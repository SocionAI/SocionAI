import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AiGovernancePanel } from "../components/AiGovernancePanel";
import { useAdminSessionStore } from "../store/session";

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

describe("AiGovernancePanel Platform Admin AI Registry", () => {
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
    useAdminSessionStore.getState().clearSession();
  });

  it("displays providers, unconfigured model pricing honesty, and aggregate telemetry without secrets", async () => {
    useAdminSessionStore.getState().setSession({
      accessToken: "admin-jwt",
      refreshToken: "admin-refresh",
      user: {
        id: "admin-1",
        email: "admin@socionai.example.com",
        full_name: "Platform Admin",
        is_active: true,
        is_verified: true,
        is_platform_admin: true,
      },
      organizations: [
        {
          organization_id: "org-admin",
          organization_name: "Platform HQ",
          org_type: "ENTERPRISE",
          role: "OWNER",
          status: "ACTIVE",
        },
      ],
      activeOrgId: "org-admin",
    });

    mockApiRequest.mockResolvedValue({
      success: true,
      data: {
        sandbox_mode: true,
        providers: [
          {
            provider_key: "gemini",
            display_name: "Google Gemini AI",
            vendor_name: "Google DeepMind",
            supports_text: true,
            supports_structured_json: true,
            supports_image: false,
            supports_video: false,
            health_status: "UNCONFIGURED",
            env_key_present: false,
            default_timeout_seconds: 20,
            default_priority: 10,
          },
          {
            provider_key: "stability",
            display_name: "Stability AI",
            vendor_name: "Stability AI",
            supports_text: false,
            supports_structured_json: false,
            supports_image: true,
            supports_video: false,
            health_status: "UNCONFIGURED",
            env_key_present: false,
            default_timeout_seconds: 20,
            default_priority: 15,
          },
        ],
        models: [
          {
            provider_key: "gemini",
            model_key: "gemini-2.5-pro",
            display_name: "Gemini 2.5 Pro",
            modality: "TEXT",
            max_context_tokens: 1000000,
            pricing_verified: false,
            is_active: true,
            capabilities: ["text_generation", "structured_json", "script_storyboard"],
          },
        ],
        platform_usage_totals: {
          total_requests: 12,
          total_tokens: 4820,
          total_images: 3,
          total_video_seconds: 0,
        },
      },
    });

    container = document.createElement("div");
    document.body.appendChild(container);
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    act(() => {
      root = createRoot(container!);
      root.render(
        <QueryClientProvider client={qc}>
          <AiGovernancePanel />
        </QueryClientProvider>
      );
    });
    await flushMicrotasks();

    expect(
      container.querySelector('[data-testid="admin-ai-total-requests"]')?.textContent
    ).toBe("12");
    expect(
      container.querySelector('[data-testid="admin-ai-provider-gemini"]')?.textContent
    ).toContain("Video: Scripts Only");
    expect(
      container.querySelector('[data-testid="admin-ai-models-table"]')?.textContent
    ).toContain("Unconfigured (Tokens metered accurately; USD omitted)");
  });
});
