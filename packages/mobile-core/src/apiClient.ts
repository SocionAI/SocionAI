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
}

export async function mobileApiRequest<T>(
  baseUrl: string,
  path: string,
  options: MobileApiOptions = {},
): Promise<T> {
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

  try {
    const res = await fetch(`${baseUrl.replace(/\/$/, "")}${path}`, {
      method: options.method ?? "GET",
      headers,
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
      signal: controller.signal,
    });
    const payload = (await res.json().catch(() => ({}))) as {
      data?: T;
      error?: { code?: string; message?: string };
    };
    if (!res.ok) {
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
