import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { WhatsAppPanel } from "../components/WhatsAppPanel";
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

describe("WhatsAppPanel Business Platform Integration", () => {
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

  function mountWithQuery(node: React.ReactElement): HTMLDivElement {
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

  function seedSession(): void {
    useCustomerSessionStore.getState().setSession({
      accessToken: "wa_test_token",
      refreshToken: "wa_test_refresh",
      user: {
        id: "u1",
        email: "wa@socionai.example.com",
        full_name: "SocionAI WhatsApp Operator",
        is_active: true,
        is_verified: true,
        is_platform_admin: false,
      },
      organizations: [
        {
          organization_id: "org-1",
          organization_name: "SocionAI Org",
          org_type: "STANDARD",
          role: "OWNER",
          status: "ACTIVE",
        },
      ],
      activeOrgId: "org-1",
    });
  }

  it("renders WhatsApp Cloud API Command Center, WABA cards, 24h inbox, templates & wallet", async () => {
    seedSession();
    mockApiRequest.mockImplementation(async (path: string) => {
      if (path.includes("/whatsapp/status")) {
        return {
          success: true,
          data: {
            provider_key: "whatsapp_business",
            api_version: "v25.0",
            sandbox_mode: true,
            connected_wabas_count: 1,
            registered_phones_count: 1,
            mappings_count: 1,
            approved_templates_count: 1,
            open_conversations_count: 1,
            active_windows_count: 1,
            unread_notifications_count: 1,
            wallet_available_usd: 25.0,
            latest_connection_status: "CONNECTED",
          },
        };
      }
      if (path.includes("/whatsapp/wabas")) {
        return {
          success: true,
          data: [
            {
              id: "w1",
              organization_id: "org-1",
              connection_id: "c1",
              waba_id: "waba_123",
              name: "SocionAI Support WABA",
              currency: "USD",
              account_review_status: "APPROVED",
              business_verification_status: "VERIFIED",
              messaging_limit_tier: "TIER_2K",
              daily_portfolio_limit: 2000,
              onboarding_method: "EMBEDDED_SIGNUP",
              is_app_subscribed: true,
              granted_scopes_json: ["whatsapp_business_management", "whatsapp_business_messaging"],
              phone_numbers: [
                {
                  id: "p1",
                  organization_id: "org-1",
                  whatsapp_account_db_id: "w1",
                  connection_id: "c1",
                  phone_number_id: "pid_1",
                  display_phone_number: "+15550199001",
                  verified_name: "SocionAI Concierge",
                  name_status: "APPROVED",
                  quality_rating: "GREEN",
                  code_verification_status: "VERIFIED",
                  platform_type: "CLOUD_API",
                  throughput_level: "STANDARD",
                  throughput_mps: 80,
                  is_registered: true,
                  two_step_pin_configured: true,
                  business_profile_json: {},
                  status: "CONNECTED",
                  created_at: new Date().toISOString(),
                },
              ],
              created_at: new Date().toISOString(),
            },
          ],
        };
      }
      if (path.includes("/whatsapp/conversations/") && path.includes("/messages")) {
        return { success: true, data: [] };
      }
      if (path.includes("/whatsapp/conversations")) {
        return {
          success: true,
          data: [
            {
              id: "conv-1",
              organization_id: "org-1",
              whatsapp_phone_db_id: "p1",
              contact_db_id: "cnt-1",
              status: "OPEN",
              unread_count: 1,
              window_open: true,
              free_entry_point_active: false,
              last_message_preview: "Where is my order?",
              contact: {
                id: "cnt-1",
                organization_id: "org-1",
                phone_e164: "+15550104422",
                profile_name: "Elena Vance",
                opt_in_status: "OPTED_IN",
                tags_json: [],
                created_at: new Date().toISOString(),
              },
              created_at: new Date().toISOString(),
            },
          ],
        };
      }
      if (path.includes("/whatsapp/wallet")) {
        return {
          success: true,
          data: {
            wallet: {
              id: "wal-1",
              organization_id: "org-1",
              currency: "USD",
              available_balance_usd: 25.0,
              reserved_balance_usd: 0,
              lifetime_credited_usd: 25.0,
              lifetime_spent_usd: 0,
              low_balance_threshold_usd: 5.0,
              auto_pause_on_zero: true,
              updated_at: new Date().toISOString(),
            },
            transactions: [],
          },
        };
      }
      return { success: true, data: [] };
    });

    const el = mountWithQuery(<WhatsAppPanel />);
    await flushMicrotasks();

    expect(el.textContent).toContain("WhatsApp Business Platform Command Center");
    expect(el.textContent).toContain("SocionAI Concierge");
    expect(el.textContent).toContain("80 MPS");
    expect(el.textContent).toContain("$25.00");
    expect(el.textContent).toContain("24h OPEN");
    expect(el.textContent).toContain("Elena Vance");
  });
});
