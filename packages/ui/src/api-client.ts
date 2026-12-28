import type { PaginatedResponse, PaginationMeta, UserMeData } from "@socion/ts-types";

export interface StandardEnvelope<T> {
  success: boolean;
  data: T;
  meta?: Record<string, unknown> | null;
}

export interface ApiErrorDetail {
  code: string;
  message: string;
  details?: Record<string, unknown> | null;
}

export class ApiClientError extends Error {
  public readonly status: number;
  public readonly code: string;
  public readonly details?: Record<string, unknown> | null;

  constructor(
    status: number,
    code: string,
    message: string,
    details?: Record<string, unknown> | null
  ) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export interface RequestOptions extends Omit<RequestInit, "body"> {
  body?: unknown;
  query?: Record<string, unknown>;
  baseUrl?: string;
  organizationId?: string | null;
  accessToken?: string | null;
  includeIdempotencyKey?: boolean;
  retries?: number;
  retryDelayMs?: number;
}

export function buildQueryString(params?: Record<string, unknown>): string {
  if (!params) return "";
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === "") continue;
    if (Array.isArray(value)) {
      if (value.length > 0) {
        search.set(key, value.join(","));
      }
    } else {
      search.set(key, String(value));
    }
  }
  const encoded = search.toString();
  return encoded ? `?${encoded}` : "";
}

const LOOPBACK_HOSTS = new Set(["localhost", "127.0.0.1"]);

/**
 * Resolves the browser/SSR API base URL, aligning loopback hostnames
 * (`localhost` vs `127.0.0.1`) to match the active page origin so CORS and
 * `SameSite=strict` auth cookies behave identically across both URLs.
 */
export function resolveApiBaseUrl(): string {
  const configured = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").trim();
  if (typeof window === "undefined") {
    return configured;
  }
  const pageHost = window.location?.hostname?.toLowerCase();
  if (!pageHost || !LOOPBACK_HOSTS.has(pageHost)) {
    return configured;
  }
  try {
    const parsed = new URL(configured);
    const apiHost = parsed.hostname.toLowerCase();
    if (LOOPBACK_HOSTS.has(apiHost) && apiHost !== pageHost) {
      parsed.hostname = pageHost;
      return parsed.toString().replace(/\/+$/, "");
    }
  } catch {
    return configured;
  }
  return configured;
}

export function createIdempotencyKey(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return `idem-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

/** Alias kept for backwards compatibility with test suite */
export const generateIdempotencyKey = createIdempotencyKey;

export interface ApiClientOptions {
  baseUrl?: string;
  getAccessToken?: () => string | null;
  getOrganizationId?: () => string | null;
}

/**
 * Stateful API client wrapper. Wraps `apiRequest` with per-instance
 * base-URL, access-token and org-id resolution.
 */
export class ApiClient {
  private readonly baseUrl: string;
  private readonly getAccessToken: () => string | null;
  private readonly getOrganizationId: () => string | null;

  constructor(opts: ApiClientOptions = {}) {
    this.baseUrl = opts.baseUrl ?? resolveApiBaseUrl();
    this.getAccessToken = opts.getAccessToken ?? (() => null);
    this.getOrganizationId = opts.getOrganizationId ?? (() => null);
  }

  async request<T>(path: string, options: RequestOptions = {}): Promise<StandardEnvelope<T>> {
    return apiRequest<T>(path, {
      baseUrl: this.baseUrl,
      accessToken: this.getAccessToken(),
      organizationId: this.getOrganizationId(),
      includeIdempotencyKey: ["POST", "PUT", "PATCH", "DELETE"].includes(
        (options.method ?? "GET").toUpperCase()
      ),
      ...options,
    });
  }

  async envelope<T>(path: string, options: RequestOptions = {}): Promise<StandardEnvelope<T>> {
    return this.request<T>(path, options);
  }
}

/**
 * Typed REST client wrapper for FastAPI backend endpoints.
 * Supports Bearer tokens, HttpOnly cookies (credentials: "include"), X-Organization-ID context,
 * and automatic Idempotency-Key generation on mutating calls.
 */
export async function apiRequest<T>(
  path: string,
  options: RequestOptions = {}
): Promise<StandardEnvelope<T>> {
  const {
    body,
    query,
    baseUrl: baseUrlOverride,
    organizationId,
    accessToken,
    includeIdempotencyKey = false,
    retries = 0,
    retryDelayMs = 250,
    headers: customHeaders,
    method = "GET",
    signal: rawSignal,
    ...rest
  } = options;

  const nativeSignal =
    rawSignal &&
    typeof globalThis.AbortSignal === "function" &&
    rawSignal instanceof globalThis.AbortSignal
      ? rawSignal
      : undefined;

  const headers = new Headers(customHeaders);
  if (body !== undefined && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (accessToken && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${accessToken}`);
  }
  if (organizationId && !headers.has("X-Organization-ID")) {
    headers.set("X-Organization-ID", organizationId);
  }
  if (
    includeIdempotencyKey &&
    ["POST", "PUT", "PATCH", "DELETE"].includes(method.toUpperCase()) &&
    !headers.has("Idempotency-Key")
  ) {
    headers.set("Idempotency-Key", createIdempotencyKey());
  }

  const resolvedBaseUrl = (baseUrlOverride ?? resolveApiBaseUrl()).replace(/\/+$/, "");
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const qs = buildQueryString(query);
  const fullUrl = `${resolvedBaseUrl}${normalizedPath}${qs}`;

  let attempt = 0;
  while (true) {
    try {
      const response = await fetch(fullUrl, {
        method,
        headers,
        credentials: "include",
        body: body !== undefined ? JSON.stringify(body) : undefined,
        ...rest,
        ...(nativeSignal ? { signal: nativeSignal } : {}),
      });

      const payload = (await response.json().catch(() => null)) as Record<string, unknown> | null;

      if (!response.ok) {
        if (
          attempt < retries &&
          [502, 503, 504].includes(response.status) &&
          !rawSignal?.aborted
        ) {
          attempt += 1;
          await new Promise((r) => setTimeout(r, retryDelayMs * attempt));
          continue;
        }
        const errObj = payload?.error as Partial<ApiErrorDetail> | undefined;
        throw new ApiClientError(
          response.status,
          errObj?.code || `HTTP_${response.status}`,
          errObj?.message ||
            (typeof payload?.detail === "string" ? payload.detail : response.statusText) ||
            "Request failed",
          errObj?.details
        );
      }

      if (payload && "success" in payload && "data" in payload) {
        return payload as unknown as StandardEnvelope<T>;
      }

      return {
        success: true,
        data: payload as T,
        meta: null,
      };
    } catch (err) {
      if (err instanceof ApiClientError || rawSignal?.aborted || attempt >= retries) {
        throw err;
      }
      attempt += 1;
      await new Promise((r) => setTimeout(r, retryDelayMs * attempt));
    }
  }
}

