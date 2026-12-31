"use client";

import type { AiUsageSummaryDTO } from "@socion/ts-types";
import { PulseCard } from "@socion/ui";
import React from "react";

export interface StudioUsageTabProps {
  usage: AiUsageSummaryDTO | undefined;
}

export function StudioUsageTab({ usage }: StudioUsageTabProps): React.ReactElement {
  return (
    <PulseCard
      title="AI Usage, Quotas & FinOps Telemetry"
      eyebrow="Two-Phase Reservation Ledger · Verified Costs Shown Only When Provider Rates Configured"
      data-testid="ai-usage-card"
      hint={{
        what: "Displays and manages ai usage, quotas & finops telemetry controls, records, and operational status.",
        when: "Updates automatically on load and after mutations or background syncs.",
        why: "Centralizes ai usage, quotas & finops telemetry governance and day-to-day workflow execution.",
        formula: "Net Total = SUM(Settled Line Items) - SUM(Applied Credits / Discounts)",
      }}
    >
      {usage ? (
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div className="rounded border border-[#CBD5E1] p-3 dark:border-[#334155]">
              <p className="text-xs text-[#756D65]">Settled Tokens ({usage.window_days}d)</p>
              <p className="text-xl font-bold" data-testid="ai-usage-total-tokens">
                {usage.total_tokens.toLocaleString()}
              </p>
            </div>
            <div className="rounded border border-[#CBD5E1] p-3 dark:border-[#334155]">
              <p className="text-xs text-[#756D65]">Generated Images</p>
              <p className="text-xl font-bold">{usage.image_count}</p>
            </div>
            <div className="rounded border border-[#CBD5E1] p-3 dark:border-[#334155]">
              <p className="text-xs text-[#756D65]">AI Requests</p>
              <p className="text-xl font-bold">{usage.total_requests}</p>
            </div>
            <div className="rounded border border-[#CBD5E1] p-3 dark:border-[#334155]">
              <p className="text-xs text-[#756D65]">Estimated Verified Cost</p>
              <p className="text-sm font-bold">
                {usage.verified_cost_usd
                  ? `$${usage.verified_cost_usd} USD`
                  : "Unconfigured (Rate Table Not Set)"}
              </p>
            </div>
          </div>

          <div className="grid gap-2 md:grid-cols-3">
            {usage.quotas.map((q) => (
              <div
                key={q.feature_key}
                className="rounded border border-[#CBD5E1] p-2.5 text-xs dark:border-[#334155]"
              >
                <p className="font-mono font-bold">{q.feature_key}</p>
                <p className="mt-1 text-[#756D65]">
                  {q.is_allowed
                    ? q.is_unlimited
                      ? "Unlimited"
                      : `Used ${q.consumed} / ${q.allowance ?? 0} (${q.reserved} reserved)`
                    : "Restricted / Subscription Required"}
                </p>
              </div>
            ))}
          </div>
        </div>
      ) : (
        <p className="text-sm text-[#756D65]">Loading AI usage metrics...</p>
      )}
    </PulseCard>
  );
}
