"use client";

import type { AdminPlatformBiResponse } from "@socion/ts-types";
import { BreakdownBarChart, DataTable, PulseCard, StatusBadge, apiRequest } from "@socion/ui";
import { useQuery } from "@tanstack/react-query";
import React, { useState } from "react";
import { useAdminSessionStore } from "@/store/session";

export function AdminBiPanel(): React.ReactElement {
  const accessToken = useAdminSessionStore((s) => s.accessToken);
  const user = useAdminSessionStore((s) => s.user);
  const [preset, setPreset] = useState<string>("last_30d");

  const biQuery = useQuery({
    queryKey: ["admin-platform-bi", user?.id, preset],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () =>
      (
        await apiRequest<AdminPlatformBiResponse>(
          `/api/v1/platform/admin/bi?preset=${preset}`,
          { accessToken },
        )
      ).data,
  });

  const data = biQuery.data;

  return (
    <div className="space-y-6" data-testid="admin-bi-panel">
      <PulseCard
        variant="hero"
        eyebrow="PLATFORM BUSINESS INTELLIGENCE"
        title="Cross-Tenant Operational Health & Telemetry"
        actions={
          <select
            aria-label="Admin BI Period"
            value={preset}
            onChange={(e) => setPreset(e.target.value)}
            className="rounded-[6px] border border-[#CBD5E1] bg-[#F8FAFC] px-3 py-1.5 text-xs font-bold dark:border-[#334155] dark:bg-[#1E293B]"
          >
            <option value="last_7d">Last 7 Days</option>
            <option value="last_30d">Last 30 Days</option>
            <option value="last_90d">Last 90 Days</option>
          </select>
        }
      
        hint={{
          what: "Displays and manages cross-tenant operational health & telemetry controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes cross-tenant operational health & telemetry governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
        {biQuery.isLoading ? (
          <p className="text-sm opacity-75">Loading platform BI metrics...</p>
        ) : data ? (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-[8px] border border-[#CBD5E1] bg-[#F8FAFC] p-4 dark:border-[#334155] dark:bg-[#111827]">
              <p className="text-xs font-bold uppercase opacity-70">Organizations / Active</p>
              <p className="mt-1 text-2xl font-bold" data-testid="admin-bi-orgs">
                {data.registered_organizations} / {data.active_tenants}
              </p>
            </div>
            <div className="rounded-[8px] border border-[#CBD5E1] bg-[#F8FAFC] p-4 dark:border-[#334155] dark:bg-[#111827]">
              <p className="text-xs font-bold uppercase opacity-70">Active Subscriptions</p>
              <p className="mt-1 text-2xl font-bold">{data.active_subscriptions}</p>
            </div>
            <div className="rounded-[8px] border border-[#CBD5E1] bg-[#F8FAFC] p-4 dark:border-[#334155] dark:bg-[#111827]">
              <p className="text-xs font-bold uppercase opacity-70">Connected Accounts</p>
              <p className="mt-1 text-2xl font-bold">{data.connected_social_accounts}</p>
            </div>
            <div className="rounded-[8px] border border-[#CBD5E1] bg-[#F8FAFC] p-4 dark:border-[#334155] dark:bg-[#111827]">
              <p className="text-xs font-bold uppercase opacity-70">Total Storage Used</p>
              <p className="mt-1 text-2xl font-bold">
                {(data.storage_consumption_bytes / 1024).toFixed(1)} KB
              </p>
            </div>
          </div>
        ) : null}
      </PulseCard>

      {data && (
        <>
          <div className="grid gap-6 lg:grid-cols-2">
            <BreakdownBarChart
              title="Connected Accounts by Platform"
              items={data.connected_accounts_by_platform.map((item) => ({
                label: item.provider_key,
                value: item.count,
              }))}
            />
            <BreakdownBarChart
              title="Integration Health Distribution"
              items={data.integration_health_summary.map((item) => ({
                label: item.health_status,
                value: item.count,
              }))}
            />
          </div>

          <div className="grid gap-6 md:grid-cols-3">
            <PulseCard eyebrow="SYNC JOBS" title="Analytics Sync Activity"
        hint={{
          what: "Displays and manages analytics sync activity controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes analytics sync activity governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
              <p className="text-xs">Total Runs: {data.analytics_sync_activity.total_runs}</p>
              <p className="text-xs">Succeeded: {data.analytics_sync_activity.succeeded}</p>
              <p className="text-xs">Failed: {data.analytics_sync_activity.failed}</p>
              <p className="text-xs font-bold">
                Records Rolled Up: {data.analytics_sync_activity.records_processed}
              </p>
            </PulseCard>
            <PulseCard eyebrow="REPORT EXPORTS" title="BI Report Generation"
        hint={{
          what: "Displays and manages bi report generation controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes bi report generation governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
              <p className="text-xs">
                Total Exports: {data.report_generation_activity.total_exports}
              </p>
              <p className="text-xs">
                Formats: {JSON.stringify(data.report_generation_activity.by_format)}
              </p>
            </PulseCard>
            <PulseCard eyebrow="FINOPS" title="Platform AI Usage"
        hint={{
          what: "Displays and manages platform ai usage controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes platform ai usage governance and day-to-day workflow execution.",
          formula: "Net Total = SUM(Settled Line Items) - SUM(Applied Credits / Discounts)",
        }}
      >
              <p className="text-xs">Requests: {data.ai_usage_summary.total_requests}</p>
              <p className="text-xs">Sandbox Calls: {data.ai_usage_summary.sandbox_requests}</p>
              <p className="text-xs font-bold">
                Total Tokens: {data.ai_usage_summary.total_tokens.toLocaleString()}
              </p>
            </PulseCard>
          </div>

          {data.recent_sync_runs.length > 0 && (
            <PulseCard eyebrow="RECENT SYNC TELEMETRY" title="Sanitized Analytics Sync Log"
        hint={{
          what: "Displays and manages sanitized analytics sync log controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes sanitized analytics sync log governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
              <DataTable
                testId="admin-bi-sync-table"
                exportFilename="bi-analytics-sync-runs"
                rows={data.recent_sync_runs}
                rowKey={(run) => String(run.id)}
                columns={[
                  {
                    key: "provider_key",
                    header: "Provider",
                    exportValue: (run) => String(run.provider_key),
                    render: (run) => <span className="font-bold">{String(run.provider_key)}</span>,
                  },
                  {
                    key: "status",
                    header: "Status",
                    exportValue: (run) => String(run.status),
                    render: (run) => <StatusBadge status={String(run.status)} />,
                  },
                  {
                    key: "records_processed",
                    header: "Records",
                    exportValue: (run) => Number(run.records_processed ?? 0),
                    render: (run) => String(run.records_processed ?? 0),
                  },
                  {
                    key: "started_at",
                    header: "Started At",
                    exportValue: (run) => String(run.started_at ?? "-"),
                    render: (run) => String(run.started_at ?? "-"),
                  },
                ]}
              />
            </PulseCard>
          )}
        </>
      )}
    </div>
  );
}
