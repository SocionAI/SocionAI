import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ContentCalendarPanel } from "../components/ContentCalendarPanel";
import { PinterestPanel } from "../components/PinterestPanel";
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

describe("PinterestPanel & ContentCalendarPanel Pinterest Integration", () => {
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
    const qc = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    const el = container;
    act(() => {
      root = createRoot(el);
      root.render(<QueryClientProvider client={qc}>{node}</QueryClientProvider>);
    });
    return el;
  }

  function seedSession(): void {
    useCustomerSessionStore.getState().setSession({
      accessToken: "pin_test_token",
      refreshToken: "pin_test_refresh",
      user: {
        id: "u1",
        email: "pin@socionai.example.com",
        full_name: "SocionAI Pinterest Studio",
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

  it("renders Pinterest Studio with Trial/Standard governance, boards, pins & unsupported notices", async () => {
    seedSession();
    mockApiRequest.mockImplementation(async (path: string) => {
      if (path.includes("/pinterest/status")) {
        return {
          data: {
            connected: true,
            connections_count: 1,
            accounts_count: 1,
            active_mappings_count: 1,
            boards_count: 1,
            pins_count: 1,
            published_pins_count: 1,
            scheduled_pins_count: 0,
            failed_pins_count: 0,
            analytics_records_count: 2,
            access_tier: "TRIAL",
            continuous_refresh: true,
            sandbox_mode: true,
          },
        };
      }
      if (path.includes("/pinterest/accounts")) {
        return {
          data: [
            {
              id: "acct-1",
              organization_id: "org-1",
              connection_id: "conn-1",
              pinterest_user_id: "pin_acct_123",
              username: "socionai_studio",
              display_name: "SocionAI Design Studio",
              business_name: "SocionAI Growth Studio",
              account_type: "BUSINESS",
              access_tier: "TRIAL",
              follower_count: 4820,
              following_count: 115,
              board_count: 6,
              pin_count: 42,
              monthly_views: 124500,
              granted_scopes_json: ["user_accounts:read", "boards:read", "pins:write"],
              sync_interval_seconds: 600,
              last_discovered_at: "2026-11-27T00:00:00Z",
              created_at: "2026-11-27T00:00:00Z",
            },
          ],
        };
      }
      if (path.includes("/pinterest/boards")) {
        return {
          data: [
            {
              id: "brd-1",
              organization_id: "org-1",
              pinterest_account_db_id: "acct-1",
              board_id: "pin_brd_1",
              name: "Brand Lookbook 2026",
              privacy: "PUBLIC",
              pin_count: 14,
              follower_count: 420,
              created_at: "2026-11-27T00:00:00Z",
            },
          ],
        };
      }
      if (path.includes("/pinterest/pins")) {
        return {
          data: [
            {
              id: "pin-1",
              organization_id: "org-1",
              pinterest_account_db_id: "acct-1",
              board_db_id: "brd-1",
              business_id: "biz-1",
              pinterest_pin_id: "pin_remote_1",
              remote_board_id: "pin_brd_1",
              title: "SocionAI Winter Campaign Pin",
              media_source_type: "image_url",
              carousel_items_json: [],
              lifecycle_status: "PUBLISHED",
              is_trial_restricted: true,
              pin_metrics_json: {},
              retry_count: 0,
              created_at: "2026-11-27T00:00:00Z",
              updated_at: "2026-11-27T00:00:00Z",
            },
          ],
        };
      }
      if (path.includes("/pinterest/capabilities")) {
        return {
          data: [
            {
              id: "cap-unsupported",
              capability_key: "engagement.comments_and_messaging",
              display_name: "Read/Reply Comments & Direct Messaging",
              access_type: "WRITE",
              required_scopes: [],
              api_availability: "UNSUPPORTED",
              is_supported: false,
              access_restrictions: "Pinterest API v5 has no organic comment/DM endpoints.",
              app_review_required: false,
              supported_account_types: [],
              implementation_status: "UNSUPPORTED",
            },
          ],
        };
      }
      return { data: [] };
    });

    const el = mountWithQuery(<PinterestPanel />);
    await flushMicrotasks();

    const text = el.textContent ?? "";
    expect(el.querySelector('[data-testid="pinterest-panel"]')).toBeTruthy();
    expect(text).toContain("@socionai_studio");
    expect(text).toContain("Brand Lookbook 2026");
    expect(text).toContain("SocionAI Winter Campaign Pin");
    expect(text).toContain("engagement.comments_and_messaging");
  });

  it("includes Pinterest option and renders Pinterest calendar items", async () => {
    seedSession();
    mockApiRequest.mockResolvedValue({
      data: [
        {
          id: "cal-pin-1",
          platform: "Pinterest",
          provider_key: "pinterest",
          business_id: "biz-1",
          target_label: "image_url",
          title: "Spring Lookbook Pin",
          post_type: "PIN",
          status: "SCHEDULED",
          scheduled_at: "2026-12-01T12:00:00Z",
          created_at: "2026-11-27T00:00:00Z",
        },
      ],
    });

    const el = mountWithQuery(<ContentCalendarPanel />);
    await flushMicrotasks();

    const selectEl = el.querySelector('[data-testid="calendar-provider-filter"]');
    expect(selectEl?.textContent).toContain("Pinterest");
    expect(el.textContent).toContain("Spring Lookbook Pin");
  });
});
