import { describe, expect, it, vi } from "vitest";
import { ApiClient, ApiClientError, generateIdempotencyKey } from "../api-client";

describe("@socion/ui ApiClient", () => {
  it("generates unique idempotency keys and injects auth and org headers on mutations", async () => {
    const k1 = generateIdempotencyKey();
    const k2 = generateIdempotencyKey();
    expect(k1).not.toBe(k2);

    const mockFetch = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ success: true, data: { ok: true } }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );
    vi.stubGlobal("fetch", mockFetch);

    const client = new ApiClient({
      baseUrl: "http://localhost:8000",
      getAccessToken: () => "tok-123",
      getOrganizationId: () => "org-456",
    });

    const result = await client.envelope<{ ok: boolean }>("/api/v1/organizations", {
      method: "POST",
      body: JSON.stringify({ name: "Test Org" }),
    });

    expect(result.success).toBe(true);
    expect(result.data.ok).toBe(true);
    expect(mockFetch).toHaveBeenCalledTimes(1);

    const callInit = mockFetch.mock.calls[0]?.[1] as RequestInit;
    const headers = new Headers(callInit.headers);
    expect(headers.get("Authorization")).toBe("Bearer tok-123");
    expect(headers.get("X-Organization-ID")).toBe("org-456");
    expect(headers.get("Idempotency-Key")).toBeTruthy();

    vi.unstubAllGlobals();
  });

  it("throws typed ApiClientError on RFC 7807 error envelopes", async () => {
    const mockFetch = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          success: false,
          error: { code: "QUOTA_EXHAUSTED", message: "Quota limit reached" },
        }),
        { status: 429, headers: { "Content-Type": "application/json" } },
      ),
    );
    vi.stubGlobal("fetch", mockFetch);

    const client = new ApiClient({ baseUrl: "http://localhost:8000" });

    await expect(client.request("/api/v1/businesses", { method: "POST" })).rejects.toMatchObject({
      name: "ApiClientError",
      status: 429,
      code: "QUOTA_EXHAUSTED",
      message: "Quota limit reached",
    } satisfies Partial<ApiClientError>);

    vi.unstubAllGlobals();
  });
});
