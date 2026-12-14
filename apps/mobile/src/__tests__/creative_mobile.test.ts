import type {
  BrandAssetDTO,
  CreativeAnalyticsResponseDTO,
  CreativeDocumentDTO,
  CreativeUsageDashboardDTO,
  DesignTemplateDTO,
} from "@damco/ts-types";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  apiGet,
  apiPost,
  paginatedRequest,
  setMobileOrganizationId,
  setMobileSession,
} from "../services/apiClient";

const orgId = "11111111-1111-4111-8111-111111111111";

describe("Mobile Creative Studio API & Approval Client", () => {
  beforeEach(async () => {
    await setMobileSession({ accessToken: "mob-tok", refreshToken: "mob-ref" });
    await setMobileOrganizationId(orgId);
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("fetches Creative Studio usage, analytics, paginated documents, brand assets, templates, and submits approval", async () => {
    const usage: CreativeUsageDashboardDTO = {
      projects_count: 2,
      templates_count: 3,
      brand_assets_count: 5,
      storage_used_bytes: 102400,
      storage_used_mb: 0.1,
      exports_total: 4,
      monthly_consumed: { "creative.exports.monthly": 4 },
      plan_allowances: { "creative.exports.monthly": 200 },
    };
    const analytics: CreativeAnalyticsResponseDTO = {
      total_creatives: 2,
      approved_creatives: 1,
      total_brand_assets: 5,
      reused_brand_assets: 3,
      unused_brand_assets: 2,
      avg_approval_turnaround_seconds: 120,
      limitations_note: "Metrics marked UNAVAILABLE reflect unmeasured creatives.",
      creatives: [],
    };
    const sampleCanvas = {
      schema_version: 1,
      width: 1080,
      height: 1920,
      background: { type: "solid", color: "#FFFFFF", image_url: null },
      grid: { enabled: true, size: 16, snap: true },
      safe_margins: { top: 120, right: 60, bottom: 120, left: 60 },
      elements: [],
    };
    const docs: CreativeDocumentDTO[] = [
      {
        id: "doc-m-1",
        organization_id: orgId,
        project_id: null,
        business_id: "biz-1",
        location_id: null,
        brand_guideline_id: null,
        template_id: null,
        system_template_id: null,
        parent_document_id: null,
        ai_content_id: null,
        ai_media_asset_id: null,
        title: "Mobile Story Banner",
        category: "SOCIAL_MEDIA_CREATIVE",
        target_platform: "instagram",
        format_preset: "INSTAGRAM_STORY",
        width: 1080,
        height: 1920,
        aspect_ratio: "9:16",
        canvas_json: sampleCanvas,
        tags_json: ["story"],
        needs_manual_review: false,
        adaptation_warnings_json: [],
        status: "DRAFT",
        approval_status: "DRAFT",
        active_approval_instance_id: null,
        approved_version_number: null,
        current_version_number: 1,
        created_at: "2026-12-03T00:00:00Z",
        updated_at: "2026-12-03T00:00:00Z",
      },
    ];
    const assets: BrandAssetDTO[] = [
      {
        id: "asset-m-1",
        organization_id: orgId,
        business_id: "biz-1",
        brand_guideline_id: null,
        collection_id: null,
        name: "Primary Crest",
        description: null,
        category: "PRIMARY_LOGO",
        file_type: "png",
        mime_type: "image/png",
        width: 512,
        height: 512,
        file_size_bytes: 2048,
        sha256_checksum: "sha",
        signed_preview_url: null,
        signed_thumbnail_url: null,
        tags_json: ["logo"],
        current_version_number: 1,
        approval_status: "APPROVED",
        active_approval_instance_id: null,
        approved_version_number: 1,
        virus_scan_status: "SCAN_SKIPPED_UNCONFIGURED",
        usage_count: 1,
        is_archived: false,
        archived_at: null,
        uploaded_by_user_id: null,
        created_at: "2026-12-03T00:00:00Z",
        updated_at: "2026-12-03T00:00:00Z",
      },
    ];
    const templates: DesignTemplateDTO[] = [
      {
        id: "tpl-m-1",
        is_system: true,
        organization_id: null,
        business_id: null,
        brand_guideline_id: null,
        name: "Reel Cover",
        description: null,
        category: "REELS_COVER",
        target_platform: "instagram",
        format_preset: "INSTAGRAM_STORY",
        width: 1080,
        height: 1920,
        aspect_ratio: "9:16",
        tags_json: ["reel"],
        design_json: sampleCanvas,
        is_favorite: false,
        current_version_number: 1,
        approval_status: "APPROVED",
        created_at: "2026-12-03T00:00:00Z",
        updated_at: "2026-12-03T00:00:00Z",
      },
    ];

    const spy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(Response.json({ success: true, data: usage, meta: null }))
      .mockResolvedValueOnce(Response.json({ success: true, data: analytics, meta: null }))
      .mockResolvedValueOnce(
        Response.json({
          success: true,
          data: docs,
          meta: {
            pagination: {
              page: 1,
              page_size: 20,
              total_items: 1,
              total_pages: 1,
              has_next: false,
              has_previous: false,
            },
          },
        }),
      )
      .mockResolvedValueOnce(
        Response.json({
          success: true,
          data: assets,
          meta: {
            pagination: {
              page: 1,
              page_size: 20,
              total_items: 1,
              total_pages: 1,
              has_next: false,
              has_previous: false,
            },
          },
        }),
      )
      .mockResolvedValueOnce(Response.json({ success: true, data: templates, meta: null }))
      .mockResolvedValueOnce(Response.json({ success: true, data: { id: "app-1" }, meta: null }));

    const u = await apiGet<CreativeUsageDashboardDTO>("/api/v1/creative-studio/usage");
    const a = await apiGet<CreativeAnalyticsResponseDTO>("/api/v1/creative-studio/analytics");
    const d = await paginatedRequest<CreativeDocumentDTO>("/api/v1/creative-studio/documents");
    const b = await paginatedRequest<BrandAssetDTO>("/api/v1/creative-studio/brand-assets");
    const t = await apiGet<DesignTemplateDTO[]>("/api/v1/creative-studio/templates");
    const sub = await apiPost<{ id: string }>("/api/v1/approvals/submit", {
      target_type: "CREATIVE_DOCUMENT",
      channel_entity_id: "doc-m-1",
      business_id: "biz-1",
    });

    expect(u.brand_assets_count).toBe(5);
    expect(a.reused_brand_assets).toBe(3);
    expect(d.items[0]?.title).toBe("Mobile Story Banner");
    expect(b.items[0]?.name).toBe("Primary Crest");
    expect(t[0]?.is_system).toBe(true);
    expect(sub.id).toBe("app-1");
    expect(spy).toHaveBeenCalledTimes(6);
  });
});
