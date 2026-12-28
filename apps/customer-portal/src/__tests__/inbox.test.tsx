import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { UnifiedInboxPanel } from "../components/inbox/UnifiedInboxPanel";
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

describe("Prompt 30 Unified Social Inbox & Customer Engagement UI", () => {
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
      accessToken: "tok-inbox",
      activeOrgId: "org-1",
      hydrated: true,
      user: {
        id: "user-agent",
        email: "agent@damcogroup.example.com",
        full_name: "Support Agent",
        is_active: true,
        is_verified: true,
        is_platform_admin: false,
      },
      organizations: [
        {
          organization_id: "org-1",
          organization_name: "DAMCO Corp",
          org_type: "SAAS",
          role: "ADMIN",
          status: "ACTIVE",
        },
      ],
    });
  }

  it("renders 3-panel inbox, isolates internal notes, inserts AI draft without auto-send, and shows reviews analytics", async () => {
    seedSession();
    const convId = "conv-1";
    const draftId = "draft-1";

    mockApiRequest.mockImplementation(async (path: string, opts?: { method?: string }) => {
      if (path.startsWith("/api/v1/inbox/capabilities")) {
        return {
          success: true,
          data: [
            {
              platform: "google_business_profile",
              display_name: "Google Business Profile",
              supported_interaction_types: ["REVIEW"],
              supports_direct_messages: false,
              supports_comments: false,
              supports_comment_reply: false,
              supports_comment_hide: false,
              supports_comment_delete: false,
              supports_reviews: true,
              supports_review_reply: true,
              supports_review_delete: false,
              supports_attachments: false,
              supports_manual_engagement: false,
              app_review_required: true,
              unsupported_reasons: [
                "Google Business Profile API does not allow deleting customer reviews.",
              ],
              connected_accounts_count: 1,
              missing_scopes: [],
            },
            {
              platform: "pinterest",
              display_name: "Pinterest",
              supported_interaction_types: [],
              supports_direct_messages: false,
              supports_comments: false,
              supports_comment_reply: false,
              supports_comment_hide: false,
              supports_comment_delete: false,
              supports_reviews: false,
              supports_review_reply: false,
              supports_review_delete: false,
              supports_attachments: false,
              supports_manual_engagement: false,
              app_review_required: true,
              unsupported_reasons: ["Pinterest API v5 excludes organic comment/DM inbox endpoints."],
              connected_accounts_count: 0,
              missing_scopes: [],
            },
          ],
        };
      }
      if (path.startsWith("/api/v1/businesses")) return { success: true, data: [] };
      if (path.includes("/members")) {
        return {
          success: true,
          data: [
            {
              id: "mem-1",
              organization_id: "org-1",
              user_id: "user-agent",
              user_full_name: "Support Agent",
              user_email: "agent@damcogroup.example.com",
              role: "ADMIN",
              status: "ACTIVE",
            },
          ],
        };
      }
      if (path.includes("/teams")) return { success: true, data: [] };
      if (path.startsWith("/api/v1/inbox/labels")) return { success: true, data: [] };
      if (path.startsWith("/api/v1/inbox/saved-views")) return { success: true, data: [] };
      if (path.startsWith("/api/v1/inbox/saved-replies")) return { success: true, data: [] };
      if (path.startsWith("/api/v1/inbox/contacts")) return { success: true, data: [] };

      if (path.startsWith("/api/v1/inbox/conversations?")) {
        return {
          success: true,
          data: {
            total: 1,
            unread_total: 1,
            items: [
              {
                id: convId,
                organization_id: "org-1",
                platform: "google_business_profile",
                interaction_type: "REVIEW",
                external_conversation_id: "rev-ext-1",
                status: "NEW",
                priority: "HIGH",
                sentiment: "POSITIVE",
                intent: "REVIEW",
                is_potential_lead: false,
                lead_status: "NONE",
                unread_count: 1,
                item_count: 1,
                last_activity_at: new Date().toISOString(),
                sla_status: "ON_TRACK",
                star_rating: 5,
                has_owner_reply: false,
                sync_status: "SYNCED",
                requires_reply_approval: false,
                last_message_preview: "Fast service and helpful team!",
                subject_title: "5★ Review — Austin Branch",
                primary_contact: {
                  id: "ct-1",
                  organization_id: "org-1",
                  platform: "google_business_profile",
                  external_user_id: "cust-1",
                  display_name: "Jordan Avery",
                  lead_status: "NONE",
                  lead_score: 0,
                  is_vip: false,
                  interaction_count: 1,
                },
                labels: [],
              },
            ],
          },
        };
      }

      if (path.startsWith(`/api/v1/inbox/conversations/${convId}?`)) {
        return {
          success: true,
          data: {
            id: convId,
            organization_id: "org-1",
            platform: "google_business_profile",
            interaction_type: "REVIEW",
            external_conversation_id: "rev-ext-1",
            status: "OPEN",
            priority: "HIGH",
            sentiment: "POSITIVE",
            intent: "REVIEW",
            is_potential_lead: false,
            lead_status: "NONE",
            unread_count: 0,
            item_count: 1,
            last_activity_at: new Date().toISOString(),
            sla_status: "ON_TRACK",
            star_rating: 5,
            has_owner_reply: false,
            sync_status: "SYNCED",
            requires_reply_approval: false,
            subject_title: "5★ Review — Austin Branch",
            primary_contact: {
              id: "ct-1",
              organization_id: "org-1",
              platform: "google_business_profile",
              external_user_id: "cust-1",
              display_name: "Jordan Avery",
              lead_status: "NONE",
              lead_score: 0,
              is_vip: false,
              interaction_count: 1,
            },
            labels: [],
            items: [
              {
                id: "item-1",
                organization_id: "org-1",
                conversation_id: convId,
                platform: "google_business_profile",
                external_interaction_id: "gbp_rev_1",
                direction: "INBOUND",
                item_type: "REVIEW",
                body_text: "Fast service and helpful team!",
                attachments_json: [],
                occurred_at: new Date().toISOString(),
                delivery_status: "RECEIVED",
                is_hidden: false,
                sync_status: "SYNCED",
              },
            ],
            internal_notes: [
              {
                id: "note-1",
                organization_id: "org-1",
                conversation_id: convId,
                author_name: "Lead Manager",
                body: "Verify branch recognition @Support",
                mentioned_user_ids_json: [],
                is_internal: true,
                created_at: new Date().toISOString(),
              },
            ],
            assignment_history: [],
            ai_drafts: [
              {
                id: draftId,
                conversation_id: convId,
                assist_action: "REPLY_DRAFT",
                tone: "PROFESSIONAL",
                draft_text: "Thank you Jordan! Our Austin team appreciates the 5-star review.",
                prompt_tokens: 45,
                completion_tokens: 18,
                status: "DRAFT_READY",
                created_at: new Date().toISOString(),
              },
            ],
            provider_metadata_json: {},
          },
        };
      }

      if (path.startsWith("/api/v1/inbox/reputation/analytics")) {
        return {
          success: true,
          data: {
            total_reviews: 4,
            average_rating: 4.5,
            replied_count: 3,
            pending_reply_count: 1,
            response_rate_percent: 75.0,
            rating_distribution: { "5": 3, "4": 0, "3": 1, "2": 0, "1": 0 },
            by_location: [],
          },
        };
      }

      if (opts?.method === "POST") {
        return { success: true, data: {} };
      }
      return { success: true, data: [] };
    });

    const el = mount(<UnifiedInboxPanel />);
    await flushMicrotasks();

    expect(el.textContent).toContain("Unified Social Inbox");
    expect(el.textContent).toContain("Jordan Avery");

    // Click conversation
    const convBtn = el.querySelector(`[data-testid="inbox-conv-row-${convId}"]`) as HTMLButtonElement;
    expect(convBtn).toBeTruthy();
    await act(async () => {
      convBtn.click();
    });
    await flushMicrotasks();

    expect(el.textContent).toContain("Fast service and helpful team!");
    expect(el.textContent).toContain("Internal Note — Never Sent to Customer");
    expect(el.textContent).toContain("Google Business Profile API does not allow deleting customer reviews.");

    // Insert AI Draft into reply composer WITHOUT auto-sending
    const insertBtn = el.querySelector(
      `[data-testid="inbox-insert-draft-${draftId}"]`
    ) as HTMLButtonElement;
    expect(insertBtn).toBeTruthy();
    await act(async () => {
      insertBtn.click();
    });
    const textarea = el.querySelector('[data-testid="inbox-reply-textarea"]') as HTMLTextAreaElement;
    expect(textarea.value).toContain("Thank you Jordan!");
    // Confirm reply POST was NOT automatically invoked on insert
    expect(
      mockApiRequest.mock.calls.some(([p]) => String(p).endsWith("/reply"))
    ).toBe(false);

    // Switch to Reputation View
    const repBtn = el.querySelector('[data-testid="inbox-subview-reputation"]') as HTMLButtonElement;
    await act(async () => {
      repBtn.click();
    });
    await flushMicrotasks();
    expect(el.textContent).toContain("Average Rating");
    expect(el.textContent).toContain("4.5");
  });
});
