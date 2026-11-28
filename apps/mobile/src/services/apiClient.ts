/**
 * Mobile API client — pure fetch, no browser APIs.
 * Uses expo-secure-store for token persistence.
 * Base URL resolved from expo-constants (injected via app.config.ts extra).
 */
import Constants from "expo-constants";
import * as SecureStore from "expo-secure-store";

const ACCESS_TOKEN_KEY = "damco_access_token";
const REFRESH_TOKEN_KEY = "damco_refresh_token";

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
    | { apiBaseUrl?: string }
    | undefined;
  return extra?.apiBaseUrl ?? "http://localhost:8000";
}

async function getAuthHeader(): Promise<Record<string, string>> {
  const token = await SecureStore.getItemAsync(ACCESS_TOKEN_KEY);
  if (token) {
    return { Authorization: `Bearer ${token}` };
  }
  return {};
}

async function request<T>(
  method: string,
  path: string,
  body?: unknown,
): Promise<T> {
  const url = `${getBaseUrl()}${path}`;
  const authHeader = await getAuthHeader();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    Accept: "application/json",
    ...authHeader,
  };

  const response = await fetch(url, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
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

  const json = (await response.json()) as { data: T };
  return json.data;
}

export async function apiGet<T>(path: string): Promise<T> {
  return request<T>("GET", path);
}

export async function apiPost<T>(path: string, body: unknown): Promise<T> {
  return request<T>("POST", path, body);
}

export async function apiPut<T>(path: string, body: unknown): Promise<T> {
  return request<T>("PUT", path, body);
}

export interface MobileSession {
  accessToken: string;
  refreshToken: string;
}

export async function getMobileSession(): Promise<MobileSession | null> {
  const accessToken = await SecureStore.getItemAsync(ACCESS_TOKEN_KEY);
  const refreshToken = await SecureStore.getItemAsync(REFRESH_TOKEN_KEY);
  if (accessToken && refreshToken) {
    return { accessToken, refreshToken };
  }
  return null;
}

export async function setMobileSession(session: MobileSession): Promise<void> {
  await SecureStore.setItemAsync(ACCESS_TOKEN_KEY, session.accessToken);
  await SecureStore.setItemAsync(REFRESH_TOKEN_KEY, session.refreshToken);
}

export async function clearMobileSession(): Promise<void> {
  await SecureStore.deleteItemAsync(ACCESS_TOKEN_KEY);
  await SecureStore.deleteItemAsync(REFRESH_TOKEN_KEY);
}

/** Env-tier label helper: maps backend environment name to display label. */
export function formatEnvTier(
  env: string | undefined,
): "DEV" | "QA" | "PROD" {
  if (!env) return "DEV";
  const normalized = env.toLowerCase();
  if (normalized === "production") return "PROD";
  if (normalized === "qa" || normalized === "staging") return "QA";
  return "DEV";
}
