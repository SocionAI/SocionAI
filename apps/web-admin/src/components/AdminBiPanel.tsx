"use client";

import type { AdminPlatformBiResponse } from "@damco/ts-types";
import { BreakdownBarChart, PulseCard, StatusBadge, apiRequest } from "@damco/ui";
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
            className="rounded-[6px] border border-[#E5DDD2] bg-[#FAF8F5] px-3 py-1.5 text-xs font-bold dark:border-[#3A2E25] dark:bg-[#26201A]"
          >
            <option value="last_7d">Last 7 Days</option>
            <option value="last_30d">Last 30 Days</option>
            <option value="last_90d">Last 90 Days</option>
          </select>
        }
      >
        {biQuery.isLoading ? (
          <p className="text-sm opacity-75">Loading platform BI metrics...</p>
        ) : data ? (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-[8px] border border-[#E5DDD5] bg-[#FAF8F5] p-4 dark:border-[#3A322C] dark:bg-[#1E1813]">
              <p className="text-xs font-bold uppercase opacity-70">Organizations / Active</p>
              <p className="mt-1 text-2xl font-bold" data-testid="admin-bi-orgs">
                {data.registered_organizations} / {data.active_tenants}
              </p>
            </div>
            <div className="rounded-[8px] border border-[#E5DDD5] bg-[#FAF8F5] p-4 dark:border-[#3A322C] dark:bg-[#1E1813]">
              <p className="text-xs font-bold uppercase opacity-70">Active Subscriptions</p>
              <p className="mt-1 text-2xl font-bold">{data.active_subscriptions}</p>
            </div>
            <div className="rounded-[8px] border border-[#E5DDD5] bg-[#FAF8F5] p-4 dark:border-[#3A322C] dark:bg-[#1E1813]">
              <p className="text-xs font-bold uppercase opacity-70">Connected Accounts</p>
              <p className="mt-1 text-2xl font-bold">{data.connected_social_accounts}</p>
            </div>
            <div className="rounded-[8px] border border-[#E5DDD5] bg-[#FAF8F5] p-4 dark:border-[#3A322C] dark:bg-[#1E1813]">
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
            <PulseCard eyebrow="SYNC JOBS" title="Analytics Sync Activity">
              <p className="text-xs">Total Runs: {data.analytics_sync_activity.total_runs}</p>
              <p className="text-xs">Succeeded: {data.analytics_sync_activity.succeeded}</p>
              <p className="text-xs">Failed: {data.analytics_sync_activity.failed}</p>
              <p className="text-xs font-bold">
                Records Rolled Up: {data.analytics_sync_activity.records_processed}
              </p>
            </PulseCard>
            <PulseCard eyebrow="REPORT EXPORTS" title="BI Report Generation">
              <p className="text-xs">
                Total Exports: {data.report_generation_activity.total_exports}
              </p>
              <p className="text-xs">
                Formats: {JSON.stringify(data.report_generation_activity.by_format)}
              </p>
            </PulseCard>
            <PulseCard eyebrow="FINOPS" title="Platform AI Usage">
              <p className="text-xs">Requests: {data.ai_usage_summary.total_requests}</p>
              <p className="text-xs">Sandbox Calls: {data.ai_usage_summary.sandbox_requests}</p>
              <p className="text-xs font-bold">
                Total Tokens: {data.ai_usage_summary.total_tokens.toLocaleString()}
              </p>
            </PulseCard>
          </div>

          {data.recent_sync_runs.length > 0 && (
            <PulseCard eyebrow="RECENT SYNC TELEMETRY" title="Sanitized Analytics Sync Log">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-[#E5DDD2] dark:border-[#2E2720]">
                      <th className="py-1.5 pr-3">Provider</th>
                      <th className="py-1.5 pr-3">Status</th>
                      <th className="py-1.5 pr-3">Records</th>
                      <th className="py-1.5 pr-3">Started At</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.recent_sync_runs.map((run) => (
                      <tr
                        key={String(run.id)}
                        className="border-b border-[#E5DDD2]/50 dark:border-[#2E2720]/50"
                      >
                        <td className="py-1.5 pr-3 font-bold">{String(run.provider_key)}</td>
                        <td className="py-1.5 pr-3">
                          <StatusBadge status={String(run.status)} />
                        </td>
                        <td className="py-1.5 pr-3">{String(run.records_processed ?? 0)}</td>
                        <td className="py-1.5 pr-3">{String(run.started_at ?? "-")}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </PulseCard>
          )}
        </>
      )}
    </div>
  );
}
