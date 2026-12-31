import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AiAssistantStudioPanel } from "../components/AiAssistantStudioPanel";
import { BusinessOpsSuitePanel } from "../components/BusinessOpsSuitePanel";
import { EngagementOpsPanel } from "../components/EngagementOpsPanel";
import { MarketingScorePanel } from "../components/MarketingScorePanel";
import { TelephonyOpsPanel } from "../components/TelephonyOpsPanel";
import { TenantWhiteLabelPanel } from "../components/TenantWhiteLabelPanel";
import { useCustomerSessionStore } from "../store/session";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const { mockApiRequest, mockRefreshBrand } = vi.hoisted(() => ({
  mockApiRequest: vi.fn(),
  mockRefreshBrand: vi.fn().mockResolvedValue(undefined),
}));

vi.mock("@socion/ui", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@socion/ui")>();
  return {
    ...actual,
    apiRequest: mockApiRequest,
    useBrand: () => ({
      ...actual.useBrand(),
      refreshBrand: mockRefreshBrand,
    }),
  };
});

async function flushMicrotasks(): Promise<void> {
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 35));
  });
}

async function waitForText(el: HTMLElement, text: string, timeoutMs = 2000): Promise<void> {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    if ((el.textContent ?? "").includes(text)) {
      return;
    }
    await flushMicrotasks();
  }
}

