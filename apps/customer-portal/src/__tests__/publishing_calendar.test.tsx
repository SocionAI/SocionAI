import { ConfirmDialog } from "@socion/ui";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ContentCalendarPanel } from "../components/ContentCalendarPanel";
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

describe("Prompt 28 ContentCalendarPanel & ConfirmDialog", () => {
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

  it("renders accessible ConfirmDialog without native browser dialogs", () => {
    const onConfirm = vi.fn();
    const onCancel = vi.fn();
    const el = mount(
      <ConfirmDialog
        open
        title="Cancel Scheduled Post"
        description="Pending targets will stop."
        confirmLabel="Confirm Cancellation"
        destructive
        onConfirm={onConfirm}
        onCancel={onCancel}
      />
    );
    expect(el.querySelector('[data-testid="socion-confirm-dialog"]')).toBeTruthy();
    const confirmBtn = el.querySelector('[data-testid="confirm-dialog-confirm"]') as HTMLButtonElement;
    act(() => {
      confirmBtn.click();
    });
    expect(onConfirm).toHaveBeenCalledTimes(1);
  });

  it("renders Calendar Views, Queue tab, History tab, and opens Composer Modal", async () => {
    useCustomerSessionStore.getState().setSession({
      accessToken: "pub_tok",
      refreshToken: "pub_ref",
      user: {
        id: "u1",
        email: "planner@socionai.example.com",
        full_name: "Maya Patel",
        is_active: true,
        is_verified: true,
        is_platform_admin: false,
      },
      organizations: [
        {
          organization_id: "org-1",
          organization_name: "Monsoon Agency",
          org_type: "AGENCY",
          role: "OWNER",
          status: "ACTIVE",
        },
      ],
      activeOrgId: "org-1",
    });

    mockApiRequest.mockImplementation(async (path: string) => {
      if (path.startsWith("/api/v1/publishing/calendar")) {
        return {
          data: {
            view_mode: "month",
            anchor_date: "2026-11-28",
            timezone: "Asia/Kolkata",
            range_start_utc: "2026-10-26T00:00:00Z",
            range_end_utc: "2026-12-06T23:59:59Z",
            total: 1,
            items: [
              {
                id: "tgt:t1",
                source_origin: "PUBLISHING_SCHEDULER",
                schedule_id: "s1",
                target_id: "t1",
                provider: "facebook",
                entity_type: "SOCIAL_POST",
                business_id: "b1",
                title: "Festival Offer Campaign",
                text_preview: "Special 20% roast savings",
                status: "SCHEDULED",
                destination_label: "Monsoon Page",
                timezone: "Asia/Kolkata",
                scheduled_at: "2026-11-29T09:00:00Z",
                scheduled_local_iso: "2026-11-29T14:30:00+05:30",
                attempt_count: 0,
                max_attempts: 3,
                created_at: "2026-11-28T06:00:00Z",
              },
            ],
            schedules: [],
          },
        };
      }
      if (path.startsWith("/api/v1/publishing/destinations")) {
        return {
          data: [
            {
              provider_key: "facebook",
              external_account_ref_id: "fb-1",
              destination_label: "Monsoon Page",
              connection_status: "ACTIVE",
              is_eligible_to_publish: true,
              granted_scopes: [],
              metadata: {},
            },
          ],
        };
      }
      if (path.startsWith("/api/v1/publishing/queue")) {
        return {
          data: {
            total: 1,
            counts_by_status: { SCHEDULED: 1 },
            targets: [
              {
                id: "t1",
                schedule_id: "s1",
                business_id: "b1",
                provider_key: "facebook",
                external_account_ref_id: "fb-1",
                destination_label: "Monsoon Page",
                platform_variant_payload_json: {},
                media_asset_ids_json: [],
                warning_flags_json: [],
                status: "SCHEDULED",
                timezone: "Asia/Kolkata",
                attempt_count: 0,
                max_attempts: 3,
                ambiguous_provider_state: false,
                created_at: "2026-11-28T06:00:00Z",
                updated_at: "2026-11-28T06:00:00Z",
              },
            ],
          },
        };
      }
      if (path.startsWith("/api/v1/publishing/history")) {
        return {
          data: {
            summary: {
              total_attempts: 2,
              published_count: 2,
              failed_count: 0,
              cancelled_count: 0,
              requires_attention_count: 0,
              failure_rate_percent: 0,
              by_provider: { facebook: { PUBLISHED: 2 } },
              daily_trend: [],
            },
            targets: [],
            recent_attempts: [],
          },
        };
      }
      if (path.startsWith("/api/v1/publishing/notifications")) {
        return { data: { unread_count: 0, items: [] } };
      }
      if (path.startsWith("/api/v1/businesses")) {
        return {
          data: [{ id: "b1", organization_id: "org-1", name: "Monsoon Roasters", timezone: "Asia/Kolkata" }],
        };
      }
      return { data: [] };
    });

    const el = mount(<ContentCalendarPanel />);
    await flushMicrotasks();

    expect(el.textContent).toContain("Festival Offer Campaign");
    expect(el.querySelector('[data-testid="calendar-month-grid"]')).toBeTruthy();

    // Switch to Week view & Day view
    const weekBtn = el.querySelector('[data-testid="cal-view-week"]') as HTMLButtonElement;
    act(() => {
      weekBtn.click();
    });
    await flushMicrotasks();
    expect(el.querySelector('[data-testid="calendar-week-grid"]')).toBeTruthy();

    // Open Composer Modal
    const composeBtn = el.querySelector('[data-testid="open-publishing-composer"]') as HTMLButtonElement;
    act(() => {
      composeBtn.click();
    });
    await flushMicrotasks();
    expect(el.querySelector('[data-testid="publishing-composer-modal"]')).toBeTruthy();

    // Close Composer & inspect Queue and History views
    const closeBtn = el.querySelector('[data-testid="close-composer-modal"]') as HTMLButtonElement;
    act(() => {
      closeBtn.click();
    });
    const queueBtn = el.querySelector('[data-testid="section-tab-queue"]') as HTMLButtonElement;
    act(() => {
      queueBtn.click();
    });
    await flushMicrotasks();
    expect(el.querySelector('[data-testid="publishing-queue-view"]')).toBeTruthy();
    expect(el.textContent).toContain("Monsoon Page");

    const histBtn = el.querySelector('[data-testid="section-tab-history"]') as HTMLButtonElement;
    act(() => {
      histBtn.click();
    });
    await flushMicrotasks();
    expect(el.querySelector('[data-testid="publishing-history-view"]')).toBeTruthy();
  });
});
