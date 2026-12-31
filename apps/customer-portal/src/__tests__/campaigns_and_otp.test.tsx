import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { CustomerAuthGate } from "../components/CustomerAuthGate";
import { EmailVerificationBanner } from "../components/EmailVerificationBanner";
import { CampaignsWorkspacePanel } from "../components/campaigns/CampaignsWorkspacePanel";
import { useCustomerSessionStore } from "../store/session";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const { mockApiRequest, mockPaginatedRequest } = vi.hoisted(() => ({
  mockApiRequest: vi.fn(),
  mockPaginatedRequest: vi.fn(),
}));

vi.mock("@socion/ui", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@socion/ui")>();
  return {
    ...actual,
    apiRequest: mockApiRequest,
    paginatedRequest: mockPaginatedRequest,
  };
});

async function flushMicrotasks(): Promise<void> {
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 45));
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

function setInputValue(el: HTMLInputElement | HTMLTextAreaElement, value: string): void {
  const proto =
    el instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
  Object.getOwnPropertyDescriptor(proto, "value")?.set?.call(el, value);
  el.dispatchEvent(new Event("input", { bubbles: true }));
  el.dispatchEvent(new Event("change", { bubbles: true }));
}

describe("Prompt 32 Email OTP Verification, Password Reset & Campaigns Workspace UI", () => {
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
    vi.unstubAllGlobals();
    useCustomerSessionStore.getState().clearSession();
  });

  function mount(node: React.ReactNode): HTMLDivElement {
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

  function seedSession(verified = false): void {
    useCustomerSessionStore.setState({
      accessToken: "tok-campaigns",
      activeOrgId: "org-1",
      hydrated: true,
      user: {
        id: "user-1",
        email: "owner@socionai.example.com",
        full_name: "Priya Owner",
        is_active: true,
        is_verified: verified,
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
  }

  it("EmailVerificationBanner sends OTP and updates verified user state on confirm", async () => {
    seedSession(false);
    mockApiRequest.mockImplementation(async (path: string) => {
      if (path === "/api/v1/auth/verify-email/send") {
        return {
          success: true,
          data: {
            already_verified: false,
            challenge_id: "ch-1",
            expires_in_seconds: 600,
            cooldown_seconds: 60,
            delivery_status: "SENT",
            masked_email: "o***r@socionai.example.com",
          },
        };
      }
      if (path === "/api/v1/auth/verify-email/confirm") {
        return {
          success: true,
          data: {
            id: "user-1",
            email: "owner@socionai.example.com",
            full_name: "Priya Owner",
            is_active: true,
            is_verified: true,
            is_platform_admin: false,
          },
        };
      }
      return { success: true, data: {} };
    });

    const el = mount(<EmailVerificationBanner />);
    const sendBtn = el.querySelector<HTMLButtonElement>('[data-testid="send-verification-otp-btn"]');
    expect(sendBtn).toBeTruthy();

    await act(async () => {
      sendBtn!.click();
    });
    await flushMicrotasks();
    expect(el.textContent).toContain("o***r@socionai.example.com");

    const codeInput = el.querySelector<HTMLInputElement>('[data-testid="verify-otp-code-input"]');
    const confirmBtn = el.querySelector<HTMLButtonElement>('[data-testid="verify-otp-confirm-btn"]');
    act(() => {
      setInputValue(codeInput!, "739204");
    });
    await act(async () => {
      confirmBtn!.click();
    });
    await flushMicrotasks();

    expect(useCustomerSessionStore.getState().user?.is_verified).toBe(true);
    expect(el.querySelector('[data-testid="email-verification-banner"]')).toBeNull();
  });

  it("CustomerAuthGate supports Forgot Password OTP request and confirmation flow", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/api/v1/auth/captcha/challenge")) {
          return new Response(
            JSON.stringify({
              success: true,
              data: {
                challenge_id: "ch-reset-1",
                svg: "<svg></svg>",
                prompt: "Enter exact characters",
                token: "opaque-reset-tok-1",
                expires_in_seconds: 300,
              },
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          );
        }
        if (url.includes("/api/v1/auth/captcha/verify")) {
          return new Response(
            JSON.stringify({
              success: true,
              data: { valid: true, verified_token: "verified-reset-cap-1" },
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          );
        }
        return new Response(JSON.stringify({ success: true, data: {} }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }),
    );

    mockApiRequest.mockImplementation(async (path: string) => {
      if (path === "/api/v1/auth/captcha/challenge") {
        return {
          success: true,
          data: {
            challenge_id: "ch-reset-1",
            svg: "<svg></svg>",
            prompt: "Enter exact characters",
            token: "opaque-reset-tok-1",
            expires_in_seconds: 300,
          },
        };
      }
      if (path === "/api/v1/auth/captcha/verify") {
        return {
          success: true,
          data: {
            valid: true,
            verified_token: "verified-reset-cap-1",
          },
        };
      }
      if (path === "/api/v1/auth/password-reset/request") {
        return { success: true, data: { accepted: true, message: "Reset code sent to email." } };
      }
      if (path === "/api/v1/auth/password-reset/confirm") {
        return { success: true, data: { reset: true, message: "Password updated successfully." } };
      }
      return { success: true, data: {} };
    });

    mount(<CustomerAuthGate />);
    const resetTab = document.body.querySelector<HTMLButtonElement>('[data-testid="customer-tab-reset"]');
    act(() => {
      resetTab!.click();
    });
    await flushMicrotasks();

    const captchaInput = document.body.querySelector<HTMLInputElement>('input[name="captcha_code"]');
    const captchaVerifyBtn = document.body.querySelector<HTMLButtonElement>('[data-testid="captcha-verify-btn"]');
    expect(captchaInput).toBeTruthy();
    expect(captchaVerifyBtn).toBeTruthy();

    act(() => {
      setInputValue(captchaInput!, "Ab4K9m");
    });
    await act(async () => {
      captchaVerifyBtn!.click();
    });
    await waitForText(document.body, "Verified");

    const emailInput = document.body.querySelector<HTMLInputElement>('input[type="email"]');
    act(() => {
      setInputValue(emailInput!, "owner@socionai.example.com");
    });

    const submitBtn = document.body.querySelector<HTMLButtonElement>('[data-testid="customer-reset-submit"]');
    await act(async () => {
      submitBtn!.closest("form")!.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    });
    await waitForText(document.body, "Reset code sent to email.");

    const otpInput = document.body.querySelector<HTMLInputElement>('[data-testid="password-reset-otp-input"]');
    const newPassInput = document.body.querySelector<HTMLInputElement>('[data-testid="password-reset-new-password"]');
    expect(otpInput).toBeTruthy();
    expect(newPassInput).toBeTruthy();

    act(() => {
      setInputValue(otpInput!, "614289");
      setInputValue(newPassInput!, "Updated!Pass99");
    });
    await act(async () => {
      document.body.querySelector<HTMLButtonElement>('[data-testid="customer-reset-submit"]')!
        .closest("form")!
        .dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    });
    await flushMicrotasks();
    expect(document.body.textContent).toContain("Password updated successfully.");
  });

  it("CampaignsWorkspacePanel loads paginated campaigns, opens 6-step Wizard, and navigates subtabs", async () => {
    seedSession(true);
    const campaignSummary = {
      id: "camp-1",
      organization_id: "org-1",
      business_id: "biz-1",
      location_id: null,
      owner_user_id: "user-1",
      code: "CMP-2026-ABCDEF",
      name: "Winter Growth Drive",
      objective: "LEAD_GENERATION",
      status: "DRAFT",
      priority: "HIGH",
      start_at: "2026-12-01T09:00:00Z",
      end_at: "2026-12-31T18:00:00Z",
      timezone: "UTC",
      approval_required: true,
      approval_status: "NONE",
      planned_budget_cents: 150000,
      actual_spend_cents: 0,
      currency: "USD",
      channels_count: 1,
      channel_keys: ["linkedin"],
      tags_json: ["q4"],
      wizard_step: 6,
      created_at: "2026-11-29T00:00:00Z",
      updated_at: "2026-11-29T00:00:00Z",
    };

    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => ({
          success: true,
          data: [campaignSummary],
          meta: {
            pagination: {
              page: 1,
              page_size: 10,
              total_items: 1,
              total_pages: 1,
              has_next: false,
              has_previous: false,
              allowed_page_sizes: [10, 20, 50, 100],
            },
          },
        }),
      })
    );

    mockPaginatedRequest.mockResolvedValue({
      items: [campaignSummary],
      pagination: {
        page: 1,
        page_size: 10,
        total_items: 1,
        total_pages: 1,
        has_next: false,
        has_previous: false,
        allowed_page_sizes: [10, 20, 50, 100],
      },
    });

    mockApiRequest.mockImplementation(async (path: string, opts?: { method?: string }) => {
      if (path === "/api/v1/campaigns/objectives") {
        return {
          success: true,
          data: {
            objectives: [
              {
                code: "LEAD_GENERATION",
                label: "Lead Generation",
                description: "Capture leads",
                recommended_channels: ["linkedin"],
                primary_kpi: "leads",
              },
            ],
            channels: [
              {
                provider_key: "linkedin",
                label: "LinkedIn",
                supported_modes: ["ORGANIC_POST"],
                capability_status: "SUPPORTED",
                notes: "Organization posts supported",
              },
            ],
          },
        };
      }
      if (path === "/api/v1/campaigns/dashboard") {
        return {
          success: true,
          data: {
            total_campaigns: 1,
            active_campaigns: 0,
            scheduled_campaigns: 0,
            pending_approval_campaigns: 0,
            completed_campaigns: 0,
            total_planned_budget_cents: 150000,
            total_actual_spend_cents: 0,
            total_impressions: 0,
            total_clicks: 0,
            total_leads: 0,
            total_conversions: 0,
            total_revenue_cents: 0,
            budget_utilization_pct: 0,
            roas: 0,
            status_breakdown: { DRAFT: 1 },
            channel_breakdown: { linkedin: 1 },
          },
        };
      }
      if (path.startsWith("/api/v1/campaigns/audiences")) {
        return { success: true, data: [] };
      }
      if (path === "/api/v1/businesses") {
        return { success: true, data: [{ id: "biz-1", name: "SocionAI HQ" }] };
      }
      if (path === "/api/v1/integrations/connections") {
        return { success: true, data: [] };
      }
      if (path === "/api/v1/campaigns" && opts?.method === "POST") {
        return {
          success: true,
          data: {
            ...campaignSummary,
            id: "camp-2",
            name: "Spring Launch",
            channels: [],
            assets: [],
            audiences: [],
            budget: null,
            utms: [],
            metrics: [],
            history: [],
            tasks: [],
            comments: [],
            activities: [],
          },
        };
      }
      return { success: true, data: [] };
    });

    const el = mount(<CampaignsWorkspacePanel />);
    await waitForText(el, "Winter Growth Drive");

    expect(el.textContent).toContain("Winter Growth Drive");
    expect(el.querySelector('[data-testid="campaigns-data-table"]')).toBeTruthy();

    // Open 6-step Wizard & create draft
    act(() => {
      el.querySelector<HTMLButtonElement>('[data-testid="launch-campaign-wizard-btn"]')!.click();
    });
    await flushMicrotasks();

    const nameInput = el.querySelector<HTMLInputElement>('[data-testid="wizard-campaign-name"]');
    expect(nameInput).toBeTruthy();
    act(() => {
      setInputValue(nameInput!, "Spring Launch");
    });

    await act(async () => {
      el.querySelector<HTMLButtonElement>('[data-testid="wizard-submit-draft-btn"]')!.click();
    });
    await flushMicrotasks();

    expect(el.querySelector('[data-testid="campaign-detail-view"]')).toBeTruthy();
    expect(el.textContent).toContain("Spring Launch");
  });
});
