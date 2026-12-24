"use client";

import type {
  LandingPageCroAnalyzeResponseDTO,
  LandingPageCroTipDTO,
  SeoWebsiteDTO,
} from "@damco/ts-types";
import { FormErrorBanner, PulseCard, StatusBadge, apiRequest } from "@damco/ui";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Check, Copy, ExternalLink, Flame, Sparkles } from "lucide-react";
import React, { useState } from "react";

interface LandingPageCroViewProps {
  accessToken: string | null;
  businesses: Array<{ id: string; name: string }>;
  selectedBusinessId: string;
  selectedWebsiteId: string;
  websites: SeoWebsiteDTO[];
}

const DIMENSION_LABELS: Record<string, string> = {
  value_proposition: "Value Proposition",
  messaging_clarity: "Messaging Clarity",
  cta_effectiveness: "CTA Effectiveness",
  trust_and_social_proof: "Trust & Social Proof",
  friction_and_ux: "Friction & UX",
};

export function LandingPageCroView({
  accessToken,
  businesses,
  selectedBusinessId,
  selectedWebsiteId,
  websites,
}: LandingPageCroViewProps): React.ReactElement {
  const qc = useQueryClient();
  const [url, setUrl] = useState("");
  const [targetAudience, setTargetAudience] = useState("");
  const [conversionGoal, setConversionGoal] = useState("");
  const [saveRecommendations, setSaveRecommendations] = useState(true);
  const [copiedRank, setCopiedRank] = useState<number | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [result, setResult] = useState<LandingPageCroAnalyzeResponseDTO | null>(null);

  const effectiveBusinessId = selectedBusinessId || businesses[0]?.id || "";

  const analyzeMutation = useMutation({
    mutationFn: async () => {
      setErrorMsg(null);
      return (
        await apiRequest<LandingPageCroAnalyzeResponseDTO>("/api/v1/seo/landing-page/analyze", {
          method: "POST",
          accessToken,
          body: {
            business_id: effectiveBusinessId,
            website_id: selectedWebsiteId || null,
            url: url.trim(),
            target_audience: targetAudience.trim() || null,
            conversion_goal: conversionGoal.trim() || null,
            provider_key: "openai",
            model_key: "gpt-4o",
            save_recommendations: saveRecommendations,
          },
        })
      ).data;
    },
    onSuccess: (data) => {
      setResult(data);
      if (data.saved_recommendation_ids.length > 0) {
        void qc.invalidateQueries({ queryKey: ["seo-recommendations"] });
      }
    },
    onError: (err: Error) => {
      setErrorMsg(err.message || "Failed to analyze landing page.");
    },
  });

  const handleCopy = async (tip: LandingPageCroTipDTO): Promise<void> => {
    if (!tip.copy_rewrite) return;
    try {
      await navigator.clipboard.writeText(tip.copy_rewrite);
      setCopiedRank(tip.rank);
      setTimeout(() => setCopiedRank((prev) => (prev === tip.rank ? null : prev)), 2000);
    } catch {
      // Clipboard unavailable in restricted context
    }
  };

  return (
    <div className="space-y-6" data-testid="landing-page-cro-view">
      <PulseCard
        eyebrow="OPENAI CRO AUDIT & ROAST"
        title="Analyze Landing Page & Get 10 Optimization Tips"
      >
        <p className="mb-4 text-sm text-slate-600 dark:text-slate-300">
          Fetch any public landing page safely, evaluate above-the-fold messaging, CTAs, and
          conversion friction with OpenAI, and generate 10 prioritized CRO recommendations.
        </p>

        {errorMsg && <FormErrorBanner message={errorMsg} />}

        <div className="grid gap-4 md:grid-cols-2">
          <div className="md:col-span-2">
            <label
              htmlFor="cro-landing-url"
              className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-600 dark:text-slate-300"
            >
              Public Landing Page URL
            </label>
            <input
              id="cro-landing-url"
              type="url"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              placeholder="https://example.com/pricing"
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-blue-500 focus:outline-none dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
            />
          </div>

          <div>
            <label
              htmlFor="cro-target-audience"
              className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-600 dark:text-slate-300"
            >
              Target Audience (optional)
            </label>
            <input
              id="cro-target-audience"
              type="text"
              value={targetAudience}
              onChange={(e) => setTargetAudience(e.target.value)}
              placeholder="e.g., B2B SaaS marketing directors"
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-blue-500 focus:outline-none dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
            />
          </div>

          <div>
            <label
              htmlFor="cro-conversion-goal"
              className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-600 dark:text-slate-300"
            >
              Conversion Goal (optional)
            </label>
            <input
              id="cro-conversion-goal"
              type="text"
              value={conversionGoal}
              onChange={(e) => setConversionGoal(e.target.value)}
              placeholder="e.g., Book a demo or start 14-day trial"
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-blue-500 focus:outline-none dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
            />
          </div>
        </div>

        <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
          <label className="flex items-center gap-2 text-sm text-slate-700 dark:text-slate-300">
            <input
              type="checkbox"
              checked={saveRecommendations}
              onChange={(e) => setSaveRecommendations(e.target.checked)}
              className="h-4 w-4 rounded border-slate-300"
            />
            <span>
              Save 10 optimization tips to SEO Recommendations
              {selectedWebsiteId && websites.length > 0 ? " (linked to selected website)" : ""}
            </span>
          </label>

          <button
            type="button"
            disabled={!effectiveBusinessId || !url.trim() || analyzeMutation.isPending}
            onClick={() => analyzeMutation.mutate()}
            data-testid="run-landing-page-cro-btn"
            className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50 dark:bg-blue-600 dark:hover:bg-blue-500"
          >
            <Sparkles className="h-4 w-4" />
            {analyzeMutation.isPending ? "Analyzing Landing Page..." : "Analyze Landing Page"}
          </button>
        </div>
      </PulseCard>

      {result && (
        <div className="space-y-6" data-testid="landing-page-cro-results">
          <div className="grid gap-4 lg:grid-cols-3">
            <PulseCard eyebrow="CRO SCORE" title={`${result.overall_score} / 100`}>
              <div className="mb-3 flex flex-wrap items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
                <StatusBadge
                  status={
                    result.overall_score >= 75
                      ? "HEALTHY"
                      : result.overall_score >= 50
                        ? "NEEDS_OPTIMIZATION"
                        : "HIGH_FRICTION"
                  }
                />
                <span>
                  {result.provider_key} ({result.model_key}) · {result.response_time_ms} ms
                </span>
              </div>
              <div className="space-y-2.5">
                {Object.entries(result.dimension_scores).map(([key, score]) => (
                  <div key={key}>
                    <div className="mb-1 flex justify-between text-xs font-medium text-slate-700 dark:text-slate-300">
                      <span>{DIMENSION_LABELS[key] || key}</span>
                      <span>{score}/100</span>
                    </div>
                    <div className="h-2 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
                      <div
                        className="h-full rounded-full bg-blue-600 dark:bg-blue-500"
                        style={{ width: `${Math.min(100, Math.max(0, score))}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </PulseCard>

            <PulseCard
              eyebrow="CANDID CRO ROAST"
              title="Executive Conversion Critique"
              className="lg:col-span-2"
            >
              <div className="mb-3 flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
                <Flame className="h-4 w-4 text-amber-500" />
                <a
                  href={result.final_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 underline hover:text-blue-600"
                >
                  {result.final_url}
                  <ExternalLink className="h-3 w-3" />
                </a>
                {result.saved_recommendation_ids.length > 0 && (
                  <span className="rounded bg-emerald-100 px-2 py-0.5 font-medium text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
                    Saved {result.saved_recommendation_ids.length} recommendations
                  </span>
                )}
              </div>
              <p className="mb-4 text-sm leading-relaxed text-slate-800 dark:text-slate-200">
                {result.roast_summary}
              </p>
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <h4 className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-emerald-700 dark:text-emerald-400">
                    What Works
                  </h4>
                  <ul className="list-disc space-y-1 pl-4 text-xs text-slate-700 dark:text-slate-300">
                    {result.strengths.map((item, idx) => (
                      <li key={idx}>{item}</li>
                    ))}
                  </ul>
                </div>
                <div>
                  <h4 className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-rose-700 dark:text-rose-400">
                    Critical Blockers
                  </h4>
                  <ul className="list-disc space-y-1 pl-4 text-xs text-slate-700 dark:text-slate-300">
                    {result.critical_blockers.map((item, idx) => (
                      <li key={idx}>{item}</li>
                    ))}
                  </ul>
                </div>
              </div>
            </PulseCard>
          </div>

          <PulseCard
            eyebrow="ACTIONABLE CRO PLAYBOOK"
            title={`Top ${result.optimization_tips.length} Optimization Tips`}
          >
            <div className="space-y-4">
              {result.optimization_tips.map((tip) => (
                <div
                  key={tip.rank}
                  className="rounded-lg border border-slate-200 bg-slate-50/70 p-4 dark:border-slate-800 dark:bg-slate-900/50"
                >
                  <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-slate-900 text-xs font-bold text-white dark:bg-blue-600">
                        {tip.rank}
                      </span>
                      <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
                        {tip.title}
                      </h3>
                      <span className="rounded bg-slate-200 px-2 py-0.5 text-xs font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                        {tip.category}
                      </span>
                    </div>
                    <StatusBadge status={`${tip.impact}_IMPACT`} />
                  </div>
                  <p className="mb-1.5 text-xs text-slate-600 dark:text-slate-400">
                    <strong className="text-slate-800 dark:text-slate-200">Issue:</strong>{" "}
                    {tip.current_issue}
                  </p>
                  <p className="mb-2 text-xs text-slate-700 dark:text-slate-300">
                    <strong className="text-slate-900 dark:text-slate-100">Fix:</strong>{" "}
                    {tip.recommended_fix}
                  </p>
                  {tip.copy_rewrite && (
                    <div className="flex items-center justify-between gap-2 rounded border border-slate-200 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-950">
                      <span className="font-mono text-slate-800 dark:text-slate-200">
                        {tip.copy_rewrite}
                      </span>
                      <button
                        type="button"
                        onClick={() => void handleCopy(tip)}
                        className="inline-flex shrink-0 items-center gap-1 rounded px-2 py-1 text-xs font-medium text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
                      >
                        {copiedRank === tip.rank ? (
                          <>
                            <Check className="h-3.5 w-3.5 text-emerald-600" />
                            Copied
                          </>
                        ) : (
                          <>
                            <Copy className="h-3.5 w-3.5" />
                            Copy
                          </>
                        )}
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </PulseCard>
        </div>
      )}
    </div>
  );
}
