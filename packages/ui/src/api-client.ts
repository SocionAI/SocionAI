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
  organizationId?: string | null;
  accessToken?: string | null;
  includeIdempotencyKey?: boolean;
}

export function resolveApiBaseUrl(): string {
  return process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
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
 * Stateful API client wrapper.  Wraps `apiRequest` with per-instance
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
    const original = resolveApiBaseUrl;
    // Temporarily override base URL resolution via env override pattern
    const prevUrl = process.env.NEXT_PUBLIC_API_URL;
    process.env.NEXT_PUBLIC_API_URL = this.baseUrl;
    try {
      return await apiRequest<T>(path, {
        accessToken: this.getAccessToken(),
        organizationId: this.getOrganizationId(),
        includeIdempotencyKey: ["POST", "PUT", "PATCH", "DELETE"].includes(
          (options.method ?? "GET").toUpperCase()
        ),
        ...options,
      });
    } finally {
      if (prevUrl === undefined) {
        delete process.env.NEXT_PUBLIC_API_URL;
      } else {
        process.env.NEXT_PUBLIC_API_URL = prevUrl;
      }
      void original; // suppress unused warning
    }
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
    organizationId,
    accessToken,
    includeIdempotencyKey = false,
    headers: customHeaders,
    method = "GET",
    ...rest
  } = options;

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

  const baseUrl = resolveApiBaseUrl().replace(/\/+$/, "");
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const response = await fetch(`${baseUrl}${normalizedPath}`, {
    method,
    headers,
    credentials: "include",
    body: body !== undefined ? JSON.stringify(body) : undefined,
    ...rest,
  });

  const payload = (await response.json().catch(() => null)) as Record<string, unknown> | null;

  if (!response.ok) {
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
}
