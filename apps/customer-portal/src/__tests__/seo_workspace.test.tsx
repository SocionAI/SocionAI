import type { RequestOptions } from "@socion/ui";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { SeoWorkspacePanel } from "../components/seo/SeoWorkspacePanel";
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
const bizId = "22222222-2222-4222-8222-222222222222";
const siteId = "33333333-3333-4333-8333-333333333333";

let root: Root | null = null;
let container: HTMLDivElement;
let client: QueryClient;

async function settle(predicate?: () => boolean): Promise<void> {
  for (let i = 0; i < 20; i += 1) {
    await act(async () => {
      await new Promise((r) => setTimeout(r, 25));
    });
    if (predicate && predicate()) {
      return;
    }
  }
}

describe("Customer SeoWorkspacePanel", () => {
  beforeEach(() => {
    container = document.createElement("div");
    document.body.appendChild(container);
    client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    useCustomerSessionStore.setState({
      user: {
        id: "u1",
        email: "owner@socionai.example.com",
        full_name: "Owner",
        is_active: true,
        is_verified: true,
        is_platform_admin: false,
      },
      accessToken: "tok",
      activeOrgId: orgId,
      hydrated: true,
    });

    mockApiRequest.mockImplementation(async (path: string) => {
      if (path.startsWith("/api/v1/businesses")) {
        return { success: true, data: [{ id: bizId, name: "SocionAI Retail" }], meta: null };
      }
      if (path.startsWith("/api/v1/seo/websites/") && path.includes("/backlinks")) {
        return {
          success: true,
          data: {
            available: false,
            availability_status: "UNAVAILABLE",
            provider_key: "none",
            status_reason: "No authorized backlink provider connected.",
            summary: { total_backlinks: 0, referring_domains: 0 },
            items: [],
          },
        };
      }
      if (path.startsWith("/api/v1/seo/websites")) {
        return {
          success: true,
          data: [
            {
              id: siteId,
              organization_id: orgId,
              business_id: bizId,
              name: "SocionAI Main Site",
              website_url: "https://socionaigrowth.example.com",
              normalized_url: "https://www.socionaigrowth.example.com",
              primary_domain: "socionaigrowth.example.com",
              preferred_domain_mode: "HTTPS_WWW",
              verification_status: "VERIFIED",
              latest_health_score: 91,
              is_active: true,
              linked_location_ids: [],
              created_at: "2026-12-03T00:00:00Z",
            },
          ],
          meta: { total_items: 1, total_pages: 1 },
        };
      }
      if (path.startsWith("/api/v1/seo/dashboard")) {
        return {
          success: true,
          data: {
            period: { preset: "last_30d", start_date: "2026-11-03", end_date: "2026-12-03", timezone_name: "UTC" },
            kpis: {
              websites_monitored: 1,
              audits_completed: 2,
              avg_site_health_score: 91,
              critical_issues: 0,
              resolved_issues: 3,
              open_recommendations: 1,
              keywords_tracked: 5,
              search_impressions: 4200,
              search_clicks: 310,
              search_ctr_pct: 7.38,
              avg_search_position: 5.2,
              search_availability_status: "AVAILABLE",
              organic_sessions: null,
              organic_conversions: null,
              ga4_availability_status: "NOT_CONNECTED",
              social_profile_health_score: 84,
              social_availability_status: "AVAILABLE",
            },
            score_disclaimer: "Site health and SMO scores are SocionAI heuristic indicators.",
          },
        };
      }
      if (path.startsWith("/api/v1/seo/recommendations")) {
        return {
          success: true,
          data: [
            {
              id: "rec-1",
              source: "WEBSITE_AUDIT",
              affected_resource: "https://www.socionaigrowth.example.com/",
              title: "Add FAQPage Schema",
              description: "Structured data opportunity.",
              priority: "MEDIUM",
              suggested_action: "Add JSON-LD FAQPage",
              status: "OPEN",
              created_at: "2026-12-03T00:00:00Z",
            },
          ],
          meta: { total_items: 1, total_pages: 1 },
        };
      }
      return { success: true, data: [], meta: { total_items: 0, total_pages: 1 } };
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

  it("renders SEO dashboard KPIs, honest availability badges, and switches sub-views", async () => {
    await act(async () => {
      root = createRoot(container);
      root.render(
        <QueryClientProvider client={client}>
          <SeoWorkspacePanel />
        </QueryClientProvider>,
      );
    });
    await settle(() => (container.textContent ?? "").includes("91/100"));

    expect(container.textContent).toContain("91/100");
    expect(container.textContent).toContain("4,200");
    expect(container.textContent).toContain("NOT_CONNECTED");

    const backlinksTab = container.querySelector('[data-testid="seo-tab-backlinks"]') as HTMLButtonElement;
    await act(async () => {
      backlinksTab.click();
    });
    await settle(() => (container.textContent ?? "").includes("Backlink Provider Unavailable"));
    expect(container.textContent).toContain("Backlink Provider Unavailable");

    const recsTab = container.querySelector('[data-testid="seo-tab-recommendations"]') as HTMLButtonElement;
    await act(async () => {
      recsTab.click();
    });
    await settle(() => (container.textContent ?? "").includes("Add FAQPage Schema"));
    expect(container.textContent).toContain("Add FAQPage Schema");
  });
});
