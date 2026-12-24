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

vi.mock("@damco/ui", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@damco/ui")>();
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
        email: "owner@damco.example.com",
        full_name: "Growth Lead",
        is_active: true,
        is_verified: true,
        is_platform_admin: false,
      },
      organizations: [
        {
          organization_id: "org-agency-1",
          organization_name: "DAMCO Digital Agency",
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
          name: "DAMCO Digital Agency",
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
        organization_name: "DAMCO Digital Agency",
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
});
