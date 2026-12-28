import type { RequestOptions } from "@socion/ui";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AiCreativeStudioPanel } from "../components/AiCreativeStudioPanel";
import { CreativeVisualEditor } from "../components/creative-studio/CreativeVisualEditor";
import { useCustomerSessionStore } from "../store/session";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const { mockApiRequest } = vi.hoisted(() => ({
  mockApiRequest: vi.fn<(path: string, options?: RequestOptions) => Promise<unknown>>(),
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

describe("Prompt 37 Enterprise AI Creative Studio Workspace & Visual Design Editor", () => {
  let root: Root | null = null;
  let container: HTMLDivElement | null = null;

  afterEach(() => {
    vi.restoreAllMocks();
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

  function seedSession(): void {
    useCustomerSessionStore.getState().setSession({
      accessToken: "cs_test_token",
      refreshToken: "cs_test_refresh",
      user: {
        id: "user-cs-1",
        email: "creative@harborcoffee.example.com",
        full_name: "Maya Patel",
        is_active: true,
        is_verified: true,
        is_platform_admin: false,
      },
      organizations: [
        {
          organization_id: "org-cs-1",
          organization_name: "Harbor Coffee Group",
          org_type: "STANDARD",
          role: "OWNER",
          status: "ACTIVE",
        },
      ],
      activeOrgId: "org-cs-1",
    });
  }

  function installMockApi(): void {
    mockApiRequest.mockImplementation(async (path: string, opts?: RequestOptions) => {
      const method = opts?.method ?? "GET";
      if (path === "/api/v1/businesses") {
        return {
          success: true,
          data: [
            {
              id: "biz-1",
              organization_id: "org-cs-1",
              name: "Harbor Espresso Bar",
              slug: "harbor-espresso-bar",
              country: "US",
              default_language: "en",
              timezone: "America/Los_Angeles",
              currency: "USD",
              status: "ACTIVE",
              created_at: "2026-01-01T00:00:00Z",
              updated_at: "2026-01-01T00:00:00Z",
            },
          ],
        };
      }
      if (path === "/api/v1/ai/providers") {
        return { success: true, data: [] };
      }
      if (path.startsWith("/api/v1/ai/contents")) {
        return { success: true, data: [] };
      }
      if (path.startsWith("/api/v1/ai/media")) {
        return { success: true, data: [] };
      }
      if (path.startsWith("/api/v1/ai/folders")) {
        return { success: true, data: [] };
      }
      if (path.startsWith("/api/v1/ai/jobs")) {
        return { success: true, data: [] };
      }
      if (path === "/api/v1/ai/brand-context/biz-1") {
        return {
          success: true,
          data: {
            business_id: "biz-1",
            business_name: "Harbor Espresso Bar",
            voice_preset: "Warm Neighborhood",
            tone_guidelines: "Inviting",
            restricted_terminology: [],
            preferred_cta_style: "Visit Today",
            target_audience: "Coffee Lovers",
            brand_colors: ["#1E293B"],
            brand_hashtags: ["#HarborCoffee"],
          },
        };
      }
      if (path === "/api/v1/creative-studio/formats") {
        return {
          success: true,
          data: [
            {
              format_key: "INSTAGRAM_POST_SQUARE",
              label: "Instagram Post (Square 1:1)",
              platform: "instagram",
              width: 1080,
              height: 1080,
              aspect_ratio: "1:1",
              recommended_safe_margin_pct: 8,
            },
            {
              format_key: "INSTAGRAM_STORY",
              label: "Instagram Story (9:16)",
              platform: "instagram",
              width: 1080,
              height: 1920,
              aspect_ratio: "9:16",
              recommended_safe_margin_pct: 14,
            },
          ],
        };
      }
      if (path.startsWith("/api/v1/creative-studio/capabilities/models")) {
        return {
          success: true,
          data: [
            {
              provider_key: "stability",
              provider_name: "Stability AI",
              model_key: "stable-image-core",
              display_name: "Stable Image Core",
              modality: "IMAGE",
              supported_aspect_ratios: ["1:1", "9:16", "16:9"],
              supported_resolutions: ["1024x1024"],
              capabilities: [
                "image_generation",
                "image_editing",
                "background_removal",
                "image_enhancement",
                "image_expansion",
              ],
              is_configured: true,
              is_sandbox_fallback: true,
            },
          ],
        };
      }
      if (path === "/api/v1/creative-studio/brand-guidelines" && method === "GET") {
        return {
          success: true,
          data: [
            {
              id: "bg-1",
              organization_id: "org-cs-1",
              business_id: "biz-1",
              brand_name: "Harbor Coffee Identity",
              is_default: true,
              logo_variants_json: {},
              color_palette_json: {
                primary_color: "#1E293B",
                accent_color: "#D97706",
                surface_color: "#F8FAFC",
              },
              typography_json: { heading_font: "Inter" },
              brand_voice: "Warm & Craft",
              image_preferences_json: {},
              logo_placement_rules_json: {},
              spacing_guidance_json: {},
              background_preferences_json: {},
              approved_messaging_json: ["Small-batch roasted daily"],
              brand_restrictions_json: ["No neon greens"],
              created_at: "2026-01-01T00:00:00Z",
              updated_at: "2026-01-01T00:00:00Z",
            },
          ],
        };
      }
      if (path === "/api/v1/creative-studio/brand-collections") {
        return { success: true, data: [] };
      }
      if (path.startsWith("/api/v1/creative-studio/brand-assets/unused")) {
        return { success: true, data: [] };
      }
      if (path.startsWith("/api/v1/creative-studio/brand-assets")) {
        return {
          success: true,
          data: [
            {
              id: "asset-1",
              organization_id: "org-cs-1",
              business_id: "biz-1",
              name: "Harbor Primary Mark",
              category: "PRIMARY_LOGO",
              file_type: "PNG",
              mime_type: "image/png",
              width: 512,
              height: 512,
              file_size_bytes: 12000,
              sha256_checksum: "abc",
              tags_json: ["logo"],
              current_version_number: 1,
              approval_status: "APPROVED",
              virus_scan_status: "SCAN_SKIPPED_UNCONFIGURED",
              usage_count: 2,
              is_archived: false,
              created_at: "2026-01-01T00:00:00Z",
              updated_at: "2026-01-01T00:00:00Z",
            },
          ],
        };
      }
      if (path === "/api/v1/creative-studio/templates") {
        return {
          success: true,
          data: [
            {
              id: "tpl-sys-1",
              name: "Social Post Square Showcase",
              category: "SOCIAL_POST",
              target_platform: "instagram",
              format_preset: "INSTAGRAM_POST_SQUARE",
              width: 1080,
              height: 1080,
              aspect_ratio: "1:1",
              design_json: { width: 1080, height: 1080, elements: [] },
              tags_json: ["social"],
              is_system: true,
              is_favorite: false,
              approval_status: "APPROVED",
              version: 1,
            },
          ],
        };
      }
      if (path.startsWith("/api/v1/creative-studio/projects")) {
        return { success: true, data: [] };
      }
      if (path.startsWith("/api/v1/creative-studio/documents")) {
        return {
          success: true,
          data: [
            {
              id: "doc-1",
              organization_id: "org-cs-1",
              business_id: "biz-1",
              title: "Autumn Roast Promo",
              category: "PROMOTIONAL_GRAPHIC",
              target_platform: "instagram",
              format_preset: "INSTAGRAM_POST_SQUARE",
              width: 1080,
              height: 1080,
              aspect_ratio: "1:1",
              status: "DRAFT",
              approval_status: "DRAFT",
              current_version_number: 1,
              needs_manual_review: false,
              adaptation_warnings_json: [],
              canvas_json: {
                width: 1080,
                height: 1080,
                background: { color: "#F8FAFC" },
                elements: [
                  {
                    id: "el-1",
                    type: "headline",
                    text: "Single Origin Harvest",
                    x: 80,
                    y: 120,
                    width: 600,
                    height: 120,
                    font_size: 48,
                    color: "#1E293B",
                    z_index: 1,
                  },
                ],
              },
              tags_json: ["coffee"],
              created_at: "2026-01-01T00:00:00Z",
              updated_at: "2026-01-01T00:00:00Z",
            },
          ],
        };
      }
      if (path === "/api/v1/creative-studio/exports") {
        return { success: true, data: [] };
      }
      if (path.startsWith("/api/v1/creative-studio/analytics")) {
        return {
          success: true,
          data: {
            total_creatives: 1,
            approved_creatives: 0,
            total_brand_assets: 1,
            reused_brand_assets: 1,
            unused_brand_assets: 0,
            avg_approval_turnaround_seconds: null,
            limitations_note: "Metrics marked UNAVAILABLE reflect unmeasured creatives.",
            creatives: [],
          },
        };
      }
      if (path === "/api/v1/creative-studio/usage") {
        return {
          success: true,
          data: {
            plan_name: "Enterprise",
            quotas: [
              { feature_key: "brand.assets.max", allowance: 1000, consumed: 1, is_unlimited: false },
            ],
            counters: {
              active_projects: 0,
              active_templates: 0,
              active_documents: 1,
              active_brand_assets: 1,
              total_exports: 0,
              brand_storage_used_mb: 0.01,
            },
          },
        };
      }
      if (path.startsWith("/api/v1/campaigns")) {
        return { success: true, data: [] };
      }
      if (path === "/api/v1/creative-studio/ai/recommendations" && method === "POST") {
        return {
          success: true,
          data: {
            improved_brief: "Highlight morning roast aroma and limited harvest.",
            explanation: "Aligned with Harbor Coffee identity palette and concise CTA.",
            visual_concepts: ["Warm ceramic pour-over lighting"],
            headlines: ["Taste the Harvest"],
            ctas: ["Order Beans"],
            recommended_colors: ["#1E293B", "#D97706"],
            improved_image_prompt: "Artisanal pour-over coffee on warm slate",
            platform_design_tips: ["Keep logo clear of top corner"],
            brand_consistency_notes: ["Follows Harbor Coffee palette"],
            model_used: "gemini-2.5-pro",
            provider_key: "gemini",
            is_sandbox: true,
          },
        };
      }
      return { success: true, data: [] };
    });
  }

  it("navigates into Design Studio workspace, wizard, brand assets, guidelines and templates", async () => {
    seedSession();
    installMockApi();

    container = document.createElement("div");
    document.body.appendChild(container);
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const el = container;
    await act(async () => {
      root = createRoot(el);
      root.render(
        <QueryClientProvider client={qc}>
          <AiCreativeStudioPanel />
        </QueryClientProvider>
      );
    });
    await flushMicrotasks();

    const designStudioTab = Array.from(el.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Design Studio & Brand Assets")
    );
    expect(designStudioTab).toBeTruthy();
    await act(async () => {
      designStudioTab?.click();
    });
    await flushMicrotasks();

    expect(el.querySelector('[data-testid="enterprise-creative-studio"]')).toBeTruthy();
    expect(el.textContent).toContain("Autumn Roast Promo");

    // Switch to AI Creative Wizard sub-tab, advance to Step 2 Brief & Style, and request AI recommendations
    const wizardBtn = el.querySelector('[data-testid="creative-subtab-wizard"]') as HTMLButtonElement;
    expect(wizardBtn).toBeTruthy();
    await act(async () => {
      wizardBtn.click();
    });
    await flushMicrotasks();

    const step2Btn = Array.from(el.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("2. Brief & Style")
    );
    expect(step2Btn).toBeTruthy();
    await act(async () => {
      step2Btn?.click();
    });

    const recBtn = Array.from(el.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("AI Improve Brief & Recommend Concepts")
    );
    expect(recBtn).toBeTruthy();
    await act(async () => {
      recBtn?.click();
    });
    await flushMicrotasks();
    expect(el.textContent).toContain("Taste the Harvest");

    // Switch to Brand Assets & Brand Guidelines tabs
    const assetsBtn = el.querySelector(
      '[data-testid="creative-subtab-brand_assets"]'
    ) as HTMLButtonElement;
    await act(async () => {
      assetsBtn.click();
    });
    await flushMicrotasks();
    expect(el.textContent).toContain("Harbor Primary Mark");

    const guidelinesBtn = el.querySelector(
      '[data-testid="creative-subtab-brand_kits"]'
    ) as HTMLButtonElement;
    await act(async () => {
      guidelinesBtn.click();
    });
    await flushMicrotasks();
    expect(el.textContent).toContain("Harbor Coffee Identity");
    expect(el.textContent).toContain("No neon greens");
  });

  it("renders CreativeVisualEditor with undo/redo, element addition, and document save", async () => {
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
    seedSession();
    const saveMock = vi.fn().mockResolvedValue({
      success: true,
      data: {
        id: "doc-1",
        organization_id: "org-cs-1",
        business_id: "biz-1",
        title: "Autumn Roast Promo",
        category: "PROMOTIONAL_GRAPHIC",
        target_platform: "instagram",
        format_preset: "INSTAGRAM_POST_SQUARE",
        width: 1080,
        height: 1080,
        aspect_ratio: "1:1",
        status: "DRAFT",
        approval_status: "DRAFT",
        current_version_number: 2,
        needs_manual_review: false,
        adaptation_warnings_json: [],
        canvas_json: { width: 1080, height: 1080, elements: [] },
        tags_json: [],
        created_at: "2026-01-01T00:00:00Z",
        updated_at: "2026-01-01T00:00:00Z",
      },
    });
    mockApiRequest.mockImplementation(async (path: string, opts?: RequestOptions) => {
      if (path === "/api/v1/creative-studio/documents/doc-1" && opts?.method === "PATCH") {
        return saveMock(path, opts);
      }
      return { success: true, data: [] };
    });

    container = document.createElement("div");
    document.body.appendChild(container);
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const el = container;

    const sampleDoc = {
      id: "doc-1",
      organization_id: "org-cs-1",
      project_id: null,
      business_id: "biz-1",
      location_id: null,
      brand_guideline_id: null,
      template_id: null,
      system_template_id: null,
      parent_document_id: null,
      ai_content_id: null,
      ai_media_asset_id: null,
      title: "Autumn Roast Promo",
      category: "PROMOTIONAL_GRAPHIC",
      target_platform: "instagram",
      format_preset: "INSTAGRAM_POST_SQUARE",
      width: 1080,
      height: 1080,
      aspect_ratio: "1:1",
      status: "DRAFT",
      approval_status: "DRAFT",
      active_approval_instance_id: null,
      approved_version_number: null,
      current_version_number: 1,
      needs_manual_review: false,
      adaptation_warnings_json: [],
      canvas_json: {
        schema_version: 1,
        width: 1080,
        height: 1080,
        background: { type: "solid" as const, color: "#F8FAFC" },
        grid: { enabled: false, size: 16, snap: false },
        safe_margins: { top: 40, right: 40, bottom: 40, left: 40 },
        elements: [
          {
            id: "el-1",
            type: "headline" as const,
            name: "Headline",
            text: "Single Origin Harvest",
            x: 80,
            y: 120,
            width: 600,
            height: 120,
            font_size: 48,
            color: "#1E293B",
            opacity: 1,
            visible: true,
            locked: false,
            z_index: 1,
          },
        ],
      },
      tags_json: [],
      created_at: "2026-01-01T00:00:00Z",
      updated_at: "2026-01-01T00:00:00Z",
    };

    await act(async () => {
      root = createRoot(el);
      root.render(
        <QueryClientProvider client={qc}>
          <CreativeVisualEditor
            accessToken="cs_test_token"
            activeOrgId="org-cs-1"
            document={sampleDoc}
            brandAssets={[]}
            formats={[]}
            campaigns={[]}
            onDocumentUpdated={vi.fn()}
            onRefreshStudio={vi.fn().mockResolvedValue(undefined)}
          />
        </QueryClientProvider>
      );
    });
    await flushMicrotasks();

    expect(el.querySelector('[data-testid="creative-visual-canvas"]')).toBeTruthy();
    expect(el.textContent).toContain("Single Origin Harvest");

    // Add a shape -> Undo becomes enabled -> Save invokes PATCH
    const addShapeBtn = Array.from(el.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("+ Shape")
    );
    expect(addShapeBtn).toBeTruthy();
    await act(async () => {
      addShapeBtn?.click();
    });

    const undoBtn = Array.from(el.querySelectorAll("button")).find(
      (b) => b.textContent?.trim() === "Undo"
    ) as HTMLButtonElement;
    expect(undoBtn.disabled).toBe(false);

    await act(async () => {
      undoBtn.click();
    });
    const redoBtn = Array.from(el.querySelectorAll("button")).find(
      (b) => b.textContent?.trim() === "Redo"
    ) as HTMLButtonElement;
    expect(redoBtn.disabled).toBe(false);

    const saveBtn = Array.from(el.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Save Design")
    );
    await act(async () => {
      saveBtn?.click();
    });
    await flushMicrotasks();
    expect(saveMock).toHaveBeenCalledTimes(1);
  });
});
