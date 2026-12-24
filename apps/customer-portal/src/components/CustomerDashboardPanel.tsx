"use client";

import type { CustomerDashboardSummaryDTO } from "@damco/ts-types";
import { PulseCard, StatusBadge, apiRequest } from "@damco/ui";
import { useQuery } from "@tanstack/react-query";
import React from "react";
import { AgentOrchestratorSection } from "@/components/AgentOrchestratorSection";
import { useCustomerSessionStore } from "@/store/session";

export interface CustomerDashboardPanelProps {
  onNavigate: (tab: string) => void;
}

export function CustomerDashboardPanel({
  onNavigate,
}: CustomerDashboardPanelProps): React.ReactElement {
  const accessToken = useCustomerSessionStore((s) => s.accessToken);
  const user = useCustomerSessionStore((s) => s.user);
  const activeOrgId = useCustomerSessionStore((s) => s.activeOrgId);

  const dashboardQuery = useQuery({
    queryKey: ["customer-dashboard-summary", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<CustomerDashboardSummaryDTO>("/api/v1/platform/dashboard/customer", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const data = dashboardQuery.data;

  return (
    <div className="space-y-6" data-testid="customer-dashboard-panel">
      <AgentOrchestratorSection onNavigate={onNavigate} />
      <PulseCard
        variant="hero"
        eyebrow="COMMAND CENTER OVERVIEW"
        title={data ? `${data.organization.name} — Growth Dashboard` : "Customer Growth Dashboard"}
        hint={{
          what: "Tenant-scoped summary of connected channels, scheduled posts, campaign performance, pending approvals, and AI quota usage.",
          when: "Updates automatically after publishing, approvals, channel syncs, or AI generation runs.",
          why: "Helps marketing teams prioritize daily content approvals, channel health, and monthly plan quota.",
          formula: "Quota Utilization % = (Used Monthly Units / Plan Monthly Limit) * 100",
        }}
        actions={
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              data-testid="dash-quick-post-btn"
              onClick={() => onNavigate("calendar")}
              className="rounded-[6px] bg-[#E32200] px-3 py-1.5 text-xs font-bold uppercase tracking-wider text-white hover:bg-[#94122C]"
            >
              Schedule Post
            </button>
            <button
              type="button"
              data-testid="dash-quick-ai-btn"
              onClick={() => onNavigate("ai_studio")}
              className="rounded-[6px] bg-[#100D08] px-3 py-1.5 text-xs font-bold uppercase tracking-wider text-white hover:bg-[#E32200] dark:bg-white dark:text-[#100D08]"
            >
              AI Studio
            </button>
            <button
              type="button"
              data-testid="dash-quick-connect-btn"
              onClick={() => onNavigate("integrations")}
              className="rounded-[6px] border border-[#100D08]/20 bg-[#FBEEDB] px-3 py-1.5 text-xs font-bold uppercase tracking-wider text-[#100D08] hover:border-[#E32200] dark:border-white/20 dark:bg-[#26201A] dark:text-white"
            >
              Connect Social Account
            </button>
          </div>
        }
      >
        {dashboardQuery.isLoading ? (
          <p className="text-sm opacity-75">Loading operational dashboard metrics...</p>
        ) : data ? (
          <div className="space-y-6">
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <button
                type="button"
                onClick={() => onNavigate("integrations")}
                className="rounded-[8px] border border-[#E5DDD5] bg-[#FAF8F5] p-4 text-left hover:border-[#E32200] dark:border-[#3A322C] dark:bg-[#1E1813]"
              >
                <p className="text-xs font-bold uppercase tracking-wider opacity-70">
                  Connected Accounts
                </p>
                <p className="mt-1 text-2xl font-bold" data-testid="dash-kpi-connected">
                  {data.connections_summary.connected_accounts_count}
                </p>
                <p className="mt-1 text-xs opacity-75">
                  {data.connections_summary.healthy_connections_count} healthy ·{" "}
                  {data.connections_summary.attention_required_count} need attention
                </p>
              </button>

              <button
                type="button"
                onClick={() => onNavigate("calendar")}
                className="rounded-[8px] border border-[#E5DDD5] bg-[#FAF8F5] p-4 text-left hover:border-[#E32200] dark:border-[#3A322C] dark:bg-[#1E1813]"
              >
                <p className="text-xs font-bold uppercase tracking-wider opacity-70">
                  Publishing Pipeline
                </p>
                <p className="mt-1 text-2xl font-bold" data-testid="dash-kpi-scheduled">
                  {data.publishing.scheduled_count}
                </p>
                <p className="mt-1 text-xs opacity-75">
                  {data.publishing.published_count} published · {data.publishing.failed_count} failed
                </p>
              </button>

              <button
                type="button"
                onClick={() => onNavigate("approvals")}
                className="rounded-[8px] border border-[#E5DDD5] bg-[#FAF8F5] p-4 text-left hover:border-[#E32200] dark:border-[#3A322C] dark:bg-[#1E1813]"
              >
                <p className="text-xs font-bold uppercase tracking-wider opacity-70">
                  Approvals Queue
                </p>
                <p className="mt-1 text-2xl font-bold" data-testid="dash-kpi-approvals">
                  {data.approvals.my_pending_tasks}
                </p>
                <p className="mt-1 text-xs opacity-75">
                  {data.approvals.org_in_review} org workflows in review
                </p>
              </button>

              <button
                type="button"
                onClick={() => onNavigate("inbox")}
                className="rounded-[8px] border border-[#E5DDD5] bg-[#FAF8F5] p-4 text-left hover:border-[#E32200] dark:border-[#3A322C] dark:bg-[#1E1813]"
              >
                <p className="text-xs font-bold uppercase tracking-wider opacity-70">
                  Unified Inbox
                </p>
                <p className="mt-1 text-2xl font-bold" data-testid="dash-kpi-inbox">
                  {data.inbox.open_conversations}
                </p>
                <p className="mt-1 text-xs opacity-75">
                  {data.inbox.unread_messages} unread · {data.inbox.sla_breached} SLA breached
                </p>
              </button>
            </div>

            <div className="grid gap-4 lg:grid-cols-2">
              <div className="rounded-[8px] border border-[#E5DDD5] p-4 dark:border-[#3A322C]">
                <div className="mb-3 flex items-center justify-between">
                  <h3 className="text-sm font-bold uppercase tracking-wider">
                    Upcoming & Pending Scheduled Posts
                  </h3>
                  <button
                    type="button"
                    onClick={() => onNavigate("calendar")}
                    className="text-xs font-bold text-[#E32200] hover:underline"
                  >
                    Open Calendar
                  </button>
                </div>
                {data.publishing.upcoming_schedules.length === 0 ? (
                  <p className="text-xs opacity-70">No scheduled posts queued right now.</p>
                ) : (
                  <div className="space-y-2">
                    {data.publishing.upcoming_schedules.map((s) => (
                      <div
                        key={s.id}
                        className="flex items-center justify-between rounded bg-[#FAF8F5] px-3 py-2 text-xs dark:bg-[#1E1813]"
                      >
                        <div>
                          <p className="font-bold">{s.title}</p>
                          <p className="opacity-70">{s.scheduled_at_utc || "Draft"} ({s.timezone_name})</p>
                        </div>
                        <StatusBadge status={s.status} />
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="rounded-[8px] border border-[#E5DDD5] p-4 dark:border-[#3A322C]">
                <div className="mb-3 flex items-center justify-between">
                  <h3 className="text-sm font-bold uppercase tracking-wider">
                    Priority Inbox & Reputation Alerts
                  </h3>
                  <button
                    type="button"
                    onClick={() => onNavigate("inbox")}
                    className="text-xs font-bold text-[#E32200] hover:underline"
                  >
                    Open Inbox
                  </button>
                </div>
                {data.inbox.urgent_items.length === 0 ? (
                  <p className="text-xs opacity-70">Inbox triage clear — zero open threads.</p>
                ) : (
                  <div className="space-y-2">
                    {data.inbox.urgent_items.map((item) => (
                      <div
                        key={item.id}
                        className="flex items-center justify-between rounded bg-[#FAF8F5] px-3 py-2 text-xs dark:bg-[#1E1813]"
                      >
                        <div>
                          <p className="font-bold">{item.subject}</p>
                          <p className="opacity-70">
                            {item.platform} · {item.interaction_type} · {item.unread_count} unread
                          </p>
                        </div>
                        <StatusBadge status={item.sla_breached ? "OVERDUE" : item.priority} />
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>

            <div className="grid gap-4 md:grid-cols-3">
              <div className="rounded-[8px] border border-[#E5DDD5] p-4 dark:border-[#3A322C]">
                <p className="text-xs font-bold uppercase tracking-wider opacity-70">
                  Businesses Managed
                </p>
                <p className="mt-1 text-xl font-bold">{data.businesses_count}</p>
                <button
                  type="button"
                  onClick={() => onNavigate("businesses")}
                  className="mt-2 text-xs font-bold text-[#E32200] hover:underline"
                >
                  Manage Profiles & Branches →
                </button>
              </div>
              <div className="rounded-[8px] border border-[#E5DDD5] p-4 dark:border-[#3A322C]">
                <p className="text-xs font-bold uppercase tracking-wider opacity-70">
                  AI Studio (30d Usage)
                </p>
                <p className="mt-1 text-xl font-bold">
                  {data.ai_usage.total_tokens.toLocaleString()} tokens
                </p>
                <p className="text-xs opacity-70">
                  {data.ai_usage.total_requests} generations · {data.ai_usage.total_images} images
                </p>
              </div>
              <div className="rounded-[8px] border border-[#E5DDD5] p-4 dark:border-[#3A322C]">
                <p className="text-xs font-bold uppercase tracking-wider opacity-70">
                  Subscription & Entitlements
                </p>
                <div className="mt-1 flex items-center gap-2">
                  <span className="text-base font-bold">
                    {data.subscription.plan_name || "No Active Plan"}
                  </span>
                  <StatusBadge status={data.subscription.status} />
                </div>
                <button
                  type="button"
                  onClick={() => onNavigate("billing")}
                  className="mt-2 text-xs font-bold text-[#E32200] hover:underline"
                >
                  Manage Plan & Quotas →
                </button>
              </div>
            </div>
          </div>
        ) : (
          <p className="text-sm text-[#E32200]">Unable to load dashboard summary.</p>
        )}
      </PulseCard>
    </div>
  );
}
