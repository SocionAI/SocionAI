import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { SetupSettingsHubPanel } from "../components/SetupSettingsHubPanel";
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

async function flush(): Promise<void> {
  await act(async () => {
    await new Promise((r) => setTimeout(r, 40));
  });
}

describe("Customer Setup & Service Connections Hub", () => {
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

  it("renders workspace readiness checklist, CRM/WhatsApp/BYOK connectors, and channel hub cleanly", async () => {
    const consoleErr = vi.spyOn(console, "error").mockImplementation(() => {});
    const onNavigateTab = vi.fn();

    mockApiRequest.mockImplementation(async (path: string) => {
      if (path.includes("/setup-readiness")) {
        return {
          success: true,
          data: {
            organization_id: "org-1",
            environment_tier: "DEV",
            sandbox_mode: true,
            email_verified: true,
            businesses_count: 1,
            locations_count: 2,
            subscription_status: "ACTIVE",
            connected_providers_count: 3,
            total_providers_count: 11,
            x_byok_configured: false,
            whatsapp_connected: true,
            whatsapp_approved_templates: 2,
            crm_meta_lead_ads_ready: false,
            crm_google_calendar_status: "NOT_CONNECTED",
            seo_backlinks_configured: false,
            ai_active_providers_count: 2,
            callback_url: "http://localhost:3001/integrations/callback",
            steps: [
              {
                step_key: "workspace_business",
                title: "Workspace Identity, Business & Branch Locations",
                category: "WORKSPACE",
                status: "READY",
                summary: "Email verified=true; 1 business(es), 2 branch(es).",
                target_tab: "businesses",
              },
              {
                step_key: "crm_connectors",
                title: "CRM Governance, Calendar & Lead Capture Setup",
                category: "CRM",
                status: "READY",
                summary: "Calendar=NOT_CONNECTED; Meta Lead Ads ready=false.",
                target_tab: "crm",
              },
            ],
          },
        };
      }
      if (path.includes("/integrations/overview")) {
        return {
          success: true,
          data: {
            sandbox_mode: true,
            summary: {
              total_providers: 11,
              connected_accounts_count: 3,
              expiring_soon_count: 0,
              attention_required_count: 0,
            },
            providers: [],
          },
        };
      }
      return { success: true, data: [] };
    });

    useCustomerSessionStore.setState({
      accessToken: "cust-tok",
      activeOrgId: "org-1",
      hydrated: true,
      user: {
        id: "u1",
        email: "owner@socionai.example.com",
        full_name: "Owner",
        is_active: true,
        is_verified: true,
        is_platform_admin: false,
      },
      organizations: [
        {
          organization_id: "org-1",
          organization_name: "Demo Org",
          org_type: "STANDARD",
          role: "OWNER",
          status: "ACTIVE",
        },
      ],
    });

    container = document.createElement("div");
    document.body.appendChild(container);
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const el = container;
    act(() => {
      root = createRoot(el);
      root.render(
        <QueryClientProvider client={qc}>
          <SetupSettingsHubPanel onNavigateTab={onNavigateTab} />
        </QueryClientProvider>,
      );
    });
    await flush();

    expect(el.querySelector('[data-testid="workspace-setup-hub"]')).toBeTruthy();
    expect(el.textContent).toContain("One-Stop Setup, Channel OAuth & Connector Readiness");
    expect(el.textContent).toContain("Connected (2 approved template(s))");

    const toggleX = el.querySelector('[data-testid="setup-toggle-x-byok"]') as HTMLButtonElement;
    const toggleBl = el.querySelector('[data-testid="setup-toggle-backlinks"]') as HTMLButtonElement;
    act(() => {
      toggleX.click();
      toggleBl.click();
    });
    await flush();
    expect(el.textContent).toContain("Save X BYOK");
    expect(el.textContent).toContain("Save Backlink Connector");
    expect(consoleErr).not.toHaveBeenCalled();
    consoleErr.mockRestore();
  });

  it("renders SetupSettingsHubPanel ErrorState on readiness failure and recovers on Retry", async () => {
    let shouldFail = true;
    mockApiRequest.mockImplementation(async (path: string) => {
      if (path.includes("/setup-readiness")) {
        if (shouldFail) throw new Error("Readiness unavailable");
        return {
          success: true,
          data: {
            organization_id: "org-1",
            environment_tier: "DEV",
            sandbox_mode: true,
            email_verified: true,
            businesses_count: 1,
            locations_count: 1,
            subscription_status: "ACTIVE",
            connected_providers_count: 1,
            total_providers_count: 11,
            x_byok_configured: false,
            whatsapp_connected: false,
            whatsapp_approved_templates: 0,
            crm_meta_lead_ads_ready: false,
            crm_google_calendar_status: "NOT_CONNECTED",
            seo_backlinks_configured: false,
            ai_active_providers_count: 1,
            steps: [],
          },
        };
      }
      if (path.includes("/integrations/overview")) {
        return {
          success: true,
          data: {
            sandbox_mode: true,
            summary: {
              total_providers: 1,
              connected_accounts_count: 0,
              expiring_soon_count: 0,
              attention_required_count: 0,
            },
            providers: [],
          },
        };
      }
      return { success: true, data: [] };
    });

    useCustomerSessionStore.setState({
      accessToken: "cust-tok",
      activeOrgId: "org-1",
      hydrated: true,
      user: {
        id: "u1",
        email: "owner@socionai.example.com",
        full_name: "Owner",
        is_active: true,
        is_verified: true,
        is_platform_admin: false,
      },
      organizations: [
        {
          organization_id: "org-1",
          organization_name: "Demo Org",
          org_type: "CUSTOMER",
          role: "OWNER",
          status: "ACTIVE",
        },
      ],
    });

    container = document.createElement("div");
    document.body.appendChild(container);
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const el = container;
    act(() => {
      root = createRoot(el);
      root.render(
        <QueryClientProvider client={qc}>
          <SetupSettingsHubPanel onNavigateTab={vi.fn()} />
        </QueryClientProvider>,
      );
    });
    await flush();
    expect(el.textContent).toContain("Unable to load setup readiness");
    expect(el.textContent).not.toContain("localhost:3001");

    shouldFail = false;
    const retryBtn = Array.from(el.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Retry"),
    );
    await act(async () => {
      retryBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    await flush();
    expect(el.textContent).not.toContain("Unable to load setup readiness");
  });
});
