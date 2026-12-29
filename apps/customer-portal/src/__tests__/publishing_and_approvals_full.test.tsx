import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ContentReviewDrawer } from "../components/approvals/ContentReviewDrawer";
import { DelegationsView } from "../components/approvals/DelegationsView";
import { WorkflowBuilderView } from "../components/approvals/WorkflowBuilderView";
import { PublishingComposerModal } from "../components/publishing/PublishingComposerModal";
import { PublishingHistoryView } from "../components/publishing/PublishingHistoryView";
import { PublishingNotificationsBar } from "../components/publishing/PublishingNotificationsBar";
import { PublishingQueueView } from "../components/publishing/PublishingQueueView";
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

describe("Web Customer Publishing & Approvals Workspace Subcomponents", () => {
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

  function mount(node: React.ReactElement): HTMLDivElement {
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
  }

  it("PublishingQueueView, PublishingHistoryView, PublishingNotificationsBar & PublishingComposerModal render live states", async () => {
    seedSession();
    const onInspect = vi.fn();

    mockApiRequest.mockImplementation(async (path: string) => {
      if (path.startsWith("/api/v1/publishing/queue")) {
        return {
          success: true,
          data: {
            total: 1,
            counts_by_status: { SCHEDULED: 1 },
            targets: [
              {
                id: "t-1",
                schedule_id: "sched-1",
                business_id: "biz-1",
                provider_key: "linkedin",
                external_account_ref_id: "urn:li:org:1",
                destination_label: "SocionAI Solutions",
                status: "SCHEDULED",
                timezone: "UTC",
                attempt_count: 0,
                max_attempts: 3,
                ambiguous_provider_state: false,
                platform_variant_payload_json: {},
                media_asset_ids_json: [],
                warning_flags_json: [],
                created_at: "2026-11-29T00:00:00Z",
                updated_at: "2026-11-29T00:00:00Z",
              },
            ],
          },
        };
      }
      if (path.startsWith("/api/v1/publishing/history")) {
        return {
          success: true,
          data: {
            summary: {
              total_attempts: 4,
              published_count: 3,
              failed_count: 1,
              cancelled_count: 0,
              requires_attention_count: 0,
              failure_rate_percent: 25,
              by_provider: { linkedin: { published: 3, failed: 1 } },
              daily_trend: [],
            },
            targets: [],
            recent_attempts: [],
          },
        };
      }
      if (path.startsWith("/api/v1/publishing/notifications")) {
        return {
          success: true,
          data: {
            unread_count: 1,
            items: [
              {
                id: "n-1",
                title: "Target Scheduled",
                message: "LinkedIn post queued for UTC delivery",
                severity: "INFO",
                is_read: false,
                created_at: "2026-11-29T00:00:00Z",
              },
            ],
          },
        };
      }
      if (path.startsWith("/api/v1/publishing/destinations")) {
        return {
          success: true,
          data: [
            {
              provider_key: "linkedin",
              external_account_ref_id: "urn:li:org:1",
              destination_label: "SocionAI Company",
              connection_status: "CONNECTED",
              is_eligible_to_publish: true,
              granted_scopes: [],
              metadata: {},
            },
          ],
        };
      }
      return { success: true, data: [] };
    });

    const qEl = mount(<PublishingQueueView onInspectSchedule={onInspect} />);
    await waitForText(qEl, "SocionAI Solutions");
    await flushMicrotasks();
    expect(qEl.textContent).toContain("SCHEDULED");

    const hEl = mount(<PublishingHistoryView />);
    await waitForText(hEl, "25%");
    await flushMicrotasks();
    expect(hEl.textContent).toContain("3");

    const nEl = mount(<PublishingNotificationsBar />);
    await waitForText(nEl, "View Feed (1)");
    await flushMicrotasks();
    expect(nEl.textContent).toContain("Publishing Alerts");

    const mEl = mount(<PublishingComposerModal open={true} onClose={vi.fn()} />);
    await waitForText(mEl, "SocionAI Company");
    await flushMicrotasks();
    expect(mEl.textContent).toContain("SocionAI Company");
  });

  it("WorkflowBuilderView, DelegationsView & ContentReviewDrawer render workflows, templates & versions", async () => {
    seedSession();
    mockApiRequest.mockImplementation(async (path: string) => {
      if (path === "/api/v1/approvals/workflows/templates") {
        return {
          success: true,
          data: [
            {
              template_key: "quick_single_approver",
              name: "Quick Single Approver",
              description: "One manager sign-off",
              category: "ESSENTIAL",
              applicable_content_types: ["*"],
              applicable_platforms: ["*"],
              allow_self_approval: false,
              allow_bulk_approval: true,
              rejection_behavior: "STOP_WORKFLOW",
              revision_behavior: "RESET_ALL_STAGES",
              stages: [],
            },
          ],
        };
      }
      if (path.startsWith("/api/v1/approvals/workflows")) {
        return {
          success: true,
          data: [
            {
              id: "wf-1",
              organization_id: "org-1",
              name: "Enterprise Two-Stage Gate",
              applicable_content_types: ["*"],
              applicable_platforms: ["*"],
              is_active: true,
              is_default: true,
              current_version_number: 1,
              stages: [],
            },
          ],
        };
      }
      if (path.startsWith("/api/v1/approvals/delegations")) {
        return {
          success: true,
          data: [
            {
              id: "del-1",
              delegator_user_id: "u1",
              delegator_name: "Priya Owner",
              delegate_user_id: "u2",
              delegate_name: "Asha Reviewer",
              reason: "Out of office delegate",
              status: "ACTIVE",
              is_active: true,
              starts_at: "2026-11-29T00:00:00Z",
              ends_at: "2026-12-05T00:00:00Z",
            },
          ],
        };
      }
      if (path === "/api/v1/approvals/instances/inst-1") {
        return {
          success: true,
          data: {
            id: "inst-1",
            organization_id: "org-1",
            business_id: "biz-1",
            business_name: "SocionAI HQ",
            location_name: null,
            target_entity_type: "PUBLISHING_SCHEDULE",
            target_entity_id: "sched-1",
            status: "IN_REVIEW",
            current_stage_order: 1,
            total_stages: 2,
            current_version_number: 1,
            submitted_version_number: 1,
            current_content_version_number: 1,
            version_is_current: true,
            publish_gate_allowed: true,
            publish_gate_reason: null,
            snapshot_hash: "abc123",
            content_snapshot_json: {
              title: "Product Release Announcement",
              base_body: "Announcing Enterprise v1.32",
              link_url: null,
              hashtags: [],
              platforms: ["linkedin"],
              media_asset_ids: [],
              targets: [],
            },
            stages: [],
            decisions: [],
            tasks: [],
            versions: [{ version_number: 1, title: "v1", created_at: "2026-11-29T00:00:00Z" }],
            comments: [],
            timeline: [],
          },
        };
      }
      return { success: true, data: [] };
    });

    const wfEl = mount(<WorkflowBuilderView />);
    await waitForText(wfEl, "Enterprise Two-Stage Gate");
    await flushMicrotasks();
    expect(wfEl.textContent).toContain("Quick Single Approver");

    const delEl = mount(<DelegationsView />);
    await waitForText(delEl, "Out of office delegate");
    await flushMicrotasks();
    expect(delEl.textContent).toContain("ACTIVE");

    const drEl = mount(<ContentReviewDrawer instanceId="inst-1" onClose={vi.fn()} />);
    await waitForText(drEl, "Product Release Announcement");
    await flushMicrotasks();
    expect(drEl.textContent).toContain("Announcing Enterprise v1.32");
  });
});
