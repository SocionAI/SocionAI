import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { CrmWorkspacePanel } from "../components/crm/CrmWorkspacePanel";
import { useCustomerSessionStore } from "../store/session";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const { mockApiRequest, mockPaginatedRequest } = vi.hoisted(() => ({
  mockApiRequest: vi.fn(),
  mockPaginatedRequest: vi.fn(),
}));

vi.mock("@socion/ui", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@socion/ui")>();
  return {
    ...actual,
    apiRequest: mockApiRequest,
    paginatedRequest: mockPaginatedRequest,
  };
});

async function flush(): Promise<void> {
  await act(async () => {
    await new Promise((r) => setTimeout(r, 40));
  });
}

describe("Prompt 35 Enterprise CRM Workspace UI", () => {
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

  function mount(): HTMLDivElement {
    useCustomerSessionStore.setState({
      accessToken: "tok-crm",
      activeOrgId: "org-crm",
      hydrated: true,
      user: {
        id: "u1",
        email: "crm@socionai.example.com",
        full_name: "CRM Lead",
        is_active: true,
        is_verified: true,
        is_platform_admin: false,
      },
      organizations: [
        {
          organization_id: "org-crm",
          organization_name: "Acme CRM Org",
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
          <CrmWorkspacePanel />
        </QueryClientProvider>,
      );
    });
    return el;
  }

  it("renders CRM dashboard KPIs, contacts, leads, and Kanban pipeline views without console errors", async () => {
    const consoleErr = vi.spyOn(console, "error").mockImplementation(() => {});
    mockApiRequest.mockImplementation(async (path: string) => {
      if (path.includes("/crm/analytics")) {
        return {
          success: true,
          data: {
            total_contacts: 14,
            total_leads: 9,
            new_leads_over_time: [],
            lead_source_performance: [],
            lead_conversion_rate_pct: 33.3,
            lead_qualification_rate_pct: 66.7,
            pipeline_value_cents: 1200000,
            won_revenue_cents: 450000,
            attributed_revenue_cents: 0,
            opportunity_win_rate_pct: 50,
            won_opportunities_count: 2,
            lost_opportunities_count: 2,
            lifecycle_distribution: [],
            team_performance: [],
            data_limitations: ["CAC requires verified campaign spend > 0."],
          },
        };
      }
      if (path.includes("/crm/pipelines/summary")) {
        return {
          success: true,
          data: {
            open_count: 1,
            won_count: 1,
            lost_count: 0,
            open_pipeline_value_cents: 250000,
            expected_revenue_cents: 125000,
            won_revenue_cents: 450000,
            win_rate_pct: 100,
          },
        };
      }
      if (path.includes("/crm/pipelines")) {
        return {
          success: true,
          data: [
            {
              id: "pipe-1",
              organization_id: "org-crm",
              name: "Standard Sales Pipeline",
              currency: "USD",
              is_default: true,
              is_active: true,
              stages: [
                {
                  id: "st-1",
                  pipeline_id: "pipe-1",
                  name: "Proposal",
                  stage_key: "PROPOSAL",
                  display_order: 1,
                  default_probability: 50,
                  stage_type: "OPEN",
                  color_hex: "#2563EB",
                  is_active: true,
                },
              ],
            },
          ],
        };
      }
      return { success: true, data: [] };
    });

    mockPaginatedRequest.mockImplementation(async (path: string) => {
      if (path.includes("/crm/contacts")) {
        return {
          items: [
            {
              id: "ct-1",
              organization_id: "org-crm",
              full_name: "Alice Johnson",
              email: "alice@example.com",
              lifecycle_stage_key: "ACTIVE_CUSTOMER",
              customer_status: "ACTIVE",
              consent_status: "OPTED_IN",
              tags_json: [],
              custom_fields_json: {},
              communication_preferences_json: { email: true, whatsapp: false },
              do_not_contact: false,
              pii_redacted: false,
              is_archived: false,
              created_at: new Date().toISOString(),
              updated_at: new Date().toISOString(),
            },
          ],
          pagination: { page: 1, page_size: 10, total_items: 1, total_pages: 1, has_next: false, has_previous: false },
        };
      }
      return {
        items: [
          {
            id: "opp-1",
            organization_id: "org-crm",
            pipeline_id: "pipe-1",
            stage_id: "st-1",
            title: "Enterprise Expansion",
            amount_cents: 250000,
            currency: "USD",
            probability: 50,
            status: "OPEN",
            created_at: new Date().toISOString(),
          },
        ],
        pagination: { page: 1, page_size: 10, total_items: 1, total_pages: 1, has_next: false, has_previous: false },
      };
    });

    const el = mount();
    await flush();
    expect(el.textContent).toContain("Enterprise CRM & Lifecycle");
    expect(el.textContent).toContain("14");
    expect(el.textContent).toContain("CAC requires verified campaign spend > 0.");

    // Switch to Pipelines & Deals tab
    const pipelinesBtn = el.querySelector('[data-testid="crm-subtab-pipelines"]') as HTMLButtonElement;
    act(() => {
      pipelinesBtn.click();
    });
    await flush();
    expect(el.textContent).toContain("Enterprise Expansion");
    expect(el.textContent).toContain("Kanban View");

    // Switch to Contacts tab
    const contactsBtn = el.querySelector('[data-testid="crm-subtab-contacts"]') as HTMLButtonElement;
    act(() => {
      contactsBtn.click();
    });
    await flush();
    expect(el.textContent).toContain("Contact 360° Timeline");

    expect(consoleErr).not.toHaveBeenCalled();
    consoleErr.mockRestore();
  });

  it("navigates across companies, leads, activities, segments, import/export, and settings sub-tabs", async () => {
    const consoleErr = vi.spyOn(console, "error").mockImplementation(() => {});
    mockApiRequest.mockImplementation(async (path: string) => {
      if (path.includes("/crm/settings")) {
        return {
          success: true,
          data: {
            organization_id: "org-crm",
            auto_create_contact_from_lead: true,
            auto_create_lead_from_inbox: false,
            require_human_approval_for_outbound: true,
            require_manual_merge_confirmation: true,
            default_lead_score_threshold_qualified: 60,
            default_lead_score_threshold_high_priority: 80,
            inactive_customer_days: 60,
            ai_capabilities_json: { lead_qualification: true },
          },
        };
      }
      if (path.includes("/crm/analytics")) {
        return {
          success: true,
          data: {
            total_contacts: 2,
            total_leads: 1,
            new_leads_over_time: [],
            lead_source_performance: [],
            lead_conversion_rate_pct: 50,
            lead_qualification_rate_pct: 100,
            pipeline_value_cents: 100000,
            won_revenue_cents: 50000,
            attributed_revenue_cents: 0,
            opportunity_win_rate_pct: 50,
            won_opportunities_count: 1,
            lost_opportunities_count: 1,
            lifecycle_distribution: [],
            team_performance: [],
            data_limitations: [],
          },
        };
      }
      return { success: true, data: [] };
    });
    mockPaginatedRequest.mockResolvedValue({
      items: [],
      pagination: { page: 1, page_size: 10, total_items: 0, total_pages: 0, has_next: false, has_previous: false },
    });

    const el = mount();
    await flush();

    for (const subTab of ["companies", "leads", "activities", "segments", "import_export", "settings"] as const) {
      const btn = el.querySelector(`[data-testid="crm-subtab-${subTab}"]`) as HTMLButtonElement;
      expect(btn).toBeTruthy();
      act(() => {
        btn.click();
      });
      await flush();
    }
    expect(el.textContent).toContain("Lifecycle Stages, Tags, Custom Fields & AI Governance");
    expect(consoleErr).not.toHaveBeenCalled();
    consoleErr.mockRestore();
  });
});
