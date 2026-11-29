/**
 * Comprehensive Mobile App Unit Tests — API Client HTTP Verbs, Error Handling,
 * SecureStore Auth Injection, Multi-Org Switching, Environment Tier Formatting,
 * and Screen Endpoint Contract Verification.
 */
import fs from "node:fs";
import path from "node:path";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { __reset as resetStore } from "./mocks/expo-secure-store";
import {
  apiGet,
  apiPost,
  apiPut,
  clearMobileSession,
  formatEnvTier,
  MobileApiError,
  setMobileSession,
} from "../services/apiClient";
import { useMobileSessionStore } from "../store/session";

describe("Mobile apiClient HTTP requests, Auth Header & Error Handling", () => {
  beforeEach(() => {
    resetStore();
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it("attaches Bearer token from SecureStore on apiGet / apiPost / apiPut and unwraps envelope data", async () => {
    await setMobileSession({ accessToken: "jwt-mob-123", refreshToken: "ref-mob-456" });

    const fetchMock = vi.fn(async (_url: string, init?: RequestInit) => {
      const headers = (init?.headers ?? {}) as Record<string, string>;
      expect(headers.Authorization).toBe("Bearer jwt-mob-123");
      return {
        ok: true,
        status: 200,
        json: async () => ({ success: true, data: { ok: true, method: init?.method } }),
      } as unknown as Response;
    });
    vi.stubGlobal("fetch", fetchMock);

    const g = await apiGet<{ ok: boolean; method: string }>("/api/v1/campaigns");
    expect(g).toEqual({ ok: true, method: "GET" });

    const p = await apiPost<{ ok: boolean; method: string }>("/api/v1/approvals/1/act", {
      action: "approve",
    });
    expect(p).toEqual({ ok: true, method: "POST" });

    const u = await apiPut<{ ok: boolean; method: string }>("/api/v1/profile", {
      name: "Damco",
    });
    expect(u).toEqual({ ok: true, method: "PUT" });
    expect(fetchMock).toHaveBeenCalledTimes(3);
  });

  it("parses API JSON error envelopes and throws structured MobileApiError", async () => {
    await clearMobileSession();
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => ({
        ok: false,
        status: 422,
        json: async () => ({
          success: false,
          error: { code: "VALIDATION_ERROR", message: "Campaign start date required" },
        }),
      }))
    );

    await expect(apiPost("/api/v1/campaigns", {})).rejects.toMatchObject({
      name: "MobileApiError",
      statusCode: 422,
      code: "VALIDATION_ERROR",
      message: "Campaign start date required",
    });

    vi.stubGlobal(
      "fetch",
      vi.fn(async () => ({
        ok: false,
        status: 502,
        json: async () => {
          throw new Error("invalid json");
        },
      }))
    );
    await expect(apiGet("/api/v1/health/ready")).rejects.toBeInstanceOf(MobileApiError);
  });

  it("maps environment tiers deterministically across DEV, QA, and PROD", () => {
    expect(formatEnvTier("development")).toBe("DEV");
    expect(formatEnvTier("qa")).toBe("QA");
    expect(formatEnvTier("staging")).toBe("QA");
    expect(formatEnvTier("production")).toBe("PROD");
  });
});

describe("Mobile Multi-Organization Switching & Rehydrate Edge Cases", () => {
  beforeEach(() => {
    resetStore();
    useMobileSessionStore.setState({
      accessToken: null,
      refreshToken: null,
      activeOrgId: null,
      user: null,
      organizations: [],
      hydrated: false,
    });
  });

  it("supports switching active organization cleanly and rehydrating with no stored tokens", async () => {
    await useMobileSessionStore.getState().rehydrate();
    expect(useMobileSessionStore.getState().hydrated).toBe(true);
    expect(useMobileSessionStore.getState().accessToken).toBeNull();

    await useMobileSessionStore.getState().setSession(
      "tok-1",
      "ref-1",
      { id: "u1", email: "agency@damco.com", full_name: "Agency Lead", platform_role: "OWNER" },
      [
        { id: "org-alpha", name: "Alpha Brand", slug: "alpha" },
        { id: "org-beta", name: "Beta Client", slug: "beta" },
      ]
    );
    expect(useMobileSessionStore.getState().activeOrgId).toBe("org-alpha");

    useMobileSessionStore.getState().setActiveOrg("org-beta");
    expect(useMobileSessionStore.getState().activeOrgId).toBe("org-beta");
  });
});

describe("Mobile Screen Files & Backend API Contract Verification", () => {
  const mobileRoot = path.resolve(__dirname, "../..");

  it("verifies all mobile Expo screens and EnvironmentPill wire expected API endpoints", () => {
    const expectations: Array<[string, string]> = [
      ["src/components/EnvironmentPill.tsx", "/api/v1/platform/environment"],
      ["app/(auth)/login.tsx", "/api/v1/auth/login"],
      ["app/(tabs)/index.tsx", "/api/v1/platform/dashboard/customer"],
      ["app/(tabs)/campaigns.tsx", "/api/v1/campaigns"],
      ["app/(tabs)/inbox.tsx", "/api/v1/inbox/conversations"],
      ["app/(tabs)/calendar.tsx", "/api/v1/publishing/calendar"],
      ["app/(tabs)/approvals.tsx", "/api/v1/approvals/tasks"],
      ["app/(tabs)/accounts.tsx", "/api/v1/integrations/overview"],
    ];

    for (const [relPath, expectedEndpoint] of expectations) {
      const fullPath = path.join(mobileRoot, relPath);
      expect(fs.existsSync(fullPath)).toBe(true);
      const source = fs.readFileSync(fullPath, "utf8");
      expect(source).toContain(expectedEndpoint);
    }
  });
});