export async function paginatedRequest<TItem>(
  path: string,
  options: RequestOptions = {}
): Promise<PaginatedResponse<TItem>> {
  const envelope = await apiRequest<
    TItem[] | { items?: TItem[]; pagination?: PaginationMeta }
  >(path, { method: "GET", ...options });

  const rawData = envelope.data;
  const metaPagination = envelope.meta?.pagination as PaginationMeta | undefined;

  if (Array.isArray(rawData)) {
    return {
      items: rawData,
      pagination: metaPagination ?? {
        page: 1,
        page_size: rawData.length || 20,
        total_items: rawData.length,
        total_pages: rawData.length > 0 ? 1 : 0,
        has_next: false,
        has_previous: false,
      },
    };
  }

  const items = Array.isArray(rawData?.items) ? rawData.items : [];
  const pagination =
    metaPagination ??
    rawData?.pagination ?? {
      page: 1,
      page_size: items.length || 20,
      total_items: items.length,
      total_pages: items.length > 0 ? 1 : 0,
      has_next: false,
      has_previous: false,
    };

  return { items, pagination };
}

let cookieSessionQueue: Promise<void> = Promise.resolve();

function queueCookieSessionOperation<TResult>(
  operation: () => Promise<TResult>,
): Promise<TResult> {
  const result = cookieSessionQueue.then(operation);
  cookieSessionQueue = result.then(
    () => undefined,
    () => undefined,
  );
  return result;
}

/** Restore web identity from HttpOnly cookies; never return credential tokens. */
export function restoreCookieSessionProfile(): Promise<UserMeData> {
  return queueCookieSessionOperation(async () => {
    try {
      return (await apiRequest<UserMeData>("/api/v1/auth/me")).data;
    } catch (error) {
      if (!(error instanceof ApiClientError) || error.status !== 401)
        throw error;
      await apiRequest("/api/v1/auth/refresh", {
        method: "POST",
        includeIdempotencyKey: true,
      });
      return (await apiRequest<UserMeData>("/api/v1/auth/me")).data;
    }
  });
}

/** Complete prior refresh responses before the server clears HttpOnly cookies. */
export function logoutCookieSession(): Promise<void> {
  return queueCookieSessionOperation(async () => {
    await apiRequest("/api/v1/auth/logout", {
      method: "POST",
      includeIdempotencyKey: true,
    });
  });
}

/** Only a non-secret organization preference may survive a browser restart. */
export function persistBrowserSessionOrganization(
  storageKey: string,
  activeOrgId: string | null,
): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.removeItem(storageKey);
    if (activeOrgId)
      window.localStorage.setItem(storageKey, JSON.stringify({ activeOrgId }));
  } catch {
    // Browser storage restrictions must not prevent cookie authentication.
  }
}

/** Whitelist the preference and synchronously remove any legacy JWT snapshot. */
export function readBrowserSessionOrganization(
  storageKey: string,
): string | null {
  if (typeof window === "undefined") return null;
  let activeOrgId: string | null = null;
  try {
    const parsed: unknown = JSON.parse(
      window.localStorage.getItem(storageKey) ?? "null",
    );
    if (
      parsed &&
      typeof parsed === "object" &&
      "activeOrgId" in parsed &&
      typeof parsed.activeOrgId === "string"
    ) {
      activeOrgId = parsed.activeOrgId;
    }
  } catch {
    // Corrupt or inaccessible legacy storage cannot establish an identity.
  }
  persistBrowserSessionOrganization(storageKey, activeOrgId);
  return activeOrgId;
}
