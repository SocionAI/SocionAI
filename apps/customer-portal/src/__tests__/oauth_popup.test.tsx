import { webcrypto } from "node:crypto";
import { TextEncoder } from "node:util";
import type { ConnectionsOverviewDTO } from "@socion/ts-types";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ConnectedAccountsHubPanel } from "../components/ConnectedAccountsHubPanel";
import { useCustomerSessionStore } from "../store/session";
import { rememberPendingOAuth } from "../utils/oauth-return";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
const { mockApiRequest } = vi.hoisted(() => ({ mockApiRequest: vi.fn() }));
vi.mock("@socion/ui", async (importOriginal) => ({ ...await importOriginal<typeof import("@socion/ui")>(), apiRequest: mockApiRequest }));

const overviewKey = ["integrations-overview", "org-1", "", "user-1"];
const state = "popup_pending_state_nonce_123456";
const authorizationUrl = "https://provider.example/authorize?state=opaque";
let root: Root | null;
let container: HTMLDivElement;
let client: QueryClient;

function overview(sandboxMode = false): ConnectionsOverviewDTO {
  return {
    organization_id: "org-1", sandbox_mode: sandboxMode,
    summary: { total_providers: 1, connected_accounts_count: 0, healthy_connections_count: 0, expiring_soon_count: 0, attention_required_count: 0 },
    providers: [{ provider_id: "provider-1", provider_key: "facebook", name: "Facebook", category: "SOCIAL_MEDIA", description: "Connect a business page", auth_mechanism: "OAUTH2", api_version: "v1", webhook_supported: true, webhook_mode: "PUSH", supports_pkce: true, supported_capabilities: [], unsupported_capabilities: [], connections: [] }],
  };
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason: unknown) => void;
  const promise = new Promise<T>((accept, decline) => { resolve = accept; reject = decline; });
  return { promise, resolve, reject };
}

function authorizationResponse(url = authorizationUrl) {
  return { success: true, data: { state, authorization_url: url, expires_at: new Date(Date.now() + 60_000).toISOString() } };
}

function reservedWindow() {
  const blank = {
    closed: false,
    opener: window as Window | null,
    document: document.implementation.createHTMLDocument(""),
    navigation: vi.fn(),
    close: vi.fn(() => { blank.closed = true; }),
  };
  const createElement = blank.document.createElement.bind(blank.document);
  vi.spyOn(blank.document, "createElement").mockImplementation((tagName, options) => {
    const element = createElement(tagName, options);
    if (element instanceof HTMLAnchorElement) {
      vi.spyOn(element, "click").mockImplementation(() => {
        expect(element.referrerPolicy).toBe("no-referrer");
        expect(element.rel).toBe("noreferrer");
        expect(element.target).toBe("_self");
        blank.navigation(element.href);
      });
    }
    return element;
  });
  return { blank, popup: blank as unknown as Window };
}

async function renderHub(sandboxMode = false): Promise<void> {
  client.setQueryData(overviewKey, overview(sandboxMode));
  mockApiRequest.mockImplementation(async (path: string) => ({ success: true, data: path.includes("integrations/overview") ? overview(sandboxMode) : [] }));
  await act(async () => {
    root = createRoot(container);
    root.render(<QueryClientProvider client={client}><ConnectedAccountsHubPanel onOpenProviderWorkspace={() => undefined} /></QueryClientProvider>);
  });
}

async function clickConnect(): Promise<void> {
  const button = container.querySelector<HTMLButtonElement>('[data-testid="hub-connect-facebook"]');
  expect(button).not.toBeNull();
  await act(async () => { button?.click(); });
}

function authorizeCalls() {
  return mockApiRequest.mock.calls.filter(([path]) => String(path).endsWith("/authorize"));
}