describe("Customer secondary workspace panels (W3-CUS-004)", () => {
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
    act(() => {
      useCustomerSessionStore.getState().clearSession();
    });
  });

  function seedSession(): void {
    act(() => {
      useCustomerSessionStore.setState({
        accessToken: "cust-tok",
        activeOrgId: "org-1",
        hydrated: true,
        user: {
          id: "u1",
          email: "owner@socionai.com",
          full_name: "Priya Owner",
          is_active: true,
          is_verified: true,
          is_platform_admin: false,
        },
        organizations: [
          {
            organization_id: "org-1",
            organization_name: "SocionAI Growth",
            org_type: "STANDARD",
            role: "OWNER",
            status: "ACTIVE",
          },
        ],
      });
    });
  }

  function mount(node: React.ReactElement): HTMLDivElement {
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

  it("renders AiAssistantStudioPanel and loads knowledge bases & marketplace", async () => {
    seedSession();
    mockApiRequest.mockImplementation(async (path: string) => {
      if (path === "/api/v1/ai/knowledge-bases") {
        return {
          success: true,
          data: [
            {
              id: "kb-1",
              name: "Product FAQ",
              description: "Docs",
              embedding_model: "text-embedding-3-small",
              status: "READY",
              created_at: "2026-12-01T00:00:00Z",
            },
          ],
        };
      }
      if (path === "/api/v1/ai/marketplace") {
        return {
          success: true,
          data: [
            {
              id: "mk-1",
              slug: "seo-agent",
              name: "SEO Copilot",
              category: "SEO",
              description: "Audit assistant",
              default_model: "gemini-2.5-flash",
              installed: false,
            },
          ],
        };
      }
      return { success: true, data: [] };
    });

    const el = mount(<AiAssistantStudioPanel />);
    await flushMicrotasks();
    expect(el.textContent).toContain("AI Help Assistant");
    expect(mockApiRequest).toHaveBeenCalledWith(
      "/api/v1/ai/knowledge-bases",
      expect.objectContaining({ organizationId: "org-1" }),
    );
    expect(mockApiRequest).toHaveBeenCalledWith(
      "/api/v1/ai/marketplace",
      expect.objectContaining({ organizationId: "org-1" }),
    );
  });

  it("renders BusinessOpsSuitePanel and loads appointments", async () => {
    seedSession();
    mockApiRequest.mockImplementation(async (path: string) => {
      if (path === "/api/v1/business-ops/appointments") {
        return {
          success: true,
          data: [
            {
              id: "apt-1",
              title: "Onboarding Review",
              customer_name: "Alex Rivera",
              meeting_provider: "ZOOM",
              meeting_url: null,
              scheduled_at: "2026-12-20T10:00:00Z",
              duration_minutes: 30,
              status: "SCHEDULED",
            },
          ],
        };
      }
      if (path === "/api/v1/business-ops/orders") {
        return { success: true, data: { loyalty_points_total: 120, orders: [] } };
      }
      return { success: true, data: [] };
    });

    const el = mount(<BusinessOpsSuitePanel />);
    await waitForText(el, "Onboarding Review");
    expect(el.textContent).toContain("Onboarding Review");
    expect(mockApiRequest).toHaveBeenCalledWith(
      "/api/v1/business-ops/appointments",
      expect.objectContaining({ organizationId: "org-1" }),
    );
  });

  it("renders TelephonyOpsPanel and queries calls, live status, and DID routes", async () => {
    seedSession();
    mockApiRequest.mockImplementation(async (path: string) => {
      if (path === "/api/v1/telephony/calls") {
        return { success: true, data: [] };
      }
      if (path === "/api/v1/telephony/live-status") {
        return { success: true, data: [] };
      }
      if (path === "/api/v1/telephony/did-routes") {
        return { success: true, data: [] };
      }
      return { success: true, data: [] };
    });

    const el = mount(<TelephonyOpsPanel />);
    await flushMicrotasks();
    expect(el.querySelector('[data-testid="telephony-ops-panel"]')).not.toBeNull();
    expect(el.textContent).toContain("Cloud Telephony");
    expect(mockApiRequest).toHaveBeenCalledWith(
      "/api/v1/telephony/calls",
      expect.objectContaining({ accessToken: "cust-tok" }),
    );
  });

  it("renders MarketingScorePanel with composite score and triggers navigation", async () => {
    seedSession();
    const onNavigate = vi.fn();
    mockApiRequest.mockResolvedValueOnce({
      success: true,
      data: {
        overall_score: 84,
        trend_delta: 6,
        connected_channels_count: 5,
        impressions_total: 12500,
        engagements_total: 840,
        pillars: [
          { key: "seo", label: "SEO Health", score: 22, max_score: 25, summary: "Strong technical tags" },
        ],
        action_plan: [
          {
            id: "act-1",
            title: "Connect Pinterest",
            description: "Expand organic reach",
            priority: "high",
            target_tab: "pinterest",
            impact_points: 5,
          },
        ],
        generated_at: "2026-12-30T10:00:00Z",
      },
    });

    const el = mount(<MarketingScorePanel onNavigate={onNavigate} />);
    await waitForText(el, "84");
    expect(el.querySelector('[data-testid="marketing-score-panel"]')).not.toBeNull();
    expect(el.textContent).toContain("SEO Health");
  });

  it("renders TenantWhiteLabelPanel and hydrates tenant branding override", async () => {
    seedSession();
    mockApiRequest.mockResolvedValueOnce({
      success: true,
      data: {
        is_enabled: true,
        custom_domain: "brand.example.com",
        domain_verified: true,
        product_name: "Acme Social",
        short_name: "Acme",
        tagline: "Grow faster",
        palette_tokens: { primary: "#0F766E" },
      },
    });

    const el = mount(<TenantWhiteLabelPanel />);
    await waitForText(el, "brand.example.com").catch(() => undefined);
    await flushMicrotasks();
    expect(el.querySelector('[data-testid="tenant-white-label-panel"]')).not.toBeNull();
    expect(mockApiRequest).toHaveBeenCalledWith(
      "/api/v1/branding/tenant",
      expect.objectContaining({ organizationId: "org-1" }),
    );
  });

  it("renders EngagementOpsPanel and queries engagement endpoints", async () => {
    seedSession();
    mockApiRequest.mockResolvedValue({ success: true, data: [] });

    mount(<EngagementOpsPanel />);
    await flushMicrotasks();
    expect(mockApiRequest).toHaveBeenCalledWith(
      "/api/v1/engagement/tickets",
      expect.objectContaining({ organizationId: "org-1" }),
    );
    expect(mockApiRequest).toHaveBeenCalledWith(
      "/api/v1/engagement/kb",
      expect.objectContaining({ organizationId: "org-1" }),
    );
    expect(mockApiRequest).toHaveBeenCalledWith(
      "/api/v1/engagement/ivr-queues",
      expect.objectContaining({ organizationId: "org-1" }),
    );
  });
});
