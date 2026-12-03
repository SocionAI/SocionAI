"use client";

import type { EnterpriseControlCenterDTO } from "@damco/ts-types";
import { PulseCard, StatusBadge, apiRequest } from "@damco/ui";
import { useQuery } from "@tanstack/react-query";
import React from "react";
import { useAdminSessionStore } from "@/store/session";

export interface AdminOverviewPanelProps {
  onNavigate: (tab: string) => void;
}

export function AdminOverviewPanel({
  onNavigate,
}: AdminOverviewPanelProps): React.ReactElement {
  const accessToken = useAdminSessionStore((s) => s.accessToken);
  const user = useAdminSessionStore((s) => s.user);
  const overviewQuery = useQuery({
    queryKey: ["admin-platform-overview", user?.id],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () =>
      (
        await apiRequest<EnterpriseControlCenterDTO>(
          "/api/v1/platform/admin/control-center",
          { accessToken },
        )
      ).data,
  });

  const data = overviewQuery.data;

  return (
    <div className="space-y-6" data-testid="admin-platform-overview-panel">
      <PulseCard
        variant="hero"
        eyebrow="ENTERPRISE CONTROL CENTER"
        title="Platform-Wide Governance & Telemetry Overview"
        actions={
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => onNavigate("monitoring_logs")}
              className="rounded-[6px] bg-[#100D08] px-3 py-1.5 text-xs font-bold uppercase text-white dark:bg-white dark:text-[#100D08]"
            >
              Monitoring & Logs
            </button>
            <button
              type="button"
              onClick={() => onNavigate("incidents_alerts")}
              className="rounded-[6px] bg-[#E32200] px-3 py-1.5 text-xs font-bold uppercase text-white"
            >
              Incidents & Alerts
            </button>
            <button
              type="button"
              onClick={() => onNavigate("releases")}
              className="rounded-[6px] border border-[#100D08]/20 bg-white px-3 py-1.5 text-xs font-bold uppercase text-[#100D08] dark:border-white/20 dark:bg-[#100D08] dark:text-white"
            >
              Releases &amp; Approvals
            </button>
          </div>
        }
      >
        {overviewQuery.isLoading ? (
          <p className="text-sm opacity-75">Loading live platform telemetry...</p>
        ) : data ? (
          <div className="space-y-6">
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <div className="rounded-[8px] border border-[#E5DDD5] bg-[#FAF8F5] p-4 dark:border-[#3A322C] dark:bg-[#1E1813]">
                <p className="text-xs font-bold uppercase opacity-70">
                  Organizations & Agencies
                </p>
                <p className="mt-1 text-2xl font-bold" data-testid="admin-kpi-orgs">
                  {data.tenancy.total_organizations}
                </p>
                <p className="mt-1 text-xs opacity-75">
                  {data.tenancy.active_organizations} active ·{" "}
                  {data.tenancy.agency_organizations} agencies
                </p>
              </div>
              <div className="rounded-[8px] border border-[#E5DDD5] bg-[#FAF8F5] p-4 dark:border-[#3A322C] dark:bg-[#1E1813]">
                <p className="text-xs font-bold uppercase opacity-70">
                  Users & Active Campaigns
                </p>
                <p className="mt-1 text-2xl font-bold">{data.users.active_users}</p>
                <p className="mt-1 text-xs opacity-75">
                  {data.users.total_users} total ·{" "}
                  {data.platform_overview?.active_campaigns ?? 0} active campaigns
                </p>
              </div>
              <div className="rounded-[8px] border border-[#E5DDD5] bg-[#FAF8F5] p-4 dark:border-[#3A322C] dark:bg-[#1E1813]">
                <p className="text-xs font-bold uppercase opacity-70">
                  Subscriptions & AI Usage
                </p>
                <p className="mt-1 text-2xl font-bold">
                  {data.billing.subscriptions_active}
                </p>
                <p className="mt-1 text-xs opacity-75">
                  {data.billing.subscriptions_trialing} trialing ·{" "}
                  {data.ai_totals.total_tokens.toLocaleString()} AI tokens
                </p>
              </div>
              <div className="rounded-[8px] border border-[#E5DDD5] bg-[#FAF8F5] p-4 dark:border-[#3A322C] dark:bg-[#1E1813]">
                <p className="text-xs font-bold uppercase opacity-70">
                  Storage & Governance
                </p>
                <p className="mt-1 text-2xl font-bold">
                  {data.platform_overview?.storage_consumption?.available
                    ? `${Math.round((data.platform_overview.storage_consumption.bytes ?? 0) / (1024 * 1024))} MB`
                    : "Unavailable"}
                </p>
                <p className="mt-1 text-xs opacity-75">
                  {data.release_governance.pending_promotions} pending promos ·{" "}
                  {data.release_governance.open_alerts} open alerts
                </p>
              </div>
            </div>

            {data.system_health && data.system_health.length > 0 && (
              <div>
                <h3 className="mb-3 text-sm font-bold uppercase tracking-wider">
                  System Health Probes
                </h3>
                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
                  {data.system_health.map((svc) => (
                    <div
                      key={svc.service_key}
                      className="rounded-[8px] border border-[#E5DDD5] bg-white p-3 text-xs dark:border-[#3A322C] dark:bg-[#100D08]"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-bold">{svc.service_name}</span>
                        <StatusBadge status={svc.status} />
                      </div>
                      <p className="mt-1.5 opacity-75">{svc.details}</p>
                      {svc.response_time_ms != null && (
                        <p className="mt-1 font-mono text-[11px] opacity-70">
                          {svc.response_time_ms} ms
                        </p>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {data.operational_activity && (
              <div>
                <h3 className="mb-3 text-sm font-bold uppercase tracking-wider">
                  Operational Activity Summary
                </h3>
                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 text-xs">
                  <div className="rounded border border-[#E5DDD5] p-3 dark:border-[#3A322C]">
                    <p className="font-bold uppercase opacity-70">Open Incidents & Tickets</p>
                    <p className="mt-1 text-lg font-bold">
                      {data.operational_activity.open_incidents} incidents ·{" "}
                      {data.operational_activity.open_support_tickets} tickets
                    </p>
                  </div>
                  <div className="rounded border border-[#E5DDD5] p-3 dark:border-[#3A322C]">
                    <p className="font-bold uppercase opacity-70">Failures & Errors</p>
                    <p className="mt-1 text-lg font-bold">
                      {data.operational_activity.failed_background_jobs} jobs ·{" "}
                      {data.operational_activity.failed_integrations} integrations
                    </p>
                    <p className="opacity-70">
                      {data.operational_activity.system_errors_in_buffer} buffered system errors
                    </p>
                  </div>
                  <div className="rounded border border-[#E5DDD5] p-3 dark:border-[#3A322C]">
                    <p className="font-bold uppercase opacity-70">Security Alerts</p>
                    <p className="mt-1 text-lg font-bold">
                      {data.operational_activity.security_alerts} high/critical
                    </p>
                  </div>
                  <div className="rounded border border-[#E5DDD5] p-3 dark:border-[#3A322C]">
                    <p className="font-bold uppercase opacity-70">Latest Backup</p>
                    <p className="mt-1 font-bold">
                      {data.operational_activity.latest_backup
                        ? `${data.operational_activity.latest_backup.status} (${data.operational_activity.latest_backup.environment_key})`
                        : "None recorded"}
                    </p>
                  </div>
                </div>
              </div>
            )}

            <div>
              <h3 className="mb-3 text-sm font-bold uppercase tracking-wider">
                Environment Release & Lock State (DEV / QA / PROD)
              </h3>
              <div className="grid gap-4 md:grid-cols-3">
                {data.release_governance.environments.map((env) => (
                  <div
                    key={env.env_key}
                    data-testid={`admin-overview-env-${env.env_key}`}
                    className="rounded-[8px] border border-[#E5DDD5] bg-white p-4 dark:border-[#3A322C] dark:bg-[#100D08]"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-bold">{env.env_key}</span>
                      <StatusBadge
                        status={
                          env.is_deployment_locked
                            ? "PAUSED"
                            : env.sandbox_mode_enabled
                              ? "TRIALING"
                              : "ACTIVE"
                        }
                      />
                    </div>
                    <p className="mt-2 font-mono text-xs">
                      Version:{" "}
                      {env.current_version ? `v${env.current_version}` : "Unpinned"}
                    </p>
                    <p className="font-mono text-xs opacity-70">
                      SHA: {env.current_commit_sha || "—"}
                    </p>
                  </div>
                ))}
              </div>
            </div>

            <div className="grid gap-4 md:grid-cols-2">
              <div className="rounded-[8px] border border-[#E5DDD5] p-4 dark:border-[#3A322C]">
                <h4 className="text-xs font-bold uppercase tracking-wider">
                  Social Fleet & Webhooks
                </h4>
                <p className="mt-2 text-sm">
                  <strong>{data.integrations.connected_connections}</strong> /{" "}
                  {data.integrations.total_connections} connected across{" "}
                  {data.integrations.total_providers} platforms
                </p>
                <p className="mt-1 text-xs opacity-75">
                  {data.integrations.attention_connections} connections needing reauth ·{" "}
                  {data.integrations.failed_webhook_events} failed webhook events
                </p>
              </div>
              <div className="rounded-[8px] border border-[#E5DDD5] p-4 dark:border-[#3A322C]">
                <h4 className="text-xs font-bold uppercase tracking-wider">
                  Verified Paid Billing Revenue
                </h4>
                {Object.keys(data.billing.revenue_by_currency).length === 0 ? (
                  <p className="mt-2 text-xs opacity-70">No paid invoices recorded yet.</p>
                ) : (
                  <div className="mt-2 space-y-1 text-xs">
                    {Object.entries(data.billing.revenue_by_currency).map(
                      ([cur, stats]) => (
                        <p key={cur}>
                          <strong>
                            {cur} {stats.total_amount}
                          </strong>{" "}
                          ({stats.paid_invoices} paid invoice(s))
                        </p>
                      ),
                    )}
                  </div>
                )}
              </div>
            </div>
          </div>
        ) : (
          <p className="text-sm text-[#E32200]">Unable to fetch overview telemetry.</p>
        )}
      </PulseCard>
    </div>
  );
}
