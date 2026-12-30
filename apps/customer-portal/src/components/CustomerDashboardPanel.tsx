"use client";

import type { CustomerDashboardSummaryDTO } from "@socion/ts-types";
import {
  ErrorState,
  IconTile,
  PulseCard,
  SkeletonLoader,
  StatusBadge,
  apiRequest,
} from "@socion/ui";
import { useQuery } from "@tanstack/react-query";
import {
  CalendarDays,
  CalendarPlus,
  CheckCircle2,
  Inbox,
  LayoutDashboard,
  Link2,
  RefreshCw,
  Sparkles,
} from "lucide-react";
import React from "react";
import { AgentOrchestratorSection } from "@/components/AgentOrchestratorSection";
import { useCustomerSessionStore } from "@/store/session";

export interface CustomerDashboardPanelProps {
  onNavigate: (tab: string) => void;
}

function formatLocalTimestamp(isoString: string | null | undefined): string {
  if (!isoString) {
    return "Draft";
  }
  const parsed = new Date(isoString);
  if (Number.isNaN(parsed.getTime())) {
    return isoString;
  }
  return new Intl.DateTimeFormat(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
    timeZoneName: "short",
  }).format(parsed);
}

export function CustomerDashboardPanel({
  onNavigate,
}: CustomerDashboardPanelProps): React.ReactElement {
  const accessToken = useCustomerSessionStore((s) => s.accessToken);
  const user = useCustomerSessionStore((s) => s.user);
  const activeOrgId = useCustomerSessionStore((s) => s.activeOrgId);
  const organizations = useCustomerSessionStore((s) => s.organizations);

  const activeOrg = organizations.find((o) => o.organization_id === activeOrgId) ?? organizations[0];
  const role = activeOrg?.role ?? "VIEWER";
  const isViewer = role === "VIEWER";
  const canManageIntegrations = role === "OWNER" || role === "ADMIN";
  const canViewBilling = role !== "COLLABORATOR";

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

  const handleRefresh = (): void => {
    if (dashboardQuery.isFetching) {
      return;
    }
    void dashboardQuery.refetch();
  };

  const liveAnnouncement = dashboardQuery.isFetching
    ? "Refreshing dashboard metrics..."
    : dashboardQuery.isError
      ? "Unable to load dashboard summary. Please retry."
      : data?.organization?.name
        ? `${data.organization.name} dashboard loaded.`
        : "";

  return (
    <div className="socion-hero-enter space-y-6" data-testid="customer-dashboard-panel">
      <div role="status" aria-live="polite" className="sr-only">
        {liveAnnouncement}
      </div>
      <AgentOrchestratorSection onNavigate={onNavigate} canControl={!isViewer} />
      <PulseCard
        variant="hero"
        icon={
          <LayoutDashboard
            className="h-5 w-5 text-[var(--brand-primary)] dark:text-[#2DD4BF]"
            aria-hidden="true"
          />
        }
        eyebrow="COMMAND CENTER OVERVIEW"
        title={
          data?.organization?.name
            ? `${data.organization.name} — Growth Dashboard`
            : "Customer Growth Dashboard"
        }
        hint={{
          what: "Tenant-scoped summary of connected channels, scheduled posts, campaign performance, pending approvals, and AI quota usage.",
          when: "Updates automatically after publishing, approvals, channel syncs, or AI generation runs.",
          why: "Helps marketing teams prioritize daily content approvals, channel health, and monthly plan quota.",
          formula: "Quota Utilization % = (Used Monthly Units / Plan Monthly Limit) * 100",
        }}
        actions={
          <div className="flex flex-wrap gap-2">
            {!isViewer ? (
              <>
                <button
                  type="button"
                  data-testid="dash-quick-post-btn"
                  onClick={() => onNavigate("calendar")}
                  className="inline-flex min-h-11 items-center rounded-[6px] bg-[var(--brand-primary)] px-3.5 py-2 text-xs font-bold uppercase tracking-wider text-white transition-colors hover:bg-[#134E4A] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:focus-visible:outline-[#2DD4BF]"
                >
                  <CalendarPlus className="mr-1.5 h-4 w-4" aria-hidden="true" />
                  Schedule Post
                </button>
                <button
                  type="button"
                  data-testid="dash-quick-ai-btn"
                  onClick={() => onNavigate("ai_studio")}
                  className="inline-flex min-h-11 items-center rounded-[6px] bg-[var(--brand-ink)] px-3.5 py-2 text-xs font-bold uppercase tracking-wider text-white transition-colors hover:bg-[var(--brand-primary)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)] dark:hover:bg-[#2DD4BF] dark:focus-visible:outline-[#2DD4BF]"
                >
                  <Sparkles className="mr-1.5 h-4 w-4" aria-hidden="true" />
                  AI Studio
                </button>
              </>
            ) : null}
            {canManageIntegrations ? (
              <button
                type="button"
                data-testid="dash-quick-connect-btn"
                onClick={() => onNavigate("integrations")}
                className="inline-flex min-h-11 items-center rounded-[6px] border border-[#CBD5E1] bg-[#F0FDFA] px-3.5 py-2 text-xs font-bold uppercase tracking-wider text-[var(--brand-ink)] transition-colors hover:border-[var(--brand-primary)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:border-[#334155] dark:bg-[#1E293B] dark:text-white dark:hover:border-[#2DD4BF] dark:focus-visible:outline-[#2DD4BF]"
              >
                <Link2 className="mr-1.5 h-4 w-4" aria-hidden="true" />
                Connect Social Account
              </button>
            ) : null}
            <button
              type="button"
              data-testid="dash-refresh-btn"
              onClick={handleRefresh}
              disabled={dashboardQuery.isFetching}
              aria-busy={dashboardQuery.isFetching}
              className="inline-flex min-h-11 items-center gap-1.5 rounded-[6px] border border-[#CBD5E1] bg-white px-3.5 py-2 text-xs font-bold uppercase tracking-wider text-[var(--brand-ink)] transition-colors hover:border-[var(--brand-primary)] hover:text-[var(--brand-primary)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] disabled:cursor-not-allowed disabled:opacity-60 dark:border-[#334155] dark:bg-[#111827] dark:text-[#F8FAFC] dark:hover:border-[#2DD4BF] dark:hover:text-[#2DD4BF] dark:focus-visible:outline-[#2DD4BF]"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${dashboardQuery.isFetching ? "animate-spin" : ""}`}
                aria-hidden="true"
              />
              {dashboardQuery.isFetching ? "Refreshing..." : "Refresh"}
            </button>
          </div>
        }
      >
        {dashboardQuery.isLoading ? (
          <SkeletonLoader lines={5} />
        ) : dashboardQuery.isError || !data ? (
          <ErrorState
            title="Unable to load dashboard summary"
            message="We could not retrieve your workspace overview. Please retry."
            onRetry={handleRefresh}
          />
        ) : (
          <div className="space-y-6">
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <button
                type="button"
                onClick={() => onNavigate("integrations")}
                className="min-h-11 rounded-[8px] border border-[#CBD5E1] bg-[#F8FAFC] p-4 text-left transition-colors hover:border-[var(--brand-primary)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:border-[#334155] dark:bg-[#111827] dark:hover:border-[#2DD4BF] dark:focus-visible:outline-[#2DD4BF]"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="text-xs font-bold uppercase tracking-wider opacity-70">
                      Connected Accounts
                    </p>
                    <p className="mt-1 text-2xl font-bold" data-testid="dash-kpi-connected">
                      {data.connections_summary.connected_accounts_count}
                    </p>
                  </div>
                  <IconTile size="sm" icon={<Link2 className="h-4 w-4" aria-hidden="true" />} />
                </div>
                <p className="mt-1 text-xs opacity-75">
                  {data.connections_summary.healthy_connections_count} healthy ·{" "}
                  {data.connections_summary.attention_required_count} need attention
                </p>
              </button>

              <button
                type="button"
                onClick={() => onNavigate("calendar")}
                className="min-h-11 rounded-[8px] border border-[#CBD5E1] bg-[#F8FAFC] p-4 text-left transition-colors hover:border-[var(--brand-primary)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:border-[#334155] dark:bg-[#111827] dark:hover:border-[#2DD4BF] dark:focus-visible:outline-[#2DD4BF]"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="text-xs font-bold uppercase tracking-wider opacity-70">
                      Publishing Pipeline
                    </p>
                    <p className="mt-1 text-2xl font-bold" data-testid="dash-kpi-scheduled">
                      {data.publishing.scheduled_count}
                    </p>
                  </div>
                  <IconTile size="sm" icon={<CalendarDays className="h-4 w-4" aria-hidden="true" />} />
                </div>
                <p className="mt-1 text-xs opacity-75">
                  {data.publishing.published_count} published · {data.publishing.failed_count} failed
                </p>
              </button>

              <button
                type="button"
                onClick={() => onNavigate("approvals")}
                className="min-h-11 rounded-[8px] border border-[#CBD5E1] bg-[#F8FAFC] p-4 text-left transition-colors hover:border-[var(--brand-primary)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:border-[#334155] dark:bg-[#111827] dark:hover:border-[#2DD4BF] dark:focus-visible:outline-[#2DD4BF]"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="text-xs font-bold uppercase tracking-wider opacity-70">
                      Approvals Queue
                    </p>
                    <p className="mt-1 text-2xl font-bold" data-testid="dash-kpi-approvals">
                      {data.approvals.my_pending_tasks}
                    </p>
                  </div>
                  <IconTile size="sm" icon={<CheckCircle2 className="h-4 w-4" aria-hidden="true" />} />
                </div>
                <p className="mt-1 text-xs opacity-75">
                  {data.approvals.org_in_review} org workflows in review
                </p>
              </button>

              <button
                type="button"
                onClick={() => onNavigate("inbox")}
                className="min-h-11 rounded-[8px] border border-[#CBD5E1] bg-[#F8FAFC] p-4 text-left transition-colors hover:border-[var(--brand-primary)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:border-[#334155] dark:bg-[#111827] dark:hover:border-[#2DD4BF] dark:focus-visible:outline-[#2DD4BF]"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="text-xs font-bold uppercase tracking-wider opacity-70">
                      Unified Inbox
                    </p>
                    <p className="mt-1 text-2xl font-bold" data-testid="dash-kpi-inbox">
                      {data.inbox.open_conversations}
                    </p>
                  </div>
                  <IconTile size="sm" icon={<Inbox className="h-4 w-4" aria-hidden="true" />} />
                </div>
                <p className="mt-1 text-xs opacity-75">
                  {data.inbox.unread_messages} unread · {data.inbox.sla_breached} SLA breached
                </p>
              </button>
            </div>

            <div className="grid gap-4 lg:grid-cols-2">
              <div className="rounded-[8px] border border-[#CBD5E1] p-4 dark:border-[#334155]">
                <div className="mb-3 flex items-center justify-between gap-2">
                  <h3 className="text-sm font-bold uppercase tracking-wider">
                    Upcoming &amp; Pending Scheduled Posts
                  </h3>
                  <button
                    type="button"
                    onClick={() => onNavigate("calendar")}
                    className="inline-flex min-h-11 items-center rounded px-2.5 py-2 text-xs font-bold text-[var(--brand-primary)] hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:text-[#2DD4BF] dark:focus-visible:outline-[#2DD4BF]"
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
                        className="flex items-center justify-between rounded bg-[#F8FAFC] px-3 py-2 text-xs dark:bg-[#111827]"
                      >
                        <div>
                          <p className="font-bold">{s.title}</p>
                          <p className="opacity-70">
                            {formatLocalTimestamp(s.scheduled_at_utc)} ({s.timezone_name})
                          </p>
                        </div>
                        <StatusBadge status={s.status} />
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="rounded-[8px] border border-[#CBD5E1] p-4 dark:border-[#334155]">
                <div className="mb-3 flex items-center justify-between gap-2">
                  <h3 className="text-sm font-bold uppercase tracking-wider">
                    Priority Inbox &amp; Reputation Alerts
                  </h3>
                  <button
                    type="button"
                    onClick={() => onNavigate("inbox")}
                    className="inline-flex min-h-11 items-center rounded px-2.5 py-2 text-xs font-bold text-[var(--brand-primary)] hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:text-[#2DD4BF] dark:focus-visible:outline-[#2DD4BF]"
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
                        className="flex items-center justify-between rounded bg-[#F8FAFC] px-3 py-2 text-xs dark:bg-[#111827]"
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
              <div className="rounded-[8px] border border-[#CBD5E1] p-4 dark:border-[#334155]">
                <p className="text-xs font-bold uppercase tracking-wider opacity-70">
                  Businesses Managed
                </p>
                <p className="mt-1 text-xl font-bold">{data.businesses_count}</p>
                <button
                  type="button"
                  onClick={() => onNavigate("businesses")}
                  className="mt-2 inline-flex min-h-11 items-center rounded px-2 py-2 text-xs font-bold text-[var(--brand-primary)] hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:text-[#2DD4BF] dark:focus-visible:outline-[#2DD4BF]"
                >
                  Manage Profiles &amp; Branches →
                </button>
              </div>
              <div className="rounded-[8px] border border-[#CBD5E1] p-4 dark:border-[#334155]">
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
              <div className="rounded-[8px] border border-[#CBD5E1] p-4 dark:border-[#334155]">
                <p className="text-xs font-bold uppercase tracking-wider opacity-70">
                  Subscription &amp; Entitlements
                </p>
                <div className="mt-1 flex items-center gap-2">
                  <span className="text-base font-bold">
                    {data.subscription.plan_name || "No Active Plan"}
                  </span>
                  <StatusBadge status={data.subscription.status} />
                </div>
                {canViewBilling ? (
                  <button
                    type="button"
                    onClick={() => onNavigate("billing")}
                    className="mt-2 inline-flex min-h-11 items-center rounded px-2 py-2 text-xs font-bold text-[var(--brand-primary)] hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:text-[#2DD4BF] dark:focus-visible:outline-[#2DD4BF]"
                  >
                    Manage Plan &amp; Quotas →
                  </button>
                ) : null}
              </div>
            </div>
          </div>
        )}
      </PulseCard>
    </div>
  );
}
