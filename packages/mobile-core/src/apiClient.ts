export type MobilePersona = "customer" | "partner" | "admin";
export type MobilePlatformTarget = "android" | "ios";

export interface MobileAppIdentity {
  persona: MobilePersona;
  platform: MobilePlatformTarget;
  bundleId: string;
  appName: string;
  apiBaseUrl: string;
}

export class MobileApiError extends Error {
  readonly status: number;
  readonly code: string;

  constructor(message: string, status = 500, code = "UNKNOWN_ERROR") {
    super(message);
    this.name = "MobileApiError";
    this.status = status;
    this.code = code;
  }
}

export interface MobileApiOptions {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  accessToken?: string | null;
  organizationId?: string | null;
  body?: unknown;
  timeoutMs?: number;
  includeIdempotencyKey?: boolean;
  idempotencyKey?: string;
  _retriedAfterRefresh?: boolean;
}

export type MobileRefreshHandler = () => Promise<string | null>;

let activeRefreshHandler: MobileRefreshHandler | null = null;
let inFlightRefreshPromise: Promise<string | null> | null = null;

export function configureMobileAuthRefresh(
  handler: MobileRefreshHandler | null,
): void {
  activeRefreshHandler = handler;
}

export function createMobileIdempotencyKey(): string {
  if (typeof globalThis.crypto?.randomUUID === "function") {
    return globalThis.crypto.randomUUID();
  }
  // Operation identifiers are not credentials. Match backend UUID headers even
  // in native runtimes without Web Crypto.
  return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (char) => {
    const value = Math.floor(Math.random() * 16);
    return (char === "x" ? value : (value & 3) | 8).toString(16);
  });
}

async function runDeduplicatedRefresh(): Promise<string | null> {
  if (!activeRefreshHandler) return null;
  if (!inFlightRefreshPromise) {
    inFlightRefreshPromise = activeRefreshHandler().finally(() => {
      inFlightRefreshPromise = null;
    });
  }
  return inFlightRefreshPromise;
}

export async function mobileApiRequest<T>(
  baseUrl: string,
  path: string,
  options: MobileApiOptions = {},
): Promise<T> {
  const method = options.method ?? "GET";
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), options.timeoutMs ?? 15000);
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
  };
  if (options.accessToken) {
    headers.Authorization = `Bearer ${options.accessToken}`;
  }
  if (options.organizationId) {
    headers["X-Organization-Id"] = options.organizationId;
  }
  const shouldAttachIdempotency =
    options.includeIdempotencyKey ?? (method === "POST" || method === "PUT" || method === "PATCH");
  if (shouldAttachIdempotency) {
    headers["Idempotency-Key"] = options.idempotencyKey ?? createMobileIdempotencyKey();
  }

  try {
    const res = await fetch(`${baseUrl.replace(/\/$/, "")}${path}`, {
      method,
      headers,
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
      signal: controller.signal,
    });
    const payload = (await res.json().catch(() => ({}))) as {
      data?: T;
      error?: { code?: string; message?: string };
    };
    if (!res.ok) {
      if (
        res.status === 401 &&
        !options._retriedAfterRefresh &&
        options.accessToken &&
        !path.startsWith("/api/v1/auth/login") &&
        !path.startsWith("/api/v1/auth/refresh")
      ) {
        const refreshedToken = await runDeduplicatedRefresh();
        if (refreshedToken) {
          return mobileApiRequest<T>(baseUrl, path, {
            ...options,
            idempotencyKey: headers["Idempotency-Key"],
            accessToken: refreshedToken,
            _retriedAfterRefresh: true,
          });
        }
      }
      throw new MobileApiError(
        payload.error?.message ?? `Request failed (${res.status})`,
        res.status,
        payload.error?.code ?? "HTTP_ERROR",
      );
    }
    return payload.data as T;
  } catch (err) {
    if (err instanceof MobileApiError) {
      throw err;
    }
    if (err instanceof Error && err.name === "AbortError") {
      throw new MobileApiError("Request timed out. Please retry.", 408, "TIMEOUT");
    }
    throw new MobileApiError("Network unavailable. Check your connection.", 0, "NETWORK_OFFLINE");
  } finally {
    clearTimeout(timer);
  }
}
