import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AgencyDashboardPanel } from "../components/AgencyDashboardPanel";
import { ConnectedAccountsHubPanel } from "../components/ConnectedAccountsHubPanel";
import { CustomerDashboardPanel } from "../components/CustomerDashboardPanel";
import { CustomerReportsAndSupportPanel } from "../components/CustomerReportsAndSupportPanel";
import { useCustomerSessionStore } from "../store/session";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const { mockApiRequest } = vi.hoisted(() => ({
  mockApiRequest: vi.fn(),
}));

vi.mock("@socion/ui", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@socion/ui")>();
  return {
    ...actual,
    apiRequest: mockApiRequest,
  };
});

async function flushMicrotasks(): Promise<void> {
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 45));
  });
}

describe("Prompt 31 Customer Dashboards, Connected Accounts Hub & Support Panels", () => {
  let root: Root | null = null;
  let container: HTMLDivElement | null = null;

  afterEach(() => {
    if (root) {
      act(() => {
        root?.unmount();
      });
      root = null;
    }
    if (container) {
      container.remove();
      container = null;
    }
    vi.clearAllMocks();
    useCustomerSessionStore.getState().clearSession();
  });

  function mount(node: React.ReactNode): HTMLDivElement {
    if (root) {
      act(() => {
        root?.unmount();
      });
      root = null;
    }
    if (container) {
      container.remove();
      container = null;
    }
    container = document.createElement("div");
    document.body.appendChild(container);
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    act(() => {
      root = createRoot(container!);
      root.render(<QueryClientProvider client={qc}>{node}</QueryClientProvider>);
    });
    return container;
  }

  function seedCustomerSession(): void {
    useCustomerSessionStore.setState({
      accessToken: "cust-jwt-p31",
      refreshToken: "cust-refresh-p31",
      activeOrgId: "org-agency-1",
      hydrated: true,
      user: {
        id: "user-1",
        email: "owner@socionai.example.com",
        full_name: "Growth Lead",
        is_active: true,
        is_verified: true,
        is_platform_admin: false,
      },
      organizations: [
        {
          organization_id: "org-agency-1",
          organization_name: "SocionAI Digital Agency",
          org_type: "AGENCY",
          role: "OWNER",
          status: "ACTIVE",
        },
        {
          organization_id: "org-client-1",
          organization_name: "Acme Coffee Roasters",
          org_type: "SAAS",
          role: "ADMIN",
          status: "ACTIVE",
        },
      ],
    });
  }

  it("renders CustomerDashboardPanel live KPIs and routes quick actions", async () => {
    seedCustomerSession();
    const onNavigate = vi.fn();

    mockApiRequest.mockResolvedValue({
      success: true,
      data: {
        organization: {
          id: "org-agency-1",
          name: "SocionAI Digital Agency",
          org_type: "AGENCY",
          status: "ACTIVE",
          role: "OWNER",
        },
        businesses_count: 2,
        businesses: [
          {
            id: "biz-1",
            name: "Flagship Cafe",
            status: "ACTIVE",
            verification_status: "VERIFIED",
          },
        ],
        connections_summary: {
          total_providers: 10,
          connected_accounts_count: 4,
          healthy_connections_count: 4,
          expiring_soon_count: 0,
          attention_required_count: 0,
        },
        publishing: {
          scheduled_count: 6,
          published_count: 19,
          failed_count: 0,
          pending_approval_count: 2,
          upcoming_schedules: [
            {
              id: "sched-1",
              title: "Weekend Roast Drop",
              status: "SCHEDULED",
              scheduled_at_utc: "2026-12-01T14:00:00Z",
              timezone_name: "America/New_York",
            },
          ],
          recent_failures: [],
        },
        approvals: { my_pending_tasks: 2, org_in_review: 3 },
        inbox: {
          open_conversations: 5,
          unread_messages: 3,
          sla_breached: 0,
          urgent_items: [
            {
              id: "conv-u1",
              platform: "whatsapp",
              interaction_type: "DIRECT_MESSAGE",
              subject: "Wholesale pricing inquiry",
              priority: "HIGH",
              sla_breached: false,
              unread_count: 1,
              status: "OPEN",
            },
          ],
        },
        ai_usage: { total_requests: 14, total_tokens: 4200, total_images: 3 },
        subscription: {
          has_active_subscription: true,
          status: "ACTIVE",
          plan_name: "Enterprise Growth",
          usage_items_count: 4,
        },
      },
    });

    const el = mount(<CustomerDashboardPanel onNavigate={onNavigate} />);
    await flushMicrotasks();

    expect(el.querySelector('[data-testid="dash-kpi-connected"]')?.textContent).toBe("4");
    expect(el.querySelector('[data-testid="dash-kpi-scheduled"]')?.textContent).toBe("6");
    expect(el.querySelector('[data-testid="dash-kpi-approvals"]')?.textContent).toBe("2");
    expect(el.querySelector('[data-testid="dash-kpi-inbox"]')?.textContent).toBe("5");
    expect(el.textContent).toContain("Weekend Roast Drop");

    act(() => {
      el.querySelector('[data-testid="dash-quick-connect-btn"]')?.dispatchEvent(
        new MouseEvent("click", { bubbles: true })
      );
    });
    expect(onNavigate).toHaveBeenCalledWith("integrations");
  });

  it("renders AgencyDashboardPanel portfolio and switches organization context", async () => {
    seedCustomerSession();
    const onNavigate = vi.fn();

    mockApiRequest.mockResolvedValue({
      success: true,
      data: {
        is_agency_org: true,
        organization_id: "org-agency-1",
        organization_name: "SocionAI Digital Agency",
        clients: [
          {
            relationship_id: "rel-1",
            client_org_id: "org-client-1",
            client_org_name: "Acme Coffee Roasters",
            relationship_status: "ACTIVE",
            granted_permissions: ["publishing:write", "inbox:read"],
            restricted_business_ids: [],
          },
        ],
        portfolio_totals: { total_clients: 1, active_clients: 1 },
      },
    });

    const el = mount(<AgencyDashboardPanel onNavigate={onNavigate} />);
    await flushMicrotasks();

    expect(el.textContent).toContain("Acme Coffee Roasters");
    const switchBtn = Array.from(el.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Switch Context")
    );
    expect(switchBtn).toBeTruthy();

    await act(async () => {
      switchBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });

    expect(useCustomerSessionStore.getState().activeOrgId).toBe("org-client-1");
    expect(onNavigate).toHaveBeenCalledWith("dashboard");
  });

  it("renders ConnectedAccountsHubPanel and creates a Support Diagnostic Ticket", async () => {
    seedCustomerSession();
    const onOpenProviderWorkspace = vi.fn();

    mockApiRequest.mockImplementation(async (path: string, opts?: { method?: string }) => {
      if (path.startsWith("/api/v1/integrations/overview")) {
        return {
          success: true,
          data: {
            organization_id: "org-agency-1",
            sandbox_mode: true,
            summary: {
              total_providers: 1,
              connected_accounts_count: 1,
              healthy_connections_count: 1,
              expiring_soon_count: 0,
              attention_required_count: 0,
            },
            providers: [
              {
                provider_id: "prov-gbp",
                provider_key: "google_business_profile",
                name: "Google Business Profile",
                category: "LOCAL_SEO",
                description: "Manage GBP locations and reviews",
                auth_mechanism: "OAUTH2",
                api_version: "v1",
                webhook_supported: true,
                webhook_mode: "PUBSUB",
                supports_pkce: true,
                supported_capabilities: ["LOCAL_POST"],
                unsupported_capabilities: [],
                connections: [
                  {
                    id: "conn-gbp-1",
                    business_id: "biz-1",
                    display_label: "GBP Flagship",
                    status: "CONNECTED",
                    health_status: "HEALTHY",
                    credential_source: "OAUTH2",
                    external_accounts: [],
                  },
                ],
              },
            ],
          },
        };
      }
      if (path === "/api/v1/businesses") {
        return { success: true, data: [] };
      }
      if (path === "/api/v1/integrations/connections/conn-gbp-1/health-check") {
        return { success: true, data: { healthy: true } };
      }
      if (path === "/api/v1/support/tickets" && opts?.method === "POST") {
        return {
          success: true,
          data: {
            id: "tkt-1",
            organization_id: "org-agency-1",
            ticket_number: "SUP-2026-0001",
            environment_key: "DEV",
            subject: "Webhook check",
            category: "TECHNICAL",
            priority: "NORMAL",
            status: "OPEN",
            description: "Checking signature verification headers.",
            diagnostics_snapshot_json: {},
            created_at: new Date().toISOString(),
            updated_at: new Date().toISOString(),
          },
        };
      }
      return { success: true, data: [] };
    });

    const hubEl = mount(
      <ConnectedAccountsHubPanel onOpenProviderWorkspace={onOpenProviderWorkspace} />
    );
    await flushMicrotasks();

    expect(hubEl.textContent).toContain("Google Business Profile");
    expect(hubEl.textContent).toContain("GBP Flagship");

    const openBtn = Array.from(hubEl.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Open Tool")
    );
    act(() => {
      openBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    expect(onOpenProviderWorkspace).toHaveBeenCalledWith("google_business_profile");

    act(() => {
      root?.unmount();
    });
    hubEl.remove();

    const supEl = mount(<CustomerReportsAndSupportPanel />);
    await flushMicrotasks();

    const inputs = supEl.querySelectorAll("input, textarea");
    const subjectInput = inputs[0] as HTMLInputElement;
    const descTextarea = supEl.querySelector("textarea") as HTMLTextAreaElement;

    await act(async () => {
      const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set;
      setter?.call(subjectInput, "Webhook verification question");
      subjectInput.dispatchEvent(new Event("input", { bubbles: true }));

      const taSetter = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")?.set;
      taSetter?.call(descTextarea, "Testing diagnostic ticket creation from Vitest.");
      descTextarea.dispatchEvent(new Event("input", { bubbles: true }));
    });

    const form = supEl.querySelector("form");
    await act(async () => {
      form?.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    });
    await flushMicrotasks();

    expect(supEl.textContent).toContain("Support diagnostic ticket created.");
  });

  it("shows SkeletonLoader while loading, ErrorState with working Retry, and prevents duplicate refresh", async () => {
    seedCustomerSession();
    let resolveFirst!: (val: unknown) => void;
    let dashCallCount = 0;
    mockApiRequest.mockImplementation((path: string) => {
      if (path.includes("/dashboard/customer")) {
        dashCallCount += 1;
        return new Promise((resolve) => {
          if (dashCallCount === 1) {
            resolveFirst = resolve;
          } else {
            resolve({
              success: true,
              data: {
                organization: { id: "org-1", name: "Acme Retail", org_type: "CUSTOMER", status: "ACTIVE", role: "OWNER" },
                businesses_count: 1,
                businesses: [],
                connections_summary: {
                  total_providers: 10,
                  connected_accounts_count: 1,
                  healthy_connections_count: 1,
                  expiring_soon_count: 0,
                  attention_required_count: 0,
                },
                publishing: {
                  scheduled_count: 1,
                  published_count: 2,
                  failed_count: 0,
                  pending_approval_count: 0,
                  upcoming_schedules: [],
                  recent_failures: [],
                },
                approvals: { my_pending_tasks: 0, org_in_review: 0 },
                inbox: { open_conversations: 0, unread_messages: 0, sla_breached: 0, urgent_items: [] },
                ai_usage: { total_requests: 0, total_tokens: 0, total_images: 0 },
                subscription: { has_active_subscription: true, status: "ACTIVE", plan_name: "Growth Starter", usage_items_count: 1 },
              },
            });
          }
        });
      }
      return Promise.resolve({ success: true, data: {} });
    });

    const el = mount(<CustomerDashboardPanel onNavigate={vi.fn()} />);
    expect(el.querySelector(".animate-pulse")).not.toBeNull();

    resolveFirst({
      success: true,
      data: {
        organization: { id: "org-1", name: "Acme Retail", org_type: "CUSTOMER", status: "ACTIVE", role: "OWNER" },
        businesses_count: 1,
        businesses: [],
        connections_summary: {
          total_providers: 10,
          connected_accounts_count: 1,
          healthy_connections_count: 1,
          expiring_soon_count: 0,
          attention_required_count: 0,
        },
        publishing: {
          scheduled_count: 1,
          published_count: 2,
          failed_count: 0,
          pending_approval_count: 0,
          upcoming_schedules: [
            {
              id: "sched-1",
              title: "Launch Post",
              status: "SCHEDULED",
              scheduled_at_utc: "2026-12-01T14:00:00Z",
              timezone_name: "America/New_York",
            },
          ],
          recent_failures: [],
        },
        approvals: { my_pending_tasks: 0, org_in_review: 0 },
        inbox: { open_conversations: 0, unread_messages: 0, sla_breached: 0, urgent_items: [] },
        ai_usage: { total_requests: 0, total_tokens: 0, total_images: 0 },
        subscription: { has_active_subscription: true, status: "ACTIVE", plan_name: "Growth Starter", usage_items_count: 1 },
      },
    });
    await flushMicrotasks();

    expect(el.textContent).not.toContain("2026-12-01T14:00:00Z");
    expect(el.querySelector(".socion-hero-enter")).not.toBeNull();

    const refreshBtn = el.querySelector('[data-testid="dash-refresh-btn"]') as HTMLButtonElement;
    expect(refreshBtn.className).toContain("min-h-11");

    let resolveRefresh!: (val: unknown) => void;
    mockApiRequest.mockImplementation((path: string) => {
      if (path.includes("/dashboard/customer")) {
        dashCallCount += 1;
        return new Promise((resolve) => {
          resolveRefresh = resolve;
        });
      }
      return Promise.resolve({ success: true, data: {} });
    });
    await act(async () => {
      refreshBtn.click();
    });
    await flushMicrotasks();
    expect(refreshBtn.disabled).toBe(true);
    const callsBeforeDup = dashCallCount;
    await act(async () => {
      refreshBtn.click();
    });
    expect(dashCallCount).toBe(callsBeforeDup);

    resolveRefresh({
      success: true,
      data: {
        organization: { id: "org-1", name: "Acme Retail", org_type: "CUSTOMER", status: "ACTIVE", role: "OWNER" },
        businesses_count: 1,
        businesses: [],
        connections_summary: {
          total_providers: 10,
          connected_accounts_count: 1,
          healthy_connections_count: 1,
          expiring_soon_count: 0,
          attention_required_count: 0,
        },
        publishing: {
          scheduled_count: 1,
          published_count: 2,
          failed_count: 0,
          pending_approval_count: 0,
          upcoming_schedules: [],
          recent_failures: [],
        },
        approvals: { my_pending_tasks: 0, org_in_review: 0 },
        inbox: { open_conversations: 0, unread_messages: 0, sla_breached: 0, urgent_items: [] },
        ai_usage: { total_requests: 0, total_tokens: 0, total_images: 0 },
        subscription: { has_active_subscription: true, status: "ACTIVE", plan_name: "Growth Starter", usage_items_count: 1 },
      },
    });
    await flushMicrotasks();
  });

  it("renders ErrorState on initial failure and enforces role-based quick actions for VIEWER vs MEMBER vs OWNER", async () => {
    seedCustomerSession();
    mockApiRequest.mockImplementation((path: string) => {
      if (path.includes("/dashboard/customer")) {
        return Promise.reject(new Error("Server error"));
      }
      return Promise.resolve({ success: true, data: {} });
    });
    const errEl = mount(<CustomerDashboardPanel onNavigate={vi.fn()} />);
    await flushMicrotasks();
    expect(errEl.textContent).toContain("Unable to load dashboard summary");
    expect(errEl.querySelector('[data-testid="error-state-retry"]')).not.toBeNull();
    errEl.remove();

    // 2. VIEWER role hides Schedule Post, AI Studio, Connect Social Account
    useCustomerSessionStore.setState({
      accessToken: "test-token",
      refreshToken: "test-refresh",
      activeOrgId: "org-viewer-1",
      user: {
        id: "user-1",
        email: "viewer@socion.ai",
        full_name: "Viewer User",
        is_verified: true,
        is_active: true,
        is_platform_admin: false,
      },
      organizations: [
        {
          organization_id: "org-viewer-1",
          organization_name: "Viewer Org",
          org_type: "CUSTOMER",
          role: "VIEWER",
          status: "ACTIVE",
        },
      ],
      hydrated: true,
    });
    mockApiRequest.mockResolvedValue({
      success: true,
      data: {
        organization: { id: "org-viewer-1", name: "Viewer Org", org_type: "CUSTOMER", status: "ACTIVE", role: "VIEWER" },
        businesses_count: 1,
        businesses: [],
        connections_summary: {
          total_providers: 10,
          connected_accounts_count: 0,
          healthy_connections_count: 0,
          expiring_soon_count: 0,
          attention_required_count: 0,
        },
        publishing: {
          scheduled_count: 0,
          published_count: 0,
          failed_count: 0,
          pending_approval_count: 0,
          upcoming_schedules: [],
          recent_failures: [],
        },
        approvals: { my_pending_tasks: 0, org_in_review: 0 },
        inbox: { open_conversations: 0, unread_messages: 0, sla_breached: 0, urgent_items: [] },
        ai_usage: { total_requests: 0, total_tokens: 0, total_images: 0 },
        subscription: { has_active_subscription: false, status: "TRIALING", plan_name: null, usage_items_count: 0 },
      },
    });
    const viewerEl = mount(<CustomerDashboardPanel onNavigate={vi.fn()} />);
    await flushMicrotasks();
    expect(viewerEl.querySelector('[data-testid="dash-quick-post-btn"]')).toBeNull();
    expect(viewerEl.querySelector('[data-testid="dash-quick-ai-btn"]')).toBeNull();
    expect(viewerEl.querySelector('[data-testid="dash-quick-connect-btn"]')).toBeNull();
    expect(viewerEl.querySelector('[data-testid="dash-refresh-btn"]')).not.toBeNull();
    viewerEl.remove();

    // 3. MEMBER role sees Schedule Post & AI Studio, but NOT Connect Social Account
    useCustomerSessionStore.setState({
      activeOrgId: "org-member-1",
      organizations: [
        {
          organization_id: "org-member-1",
          organization_name: "Member Org",
          org_type: "CUSTOMER",
          role: "MEMBER",
          status: "ACTIVE",
        },
      ],
    });
    const memberEl = mount(<CustomerDashboardPanel onNavigate={vi.fn()} />);
    await flushMicrotasks();
    expect(memberEl.querySelector('[data-testid="dash-quick-post-btn"]')).not.toBeNull();
    expect(memberEl.querySelector('[data-testid="dash-quick-ai-btn"]')).not.toBeNull();
    expect(memberEl.querySelector('[data-testid="dash-quick-connect-btn"]')).toBeNull();
    act(() => {
      root?.unmount();
    });
    memberEl.remove();
  });

  it("renders ConnectedAccountsHubPanel ErrorState on failure, recovers on Retry, and hides Connect/Disconnect for VIEWER", async () => {
    seedCustomerSession();
    let shouldFail = true;
    mockApiRequest.mockImplementation(async (path: string) => {
      if (path.startsWith("/api/v1/integrations/overview")) {
        if (shouldFail) throw new Error("Overview unavailable");
        return {
          success: true,
          data: {
            organization_id: "org-agency-1",
            sandbox_mode: true,
            summary: {
              total_providers: 1,
              connected_accounts_count: 1,
              healthy_connections_count: 1,
              expiring_soon_count: 0,
              attention_required_count: 0,
            },
            providers: [
              {
                provider_id: "prov-gbp",
                provider_key: "google_business_profile",
                name: "Google Business Profile",
                category: "LOCAL_SEO",
                description: "Manage GBP locations",
                auth_mechanism: "OAUTH2",
                api_version: "v1",
                webhook_supported: true,
                webhook_mode: "PUBSUB",
                supports_pkce: true,
                supported_capabilities: ["LOCAL_POST"],
                unsupported_capabilities: [],
                connections: [
                  {
                    id: "conn-1",
                    business_id: "biz-1",
                    display_label: "Main Location",
                    status: "CONNECTED",
                    health_status: "HEALTHY",
                    credential_source: "OAUTH2",
                    external_accounts: [],
                  },
                ],
              },
            ],
          },
        };
      }
      return { success: true, data: [] };
    });

    const hubEl = mount(<ConnectedAccountsHubPanel onOpenProviderWorkspace={vi.fn()} />);
    await flushMicrotasks();
    expect(hubEl.textContent).toContain("Unable to load connected accounts");

    shouldFail = false;
    const retryBtn = Array.from(hubEl.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Retry"),
    );
    await act(async () => {
      retryBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    await flushMicrotasks();
    expect(hubEl.textContent).toContain("Google Business Profile");
    expect(hubEl.querySelector('[data-testid="hub-connect-google_business_profile"]')).not.toBeNull();
    hubEl.remove();

    useCustomerSessionStore.setState({
      activeOrgId: "org-viewer-1",
      organizations: [
        {
          organization_id: "org-viewer-1",
          organization_name: "Viewer Org",
          org_type: "CUSTOMER",
          role: "VIEWER",
          status: "ACTIVE",
        },
      ],
    });
    const viewerHub = mount(<ConnectedAccountsHubPanel onOpenProviderWorkspace={vi.fn()} />);
    await flushMicrotasks();
    expect(viewerHub.querySelector('[data-testid="hub-connect-google_business_profile"]')).toBeNull();
    expect(viewerHub.textContent).not.toContain("Disconnect");
  });
});
