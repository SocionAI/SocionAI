/**
 * Mobile API client — pure fetch, no browser APIs.
 * Uses expo-secure-store for token persistence.
 * Base URL resolved from expo-constants (injected via app.config.ts extra).
 */
import Constants from "expo-constants";
import * as Crypto from "expo-crypto";
import * as SecureStore from "expo-secure-store";
import { Platform } from "react-native";
import type { PaginatedResponse, PaginationMeta } from "@damco/ts-types";

const webMemoryStore = new Map<string, string>();

async function readCredential(key: string): Promise<string | null> {
  if (Platform.OS === "web") return webMemoryStore.get(key) ?? null;
  return SecureStore.getItemAsync(key);
}

async function writeCredential(key: string, value: string): Promise<void> {
  if (Platform.OS === "web") {
    webMemoryStore.set(key, value);
    return;
  }
  await SecureStore.setItemAsync(key, value);
}

async function deleteCredential(key: string): Promise<void> {
  if (Platform.OS === "web") {
    webMemoryStore.delete(key);
    return;
  }
  await SecureStore.deleteItemAsync(key);
}

const ACCESS_TOKEN_KEY = "damco_access_token";
const REFRESH_TOKEN_KEY = "damco_refresh_token";
const ORGANIZATION_KEY = "damco_active_organization";
let selectedOrganization: string | null | undefined;
let organizationRevision = 0;
let credentialOperation: Promise<unknown> = Promise.resolve();
function queueCredentialOperation<T>(operation: () => Promise<T>): Promise<T> {
  const pending = credentialOperation.catch(() => undefined).then(operation);
  credentialOperation = pending;
  return pending;
}

export interface MobileRequestOptions {
  organizationId?: string | null;
  signal?: AbortSignal;
  idempotencyKey?: string;
  query?: Record<string, string | number | boolean | null | undefined>;
}

export async function setMobileOrganizationId(
  organizationId: string | null,
): Promise<void> {
  organizationRevision += 1;
  selectedOrganization = organizationId;
  await queueCredentialOperation(async () => {
    if (organizationId)
      await writeCredential(ORGANIZATION_KEY, organizationId);
    else await deleteCredential(ORGANIZATION_KEY);
  });
}

export async function getMobileOrganizationId(): Promise<string | null> {
  const revision = organizationRevision;
  await credentialOperation.catch(() => undefined);
  const stored = await readCredential(ORGANIZATION_KEY);
  if (revision === organizationRevision) selectedOrganization = stored;
  return selectedOrganization ?? null;
}

export class MobileApiError extends Error {
  constructor(
    public readonly statusCode: number,
    public readonly code: string,
    message: string,
  ) {
    super(message);
    this.name = "MobileApiError";
  }
}

function getBaseUrl(): string {
  const extra = Constants.expoConfig?.extra as
    { apiBaseUrl?: string } | undefined;
  return extra?.apiBaseUrl ?? "http://localhost:8000";
}

async function getAuthHeader(): Promise<Record<string, string>> {
  await credentialOperation.catch(() => undefined);
  const token = await readCredential(ACCESS_TOKEN_KEY);
  if (token) {
    return { Authorization: `Bearer ${token}` };
  }
  return {};
}

