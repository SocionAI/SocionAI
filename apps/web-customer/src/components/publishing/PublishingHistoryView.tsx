"use client";

import type { PublishingAuditLogDTO, PublishingHistoryResponseDTO } from "@damco/ts-types";
import { PulseCard, StatusBadge, apiRequest } from "@damco/ui";
import { useQuery } from "@tanstack/react-query";
import React, { useState } from "react";
import { useCustomerSessionStore } from "@/store/session";

interface Props {
  businessId?: string;
  providerFilter?: string;
}

export function PublishingHistoryView({ businessId, providerFilter }: Props) {
  const { accessToken, activeOrgId } = useCustomerSessionStore();
  const [days, setDays] = useState<number>(30);
  const authOpts = { accessToken, organizationId: activeOrgId };

  const historyQuery = useQuery({
    queryKey: ["publishing-history", activeOrgId, businessId ?? "", providerFilter ?? "", days],
    enabled: Boolean(accessToken && activeOrgId),
    queryFn: async () => {
      const qs = new URLSearchParams({ days: String(days) });
      if (businessId) qs.set("business_id", businessId);
      if (providerFilter) qs.set("provider_key", providerFilter);
      const res = await apiRequest<PublishingHistoryResponseDTO>(
        `/api/v1/publishing/history?${qs.toString()}`,
        authOpts
      );
      const raw = res.data;
      if (raw && typeof raw === "object" && !Array.isArray(raw) && raw.summary) {
        return raw;
      }
      return {
        summary: {
          total_attempts: 0,
          published_count: 0,
          failed_count: 0,
          cancelled_count: 0,
          requires_attention_count: 0,
          failure_rate_percent: 0,
          by_provider: {},
          daily_trend: [],
        },
        targets: [],
        recent_attempts: [],
      };
    },
  });

  const auditQuery = useQuery({
    queryKey: ["publishing-audit-logs", activeOrgId, businessId ?? ""],
    enabled: Boolean(accessToken && activeOrgId),
    queryFn: async () => {
      const qs = businessId ? `?business_id=${encodeURIComponent(businessId)}` : "";
      const res = await apiRequest<PublishingAuditLogDTO[]>(
        `/api/v1/publishing/audit-logs${qs}`,
        authOpts
      );
      return Array.isArray(res.data) ? res.data : [];
    },
  });

  const data = historyQuery.data;
  const summary = data?.summary;

  return (
    <div className="space-y-6" data-testid="publishing-history-view">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-extrabold uppercase tracking-wider text-[#100D08] dark:text-white">
          Publishing Delivery History & Platform Breakdown
        </h3>
        <select
          aria-label="History lookback window"
          value={days}
          onChange={(e) => setDays(Number(e.target.value))}
          className="rounded-md border border-[#C8BFB0] bg-white px-3 py-1.5 text-xs font-semibold dark:border-[#3E352B] dark:bg-[#1C1712]"
        >
          <option value={7}>Last 7 Days</option>
          <option value={30}>Last 30 Days</option>
          <option value={90}>Last 90 Days</option>
        </select>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <PulseCard title="Attempts">
          <div className="text-2xl font-extrabold">{summary?.total_attempts ?? 0}</div>
        </PulseCard>
        <PulseCard title="Published">
          <div className="text-2xl font-extrabold text-[#16A34A]">
            {summary?.published_count ?? 0}
          </div>
        </PulseCard>
        <PulseCard title="Failed">
          <div className="text-2xl font-extrabold text-[#E32200]">
            {summary?.failed_count ?? 0}
          </div>
        </PulseCard>
        <PulseCard title="Needs Reauth / Attention">
          <div className="text-2xl font-extrabold text-[#D97706]">
            {summary?.requires_attention_count ?? 0}
          </div>
        </PulseCard>
        <PulseCard title="Failure Rate">
          <div className="text-2xl font-extrabold">{summary?.failure_rate_percent ?? 0}%</div>
        </PulseCard>
      </div>

      {summary && Object.keys(summary.by_provider).length > 0 && (
        <PulseCard title="Results by Platform">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {Object.entries(summary.by_provider).map(([pkey, counts]) => (
              <div
                key={pkey}
                className="rounded-md border border-[#E5DEC9] p-3 text-xs dark:border-[#3E352B]"
              >
                <div className="mb-1 font-extrabold uppercase text-[#100D08] dark:text-white">
                  {pkey.replace(/_/g, " ")}
                </div>
                <div className="space-y-0.5 text-[#4F473E] dark:text-[#C8BFB0]">
                  {Object.entries(counts).map(([statusKey, count]) => (
                    <div key={statusKey} className="flex justify-between">
                      <span>{statusKey}</span>
                      <span className="font-bold">{count}</span>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </PulseCard>
      )}

      <PulseCard title="Execution Attempt Ledger">
        {!data?.recent_attempts.length ? (
          <p className="text-xs text-[#6B6257]">No publishing execution attempts recorded yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-[#E5DEC9] text-left text-xs dark:divide-[#3E352B]">
              <thead>
                <tr className="text-[11px] font-bold uppercase text-[#4F473E]">
                  <th className="py-2 pr-4">Attempt</th>
                  <th className="py-2 pr-4">Mode</th>
                  <th className="py-2 pr-4">Status</th>
                  <th className="py-2 pr-4">Started</th>
                  <th className="py-2 pr-4">Remote ID / Error</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E5DEC9] dark:divide-[#3E352B]">
                {data.recent_attempts.map((a) => (
                  <tr key={a.id}>
                    <td className="py-2 pr-4 font-bold">#{a.attempt_number}</td>
                    <td className="py-2 pr-4">{a.execution_mode}</td>
                    <td className="py-2 pr-4">
                      <StatusBadge status={a.status} />
                    </td>
                    <td className="py-2 pr-4">{new Date(a.started_at).toLocaleString()}</td>
                    <td className="py-2 pr-4">
                      {a.external_post_url ? (
                        <a
                          href={a.external_post_url}
                          target="_blank"
                          rel="noreferrer"
                          className="font-semibold text-[#E32200] underline"
                        >
                          {a.external_post_id || "View Post"}
                        </a>
                      ) : a.sanitized_error ? (
                        <span className="text-[#991B1B] dark:text-[#FCA5A5]">
                          {a.error_code ? `[${a.error_code}] ` : ""}
                          {a.sanitized_error}
                        </span>
                      ) : (
                        <span>{a.external_post_id || "Completed"}</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </PulseCard>

      <PulseCard title="Scheduler & Lifecycle Audit Trail">
        {!auditQuery.data?.length ? (
          <p className="text-xs text-[#6B6257]">No audit entries found.</p>
        ) : (
          <div className="max-h-60 space-y-2 overflow-y-auto text-xs">
            {auditQuery.data.map((log) => (
              <div
                key={log.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded border border-[#E5DEC9] px-3 py-2 dark:border-[#3E352B]"
              >
                <div className="font-bold text-[#100D08] dark:text-white">{log.action}</div>
                <div className="text-[#6B6257]">
                  {log.resource_type} · {new Date(log.created_at).toLocaleString()}
                </div>
              </div>
            ))}
          </div>
        )}
      </PulseCard>
    </div>
  );
}