beforeEach(() => {
  vi.stubGlobal("crypto", webcrypto);
  vi.stubGlobal("TextEncoder", TextEncoder);
  localStorage.clear();
  useCustomerSessionStore.setState({
    hydrated: true, activeOrgId: "org-1",
    user: { id: "user-1", email: "owner@example.com", full_name: "Owner", is_active: true, is_verified: true, is_platform_admin: false },
    organizations: [{ organization_id: "org-1", organization_name: "Workspace", org_type: "STANDARD", role: "OWNER", status: "ACTIVE" }],
  });
  container = document.createElement("div");
  document.body.appendChild(container);
  root = null;
  client = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: Infinity } } });
});

afterEach(() => {
  act(() => root?.unmount());
  root = null;
  client.clear();
  container.remove();
  vi.restoreAllMocks();
  vi.clearAllMocks();
  vi.unstubAllGlobals();
  localStorage.clear();
});

describe("OAuth authorization window", () => {
  it("reports a blocked window before requesting authorization and permits retry", async () => {
    vi.spyOn(window, "open").mockReturnValue(null);
    await renderHub();
    await clickConnect();
    expect(authorizeCalls()).toHaveLength(0);
    expect(container.textContent).toContain("Allow popups for SocionAI");
    expect(container.querySelector('[role="alert"]')?.textContent).toContain("Allow popups for SocionAI");
    expect(container.textContent).not.toContain("Opened OAuth authorization");
    expect(container.querySelector<HTMLButtonElement>('[data-testid="hub-connect-facebook"]')?.disabled).toBe(false);
  });

  it("reserves a safe blank window during the click and navigates only after delayed authorization", async () => {
    const { blank, popup } = reservedWindow();
    const open = vi.spyOn(window, "open").mockReturnValue(popup);
    await renderHub();
    const pending = deferred<ReturnType<typeof authorizationResponse>>();
    mockApiRequest.mockImplementation((path: string) => {
      if (path.endsWith("/authorize")) {
        expect(open).toHaveBeenCalledWith("about:blank", "_blank");
        expect(blank.opener).toBeNull();
        expect(blank.document.querySelector('meta[name="referrer"]')?.getAttribute("content")).toBe("no-referrer");
        expect(blank.document.querySelector('[role="status"]')?.textContent).toContain("Preparing secure authorization");
        return pending.promise;
      }
      return Promise.resolve({ success: true, data: [] });
    });
    await clickConnect();
    expect(blank.navigation).not.toHaveBeenCalled();
    await act(async () => {
      pending.resolve(authorizationResponse());
      await vi.waitFor(() => expect(blank.navigation).toHaveBeenCalledWith(authorizationUrl));
    });
    expect(Object.keys(localStorage).some((key) => key.startsWith("socion-ai:oauth-pending:"))).toBe(true);
    expect(container.textContent).toContain("Opened OAuth authorization for Facebook");
    expect(container.querySelector('[role="status"]')?.textContent).toContain("Opened OAuth authorization for Facebook");
    act(() => root?.unmount());
    root = null;
    expect(blank.close).not.toHaveBeenCalled();
  });

  it("closes the reservation and shows safe recovery when authorization fails", async () => {
    const { blank, popup } = reservedWindow();
    vi.spyOn(window, "open").mockReturnValue(popup);
    await renderHub();
    mockApiRequest.mockRejectedValue(new Error("provider client_secret=private"));
    await clickConnect();
    expect(blank.close).toHaveBeenCalledTimes(1);
    expect(blank.navigation).not.toHaveBeenCalled();
    expect(container.textContent).toContain("Select Connect to try again");
    expect(container.textContent).not.toContain("client_secret");
    expect(container.textContent).not.toContain("Opened OAuth authorization");
  });

  it("does not navigate a window closed while the authorization request is pending", async () => {
    const { blank, popup } = reservedWindow();
    vi.spyOn(window, "open").mockReturnValue(popup);
    await renderHub();
    const pending = deferred<ReturnType<typeof authorizationResponse>>();
    mockApiRequest.mockReturnValue(pending.promise);
    await clickConnect();
    blank.closed = true;
    await act(async () => { pending.resolve(authorizationResponse()); });
    expect(blank.navigation).not.toHaveBeenCalled();
    expect(container.textContent).toContain("window was closed");
    expect(Object.keys(localStorage)).toHaveLength(0);
  });

  it("closes a reserved window on unmount while the request is pending", async () => {
    const { blank, popup } = reservedWindow();
    vi.spyOn(window, "open").mockReturnValue(popup);
    await renderHub();
    const pending = deferred<ReturnType<typeof authorizationResponse>>();
    mockApiRequest.mockReturnValue(pending.promise);
    await clickConnect();
    act(() => root?.unmount());
    root = null;
    expect(blank.close).toHaveBeenCalledTimes(1);
    await act(async () => { pending.resolve(authorizationResponse()); });
    expect(blank.navigation).not.toHaveBeenCalled();
    expect(Object.keys(localStorage)).toHaveLength(0);
  });

  it("keeps known sandbox authorization inline without opening a window", async () => {
    const open = vi.spyOn(window, "open");
    await renderHub(true);
    mockApiRequest.mockImplementation(async (path: string) => path.endsWith("/authorize") ? authorizationResponse() : { success: true, data: path.includes("integrations/overview") ? overview(true) : [] });
    await clickConnect();
    expect(open).not.toHaveBeenCalled();
    expect(mockApiRequest).toHaveBeenCalledWith("/api/v1/integrations/oauth/callback/facebook", expect.objectContaining({ method: "POST" }));
    expect(container.textContent).toContain("Connected Facebook via Sandbox OAuth flow");
  });

  it("closes a reservation if current environment metadata resolves to sandbox", async () => {
    const { blank, popup } = reservedWindow();
    vi.spyOn(window, "open").mockReturnValue(popup);
    await renderHub();
    const pending = deferred<ReturnType<typeof authorizationResponse>>();
    mockApiRequest.mockImplementation((path: string) => path.endsWith("/authorize") ? pending.promise : Promise.resolve({ success: true, data: path.includes("integrations/overview") ? overview(true) : [] }));
    await clickConnect();
    await act(async () => { client.setQueryData(overviewKey, overview(true)); pending.resolve(authorizationResponse()); });
    expect(blank.close).toHaveBeenCalledTimes(1);
    expect(blank.navigation).not.toHaveBeenCalled();
    expect(mockApiRequest).toHaveBeenCalledWith("/api/v1/integrations/oauth/callback/facebook", expect.objectContaining({ method: "POST" }));
  });

  it.each(["javascript:alert(1)", "https://user:private@provider.example/authorize"])("rejects an unsafe authorization destination (case %#)", async (url) => {
    const { blank, popup } = reservedWindow();
    vi.spyOn(window, "open").mockReturnValue(popup);
    await renderHub();
    mockApiRequest.mockResolvedValue(authorizationResponse(url));
    await clickConnect();
    expect(blank.close).toHaveBeenCalledTimes(1);
    expect(blank.navigation).not.toHaveBeenCalled();
    expect(container.textContent).toContain("Select Connect to try again");
    expect(container.textContent).not.toContain(url);
  });

  it("removes only its own correlation when navigation fails after persistence", async () => {
    const { blank, popup } = reservedWindow();
    blank.navigation.mockImplementation(() => { throw new Error("Navigation denied"); });
    vi.spyOn(window, "open").mockReturnValue(popup);
    await renderHub();
    await rememberPendingOAuth("another_pending_connection_nonce", { providerKey: "linkedin", organizationId: "org-1", userId: "user-1", redirectUri: window.location.origin + "/integrations/callback", expiresAt: Date.now() + 60_000 });
    const originalKeys = Object.keys(localStorage);
    mockApiRequest.mockResolvedValue(authorizationResponse());
    await clickConnect();
    await act(async () => {
      await vi.waitFor(() => expect(blank.close).toHaveBeenCalledTimes(1));
      await vi.waitFor(() => expect(Object.keys(localStorage)).toEqual(originalKeys));
    });
    expect(container.textContent).not.toContain("Opened OAuth authorization");
  });
});
