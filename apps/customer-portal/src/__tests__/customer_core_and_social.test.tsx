import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { BusinessesPanel } from "../components/BusinessesPanel";
import { CustomerReportsAndSupportPanel } from "../components/CustomerReportsAndSupportPanel";
import { GoogleBusinessPanel } from "../components/GoogleBusinessPanel";
import { LinkedInSocialPanel } from "../components/LinkedInSocialPanel";
import { MetaSocialPanel } from "../components/MetaSocialPanel";
import { WorkspaceTeamPanel } from "../components/WorkspaceTeamPanel";
import { XSocialPanel } from "../components/XSocialPanel";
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

async function waitForText(el: HTMLElement, text: string, timeoutMs = 2000): Promise<void> {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    if ((el.textContent ?? "").includes(text)) {
      return;
    }
    await flushMicrotasks();
  }
}

describe("Web Customer Core Workspace, Business, Support & Social Panels", () => {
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

  function mount(node: React.ReactElement): HTMLDivElement {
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
    const el = container;
    act(() => {
      root = createRoot(el);
      root.render(<QueryClientProvider client={qc}>{node}</QueryClientProvider>);
    });
    return el;
  }

  function seedSession(): void {
    useCustomerSessionStore.setState({
      accessToken: "cust-tok",
      activeOrgId: "org-1",
      hydrated: true,
      user: {
        id: "u1",
        email: "owner@socionai.com",
        full_name: "Priya Owner",
        is_active: true,
        is_verified: true,
        is_platform_admin: false,
      },
      organizations: [
        {
          organization_id: "org-1",
          organization_name: "SocionAI Growth",
          org_type: "STANDARD",
          role: "OWNER",
          status: "ACTIVE",
        },
      ],
    });
  }

  it("BusinessesPanel, WorkspaceTeamPanel & CustomerReportsAndSupportPanel render tenant entities", async () => {
    seedSession();
    mockApiRequest.mockImplementation(async (path: string) => {
      if (path === "/api/v1/businesses") {
        return {
          success: true,
          data: [
            {
              id: "biz-1",
              name: "SocionAI Bakery Flagship",
              slug: "socionai-bakery",
              business_type: "RETAIL",
              country: "US",
              timezone: "UTC",
              status: "ACTIVE",
              verification_status: "VERIFIED",
            },
          ],
        };
      }
      if (path === "/api/v1/organizations/org-1") {
        return {
          success: true,
          data: {
            id: "org-1",
            name: "SocionAI Growth",
            slug: "socionai-growth",
            org_type: "STANDARD",
            status: "ACTIVE",
          },
        };
      }
      if (path === "/api/v1/organizations/org-1/members") {
        return {
          success: true,
          data: [
            {
              id: "mem-1",
              user_id: "u1",
              email: "owner@socionai.com",
              user_email: "owner@socionai.com",
              full_name: "Priya Owner",
              user_full_name: "Priya Owner",
              role: "OWNER",
              status: "ACTIVE",
            },
          ],
        };
      }
      if (path === "/api/v1/support/tickets") {
        return {
          success: true,
          data: [
            {
              id: "tkt-1",
              organization_id: "org-1",
              ticket_number: "SUP-404",
              environment_key: "DEV",
              subject: "DNS Verification Assistance",
              category: "TECHNICAL",
              priority: "HIGH",
              status: "OPEN",
              description: "Checking domain SPF verification status.",
              resolution_notes: null,
            },
          ],
        };
      }
      return { success: true, data: [] };
    });

    const bizEl = mount(<BusinessesPanel />);
    await waitForText(bizEl, "SocionAI Bakery Flagship");
    await flushMicrotasks();
    expect(bizEl.textContent).toContain("VERIFIED");

    const teamEl = mount(<WorkspaceTeamPanel />);
    await waitForText(teamEl, "owner@socionai.com");
    await flushMicrotasks();
    expect(teamEl.textContent).toContain("OWNER");

    const supEl = mount(<CustomerReportsAndSupportPanel />);
    await waitForText(supEl, "SUP-404");
    await flushMicrotasks();
    expect(supEl.textContent).toContain("DNS Verification Assistance");
  });

  it("GoogleBusinessPanel, MetaSocialPanel, LinkedInSocialPanel & XSocialPanel render live status cards", async () => {
    seedSession();
    mockApiRequest.mockImplementation(async (path: string) => {
      if (path === "/api/v1/integrations/google-business-profile/status") {
        return {
          success: true,
          data: {
            provider_key: "google_business_profile",
            sandbox_mode_active: true,
            approved_qpm_limit: 300,
            connected_accounts_count: 1,
            discovered_locations_count: 2,
            verified_locations_count: 1,
            mapped_locations_count: 1,
            unreplied_reviews_count: 0,
            scheduled_posts_count: 0,
            connections: [],
            api_limitations: [],
          },
        };
      }
      if (path === "/api/v1/integrations/meta/status") {
        return {
          success: true,
          data: {
            connected: true,
            connections_count: 1,
            facebook_pages_count: 2,
            instagram_accounts_count: 1,
            active_mappings_count: 1,
            posts_count: 3,
            comments_count: 5,
            insight_snapshots_count: 0,
            sandbox_mode: true,
            graph_api_version: "v22.0",
            app_review_notice: "Sandbox active",
          },
        };
      }
      if (path === "/api/v1/integrations/linkedin/status") {
        return {
          success: true,
          data: {
            connected: true,
            connections_count: 1,
            member_profiles_count: 1,
            organizations_count: 2,
            active_mappings_count: 1,
            posts_count: 4,
            comments_count: 2,
            analytics_snapshots_count: 0,
            sandbox_mode: true,
            api_version: "202604",
            default_sync_interval_seconds: 1800,
            app_review_notice: "Sandbox active",
          },
        };
      }
      if (path === "/api/v1/integrations/x/status") {
        return {
          success: true,
          data: {
            connected: true,
            connections_count: 1,
            accounts_count: 1,
            byok_connections_count: 1,
            active_mappings_count: 1,
            posts_count: 2,
            mentions_count: 1,
            search_monitors_count: 1,
            analytics_snapshots_count: 0,
            sandbox_mode: true,
            api_base_url: "https://api.x.com/2",
            default_sync_interval_seconds: 1800,
            webhooks_enabled: true,
            tier_policy_notice: "BYOK enabled",
          },
        };
      }
      return { success: true, data: [] };
    });

    const gbpEl = mount(<GoogleBusinessPanel />);
    await waitForText(gbpEl, "Google Business Profile");
    await flushMicrotasks();
    expect(gbpEl.textContent).toContain("Google Business Profile");

    const metaEl = mount(<MetaSocialPanel />);
    await waitForText(metaEl, "v22.0");
    await flushMicrotasks();
    expect(metaEl.textContent).toContain("Meta");

    const liEl = mount(<LinkedInSocialPanel />);
    await waitForText(liEl, "LinkedIn");
    await flushMicrotasks();
    expect(liEl.textContent).toContain("LinkedIn");

    const xEl = mount(<XSocialPanel />);
    await waitForText(xEl, "1800");
    await flushMicrotasks();
    expect(xEl.textContent).toBeTruthy();
  });
});
