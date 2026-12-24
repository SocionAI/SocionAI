import { afterEach, describe, expect, it, vi } from "vitest";
import { MobileApiError, mobileApiRequest } from "../apiClient";
import { fetchMobileCaptchaChallenge, loginMobileUser } from "../authHelpers";

describe("@damco/mobile-core", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("parses RFC 7807 error envelopes into MobileApiError", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => ({
        ok: false,
        status: 401,
        json: async () => ({
          error: { code: "MFA_REQUIRED", message: "Multi-factor authentication code is required." },
        }),
      })),
    );

    await expect(
      loginMobileUser("http://localhost:8000", { email: "a@b.com", password: "secret" }),
    ).rejects.toMatchObject({
      name: "MobileApiError",
      status: 401,
      code: "MFA_REQUIRED",
    });
  });

  it("returns data envelope on success", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => ({
        ok: true,
        status: 200,
        json: async () => ({
          data: {
            challenge_id: "c1",
            svg: "<svg></svg>",
            prompt: "Enter the 6 characters shown in the image",
            token: "tok",
            expires_in_seconds: 300,
          },
        }),
      })),
    );

    const chal = await fetchMobileCaptchaChallenge("http://localhost:8000");
    expect(chal.challenge_id).toBe("c1");
    expect(chal.svg).toContain("<svg>");
  });

  it("normalizes network failures into NETWORK_OFFLINE MobileApiError", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => {
        throw new TypeError("fetch failed");
      }),
    );

    try {
      await mobileApiRequest("http://localhost:8000", "/api/v1/health");
      expect.unreachable();
    } catch (err) {
      expect(err).toBeInstanceOf(MobileApiError);
      expect((err as MobileApiError).code).toBe("NETWORK_OFFLINE");
    }
  });
});
