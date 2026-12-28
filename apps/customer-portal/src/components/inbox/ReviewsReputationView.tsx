"use client";

import type { InboxReputationAnalyticsDTO } from "@socion/ts-types";
import { PulseCard } from "@socion/ui";
import React from "react";

export function ReviewsReputationView({
  analytics,
  onFilterPendingReviews,
}: {
  analytics: InboxReputationAnalyticsDTO | null;
  onFilterPendingReviews: () => void;
}): React.ReactElement {
  if (!analytics) {
    return (
      <PulseCard className="p-6 text-center text-sm opacity-75">
        Loading Google Business Profile reviews & reputation metrics...
      </PulseCard>
    );
  }

  const maxBucket = Math.max(1, ...Object.values(analytics.rating_distribution || {}));

  return (
    <div data-testid="inbox-reputation-view" className="space-y-5">
      <div className="rounded-[8px] border border-amber-500/40 bg-amber-50/70 p-3 text-xs font-semibold text-amber-950 dark:bg-amber-950/30 dark:text-amber-200">
        Platform Policy Notice: Google Business Profile API allows reading reviews and posting,
        updating, or deleting verified owner replies. Deleting customer reviews is unsupported by
        Google&apos;s API and cannot be performed from SocionAI.
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-4">
        <PulseCard className="p-4">
          <p className="text-[11px] font-bold uppercase opacity-70">Total Reviews</p>
          <p className="mt-1 text-2xl font-extrabold">{analytics.total_reviews}</p>
        </PulseCard>
        <PulseCard className="p-4">
          <p className="text-[11px] font-bold uppercase opacity-70">Average Rating</p>
          <p className="mt-1 text-2xl font-extrabold text-amber-600 dark:text-amber-400">
            {analytics.average_rating} ★
          </p>
        </PulseCard>
        <PulseCard className="p-4">
          <p className="text-[11px] font-bold uppercase opacity-70">Response Rate</p>
          <p className="mt-1 text-2xl font-extrabold text-emerald-700 dark:text-emerald-400">
            {analytics.response_rate_percent}%
          </p>
        </PulseCard>
        <PulseCard className="p-4">
          <p className="text-[11px] font-bold uppercase opacity-70">Awaiting Reply</p>
          <div className="mt-1 flex items-center justify-between">
            <span className="text-2xl font-extrabold text-[var(--brand-primary)]">
              {analytics.pending_reply_count}
            </span>
            <button
              type="button"
              onClick={onFilterPendingReviews}
              className="rounded-[6px] bg-[var(--brand-ink)] px-2.5 py-1 text-[11px] font-bold text-white hover:bg-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)]"
            >
              Open Queue
            </button>
          </div>
        </PulseCard>
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <PulseCard className="p-5">
          <h4 className="mb-3 text-sm font-extrabold uppercase tracking-wider">
            Star Rating Distribution
          </h4>
          <div className="space-y-2.5">
            {["5", "4", "3", "2", "1"].map((stars) => {
              const count = analytics.rating_distribution[stars] || 0;
              const widthPct = Math.round((count / maxBucket) * 100);
              return (
                <div key={stars} className="flex items-center gap-3 text-xs">
                  <span className="w-10 font-bold">{stars} ★</span>
                  <div className="h-3 flex-1 overflow-hidden rounded-full bg-[var(--brand-ink)]/10 dark:bg-white/10">
                    <div
                      className="h-full rounded-full bg-[var(--brand-primary)]"
                      style={{ width: `${widthPct}%` }}
                    />
                  </div>
                  <span className="w-10 text-right font-bold">{count}</span>
                </div>
              );
            })}
          </div>
        </PulseCard>

        <PulseCard className="p-5">
          <h4 className="mb-3 text-sm font-extrabold uppercase tracking-wider">
            Branch Location Breakdown
          </h4>
          {analytics.by_location.length === 0 ? (
            <p className="text-xs opacity-70">No synced reviews by location yet.</p>
          ) : (
            <div className="space-y-2">
              {analytics.by_location.map((loc) => (
                <div
                  key={loc.location_ref}
                  className="flex items-center justify-between rounded-[6px] border border-[var(--brand-ink)]/10 px-3 py-2 text-xs dark:border-white/10"
                >
                  <div>
                    <p className="font-bold">{loc.location_ref}</p>
                    <p className="text-[11px] opacity-70">
                      {loc.replied_count}/{loc.total_reviews} replied
                    </p>
                  </div>
                  <span className="font-extrabold text-amber-600 dark:text-amber-400">
                    {loc.average_rating} ★
                  </span>
                </div>
              ))}
            </div>
          )}
        </PulseCard>
      </div>
    </div>
  );
}
