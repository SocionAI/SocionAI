import { webcrypto } from "node:crypto";
import { TextEncoder } from "node:util";
import React, { act, StrictMode } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { ConnectedAccountsHubPanel } from "../components/ConnectedAccountsHubPanel";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { OAuthReturnPanel } from "../components/OAuthReturnPanel";
import { OAUTH_COMPLETION_KEY, rememberPendingOAuth } from "../utils/oauth-return";
import { useCustomerSessionStore } from "../store/session";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
const { mockApiRequest } = vi.hoisted(() => ({ mockApiRequest: vi.fn() }));
vi.mock("@socion/ui", async (importOriginal) => ({ ...await importOriginal<typeof import("@socion/ui")>(), apiRequest: mockApiRequest }));
let root: Root | null = null;
let container: HTMLDivElement;
beforeEach(() => {
  vi.stubGlobal("crypto", webcrypto);
  vi.stubGlobal("TextEncoder", TextEncoder);
  localStorage.clear();
  useCustomerSessionStore.setState({
    hydrated: true, activeOrgId: "org-1",
    user: { id: "user-1", email: "owner@example.com", full_name: "Owner", is_active: true, is_verified: true, is_platform_admin: false },
    organizations: [{ organization_id: "org-1", organization_name: "Workspace", org_type: "STANDARD", role: "OWNER", status: "ACTIVE" }],
  });
  vi.spyOn(useCustomerSessionStore.getState(), "hydrateFromStorage").mockResolvedValue(undefined);
  container = document.createElement("div");
  document.body.appendChild(container);
});
afterEach(() => {
  act(() => root?.unmount());
  root = null;
  container.remove();
  vi.restoreAllMocks();
  vi.clearAllMocks();
  vi.unstubAllGlobals();
  localStorage.clear();
});

async function renderReturn(state: string): Promise<void> {
  const redirectUri = window.location.origin + "/integrations/callback";
  await rememberPendingOAuth(state, { providerKey: "facebook", userId: "user-1", organizationId: "org-1", redirectUri, expiresAt: Date.now() + 60_000 });
  window.history.replaceState(null, "", "/integrations/callback?" + new URLSearchParams({ state, code: "provider-private-code" }));
  await act(async () => { root = createRoot(container); root.render(<StrictMode><OAuthReturnPanel /></StrictMode>); });
  await act(async () => { await new Promise((resolve) => setTimeout(resolve, 50)); });
}

describe("OAuth return page", () => {
  it("refreshes the original Hub only for a matching non-secret completion event", async () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const invalidate = vi.spyOn(client, "invalidateQueries");
    mockApiRequest.mockImplementation(async (path: string) => ({ success: true, data: path.includes("integrations/overview") ? { sandbox_mode: false, providers: [], summary: { total_providers: 0, connected_accounts_count: 0, expiring_soon_count: 0, attention_required_count: 0 } } : [] }));
    await act(async () => { root = createRoot(container); root.render(<QueryClientProvider client={client}><ConnectedAccountsHubPanel onOpenProviderWorkspace={() => undefined} /></QueryClientProvider>); });
    await act(async () => { await new Promise((resolve) => setTimeout(resolve, 40)); });
    localStorage.setItem(OAUTH_COMPLETION_KEY, JSON.stringify({ userId: "other-user", organizationId: "org-1", expiresAt: Date.now() + 60_000 }));
    act(() => window.dispatchEvent(new StorageEvent("storage", { key: OAUTH_COMPLETION_KEY, storageArea: localStorage })));
    expect(invalidate).not.toHaveBeenCalled();
    localStorage.setItem(OAUTH_COMPLETION_KEY, JSON.stringify({ userId: "user-1", organizationId: "org-1", expiresAt: Date.now() + 60_000 }));
    await act(async () => { window.dispatchEvent(new StorageEvent("storage", { key: OAUTH_COMPLETION_KEY, storageArea: localStorage })); });
    expect(invalidate).toHaveBeenCalledWith({ queryKey: ["integrations-overview"] });
    expect(invalidate).toHaveBeenCalledWith({ queryKey: ["customer-dashboard-summary"] });
    expect(localStorage.getItem(OAUTH_COMPLETION_KEY)).toBeNull();
    client.clear();
  });
  it("submits one protected JSON callback under StrictMode and clears the URL", async () => {
    mockApiRequest.mockResolvedValue({ success: true, data: { status: "connected" } });
    await renderReturn("page_success_state_nonce_12345");
    expect(mockApiRequest).toHaveBeenCalledTimes(1);
    expect(mockApiRequest).toHaveBeenCalledWith("/api/v1/integrations/oauth/callback/facebook", expect.objectContaining({
      method: "POST", organizationId: "org-1", includeIdempotencyKey: true,
      body: expect.objectContaining({ state: "page_success_state_nonce_12345", code: "provider-private-code" }),
    }));
    expect(window.location.search).toBe("");
    expect(container.textContent).toContain("Account connected");
    expect(container.querySelector("main")).not.toBeNull();
  });

  it("shows a recovery action without exposing raw provider or backend errors", async () => {
    mockApiRequest.mockRejectedValue(new Error("raw provider client_secret=private"));
    await renderReturn("page_failed_state_nonce_12345");
    expect(container.textContent).toContain("Connection could not be completed");
    expect(container.textContent).toContain("Return and try again");
    expect(container.textContent).not.toContain("client_secret");
    expect(container.querySelector('[role="alert"]')).not.toBeNull();
    expect(window.location.search).toBe("");
  });
});
