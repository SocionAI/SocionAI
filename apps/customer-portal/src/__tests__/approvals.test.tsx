import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApprovalsPanel } from "../components/approvals/ApprovalsPanel";
import { ContentReviewDrawer } from "../components/approvals/ContentReviewDrawer";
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

describe("Prompt 29 Content Approval Workflows & Collaboration UI", () => {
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

  function seedSession(): void {
    useCustomerSessionStore.setState({
      accessToken: "tok-test",
      activeOrgId: "org-1",
      hydrated: true,
      user: {
        id: "user-reviewer",
        email: "reviewer@socionai.example.com",
        full_name: "Lead Reviewer",
        is_active: true,
        is_verified: true,
        is_platform_admin: false,
      },
      organizations: [
        {
          organization_id: "org-1",
          organization_name: "SocionAI Corp",
          org_type: "SAAS",
          role: "ADMIN",
          status: "ACTIVE",
        },
      ],
    });
  }

  it("renders approval inbox, all 8 categories, and guarded bulk partial failure feedback", async () => {
    seedSession();
    mockApiRequest.mockImplementation(async (path: string, opts?: { method?: string }) => {
      if (path.startsWith("/api/v1/approvals/metrics")) {
        return {
          success: true,
          data: {
            total_instances: 4,
            pending_count: 2,
            in_review_count: 1,
            revision_requested_count: 1,
            approved_count: 1,
            rejected_count: 0,
            withdrawn_count: 0,
            overdue_tasks_count: 1,
            average_turnaround_hours: 3.5,
            approval_rate_percent: 100,
            rejection_rate_percent: 0,
            revision_rate_percent: 25,
            bottleneck_stages: [{ stage_name: "Legal Review", pending_tasks: 2 }],
          },
        };
      }
      if (path.startsWith("/api/v1/businesses")) {
        return { success: true, data: [{ id: "biz-1", name: "SocionAI Studio" }] };
      }
      if (path.startsWith("/api/v1/approvals/tasks/bulk") && opts?.method === "POST") {
        return {
          success: true,
          data: {
            total_requested: 2,
            succeeded_count: 1,
            failed_count: 1,
            results: [
              { task_id: "task-1111", success: true, status: "APPROVED" },
              {
                task_id: "task-2222",
                success: false,
                error_code: "MANDATORY_FINAL_REQUIRES_INDIVIDUAL_REVIEW",
                error_message: "Mandatory final approver stages cannot be bulk-approved.",
              },
            ],
          },
        };
      }
      if (path.startsWith("/api/v1/approvals/tasks")) {
        return {
          success: true,
          data: [
            {
              id: "task-1111",
              organization_id: "org-1",
              business_id: "biz-1",
              business_name: "SocionAI Studio",
              instance_id: "inst-1111",
              stage_order: 1,
              stage_key: "marketing",
              stage_name: "Marketing Review",
              assignment_type: "USER",
              is_optional_reviewer: false,
              is_mandatory_final: false,
              status: "PENDING",
              is_overdue: false,
              content_version_number: 1,
              content_title: "Spring Product Launch",
              content_type: "SOCIAL_POST",
              target_platforms: ["linkedin", "instagram"],
              creator_name: "Alice Creator",
              approval_status: "PENDING_APPROVAL",
              priority: "HIGH",
              created_at: new Date().toISOString(),
            },
            {
              id: "task-2222",
              organization_id: "org-1",
              business_id: "biz-1",
              business_name: "SocionAI Studio",
              instance_id: "inst-2222",
              stage_order: 2,
              stage_key: "final",
              stage_name: "Owner Final",
              assignment_type: "USER",
              is_optional_reviewer: false,
              is_mandatory_final: true,
              status: "PENDING",
              is_overdue: true,
              content_version_number: 2,
              content_title: "Pricing Campaign",
              content_type: "SOCIAL_POST",
              target_platforms: ["facebook"],
              creator_name: "Alice Creator",
              approval_status: "PENDING_APPROVAL",
              priority: "URGENT",
              created_at: new Date().toISOString(),
            },
          ],
        };
      }
      return { success: true, data: [] };
    });

    const el = mount(<ApprovalsPanel />);
    await flushMicrotasks();

    expect(el.textContent).toContain("Spring Product Launch");
    expect(el.textContent).toContain("Pricing Campaign");
    expect(el.querySelector('[data-testid="task-category-delegated"]')).toBeTruthy();
    expect(el.querySelector('[data-testid="task-category-revision_requests"]')).toBeTruthy();

    const checkboxes = el.querySelectorAll('input[type="checkbox"]');
    expect(checkboxes.length).toBe(2);
    act(() => {
      (checkboxes[0] as HTMLInputElement).click();
      (checkboxes[1] as HTMLInputElement).click();
    });
    await flushMicrotasks();

    const bulkApproveBtn = el.querySelector('[data-testid="bulk-approve-btn"]') as HTMLButtonElement;
    expect(bulkApproveBtn).toBeTruthy();
    act(() => {
      bulkApproveBtn.click();
    });
    await flushMicrotasks();

    const summary = el.querySelector('[data-testid="bulk-action-result-banner"]');
    expect(summary?.textContent).toContain("1 succeeded, 1 failed out of 2");
    expect(summary?.textContent).toContain("MANDATORY_FINAL_REQUIRES_INDIVIDUAL_REVIEW");
  });

  it("renders ContentReviewDrawer with versions diff, comments/mentions, and stale-version guard", async () => {
    seedSession();
    mockApiRequest.mockImplementation(async (path: string) => {
      if (path === "/api/v1/approvals/instances/inst-99") {
        return {
          success: true,
          data: {
            id: "inst-99",
            organization_id: "org-1",
            business_id: "biz-1",
            business_name: "SocionAI Studio",
            workflow_id: "wf-1",
            workflow_name: "Sequential Two-Step",
            workflow_version_id: "wfv-1",
            workflow_version_number: 1,
            target_type: "CONTENT_SCHEDULE",
            submitted_version_number: 1,
            current_content_version_number: 2,
            version_is_current: false,
            content_snapshot_hash: "deadbeef1234",
            content_snapshot_json: {
              title: "AI Automation Summit",
              base_body: "Join our webinar on omnichannel governance.",
              hashtags: ["AI", "Marketing"],
              platforms: ["linkedin"],
              targets: [{ provider_key: "linkedin", destination_label: "SocionAI Page" }],
            },
            status: "REVISION_REQUESTED",
            current_stage_order: 1,
            total_stages: 2,
            priority: "HIGH",
            submitted_at: new Date().toISOString(),
            is_overdue: false,
            last_activity_at: new Date().toISOString(),
            invalidated_reason: "Edited after submission",
            created_at: new Date().toISOString(),
            tasks: [],
            decisions: [],
            comments: [
              {
                id: "cmt-1",
                organization_id: "org-1",
                business_id: "biz-1",
                author_user_id: "user-reviewer",
                author_name: "Lead Reviewer",
                comment_type: "REVISION",
                body: "Clarify ROI benchmark figure.",
                mentions_json: [],
                is_resolved: false,
                edit_history_json: [],
                is_deleted: false,
                created_at: new Date().toISOString(),
                updated_at: new Date().toISOString(),
              },
            ],
            versions: [
              {
                version_number: 2,
                edit_action: "MANUAL_EDIT",
                title: "AI Automation Summit (Revised)",
                body_text: "Updated ROI metrics added.",
                hashtags: ["AI"],
                media_asset_ids: [],
                targets_snapshot: [],
                snapshot_hash: "cafe5678",
                created_at: new Date().toISOString(),
              },
              {
                version_number: 1,
                edit_action: "CREATED",
                title: "AI Automation Summit",
                body_text: "Join our webinar on omnichannel governance.",
                hashtags: ["AI"],
                media_asset_ids: [],
                targets_snapshot: [],
                snapshot_hash: "deadbeef1234",
                created_at: new Date().toISOString(),
              },
            ],
            timeline: [
              {
                event_id: "ev-1",
                event_type: "REVISION_REQUESTED",
                title: "Revision Requested",
                description: "Clarify ROI figure",
                timestamp: new Date().toISOString(),
                metadata: {},
              },
            ],
            publish_gate_allowed: false,
            publish_gate_reason: "Content changed since submission; resubmission required.",
          },
        };
      }
      if (path.startsWith("/api/v1/approvals/mentions/candidates")) {
        return {
          success: true,
          data: [
            {
              user_id: "user-2",
              email: "editor@socionai.example.com",
              full_name: "Alice Editor",
              role: "MEMBER",
            },
          ],
        };
      }
      if (path.includes("/versions/compare")) {
        return {
          success: true,
          data: {
            from_version: 1,
            to_version: 2,
            has_changes: true,
            fields: [
              {
                field: "body_text",
                from_value: "Join our webinar",
                to_value: "Updated ROI metrics added.",
                changed: true,
                unified_diff: ["-Join our webinar", "+Updated ROI metrics added."],
              },
            ],
          },
        };
      }
      return { success: true, data: {} };
    });

    const el = mount(<ContentReviewDrawer instanceId="inst-99" onClose={() => undefined} />);
    await flushMicrotasks();

    expect(el.querySelector('[data-testid="stale-version-warning"]')).toBeTruthy();
    expect(el.querySelector('[data-testid="publish-gate-blocked-banner"]')?.textContent).toContain(
      "resubmission required"
    );
    expect(el.querySelector('[data-testid="review-resubmit-btn"]')).toBeTruthy();

    const verTab = el.querySelector('[data-testid="review-tab-versions"]') as HTMLButtonElement;
    act(() => {
      verTab.click();
    });
    await flushMicrotasks();
    expect(el.textContent).toContain("+Updated ROI metrics added.");

    const cmtTab = el.querySelector('[data-testid="review-tab-comments"]') as HTMLButtonElement;
    act(() => {
      cmtTab.click();
    });
    await flushMicrotasks();
    expect(el.textContent).toContain("Clarify ROI benchmark figure.");
    expect(el.textContent).toContain("@Alice Editor");
  });
});