async function request<T>(
  method: string,
  path: string,
  body?: unknown,
  options: MobileRequestOptions = {},
): Promise<{ data: T; meta?: { pagination?: PaginationMeta } }> {
  const scope = Object.hasOwn(options, "organizationId")
    ? options.organizationId
    : selectedOrganization === undefined
      ? await getMobileOrganizationId()
      : selectedOrganization;
  const query = Object.entries(options.query ?? {})
    .filter(
      ([, value]) => value !== undefined && value !== null && value !== "",
    )
    .map(
      ([key, value]) =>
        `${encodeURIComponent(key)}=${encodeURIComponent(String(value))}`,
    )
    .join("&");
  const url = `${getBaseUrl()}${path}${query ? `${path.includes("?") ? "&" : "?"}${query}` : ""}`;
  const authHeader = await getAuthHeader();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    Accept: "application/json",
    ...authHeader,
  };
  if (scope) headers["X-Organization-ID"] = scope;
  if (!["GET", "HEAD", "OPTIONS"].includes(method))
    headers["Idempotency-Key"] = options.idempotencyKey ?? Crypto.randomUUID();

  const response = await fetch(url, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
    signal: options.signal,
  });

  if (!response.ok) {
    let code = "API_ERROR";
    let message = `HTTP ${response.status}`;
    try {
      const json = (await response.json()) as {
        error?: { code?: string; message?: string };
      };
      code = json?.error?.code ?? code;
      message = json?.error?.message ?? message;
    } catch {
      // non-JSON error body
    }
    throw new MobileApiError(response.status, code, message);
  }

  const json = (await response.json()) as {
    data: T;
    meta?: { pagination?: PaginationMeta };
  };
  return json;
}

export async function apiGet<T>(
  path: string,
  options?: MobileRequestOptions,
): Promise<T> {
  return (await request<T>("GET", path, undefined, options)).data;
}

export async function apiPost<T>(
  path: string,
  body: unknown,
  options?: MobileRequestOptions,
): Promise<T> {
  return (await request<T>("POST", path, body, options)).data;
}

export async function apiPut<T>(
  path: string,
  body: unknown,
  options?: MobileRequestOptions,
): Promise<T> {
  return (await request<T>("PUT", path, body, options)).data;
}

export async function paginatedRequest<T>(
  path: string,
  options?: MobileRequestOptions,
): Promise<PaginatedResponse<T>> {
  const response = await request<T[]>("GET", path, undefined, options);
  const pagination = response.meta?.pagination;
  if (
    !Array.isArray(response.data) ||
    !pagination ||
    !Number.isInteger(pagination.page) ||
    !Number.isInteger(pagination.page_size) ||
    !Number.isInteger(pagination.total_items) ||
    !Number.isInteger(pagination.total_pages) ||
    pagination.page < 1 ||
    pagination.page_size < 1 ||
    pagination.total_items < 0 ||
    pagination.total_pages < 0 ||
    typeof pagination.has_next !== "boolean" ||
    typeof pagination.has_previous !== "boolean"
  ) {
    throw new MobileApiError(
      502,
      "INVALID_RESPONSE",
      "The server returned an incomplete list. Refresh to try again.",
    );
  }
  return { items: response.data, pagination };
}

export interface MobileSession {
  accessToken: string;
  refreshToken: string;
}

export async function getMobileSession(): Promise<MobileSession | null> {
  await credentialOperation.catch(() => undefined);
  const accessToken = await readCredential(ACCESS_TOKEN_KEY);
  const refreshToken = await readCredential(REFRESH_TOKEN_KEY);
  if (accessToken && refreshToken) {
    return { accessToken, refreshToken };
  }
  return null;
}

export async function setMobileSession(session: MobileSession): Promise<void> {
  await queueCredentialOperation(async () => {
    await writeCredential(ACCESS_TOKEN_KEY, session.accessToken);
    await writeCredential(REFRESH_TOKEN_KEY, session.refreshToken);
  });
}

export async function clearMobileSession(): Promise<void> {
  organizationRevision += 1;
  selectedOrganization = null;
  await queueCredentialOperation(async () => {
    await deleteCredential(ACCESS_TOKEN_KEY);
    await deleteCredential(REFRESH_TOKEN_KEY);
    await deleteCredential(ORGANIZATION_KEY);
  });
}

/** Env-tier label helper: maps backend environment name to display label. */
export function formatEnvTier(env: string | undefined): "DEV" | "QA" | "PROD" {
  if (!env) return "DEV";
  const normalized = env.toLowerCase();
  if (normalized === "production") return "PROD";
  if (normalized === "qa" || normalized === "staging") return "QA";
  return "DEV";
}
