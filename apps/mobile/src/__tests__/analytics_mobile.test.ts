import type { UnifiedDashboardResponse } from "@damco/ts-types";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { apiGet, setMobileOrganizationId, setMobileSession } from "../services/apiClient";

const orgId = "11111111-1111-4111-8111-111111111111";

describe("Mobile Consolidated Analytics API client", () => {
  beforeEach(async () => {
    await setMobileSession({
      accessToken: "mob-tok",
      refreshToken: "mob-ref",
    });
    await setMobileOrganizationId(orgId);
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("requests consolidated analytics summary scoped to active organization", async () => {
    const sample: UnifiedDashboardResponse = {
      organization_id: orgId,
      preset: "last_30d",
      timezone_name: "UTC",
      start_date: "2026-05-01",
      end_date: "2026-05-30",
      prev_start_date: "2026-04-01",
      prev_end_date: "2026-04-30",
      mixed_currencies_detected: false,
      ai_insights_enabled: true,
      cards: [],
      time_series: [],
      platform_breakdown: [],
      freshness: [],
      publishing_summary: {},
      review_summary: {},
      campaign_summary: {},
    };
    const spy = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      Response.json({ success: true, data: sample, meta: null }),
    );
    const data = await apiGet<UnifiedDashboardResponse>(
      "/api/v1/analytics/dashboard?preset=last_30d&timezone_name=UTC",
    );
    expect(data.organization_id).toBe(orgId);
    expect(spy).toHaveBeenCalledOnce();
  });
});
