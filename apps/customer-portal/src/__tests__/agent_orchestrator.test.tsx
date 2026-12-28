import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AgentOrchestratorSection } from "../components/AgentOrchestratorSection";
import { useCustomerSessionStore } from "../store/session";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

vi.mock("@socion/ui", async () => {
  const actual = await vi.importActual<typeof import("@socion/ui")>("@socion/ui");
  return {
    ...actual,
    apiRequest: vi.fn(async (path: string) => {
      if (path.includes("/automations/agent/state")) {
        return {
          success: true,
          data: {
            mode: "approval",
            status: "needs_attention",
            last_run_at: "2026-12-16T05:30:00Z",
            stages: [
              { id: "sync", label: "Sync", status: "completed", timestamp: "05:30 AM" },
              { id: "research", label: "Research", status: "completed", timestamp: "05:30 AM" },
              { id: "plan", label: "Plan", status: "completed", timestamp: "05:30 AM" },
              { id: "create", label: "Create", status: "completed", timestamp: "05:30 AM" },
              { id: "validate", label: "Validate", status: "completed", timestamp: "05:30 AM" },
              { id: "approve", label: "Approve", status: "in_progress" },
              { id: "schedule", label: "Schedule", status: "not_run" },
              { id: "monitor", label: "Monitor", status: "completed", timestamp: "05:30 AM" },
              { id: "learn", label: "Learn", status: "not_run" },
            ],
            attention_items: [
              {
                id: "att-approvals",
                category: "approval",
                severity: "high",
                title: "Content approval required",
                summary: "2 workflow item(s) waiting for human sign-off.",
                action_label: "Review approvals",
                target_tab: "approvals",
                reason: "Organization policy is in Approval mode.",
              },
            ],
          },
        };
      }
      return { success: true, data: {} };
    }),
  };
});

describe("AgentOrchestratorSection", () => {
  let root: Root | null = null;
  let container: HTMLDivElement | null = null;

  beforeEach(() => {
    useCustomerSessionStore.setState({
      accessToken: "token",
      activeOrgId: "org-1",
      user: {
        id: "u-1",
        email: "owner@example.com",
        full_name: "Owner",
        is_active: true,
        is_verified: true,
        is_platform_admin: false,
      },
      organizations: [],
      hydrated: true,
    });
  });

  afterEach(() => {
    if (root) {
      act(() => root?.unmount());
      root = null;
    }
    if (container) {
      container.remove();
      container = null;
    }
  });

  it("renders 9-stage rail, mode controls, attention triage, and why-action drawer", async () => {
    const onNavigate = vi.fn();
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    container = document.createElement("div");
    document.body.appendChild(container);
    const el = container;

    await act(async () => {
      root = createRoot(el);
      root.render(
        <QueryClientProvider client={qc}>
          <AgentOrchestratorSection onNavigate={onNavigate} />
        </QueryClientProvider>
      );
    });
    await act(async () => {
      await new Promise((r) => setTimeout(r, 20));
    });

    expect(el.querySelector('[data-testid="agent-mode-select"]')).not.toBeNull();
    expect(el.querySelector('[data-testid="agent-status-pill"]')?.textContent).toContain("Waiting for approval");
    for (const id of ["sync", "research", "plan", "create", "validate", "approve", "schedule", "monitor", "learn"]) {
      expect(el.querySelector(`[data-testid="agent-stage-${id}"]`)).not.toBeNull();
    }
    expect(el.querySelector('[data-testid="attention-item-att-approvals"]')).not.toBeNull();

    const whyBtn = el.querySelector('button[aria-label="Why this action: Content approval required"]');
    act(() => {
      whyBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    expect(el.querySelector('[data-testid="why-action-drawer"]')?.textContent).toContain("Organization policy is in Approval mode.");
  });
});
