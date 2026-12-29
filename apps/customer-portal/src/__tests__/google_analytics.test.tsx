import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { GoogleAnalyticsPanel } from "../components/GoogleAnalyticsPanel";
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

describe("GoogleAnalyticsPanel GA4 Data & Admin Integration", () => {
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
      accessToken: "ga4_test_token",
      refreshToken: "ga4_test_refresh",
      user: {
        id: "u1",
        email: "ga4@socionai.example.com",
        full_name: "SocionAI Analytics Lead",
        is_active: true,
        is_verified: true,
        is_platform_admin: false,
      },
      organizations: [
        {
          organization_id: "org-1",
          organization_name: "SocionAI Analytics Org",
          org_type: "STANDARD",
          role: "OWNER",
          status: "ACTIVE",
        },
      ],
      activeOrgId: "org-1",
    });
  }

  it("renders GA4 v1beta command center, property streams, standard & realtime reports cleanly", async () => {
    seedSession();
    mockApiRequest.mockImplementation(async (path: string) => {
      if (path.includes("/google-analytics/status")) {
        return {
          success: true,
          data: {
            provider_key: "google_analytics",
            data_api_version: "v1beta",
            admin_api_version: "v1beta",
            sandbox_mode: true,
            sandbox_scenario: "healthy",
            required_scope: "https://www.googleapis.com/auth/analytics.readonly",
            freshness_notice: "24-48h processing latency; trailing 30m realtime isolated.",
            quota_policy: { core_tokens_per_property_per_day: 200000 },
            connected_accounts_count: 1,
            connected_properties_count: 1,
            mapped_properties_count: 1,
            saved_report_definitions_count: 1,
            insufficient_permission_properties_count: 0,
          },
        };
      }
      if (path.includes("/google-analytics/accounts")) {
        return {
          success: true,
          data: [
            {
              id: "ga-acct-1",
              organization_id: "org-1",
              connection_id: "conn-1",
              account_id: "41001122",
              resource_name: "accounts/41001122",
              display_name: "SocionAI Digital Analytics Enterprise",
              created_at: new Date().toISOString(),
            },
          ],
        };
      }
      if (path.includes("/google-analytics/properties/") && path.includes("/streams")) {
        return {
          success: true,
          data: [
            {
              id: "ds-1",
              organization_id: "org-1",
              google_analytics_property_db_id: "ga-prop-1",
              stream_id: "71001",
              resource_name: "properties/412345678/dataStreams/71001",
              stream_type: "WEB_DATA_STREAM",
              display_name: "SocionAI Global Web Stream",
              measurement_id: "G-41234567",
              default_uri: "https://socionaigrowth.example.com",
              enhanced_measurement_enabled: true,
              created_at: new Date().toISOString(),
            },
          ],
        };
      }
      if (path.includes("/google-analytics/properties")) {
        return {
          success: true,
          data: [
            {
              id: "ga-prop-1",
              organization_id: "org-1",
              google_analytics_account_db_id: "ga-acct-1",
              connection_id: "conn-1",
              property_id: "412345678",
              resource_name: "properties/412345678",
              parent_account_id: "41001122",
              display_name: "SocionAI Global Storefront (US Web + App)",
              property_type: "PROPERTY_TYPE_ORDINARY",
              service_level: "GOOGLE_ANALYTICS_STANDARD",
              time_zone: "America/New_York",
              currency_code: "USD",
              industry_category: "TECHNOLOGY",
              ecommerce_enabled: true,
              google_signals_active: false,
              has_insufficient_permissions: false,
              access_status: "ACTIVE",
              freshness_lag_hours: 24,
              custom_dimensions_json: [{ parameterName: "plan_tier" }],
              custom_metrics_json: [{ parameterName: "lead_score" }],
              key_events_json: [{ eventName: "generate_lead" }],
              google_ads_links_json: [{ customerId: "5556667778" }],
              created_at: new Date().toISOString(),
            },
          ],
        };
      }
      if (path.includes("/google-analytics/reports/realtime")) {
        return {
          success: true,
          data: {
            execution_id: "exec-rt-1",
            property_id: "412345678",
            property_name: "SocionAI Global Storefront",
            is_realtime: true,
            window_minutes: 30,
            dimensions: ["minutesAgo", "country"],
            metrics: ["activeUsers", "keyEvents"],
            rows: [{ dimensions: { minutesAgo: "02", country: "United States" }, metrics: { activeUsers: "34", keyEvents: "3" } }],
            row_count: 1,
            quota: { realtime_tokens_consumed: 2, realtime_tokens_remaining: 39998 },
            freshness_notice: "Trailing 30m only",
            warnings: [],
          },
        };
      }
      return { success: true, data: [] };
    });

    const el = mountWithQuery(<GoogleAnalyticsPanel />);
    await flushMicrotasks();

    expect(el.textContent).toContain("GA4 Web/App Analytics");
    expect(el.textContent).toContain("SocionAI Global Storefront");
    expect(el.textContent).toContain("G-41234567");
    expect(el.textContent).toContain("200000 tok");

    const rtBtn = el.querySelector('[data-testid="ga4-run-realtime-btn"]') as HTMLButtonElement;
    expect(rtBtn).toBeTruthy();
    await act(async () => {
      rtBtn.click();
    });
    await flushMicrotasks();
    expect(el.textContent).toContain("TRAILING 30 MINUTES ONLY");
  });
});
