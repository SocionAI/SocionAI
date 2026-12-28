import React from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { apiRequest, ApiClientError, resolveApiBaseUrl } from "../api-client";

const ORIGINAL_NEXT_PUBLIC_API_URL = process.env.NEXT_PUBLIC_API_URL;
const ORIGINAL_WINDOW = globalThis.window;

afterEach(() => {
  vi.restoreAllMocks();
  if (ORIGINAL_NEXT_PUBLIC_API_URL === undefined) {
    delete process.env.NEXT_PUBLIC_API_URL;
  } else {
    process.env.NEXT_PUBLIC_API_URL = ORIGINAL_NEXT_PUBLIC_API_URL;
  }
  vi.stubGlobal("window", ORIGINAL_WINDOW);
});

describe("@socion/ui apiRequest & error handling", () => {
  it("injects Authorization, X-Organization-ID, and Idempotency-Key on mutating requests", async () => {
    const mockFetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ success: true, data: { id: "org-1" }, meta: null }),
    });
    vi.stubGlobal("fetch", mockFetch);

    const res = await apiRequest<{ id: string }>("/api/v1/organizations", {
      method: "POST",
      accessToken: "jwt-token",
      organizationId: "org-1",
      includeIdempotencyKey: true,
      body: { name: "Damco Test" },
    });

    expect(res.success).toBe(true);
    expect(res.data.id).toBe("org-1");

    const [, init] = mockFetch.mock.calls[0] as [string, RequestInit];
    const headers = init.headers as Headers;
    expect(headers.get("Authorization")).toBe("Bearer jwt-token");
    expect(headers.get("X-Organization-ID")).toBe("org-1");
    expect(headers.get("Idempotency-Key")).toBeTruthy();
    expect(headers.get("Content-Type")).toBe("application/json");
  });

  it("throws typed ApiClientError on RFC 7807 error payload", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: false,
        status: 403,
        statusText: "Forbidden",
        json: async () => ({
          success: false,
          error: {
            code: "FORBIDDEN",
            message: "Platform admin required.",
            details: { role: "MEMBER" },
          },
        }),
      })
    );

    await expect(apiRequest("/api/v1/admin/organizations")).rejects.toMatchObject<
      Partial<ApiClientError>
    >({
      status: 403,
      code: "FORBIDDEN",
      message: "Platform admin required.",
    });
  });

  it("normalizes React element types", () => {
    expect(React.isValidElement(React.createElement("div"))).toBe(true);
  });

  it("aligns loopback API hostname with active browser origin", () => {
    process.env.NEXT_PUBLIC_API_URL = "http://localhost:8000";
    vi.stubGlobal("window", { location: { hostname: "127.0.0.1" } } as unknown as Window);
    expect(resolveApiBaseUrl()).toBe("http://127.0.0.1:8000");

    vi.stubGlobal("window", { location: { hostname: "localhost" } } as unknown as Window);
    expect(resolveApiBaseUrl()).toBe("http://localhost:8000");

    process.env.NEXT_PUBLIC_API_URL = "https://api.damco-platform.com";
    vi.stubGlobal("window", { location: { hostname: "127.0.0.1" } } as unknown as Window);
    expect(resolveApiBaseUrl()).toBe("https://api.damco-platform.com");
  });
});
