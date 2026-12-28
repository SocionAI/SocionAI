import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AiCreativeStudioPanel } from "../components/AiCreativeStudioPanel";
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

describe("AiCreativeStudioPanel Multi-Tenant Studio Workflows", () => {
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

  function mountPanel(): HTMLDivElement {
    container = document.createElement("div");
    document.body.appendChild(container);
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const el = container;
    act(() => {
      root = createRoot(el);
      root.render(
        <QueryClientProvider client={qc}>
          <AiCreativeStudioPanel />
        </QueryClientProvider>
      );
    });
    return el;
  }

  function seedSession(role: "OWNER" | "MEMBER"): void {
    useCustomerSessionStore.getState().setSession({
      accessToken: "ai_test_token",
      refreshToken: "ai_test_refresh",
      user: {
        id: "user-1",
        email: "studio@harborcoffee.example.com",
        full_name: "Maya Patel",
        is_active: true,
        is_verified: true,
        is_platform_admin: false,
      },
      organizations: [
        {
          organization_id: "org-1",
          organization_name: "Harbor Coffee Group",
          org_type: "STANDARD",
          role,
          status: "ACTIVE",
        },
      ],
      activeOrgId: "org-1",
    });
  }

  function mockBaselineApi(): void {
    mockApiRequest.mockImplementation(async (path: string, opts?: { method?: string }) => {
      if (path === "/api/v1/businesses") {
        return {
          success: true,
          data: [
            {
              id: "biz-1",
              organization_id: "org-1",
              name: "Harbor Espresso Bar",
              slug: "harbor-espresso-bar",
              country: "US",
              default_language: "en",
              timezone: "America/Los_Angeles",
              currency: "USD",
              status: "ACTIVE",
              verification_status: "VERIFIED",
            },
          ],
        };
      }
      if (path.endsWith("/locations")) {
        return { success: true, data: [] };
      }
      if (path.includes("/brand-context")) {
        return {
          success: true,
          data: {
            business_name: "Harbor Espresso Bar",
            voice_preset: "FRIENDLY",
            preferred_language: "en",
            products_and_services: [{ name: "Single-Origin Espresso" }],
          },
        };
      }
      if (path === "/api/v1/ai/providers") {
        return {
          success: true,
          data: [
            {
              id: "prov-1",
              provider_key: "gemini",
              display_name: "Google Gemini AI",
              vendor_name: "Google DeepMind",
              requires_api_key: true,
              supports_text: true,
              supports_structured_json: true,
              supports_image: false,
              supports_video: false,
              supports_embeddings: false,
              health_status: "UNCONFIGURED",
              default_timeout_seconds: 20,
              default_priority: 10,
              is_active: true,
              is_sandbox_fallback_active: true,
              is_configured: false,
              has_env_key: false,
              has_org_key: false,
              fallback_priority: 10,
              timeout_seconds: 20,
              max_retries: 2,
              rate_limit_rpm: 60,
              is_enabled: true,
              models: [],
            },
          ],
        };
      }
      if (path === "/api/v1/ai/generate/copy" && opts?.method === "POST") {
        return {
          success: true,
          data: {
            job: {
              id: "job-1",
              organization_id: "org-1",
              job_type: "SOCIAL_POST",
              status: "SUCCEEDED",
              provider_key: "sandbox_deterministic",
              model_key: "sandbox-creative-v1",
              fallback_trail_json: [],
              created_at: new Date().toISOString(),
            },
            items: [
              {
                id: "draft-1",
                organization_id: "org-1",
                business_id: "biz-1",
                title: "Harbor Espresso Autumn Release",
                content_type: "SOCIAL_POST",
                category: "SOCIAL_POST",
                platform: "instagram",
                status: "DRAFT",
                language: "en",
                body_text: "Sip crisp autumn notes with Harbor Espresso Bar.",
                hashtags_json: ["#HarborCoffee"],
                seo_keywords_json: ["espresso"],
                structured_payload_json: {},
                claims_requiring_verification_json: [],
                guardrail_warnings_json: [],
                tags_json: [],
                is_favorite: false,
                current_version_number: 1,
                provider_key: "sandbox_deterministic",
                model_key: "sandbox-creative-v1",
                is_sandbox_generated: true,
                human_review_required: true,
                created_at: new Date().toISOString(),
                updated_at: new Date().toISOString(),
              },
            ],
            total_tokens: 85,
            estimated_cost_usd: null,
            cost_configured: false,
          },
        };
      }
      if (path === "/api/v1/ai/generate/video" && opts?.method === "POST") {
        const { ApiClientError } = await import("@socion/ui");
        throw new ApiClientError(
          422,
          "AI_VIDEO_CAPABILITY_UNAVAILABLE",
          "No video-capable AI provider configured."
        );
      }
      if (path.startsWith("/api/v1/ai/usage")) {
        return {
          success: true,
          data: {
            organization_id: "org-1",
            window_days: 30,
            total_requests: 1,
            prompt_tokens: 40,
            completion_tokens: 45,
            total_tokens: 85,
            image_count: 0,
            video_seconds: 0,
            verified_cost_usd: null,
            cost_configured_requests: 0,
            cost_unconfigured_requests: 1,
            by_provider: [],
            by_operation: [],
            quotas: [
              {
                feature_key: "ai.tokens.monthly",
                is_allowed: true,
                is_unlimited: false,
                allowance: 25000,
                consumed: 85,
                reserved: 0,
                remaining: 24915,
              },
            ],
            recent_records: [],
          },
        };
      }
      return { success: true, data: [] };
    });
  }

  it("renders customer brand context separately and generates editable drafts", async () => {
    seedSession("OWNER");
    mockBaselineApi();
    const el = mountPanel();
    await flushMicrotasks();
    await flushMicrotasks();

    const contextPreview = el.querySelector('[data-testid="ai-brand-context-preview"]');
    expect(contextPreview?.textContent).toContain("Harbor Espresso Bar");
    expect(contextPreview?.textContent).toContain("FRIENDLY");

    const genBtn = el.querySelector('[data-testid="ai-generate-social-btn"]') as HTMLButtonElement;
    await act(async () => {
      genBtn.click();
    });
    await flushMicrotasks();

    const output = el.querySelector('[data-testid="ai-generated-card-instagram"]');
    expect(output?.textContent).toContain("Sip crisp autumn notes with Harbor Espresso Bar.");
    expect(output?.textContent).toContain("DRAFT");

    // Verify AI Settings visible to OWNER
    const settingsTab = el.querySelector(
      '[data-testid="ai-studio-subtab-settings"]'
    ) as HTMLButtonElement;
    await act(async () => {
      settingsTab.click();
    });
    await flushMicrotasks();
    expect(el.querySelector('[data-testid="ai-settings-apikey-input"]')).not.toBeNull();
  });

  it("shows honest video capability notice and blocks AI Settings for non-admin MEMBER", async () => {
    seedSession("MEMBER");
    mockBaselineApi();
    const el = mountPanel();
    await flushMicrotasks();

    const videoTab = el.querySelector(
      '[data-testid="ai-studio-subtab-video"]'
    ) as HTMLButtonElement;
    await act(async () => {
      videoTab.click();
    });
    await flushMicrotasks();

    const reqBtn = el.querySelector(
      '[data-testid="ai-request-video-render-btn"]'
    ) as HTMLButtonElement;
    await act(async () => {
      reqBtn.click();
    });
    await flushMicrotasks();

    const notice = el.querySelector('[data-testid="ai-video-capability-notice"]');
    expect(notice?.textContent).toContain("AI_VIDEO_CAPABILITY_UNAVAILABLE");

    const settingsTab = el.querySelector(
      '[data-testid="ai-studio-subtab-settings"]'
    ) as HTMLButtonElement;
    await act(async () => {
      settingsTab.click();
    });
    await flushMicrotasks();

    expect(el.querySelector('[data-testid="ai-settings-rbac-restricted"]')).not.toBeNull();
    expect(el.querySelector('[data-testid="ai-settings-apikey-input"]')).toBeNull();
  });
});
