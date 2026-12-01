/**
 * Mobile app unit tests — node environment (no DOM, no Expo native).
 * Mocks: react-native, expo-secure-store, expo-constants, expo-router,
 *        expo-status-bar, expo-linking are aliased in vitest.config.ts.
 */
import { describe, it, expect, beforeEach, afterEach, vi } from "vitest";
import { __reset as resetStore } from "./mocks/expo-secure-store";
import * as SecureStore from "expo-secure-store";
import {
  setMobileSession,
  getMobileSession,
  clearMobileSession,
  formatEnvTier,
  MobileApiError,
} from "../services/apiClient";
import { useMobileSessionStore } from "../store/session";
afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

// ─────────────────────────────────────────────────────────────
// 1. formatEnvTier helper
// ─────────────────────────────────────────────────────────────
describe("formatEnvTier", () => {
  it("maps 'production' → 'PROD'", () => {
    expect(formatEnvTier("production")).toBe("PROD");
  });
  it("maps 'Production' → 'PROD' (case-insensitive)", () => {
    expect(formatEnvTier("Production")).toBe("PROD");
  });
  it("maps 'qa' → 'QA'", () => {
    expect(formatEnvTier("qa")).toBe("QA");
  });
  it("maps 'staging' → 'QA'", () => {
    expect(formatEnvTier("staging")).toBe("QA");
  });
  it("maps 'development' → 'DEV'", () => {
    expect(formatEnvTier("development")).toBe("DEV");
  });
  it("maps undefined → 'DEV'", () => {
    expect(formatEnvTier(undefined)).toBe("DEV");
  });
});

// ─────────────────────────────────────────────────────────────
// 2. SecureStore-backed session helpers
// ─────────────────────────────────────────────────────────────
describe("Mobile session helpers", () => {
  beforeEach(() => resetStore());

  it("setMobileSession stores tokens in SecureStore", async () => {
    await setMobileSession({
      accessToken: "acc-tok-123",
      refreshToken: "ref-tok-456",
    });
    const acc = await SecureStore.getItemAsync("damco_access_token");
    const ref = await SecureStore.getItemAsync("damco_refresh_token");
    expect(acc).toBe("acc-tok-123");
    expect(ref).toBe("ref-tok-456");
  });

  it("getMobileSession returns stored session", async () => {
    await setMobileSession({
      accessToken: "acc-tok-abc",
      refreshToken: "ref-tok-def",
    });
    const session = await getMobileSession();
    expect(session).toEqual({
      accessToken: "acc-tok-abc",
      refreshToken: "ref-tok-def",
    });
  });

  it("getMobileSession returns null when no tokens stored", async () => {
    const session = await getMobileSession();
    expect(session).toBeNull();
  });

  it("clearMobileSession removes tokens from SecureStore", async () => {
    await setMobileSession({
      accessToken: "tok",
      refreshToken: "ref",
    });
    await clearMobileSession();
    const session = await getMobileSession();
    expect(session).toBeNull();
  });
});

// ─────────────────────────────────────────────────────────────
// 3. Session store (Zustand)
// ─────────────────────────────────────────────────────────────
describe("useMobileSessionStore", () => {
  beforeEach(() => {
    resetStore();
    // Reset zustand store state
    useMobileSessionStore.setState({
      accessToken: null,
      refreshToken: null,
      activeOrgId: null,
      user: null,
      organizations: [],
      hydrated: false,
    });
  });

  it("starts with no session", () => {
    const { accessToken, user, hydrated } = useMobileSessionStore.getState();
    expect(accessToken).toBeNull();
    expect(user).toBeNull();
    expect(hydrated).toBe(false);
  });

  it("setSession stores tokens and user in state", async () => {
    const store = useMobileSessionStore.getState();
    await store.setSession(
      "access-123",
      "refresh-456",
      { id: "u1", email: "test@example.com", full_name: "Test User" },
      [{ id: "org1", name: "DAMCO", slug: "damco" }],
    );
    const state = useMobileSessionStore.getState();
    expect(state.accessToken).toBe("access-123");
    expect(state.user?.email).toBe("test@example.com");
    expect(state.activeOrgId).toBe("org1");
    expect(state.hydrated).toBe(true);
  });

  it("logout clears state", async () => {
    const store = useMobileSessionStore.getState();
    await store.setSession(
      "access-123",
      "refresh-456",
      { id: "u1", email: "test@example.com", full_name: "Test User" },
      [],
    );
    await useMobileSessionStore.getState().logout();
    const state = useMobileSessionStore.getState();
    expect(state.accessToken).toBeNull();
    expect(state.user).toBeNull();
  });

  it("rehydrate verifies the stored token and restores its actual user and organizations", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        Response.json({
          success: true,
          data: {
            user: {
              id: "restored-user",
              email: "owner@example.com",
              full_name: "Restored Owner",
              is_active: true,
              is_verified: true,
              is_platform_admin: false,
            },
            organizations: [
              {
                organization_id: "restored-org",
                organization_name: "Restored workspace",
                org_type: "STANDARD",
                role: "OWNER",
                status: "ACTIVE",
              },
            ],
          },
        }),
      ),
    );
    await setMobileSession({
      accessToken: "persisted-tok",
      refreshToken: "persisted-ref",
    });
    await useMobileSessionStore.getState().rehydrate();
    const state = useMobileSessionStore.getState();
    expect(state.accessToken).toBe("persisted-tok");
    expect(state.hydrated).toBe(true);
    expect(state.user?.id).toBe("restored-user");
    expect(state.activeOrgId).toBe("restored-org");
  });
});

// ─────────────────────────────────────────────────────────────
// 4. MobileApiError class
// ─────────────────────────────────────────────────────────────
describe("MobileApiError", () => {
  it("carries statusCode and code", () => {
    const err = new MobileApiError(401, "UNAUTHORIZED", "Token expired");
    expect(err.statusCode).toBe(401);
    expect(err.code).toBe("UNAUTHORIZED");
    expect(err.message).toBe("Token expired");
    expect(err.name).toBe("MobileApiError");
  });

  it("is instanceof Error", () => {
    const err = new MobileApiError(403, "FORBIDDEN", "No access");
    expect(err instanceof Error).toBe(true);
  });
});

// ─────────────────────────────────────────────────────────────
// 5. TypeScript contract smoke test — TS types from @damco/ts-types
// ─────────────────────────────────────────────────────────────
describe("@damco/ts-types contract", () => {
  it("ApprovalWorkflowSummaryDTO & CampaignSummary shapes resolve from package", async () => {
    // Dynamic import to verify the ts-types package resolves from workspace
    const types = await import("@damco/ts-types");
    // The package must export something (index.ts re-exports)
    expect(typeof types).toBe("object");
    const sampleCampaign: import("@damco/ts-types").CampaignSummary = {
      id: "camp-1",
      organization_id: "org-1",
      business_id: "biz-1",
      location_id: null,
      owner_user_id: null,
      code: "CMP-2026-001",
      name: "Mobile Readiness Campaign",
      objective: "BRAND_AWARENESS",
      status: "DRAFT",
      priority: "MEDIUM",
      start_at: null,
      end_at: null,
      timezone: "UTC",
      approval_required: true,
      approval_status: "NONE",
      planned_budget_cents: 10000,
      actual_spend_cents: 0,
      currency: "USD",
      channels_count: 1,
      channel_keys: ["linkedin"],
      tags_json: [],
      wizard_step: 1,
      created_at: "2026-11-29T00:00:00Z",
      updated_at: "2026-11-29T00:00:00Z",
    };
    expect(sampleCampaign.status).toBe("DRAFT");
  });
});
