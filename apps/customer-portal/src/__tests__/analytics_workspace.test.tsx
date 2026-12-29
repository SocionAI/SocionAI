import type { RequestOptions } from "@socion/ui";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AnalyticsWorkspacePanel } from "../components/analytics/AnalyticsWorkspacePanel";
import { useCustomerSessionStore } from "../store/session";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const { mockApiRequest } = vi.hoisted(() => ({
  mockApiRequest: vi.fn<(path: string, options?: RequestOptions) => Promise<unknown>>(),
}));

vi.mock("../../../../packages/ui/src/api-client", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../../../../packages/ui/src/api-client")>()),
  apiRequest: mockApiRequest,
}));

const orgId = "11111111-1111-4111-8111-111111111111";
let root: Root | null = null;
let container: HTMLDivElement;
let client: QueryClient;

async function settle(): Promise<void> {
  await act(async () => {
    await new Promise((r) => setTimeout(r, 40));
  });
}

describe("Customer AnalyticsWorkspacePanel", () => {
  beforeEach(() => {
    container = document.createElement("div");
    document.body.appendChild(container);
    client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    useCustomerSessionStore.setState({
      user: {
        id: "user-1",
        email: "owner@socionai.example.com",
        full_name: "Demo Owner",
        is_active: true,
        is_verified: true,
        is_platform_admin: false,
      },
      accessToken: "tok",
      activeOrgId: orgId,
      hydrated: true,
    });

    mockApiRequest.mockImplementation(async (path: string) => {
      if (path.startsWith("/api/v1/analytics/dashboard")) {
        return {
          success: true,
          data: {
            organization_id: orgId,
            preset: "last_30d",
            timezone_name: "UTC",
            start_date: "2026-05-01",
            end_date: "2026-05-30",
            prev_start_date: "2026-04-01",
            prev_end_date: "2026-04-30",
            currency_code: "USD",
            mixed_currencies_detected: false,
            ai_insights_enabled: true,
            cards: [
              {
                metric_key: "impressions",
                display_name: "Impressions",
                category: "visibility",
                unit: "count",
                value: 8450,
                previous_value: 7100,
                change_percent: 19.01,
                availability_status: "AVAILABLE",
                supported_providers: ["gbp", "facebook"],
              },
              {
                metric_key: "roas",
                display_name: "Return on Ad Spend (ROAS)",
                category: "advertising",
                unit: "ratio",
                value: null,
                availability_status: "UNSUPPORTED_BY_PROVIDER",
                status_reason: "ROAS requires configured conversion value data.",
                supported_providers: ["google_ads"],
              },
            ],
            time_series: [],
            platform_breakdown: [
              {
                provider_key: "gbp",
                display_name: "Google Business Profile",
                availability_status: "AVAILABLE",
                connection_count: 1,
                impressions: 5400,
              },
            ],
            freshness: [
              {
                provider_key: "gbp",
                display_name: "Google Business Profile",
                connection_status: "CONNECTED",
                availability_status: "AVAILABLE",
                last_synced_at: "2026-05-30T10:00:00Z",
              },
            ],
            publishing_summary: {},
            review_summary: {},
            campaign_summary: {},
          },
          meta: null,
        };
      }
      if (path.startsWith("/api/v1/analytics/settings")) {
        return {
          success: true,
          data: {
            organization_id: orgId,
            ai_insights_enabled: true,
            default_timezone: "UTC",
            default_currency: "USD",
            updated_at: "2026-05-30T10:00:00Z",
          },
        };
      }
      if (path.startsWith("/api/v1/analytics/insights")) {
        return { success: true, data: [] };
      }
      if (path.startsWith("/api/v1/reports/templates")) {
        return {
          success: true,
          data: [
            {
              template_key: "monthly_marketing_performance",
              name: "Monthly Marketing Performance",
              category: "executive",
              default_config_json: {
                platforms: ["gbp"],
                metrics: ["impressions", "engagement"],
              },
              is_system: true,
            },
          ],
        };
      }
      return { success: true, data: [] };
    });
  });

  afterEach(async () => {
    if (root) {
      await act(async () => {
        root?.unmount();
      });
      root = null;
    }
    container.remove();
    client.clear();
  });

  it("renders unified dashboard KPIs without fabricating unsupported metrics and switches to Report Builder", async () => {
    await act(async () => {
      root = createRoot(container);
      root.render(
        <QueryClientProvider client={client}>
          <AnalyticsWorkspacePanel />
        </QueryClientProvider>,
      );
    });
    await settle();

    expect(container.textContent).toContain("Consolidated Analytics, BI & Custom Reporting");
    expect(container.textContent).toContain("8,450");
    expect(container.textContent).toContain("ROAS requires configured conversion value data.");

    const reportsTab = container.querySelector('[data-testid="analytics-subtab-reports"]') as HTMLButtonElement;
    await act(async () => {
      reportsTab.click();
    });
    await settle();

    expect(container.textContent).toContain("Configure, Preview & Save BI Reports");
    expect(container.querySelector('[data-testid="bi-template-select"]')).not.toBeNull();
  });
});
