import type { SeoDashboardDTO } from "@damco/ts-types";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { apiGet, setMobileOrganizationId, setMobileSession } from "../services/apiClient";

const orgId = "11111111-1111-4111-8111-111111111111";

describe("Mobile SEO & SMO API client", () => {
  beforeEach(async () => {
    await setMobileSession({ accessToken: "mob-tok", refreshToken: "mob-ref" });
    await setMobileOrganizationId(orgId);
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("fetches SEO & SMO dashboard summary cleanly", async () => {
    const sample: SeoDashboardDTO = {
      period: {
        preset: "last_30d",
        start_date: "2026-11-03",
        end_date: "2026-12-03",
        timezone_name: "UTC",
      },
      kpis: {
        websites_monitored: 2,
        audits_completed: 4,
        avg_site_health_score: 89,
        critical_issues: 0,
        resolved_issues: 5,
        open_recommendations: 2,
        keywords_tracked: 12,
        search_impressions: null,
        search_clicks: null,
        search_ctr_pct: null,
        avg_search_position: null,
        search_availability_status: "NOT_CONNECTED",
        organic_sessions: null,
        organic_conversions: null,
        ga4_availability_status: "NOT_CONNECTED",
        social_profile_health_score: 80,
        social_availability_status: "AVAILABLE",
      },
      score_disclaimer: "Heuristic indicators only.",
    };
    const spy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(Response.json({ success: true, data: sample, meta: null }));
    const data = await apiGet<SeoDashboardDTO>(
      "/api/v1/seo/dashboard?preset=last_30d&timezone_name=UTC",
    );
    expect(data.kpis.websites_monitored).toBe(2);
    expect(spy).toHaveBeenCalledOnce();
  });
});
