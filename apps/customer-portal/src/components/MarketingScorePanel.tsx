"use client";

import { PulseCard, apiRequest } from "@socion/ui";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, CheckCircle2, Sparkles, TrendingUp } from "lucide-react";
import React from "react";
import { useCustomerSessionStore } from "@/store/session";

interface MarketingScorePillar {
  key: string;
  label: string;
  score: number;
  max_score: number;
  summary: string;
}

interface MarketingScoreActionItem {
  id: string;
  title: string;
  description: string;
  priority: "high" | "medium" | "low";
  target_tab: string;
  impact_points: number;
}

interface MarketingScoreDTO {
  overall_score: number;
  trend_delta: number;
  connected_channels_count: number;
  impressions_total: number;
  engagements_total: number;
  pillars: MarketingScorePillar[];
  action_plan: MarketingScoreActionItem[];
  generated_at: string;
}

export interface MarketingScorePanelProps {
  onNavigate: (tab: string) => void;
}

export function MarketingScorePanel({
  onNavigate,
}: MarketingScorePanelProps): React.ReactElement {
  const { accessToken, activeOrgId, user } = useCustomerSessionStore();

  const scoreQuery = useQuery({
    queryKey: ["customer-marketing-score", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<MarketingScoreDTO>("/api/v1/analytics/marketing-score", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
    retry: false,
  });

  const data = scoreQuery.data;

  return (
    <div className="space-y-6" data-testid="marketing-score-panel">
      <PulseCard
        variant="hero"
        eyebrow="GROWTH DIAGNOSTIC"
        title="Marketing Score & Action Plan"
        hint={{
          what: "Composite 0–100 score across SEO, Social Engagement, Customer Reviews, and Profile Completeness.",
          when: "Recalculates dynamically as you connect channels, publish content, and collect reviews.",
          why: "Prioritizes the highest-impact actions to lift organic visibility and conversions.",
        }}
      >
        {scoreQuery.isLoading ? (
          <p className="text-xs opacity-70">Calculating workspace marketing score...</p>
        ) : data ? (
          <div className="grid gap-6 lg:grid-cols-3">
            <div className="flex flex-col justify-between rounded-[10px] border border-[var(--brand-primary)]/25 bg-[#F0FDFA]/50 p-5 dark:bg-[#1E293B]">
              <div>
                <p className="text-xs font-extrabold tracking-wider text-[var(--brand-primary)] uppercase">
                  Overall Score
                </p>
                <div className="mt-2 flex items-baseline gap-2">
                  <span className="text-5xl font-black">{data.overall_score}</span>
                  <span className="text-sm font-bold opacity-60">/ 100</span>
                </div>
                <p className="mt-2 inline-flex items-center gap-1 text-xs font-bold text-emerald-700 dark:text-emerald-400">
                  <TrendingUp className="h-3.5 w-3.5" aria-hidden="true" />
                  +{data.trend_delta} pts this cycle
                </p>
              </div>
              <div className="mt-4 h-2.5 w-full overflow-hidden rounded-full bg-[var(--brand-ink)]/10 dark:bg-white/10">
                <div
                  className="h-full rounded-full bg-[var(--brand-primary)] transition-all"
                  style={{ width: `${Math.min(100, Math.max(0, data.overall_score))}%` }}
                />
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-2 lg:col-span-2">
              {data.pillars.map((pillar) => (
                <div
                  key={pillar.key}
                  className="rounded-[10px] border border-[var(--brand-ink)]/10 bg-white p-4 dark:border-white/10 dark:bg-[#090D16]"
                >
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-xs font-bold">{pillar.label}</p>
                    <span className="text-sm font-black text-[var(--brand-primary)]">
                      {pillar.score}/{pillar.max_score}
                    </span>
                  </div>
                  <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-[var(--brand-ink)]/10 dark:bg-white/10">
                    <div
                      className="h-full rounded-full bg-[var(--brand-primary)]"
                      style={{ width: `${Math.min(100, pillar.score)}%` }}
                    />
                  </div>
                  <p className="mt-2 text-[11px] opacity-70">{pillar.summary}</p>
                </div>
              ))}
            </div>
          </div>
        ) : (
          <p className="text-xs opacity-70">Unable to load marketing score right now.</p>
        )}
      </PulseCard>

      {data && data.action_plan.length > 0 ? (
        <PulseCard title="Prioritized Action Plan" eyebrow="RECOMMENDED NEXT STEPS">
          <div className="space-y-3">
            {data.action_plan.map((item) => (
              <div
                key={item.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-[8px] border border-[var(--brand-ink)]/10 bg-[#F8FAFC] p-4 dark:border-white/10 dark:bg-[#1E293B]"
              >
                <div className="flex items-start gap-3">
                  <Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-[var(--brand-primary)]" aria-hidden="true" />
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-sm font-bold">{item.title}</h3>
                      <span className="rounded bg-[var(--brand-primary)]/10 px-2 py-0.5 text-[10px] font-extrabold text-[var(--brand-primary)] uppercase">
                        +{item.impact_points} pts • {item.priority}
                      </span>
                    </div>
                    <p className="mt-1 text-xs opacity-75">{item.description}</p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => onNavigate(item.target_tab)}
                  className="inline-flex min-h-9 items-center gap-1.5 rounded-[6px] bg-[var(--brand-ink)] px-3 py-1.5 text-xs font-bold text-white hover:bg-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)] dark:hover:bg-[var(--brand-primary)] dark:hover:text-white"
                >
                  Take Action
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              </div>
            ))}
          </div>
        </PulseCard>
      ) : (
        <PulseCard title="Action Plan Complete" eyebrow="STATUS">
          <p className="flex items-center gap-2 text-xs font-semibold text-emerald-700 dark:text-emerald-400">
            <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
            All core marketing channels and profile checks are configured.
          </p>
        </PulseCard>
      )}
    </div>
  );
}
