"use client";

import type { PlatformAdminOverviewDTO } from "@damco/ts-types";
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
      (await apiRequest<PlatformAdminOverviewDTO>("/api/v1/platform/admin/overview", { accessToken }))
        .data,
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
              onClick={() => onNavigate("releases")}
              className="rounded-[6px] bg-[#E32200] px-3 py-1.5 text-xs font-bold uppercase text-white"
            >
              Releases & Approvals
            </button>
            <button
              type="button"
              onClick={() => onNavigate("ops")}
              className="rounded-[6px] bg-[#100D08] px-3 py-1.5 text-xs font-bold uppercase text-white dark:bg-white dark:text-[#100D08]"
            >
              Monitoring & Tests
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
                <p className="text-xs font-bold uppercase opacity-70">Organizations & Agencies</p>
                <p className="mt-1 text-2xl font-bold" data-testid="admin-kpi-orgs">
                  {data.tenancy.total_organizations}
                </p>
                <p className="mt-1 text-xs opacity-75">
                  {data.tenancy.active_organizations} active · {data.tenancy.agency_organizations} agencies
                </p>
              </div>
              <div className="rounded-[8px] border border-[#E5DDD5] bg-[#FAF8F5] p-4 dark:border-[#3A322C] dark:bg-[#1E1813]">
                <p className="text-xs font-bold uppercase opacity-70">Users & Businesses</p>
                <p className="mt-1 text-2xl font-bold">{data.users.total_users}</p>
                <p className="mt-1 text-xs opacity-75">
                  {data.businesses.total_businesses} businesses · {data.businesses.total_branches} branches
                </p>
              </div>
              <div className="rounded-[8px] border border-[#E5DDD5] bg-[#FAF8F5] p-4 dark:border-[#3A322C] dark:bg-[#1E1813]">
                <p className="text-xs font-bold uppercase opacity-70">Subscriptions & AI</p>
                <p className="mt-1 text-2xl font-bold">{data.billing.subscriptions_active}</p>
                <p className="mt-1 text-xs opacity-75">
                  {data.billing.subscriptions_trialing} trialing · {data.ai_totals.total_tokens.toLocaleString()} AI tokens
                </p>
              </div>
              <div className="rounded-[8px] border border-[#E5DDD5] bg-[#FAF8F5] p-4 dark:border-[#3A322C] dark:bg-[#1E1813]">
                <p className="text-xs font-bold uppercase opacity-70">Governance & Alerts</p>
                <p className="mt-1 text-2xl font-bold">{data.release_governance.pending_promotions}</p>
                <p className="mt-1 text-xs opacity-75">
                  pending promotions · {data.release_governance.open_alerts} open alerts
                </p>
              </div>
            </div>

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
                      Version: {env.current_version ? `v${env.current_version}` : "Unpinned"}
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
                    {Object.entries(data.billing.revenue_by_currency).map(([cur, stats]) => (
                      <p key={cur}>
                        <strong>
                          {cur} {stats.total_amount}
                        </strong>{" "}
                        ({stats.paid_invoices} paid invoice(s))
                      </p>
                    ))}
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
