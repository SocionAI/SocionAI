import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { GoogleAdsPanel } from "../components/GoogleAdsPanel";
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
    await new Promise((resolve) => setTimeout(resolve, 40));
  });
}

describe("GoogleAdsPanel API v26 Integration", () => {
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

  function mountWithQuery(node: React.ReactElement): HTMLDivElement {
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
    useCustomerSessionStore.getState().setSession({
      accessToken: "gads_test_token",
      refreshToken: "gads_test_refresh",
      user: {
        id: "u1",
        email: "ads@socionai.example.com",
        full_name: "SocionAI Ads Manager",
        is_active: true,
        is_verified: true,
        is_platform_admin: false,
      },
      organizations: [
        {
          organization_id: "org-1",
          organization_name: "SocionAI Ads Org",
          org_type: "STANDARD",
          role: "OWNER",
          status: "ACTIVE",
        },
      ],
      activeOrgId: "org-1",
    });
  }

  it("renders Google Ads v26 command center, MCC hierarchy, paused campaign & spend confirm gate", async () => {
    seedSession();
    mockApiRequest.mockImplementation(async (path: string) => {
      if (path.includes("/google-ads/status")) {
        return {
          success: true,
          data: {
            provider_key: "google_ads",
            api_version: "v26",
            sandbox_mode: true,
            sandbox_scenario: "healthy",
            project_access_level: "TEST",
            developer_token_configured: false,
            developer_token_sunset_note: "Cloud Project tier governs access post-Sep 2026.",
            spend_disclaimer: "Budgets are target caps, not guaranteed spend.",
            connected_accounts_count: 2,
            manager_accounts_count: 1,
            campaigns_count: 1,
            active_campaigns_count: 0,
            pending_approval_campaigns_count: 1,
            conversion_actions_count: 2,
            latest_connection_status: "CONNECTED",
          },
        };
      }
      if (path.includes("/google-ads/accounts")) {
        return {
          success: true,
          data: [
            {
              id: "acc-1",
              organization_id: "org-1",
              connection_id: "conn-1",
              customer_id: "5556667778",
              resource_name: "customers/5556667778",
              descriptive_name: "SocionAI Search USD",
              is_manager: false,
              hierarchy_level: 1,
              currency_code: "USD",
              time_zone: "America/New_York",
              account_status: "ENABLED",
              is_test_account: true,
              billing_configured: true,
              project_access_level: "TEST",
              granted_scopes_json: ["https://www.googleapis.com/auth/adwords"],
              created_at: new Date().toISOString(),
            },
          ],
        };
      }
      if (path.includes("/google-ads/campaigns")) {
        return {
          success: true,
          data: [
            {
              id: "camp-1",
              organization_id: "org-1",
              google_ads_account_db_id: "acc-1",
              external_campaign_id: "9001",
              resource_name: "customers/5556667778/campaigns/9001",
              name: "Q4 Search Growth",
              advertising_channel_type: "SEARCH",
              campaign_status: "PAUSED",
              serving_status: "NONE",
              approval_state: "PENDING_APPROVAL",
              contains_eu_political_advertising: "DOES_NOT_CONTAIN_EU_POLITICAL_ADVERTISING",
              bidding_strategy_type: "MAXIMIZE_CONVERSIONS",
              daily_budget_micros: 25_000_000,
              daily_budget_formatted: "25.00",
              currency_code: "USD",
              network_settings_json: {},
              targeting_json: {},
              created_at: new Date().toISOString(),
            },
          ],
        };
      }
      if (path.includes("/google-ads/ads")) {
        return {
          success: true,
          data: [
            {
              id: "ad-1",
              organization_id: "org-1",
              google_ads_account_db_id: "acc-1",
              google_ads_campaign_db_id: "camp-1",
              google_ads_ad_group_db_id: "ag-1",
              external_ad_id: "ad99",
              resource_name: "customers/5556667778/adGroupAds/ad99",
              ad_type: "RESPONSIVE_SEARCH_AD",
              status: "ENABLED",
              policy_approval_status: "PENDING_REVIEW",
              policy_review_status: "REVIEW_IN_PROGRESS",
              headlines_json: [{ text: "H1" }, { text: "H2" }, { text: "H3" }],
              descriptions_json: [{ text: "D1" }, { text: "D2" }],
              final_urls_json: ["https://socionaigrowth.example.com"],
              created_at: new Date().toISOString(),
            },
          ],
        };
      }
      if (path.includes("/google-ads/conversions")) {
        return {
          success: true,
          data: [
            {
              id: "ca-1",
              organization_id: "org-1",
              google_ads_account_db_id: "acc-1",
              external_conversion_action_id: "ca1",
              resource_name: "customers/5556667778/conversionActions/ca1",
              name: "Lead Form Submit",
              category: "SUBMIT_LEAD_FORM",
              action_type: "WEBPAGE",
              status: "ENABLED",
              counting_type: "ONE_PER_CLICK",
              attribution_model: "DATA_DRIVEN",
              primary_for_goal: true,
              all_conversions: 42,
              all_conversions_value: 4200,
              tag_setup_notes: "Requires gtag.js",
            },
          ],
        };
      }
      return { success: true, data: [] };
    });

    const el = mountWithQuery(<GoogleAdsPanel />);
    await flushMicrotasks();

    expect(el.textContent).toContain("Google Ads Command Center");
    expect(el.textContent).toContain("SocionAI Search USD");
    expect(el.textContent).toContain("Q4 Search Growth");
    expect(el.textContent).toContain("PENDING_REVIEW");
    expect(el.textContent).toContain("Lead Form Submit");

    // Clicking "Activate (Confirm Spend)" opens explicit spend confirmation modal
    const actBtn = el.querySelector('[data-testid="google-ads-open-activate-modal-btn"]') as HTMLButtonElement;
    expect(actBtn).toBeTruthy();
    await act(async () => {
      actBtn.click();
    });
    await flushMicrotasks();
    expect(el.querySelector('[data-testid="google-ads-spend-confirm-modal"]')).toBeTruthy();
  });
});
