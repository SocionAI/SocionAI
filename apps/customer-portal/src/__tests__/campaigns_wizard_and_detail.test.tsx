import type { CampaignDetail } from "@socion/ts-types";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { CampaignDetailView } from "../components/campaigns/CampaignDetailView";
import { CampaignWizardModal } from "../components/campaigns/CampaignWizardModal";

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
    await new Promise((resolve) => setTimeout(resolve, 40));
  });
}

function setInputValue(el: HTMLInputElement | HTMLTextAreaElement, value: string): void {
  const proto =
    el instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
  Object.getOwnPropertyDescriptor(proto, "value")?.set?.call(el, value);
  el.dispatchEvent(new Event("input", { bubbles: true }));
  el.dispatchEvent(new Event("change", { bubbles: true }));
}

describe("CampaignWizardModal Connection Provider Resolution & CampaignDetailView Subtabs", () => {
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
  });

  function mount(node: React.ReactElement): HTMLDivElement {
    container = document.createElement("div");
    document.body.appendChild(container);
    const el = container;
    act(() => {
      root = createRoot(el);
      root.render(node);
    });
    return el;
  }

  it("CampaignWizardModal resolves provider_id to provider_key and submits mapped connection", async () => {
    const onCreated = vi.fn();
    const onClose = vi.fn();

    mockApiRequest.mockImplementation(async (path: string, opts?: { method?: string; body?: unknown }) => {
      if (path.startsWith("/api/v1/integrations/providers")) {
        return {
          success: true,
          data: [{ id: "prov-li-uuid", provider_key: "linkedin" }],
        };
      }
      if (path === "/api/v1/businesses") {
        return { success: true, data: [{ id: "biz-1", name: "SocionAI Enterprise" }] };
      }
      if (path === "/api/v1/integrations/connections") {
        return {
          success: true,
          data: [
            {
              id: "conn-li-999",
              provider_id: "prov-li-uuid",
              status: "CONNECTED",
              display_label: "SocionAI LinkedIn Official",
            },
          ],
        };
      }
      if (path === "/api/v1/campaigns" && opts?.method === "POST") {
        return {
          success: true,
          data: {
            id: "camp-new",
            organization_id: "org-1",
            business_id: "biz-1",
            code: "CMP-2026-999",
            name: "Q4 Omnichannel Drive",
            objective: "LEAD_GENERATION",
            status: "DRAFT",
            priority: "MEDIUM",
            timezone: "UTC",
            approval_required: true,
            approval_status: "NONE",
            planned_budget_cents: 100000,
            actual_spend_cents: 0,
            currency: "USD",
            channels_count: 1,
            channel_keys: ["linkedin"],
            tags_json: [],
            wizard_step: 6,
            created_at: "2026-11-29T00:00:00Z",
            updated_at: "2026-11-29T00:00:00Z",
            channels: [],
            assets: [],
            audiences: [],
            utms: [],
            metrics: [],
            history: [],
            tasks: [],
            comments: [],
            activities: [],
          },
        };
      }
      return { success: true, data: [] };
    });

    const el = mount(
      <CampaignWizardModal
        open={true}
        accessToken="tok-1"
        organizationId="org-1"
        objectives={[
          {
            code: "LEAD_GENERATION",
            label: "Lead Generation",
            description: "Drive MQLs",
            recommended_channels: ["linkedin"],
            primary_kpi: "leads",
          },
        ]}
        channelCapabilities={[
          {
            provider_key: "linkedin",
            label: "LinkedIn",
            supported_modes: ["ORGANIC_POST"],
            capability_status: "SUPPORTED",
            notes: "Ready",
          },
        ]}
        onClose={onClose}
        onCreated={onCreated}
      />
    );
    await flushMicrotasks();

    const nameInput = el.querySelector<HTMLInputElement>('[data-testid="wizard-campaign-name"]')!;
    act(() => {
      setInputValue(nameInput, "Q4 Omnichannel Drive");
    });

    await act(async () => {
      el.querySelector<HTMLButtonElement>('[data-testid="wizard-submit-draft-btn"]')!.click();
    });
    await flushMicrotasks();

    const postCall = mockApiRequest.mock.calls.find(
      (c) => c[0] === "/api/v1/campaigns" && c[1]?.method === "POST"
    );
    expect(postCall).toBeTruthy();
    const sentChannels = (postCall![1] as { body: { channels: Array<Record<string, unknown>> } }).body
      .channels;
    expect(sentChannels[0]?.provider_key).toBe("linkedin");
    expect(sentChannels[0]?.integration_connection_id).toBe("conn-li-999");
    expect(sentChannels[0]?.external_account_name).toBe("SocionAI LinkedIn Official");
    expect(onCreated).toHaveBeenCalledTimes(1);
  });

  it("CampaignDetailView switches subtabs, saves budget alerts, builds UTMs, syncs metrics & creates tasks", async () => {
    const baseCampaign: CampaignDetail = {
      id: "camp-1",
      organization_id: "org-1",
      business_id: "biz-1",
      location_id: null,
      owner_user_id: "u1",
      code: "CMP-2026-100",
      name: "Holiday Omni Drive",
      description: "Full funnel",
      objective: "CONVERSIONS",
      status: "APPROVED",
      priority: "HIGH",
      start_at: "2026-12-01T00:00:00Z",
      end_at: "2026-12-31T00:00:00Z",
      timezone: "UTC",
      approval_required: true,
      approval_status: "APPROVED",
      planned_budget_cents: 100000,
      actual_spend_cents: 85000,
      currency: "USD",
      channels_count: 1,
      channel_keys: ["linkedin"],
      tags_json: ["q4"],
      wizard_step: 6,
      parent_campaign_id: null,
      active_approval_instance_id: null,
      target_kpi_json: {},
      wizard_payload_json: {},
      activated_at: null,
      completed_at: null,
      cancelled_at: null,
      archived_at: null,
      last_error_code: null,
      last_error_message: null,
      created_at: "2026-11-29T00:00:00Z",
      updated_at: "2026-11-29T00:00:00Z",
      channels: [
        {
          id: "ch-1",
          campaign_id: "camp-1",
          provider_key: "linkedin",
          channel_type: "SOCIAL_ORGANIC",
          publishing_mode: "ORGANIC_POST",
          integration_connection_id: null,
          linked_google_ads_campaign_id: null,
          linked_whatsapp_campaign_id: null,
          external_account_id: null,
          external_account_name: null,
          capability_status: "SUPPORTED",
          capability_notes: null,
          sync_status: "SYNCED",
          config_json: {},
        },
      ],
      assets: [],
      audiences: [],
      budget: {
        id: "bgt-1",
        campaign_id: "camp-1",
        currency: "USD",
        planned_budget_cents: 100000,
        approved_budget_cents: 100000,
        committed_spend_cents: 0,
        actual_spend_cents: 85000,
        alert_threshold_pct: 80,
        alert_80_triggered_at: "2026-11-29T01:00:00Z",
        alert_100_triggered_at: null,
        notes: null,
        utilization_pct: 85,
        allocations: [],
      },
      utms: [],
      metrics: [],
      history: [
        {
          id: "h-1",
          campaign_id: "camp-1",
          actor_user_id: "u1",
          from_status: "DRAFT",
          to_status: "APPROVED",
          reason: null,
          created_at: "2026-11-29T00:00:00Z",
        },
      ],
      tasks: [],
      comments: [],
      activities: [],
    };

    const onUpdated = vi.fn();
    mockApiRequest.mockResolvedValue({ success: true, data: baseCampaign });

    const el = mount(
      <CampaignDetailView
        campaign={baseCampaign}
        accessToken="tok-1"
        organizationId="org-1"
        channelCapabilities={[
          {
            provider_key: "linkedin",
            label: "LinkedIn",
            supported_modes: ["ORGANIC_POST"],
            capability_status: "SUPPORTED",
            notes: "Ready",
          },
        ]}
        availableAudiences={[
          {
            id: "seg-1",
            organization_id: "org-1",
            business_id: null,
            name: "Opted-in Leads",
            description: null,
            segment_type: "INBOX_LEADS",
            filter_rules_json: {},
            consent_required: true,
            estimated_reach: 120,
            opted_in_count: 110,
            suppressed_count: 10,
            synced_at: null,
            created_at: "2026-11-29T00:00:00Z",
          },
        ]}
        onBack={vi.fn()}
        onUpdated={onUpdated}
      />
    );

    expect(el.textContent).toContain("Holiday Omni Drive");
    expect(el.textContent).toContain("DRAFT → APPROVED");

    // Audience & UTM tab
    act(() => {
      el.querySelector<HTMLButtonElement>('[data-testid="campaign-detail-tab-audience_utm"]')!.click();
    });
    expect(el.textContent).toContain("Opted-in Leads");
    const utmInput = el.querySelector<HTMLInputElement>('input[placeholder*="Link label"]')!;
    act(() => {
      setInputValue(utmInput, "Hero CTA");
    });
    await act(async () => {
      const btn = Array.from(el.querySelectorAll("button")).find((b) =>
        b.textContent?.includes("Generate Tracked UTM Link")
      )!;
      btn.click();
    });
    await flushMicrotasks();
    expect(
      mockApiRequest.mock.calls.some((c) => c[0] === "/api/v1/campaigns/camp-1/utms")
    ).toBe(true);

    // Budget Ledger tab shows 80% threshold alert badge & saves budget
    act(() => {
      el.querySelector<HTMLButtonElement>('[data-testid="campaign-detail-tab-budget"]')!.click();
    });
    expect(el.textContent).toContain("80% reached");
    await act(async () => {
      el.querySelector<HTMLButtonElement>('[data-testid="save-campaign-budget-btn"]')!.click();
    });
    await flushMicrotasks();
    expect(
      mockApiRequest.mock.calls.some((c) => c[0] === "/api/v1/campaigns/camp-1/budget")
    ).toBe(true);

    // Analytics tab syncs metrics
    act(() => {
      el.querySelector<HTMLButtonElement>('[data-testid="campaign-detail-tab-analytics"]')!.click();
    });
    await act(async () => {
      el.querySelector<HTMLButtonElement>('[data-testid="sync-campaign-metrics-btn"]')!.click();
    });
    await flushMicrotasks();
    expect(
      mockApiRequest.mock.calls.some((c) => c[0] === "/api/v1/campaigns/camp-1/metrics/sync")
    ).toBe(true);
  });
});
