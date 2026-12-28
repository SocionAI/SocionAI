import { webcrypto } from "node:crypto";
import { TextEncoder } from "node:util";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { createOAuthReturnHandler, discardPendingOAuth, OAUTH_COMPLETION_KEY, readOAuthCompletion, rememberPendingOAuth } from "../utils/oauth-return";

const state = "callback_state_nonce_value_123456";
const redirectUri = "http://localhost:3001/integrations/callback";
const now = 1_800_000_000_000;
const context = { providerKey: "facebook", organizationId: "org-1", userId: "user-1", redirectUri, expiresAt: now + 60_000 };

function callback(query: Record<string, string> = {}): string {
  return redirectUri + "?" + new URLSearchParams({ state, code: "private-code", ...query }).toString();
}

function dependencies() {
  return {
    storage: window.localStorage, now: () => now,
    restoreSession: vi.fn(async () => ({ userId: "user-1", activeOrgId: "org-1", organizationIds: ["org-1"] })),
    finish: vi.fn(async () => undefined),
  };
}

beforeEach(() => {
  window.localStorage.clear();
  vi.stubGlobal("crypto", webcrypto);
  vi.stubGlobal("TextEncoder", TextEncoder);
});
afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

describe("OAuth browser return correlation", () => {
  it("discards only the aborted initiation and preserves another pending connection", async () => {
    await rememberPendingOAuth(state, context, localStorage, now);
    const abortedKey = Object.keys(localStorage)[0];
    await rememberPendingOAuth("another_pending_state_nonce_12345", context, localStorage, now);
    expect(abortedKey).toBeDefined();
    await discardPendingOAuth(state, localStorage);
    expect(Object.keys(localStorage)).toHaveLength(1);
    expect(localStorage.getItem(abortedKey ?? "")).toBeNull();
    expect(await createOAuthReturnHandler()(callback({ state: "another_pending_state_nonce_12345" }), dependencies())).toBe("connected");
  });

  it("keeps cleanup best effort when storage removal or browser access is rejected", async () => {
    vi.spyOn(Storage.prototype, "removeItem").mockImplementation(() => { throw new Error("Storage denied"); });
    await expect(discardPendingOAuth(state, localStorage)).resolves.toBeUndefined();
    vi.spyOn(window, "localStorage", "get").mockImplementation(() => { throw new Error("Storage unavailable"); });
    await expect(discardPendingOAuth(state)).resolves.toBeUndefined();
  });

  it("stores a hash and whitelisted metadata without credentials or the raw nonce", async () => {
    const extended = { ...context, accessToken: "must-not-persist", refreshToken: "also-private", code: "private-code" };
    await rememberPendingOAuth(state, extended, localStorage, now);
    const keys = Object.keys(localStorage);
    expect(keys).toHaveLength(1);
    expect(keys[0]).toMatch(/^socion-ai:oauth-pending:[a-f0-9]{64}$/);
    const key = keys[0];
    if (!key) throw new Error("Pending correlation was not stored");
    const saved = localStorage.getItem(key) ?? "";
    expect(saved).not.toContain(state);
    expect(saved).not.toContain("must-not-persist");
    expect(saved).not.toContain("refreshToken");
    expect(saved).not.toContain("private-code");
  });

  it("restores the session and completes duplicate calls exactly once", async () => {
    await rememberPendingOAuth(state, context, localStorage, now);
    const deps = dependencies();
    const complete = createOAuthReturnHandler();
    expect(await Promise.all([complete(callback(), deps), complete(callback(), deps)])).toEqual(["connected", "connected"]);
    expect(deps.restoreSession).toHaveBeenCalledTimes(1);
    expect(deps.finish).toHaveBeenCalledTimes(1);
    expect(deps.finish).toHaveBeenCalledWith({ providerKey: "facebook", organizationId: "org-1", state, code: "private-code", redirectUri });
    expect(Object.keys(localStorage).filter((key) => key.includes("oauth-pending"))).toEqual([]);
    const notice = localStorage.getItem(OAUTH_COMPLETION_KEY) ?? "";
    expect(notice).not.toContain(state);
    expect(notice).not.toContain("private-code");
    expect(readOAuthCompletion(localStorage, now)).toEqual({ userId: "user-1", organizationId: "org-1" });
  });

  it.each([
    redirectUri + "?code=private-code",
    callback({ state: "unmatched_nonce_12345678" }),
    callback() + "&state=another_nonce_123456",
    callback({ provider: "linkedin" }),
    callback() + "&error=access_denied",
    redirectUri + "?state=" + state,
  ])("rejects missing, mismatched or ambiguous nonce/context without making a callback (case %#)", async (url) => {
    await rememberPendingOAuth(state, context, localStorage, now);
    const deps = dependencies();
    expect(await createOAuthReturnHandler()(url, deps)).toBe("invalid");
    expect(deps.finish).not.toHaveBeenCalled();
    expect(deps.restoreSession).not.toHaveBeenCalled();
  });

  it("rejects expired metadata and removes it", async () => {
    await rememberPendingOAuth(state, context, localStorage, now);
    const deps = { ...dependencies(), now: () => now + 60_001 };
    expect(await createOAuthReturnHandler()(callback(), deps)).toBe("expired");
    expect(localStorage.length).toBe(0);
    expect(deps.finish).not.toHaveBeenCalled();
  });

  it.each([
    { userId: "other-user", activeOrgId: "org-1", organizationIds: ["org-1"] },
    { userId: "user-1", activeOrgId: "other-org", organizationIds: ["org-1", "other-org"] },
    { userId: "user-1", activeOrgId: "org-1", organizationIds: [] },
  ])("rejects a changed account, workspace or membership (case %#)", async (session) => {
    await rememberPendingOAuth(state, context, localStorage, now);
    const deps = dependencies();
    deps.restoreSession.mockResolvedValue(session);
    expect(await createOAuthReturnHandler()(callback(), deps)).toBe("session");
    expect(deps.finish).not.toHaveBeenCalled();
    expect(localStorage.length).toBe(0);
  });

  it("records provider denial through the protected callback without exposing provider text", async () => {
    await rememberPendingOAuth(state, context, localStorage, now);
    const deps = dependencies();
    deps.finish.mockRejectedValue(new Error("raw provider details and client_secret"));
    const url = redirectUri + "?" + new URLSearchParams({ state, error: "access_denied", error_description: "private provider details" });
    expect(await createOAuthReturnHandler()(url, deps)).toBe("cancelled");
    expect(deps.finish).toHaveBeenCalledWith({ providerKey: "facebook", organizationId: "org-1", state, error: "access_denied", redirectUri });
    expect(localStorage.length).toBe(0);
  });

  it("returns a safe failure and never reuses consumed correlation after a network error", async () => {
    await rememberPendingOAuth(state, context, localStorage, now);
    const deps = dependencies();
    deps.finish.mockRejectedValue(new Error("private backend error"));
    expect(await createOAuthReturnHandler()(callback(), deps)).toBe("failed");
    expect(await createOAuthReturnHandler()(callback(), deps)).toBe("invalid");
    expect(deps.finish).toHaveBeenCalledTimes(1);
  });

  it("fails closed when correlation storage is corrupt or unavailable", async () => {
    await rememberPendingOAuth(state, context, localStorage, now);
    const key = Object.keys(localStorage)[0];
    if (!key) throw new Error("Pending correlation was not stored");
    localStorage.setItem(key, "{invalid");
    expect(await createOAuthReturnHandler()(callback(), dependencies())).toBe("invalid");
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => { throw new Error("storage unavailable"); });
    expect(await createOAuthReturnHandler()(callback(), dependencies())).toBe("invalid");
  });

  it("removes stale completion notifications", () => {
    localStorage.setItem(OAUTH_COMPLETION_KEY, JSON.stringify({ userId: "user-1", organizationId: "org-1", expiresAt: now - 1 }));
    expect(readOAuthCompletion(localStorage, now)).toBeNull();
    expect(localStorage.length).toBe(0);
  });
});
