"use client";

import type { PublishingAuditLogDTO, PublishingHistoryResponseDTO } from "@socion/ts-types";
import { DataTable, PulseCard, StatusBadge, apiRequest } from "@socion/ui";
import { useQuery } from "@tanstack/react-query";
import React, { useState } from "react";
import { useCustomerSessionStore } from "@/store/session";

interface Props {
  businessId?: string;
  providerFilter?: string;
}

export function PublishingHistoryView({ businessId, providerFilter }: Props) {
  const { user, accessToken, activeOrgId } = useCustomerSessionStore();
  const [days, setDays] = useState<number>(30);
  const authOpts = { accessToken, organizationId: activeOrgId };

  const historyQuery = useQuery({
    queryKey: ["publishing-history", activeOrgId, businessId ?? "", providerFilter ?? "", days],
    enabled: Boolean(user && activeOrgId),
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
    enabled: Boolean(user && activeOrgId),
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
        <h3 className="text-sm font-extrabold uppercase tracking-wider text-[var(--brand-ink)] dark:text-white">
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
        <PulseCard title="Attempts"
        hint={{
          what: "Displays and manages attempts controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes attempts governance and day-to-day workflow execution.",
        }}
      >
          <div className="text-2xl font-extrabold">{summary?.total_attempts ?? 0}</div>
        </PulseCard>
        <PulseCard title="Published"
        hint={{
          what: "Displays and manages published controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes published governance and day-to-day workflow execution.",
        }}
      >
          <div className="text-2xl font-extrabold text-[#16A34A]">
            {summary?.published_count ?? 0}
          </div>
        </PulseCard>
        <PulseCard title="Failed"
        hint={{
          what: "Displays and manages failed controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes failed governance and day-to-day workflow execution.",
        }}
      >
          <div className="text-2xl font-extrabold text-[var(--brand-primary)]">
            {summary?.failed_count ?? 0}
          </div>
        </PulseCard>
        <PulseCard title="Needs Reauth / Attention"
        hint={{
          what: "Displays and manages needs reauth / attention controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes needs reauth / attention governance and day-to-day workflow execution.",
        }}
      >
          <div className="text-2xl font-extrabold text-[#D97706]">
            {summary?.requires_attention_count ?? 0}
          </div>
        </PulseCard>
        <PulseCard title="Failure Rate"
        hint={{
          what: "Displays and manages failure rate controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes failure rate governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
          <div className="text-2xl font-extrabold">{summary?.failure_rate_percent ?? 0}%</div>
        </PulseCard>
      </div>

      {summary && Object.keys(summary.by_provider).length > 0 && (
        <PulseCard title="Results by Platform"
        hint={{
          what: "Displays and manages results by platform controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes results by platform governance and day-to-day workflow execution.",
        }}
      >
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {Object.entries(summary.by_provider).map(([pkey, counts]) => (
              <div
                key={pkey}
                className="rounded-md border border-[#E5DEC9] p-3 text-xs dark:border-[#3E352B]"
              >
                <div className="mb-1 font-extrabold uppercase text-[var(--brand-ink)] dark:text-white">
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

      <PulseCard title="Execution Attempt Ledger"
        hint={{
          what: "Displays and manages execution attempt ledger controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes execution attempt ledger governance and day-to-day workflow execution.",
        }}
      >
        <DataTable
          testId="publishing-history-table"
          exportFilename="publishing-execution-attempts"
          rows={data?.recent_attempts ?? []}
          rowKey={(a) => a.id}
          emptyTitle="No publishing execution attempts recorded yet"
          columns={[
            {
              key: "attempt_number",
              header: "Attempt",
              exportValue: (a) => `#${a.attempt_number}`,
              render: (a) => <span className="font-bold">#{a.attempt_number}</span>,
            },
            {
              key: "execution_mode",
              header: "Mode",
              exportValue: (a) => a.execution_mode,
              render: (a) => a.execution_mode,
            },
            {
              key: "status",
              header: "Status",
              exportValue: (a) => a.status,
              render: (a) => <StatusBadge status={a.status} />,
            },
            {
              key: "started_at",
              header: "Started",
              exportValue: (a) => new Date(a.started_at).toLocaleString(),
              render: (a) => new Date(a.started_at).toLocaleString(),
            },
            {
              key: "result",
              header: "Remote ID / Error",
              exportValue: (a) =>
                a.external_post_url || a.sanitized_error || a.external_post_id || "Completed",
              render: (a) =>
                a.external_post_url ? (
                  <a
                    href={a.external_post_url}
                    target="_blank"
                    rel="noreferrer"
                    className="font-semibold text-[var(--brand-primary)] underline"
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
                ),
            },
          ]}
        />
      </PulseCard>

      <PulseCard title="Scheduler & Lifecycle Audit Trail"
        hint={{
          what: "Displays and manages scheduler & lifecycle audit trail controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes scheduler & lifecycle audit trail governance and day-to-day workflow execution.",
        }}
      >
        {!auditQuery.data?.length ? (
          <p className="text-xs text-[#6B6257]">No audit entries found.</p>
        ) : (
          <div className="max-h-60 space-y-2 overflow-y-auto text-xs">
            {auditQuery.data.map((log) => (
              <div
                key={log.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded border border-[#E5DEC9] px-3 py-2 dark:border-[#3E352B]"
              >
                <div className="font-bold text-[var(--brand-ink)] dark:text-white">{log.action}</div>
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
