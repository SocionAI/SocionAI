"use client";

import type { AiGeneratedContentDTO, AiPromptSummaryDTO } from "@socion/ts-types";
import { Button, PulseCard, StatusBadge } from "@socion/ui";
import { Sparkles } from "lucide-react";
import React from "react";
import { SOCIAL_PLATFORMS, VOICE_PRESETS } from "./constants";

export interface StudioSocialTabProps {
  topic: string;
  setTopic: (value: string) => void;
  multiPlatformEnabled: boolean;
  setMultiPlatformEnabled: (value: boolean) => void;
  selectedPromptId: string;
  setSelectedPromptId: (value: string) => void;
  prompts: AiPromptSummaryDTO[];
  targetPlatforms: string[];
  setTargetPlatforms: React.Dispatch<React.SetStateAction<string[]>>;
  primaryPlatform: string;
  setPrimaryPlatform: (value: string) => void;
  toneOverride: string;
  setToneOverride: (value: string) => void;
  language: string;
  setLanguage: (value: string) => void;
  numVariants: number;
  setNumVariants: (value: number) => void;
  ctaInput: string;
  setCtaInput: (value: string) => void;
  busy: boolean;
  latestCopySummary: string | null;
  latestGenerated: AiGeneratedContentDTO[];
  onGenerateSocial: () => void;
  onSelectForRefine: (item: AiGeneratedContentDTO) => void;
}

export function StudioSocialTab({
  topic,
  setTopic,
  multiPlatformEnabled,
  setMultiPlatformEnabled,
  selectedPromptId,
  setSelectedPromptId,
  prompts,
  targetPlatforms,
  setTargetPlatforms,
  primaryPlatform,
  setPrimaryPlatform,
  toneOverride,
  setToneOverride,
  language,
  setLanguage,
  numVariants,
  setNumVariants,
  ctaInput,
  setCtaInput,
  busy,
  latestCopySummary,
  latestGenerated,
  onGenerateSocial,
  onSelectForRefine,
}: StudioSocialTabProps): React.ReactElement {
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <PulseCard
        title="Social Media & Omnichannel Copy Generator"
        eyebrow="Platform Character & Hashtag Guardrails Enforced"
        data-testid="ai-social-generator-card"
        hint={{
          what: "Displays and manages social media & omnichannel copy generator controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes social media & omnichannel copy generator governance and day-to-day workflow execution.",
        }}
      >
        <div className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-bold uppercase">Topic or Campaign Brief</label>
            <textarea
              rows={3}
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
              data-testid="ai-topic-input"
              className="w-full rounded-[6px] border border-[#D4C8BE] p-2.5 text-sm dark:border-[#334155] dark:bg-[var(--brand-ink)] dark:text-white"
            />
          </div>

          <div className="flex items-center justify-between gap-2">
            <label className="flex items-center gap-2 text-xs font-bold uppercase">
              <input
                type="checkbox"
                checked={multiPlatformEnabled}
                onChange={(e) => setMultiPlatformEnabled(e.target.checked)}
                data-testid="ai-multiplatform-toggle"
              />
              Generate Multi-Platform Adaptations Together
            </label>
            <select
              value={selectedPromptId}
              onChange={(e) => setSelectedPromptId(e.target.value)}
              className="rounded-[6px] border border-[#D4C8BE] px-2 py-1 text-xs dark:border-[#334155] dark:bg-[var(--brand-ink)] dark:text-white"
            >
              <option value="">Default System Template</option>
              {prompts.map((pr) => (
                <option key={pr.id} value={pr.id}>
                  {pr.name} {pr.is_system_builtin ? "(Built-in)" : `(v${pr.active_version_number})`}
                </option>
              ))}
            </select>
          </div>

          {multiPlatformEnabled ? (
            <div className="flex flex-wrap gap-2">
              {SOCIAL_PLATFORMS.map((p) => {
                const active = targetPlatforms.includes(p);
                return (
                  <button
                    key={p}
                    type="button"
                    onClick={() =>
                      setTargetPlatforms((prev) =>
                        prev.includes(p) ? prev.filter((x) => x !== p) : [...prev, p]
                      )
                    }
                    data-testid={`ai-platform-chip-${p}`}
                    className={`rounded-full px-3 py-1 text-xs font-semibold border ${
                      active
                        ? "border-[var(--brand-primary)] bg-[var(--brand-primary)] text-white"
                        : "border-[#D4C8BE] text-[#4A433D] dark:border-[#334155] dark:text-[#C8C0B8]"
                    }`}
                  >
                    {p}
                  </button>
                );
              })}
            </div>
          ) : (
            <select
              value={primaryPlatform}
              onChange={(e) => setPrimaryPlatform(e.target.value)}
              className="w-full rounded-[6px] border border-[#D4C8BE] px-3 py-2 text-sm dark:border-[#334155] dark:bg-[var(--brand-ink)] dark:text-white"
            >
              {SOCIAL_PLATFORMS.map((p) => (
                <option key={p} value={p}>
                  {p}
                </option>
              ))}
            </select>
          )}

          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="mb-1 block text-xs font-bold uppercase">Tone</label>
              <select
                value={toneOverride}
                onChange={(e) => setToneOverride(e.target.value)}
                className="w-full rounded-[6px] border border-[#D4C8BE] px-2 py-2 text-xs dark:border-[#334155] dark:bg-[var(--brand-ink)] dark:text-white"
              >
                {VOICE_PRESETS.map((v) => (
                  <option key={v} value={v}>
                    {v}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-bold uppercase">Language</label>
              <input
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
                className="w-full rounded-[6px] border border-[#D4C8BE] px-2 py-2 text-xs dark:border-[#334155] dark:bg-[var(--brand-ink)] dark:text-white"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-bold uppercase">Variants (1-3)</label>
              <input
                type="number"
                min={1}
                max={3}
                value={numVariants}
                onChange={(e) => setNumVariants(Number(e.target.value) || 1)}
                data-testid="ai-variants-input"
                className="w-full rounded-[6px] border border-[#D4C8BE] px-2 py-2 text-xs dark:border-[#334155] dark:bg-[var(--brand-ink)] dark:text-white"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-bold uppercase">Call To Action (Optional)</label>
            <input
              value={ctaInput}
              onChange={(e) => setCtaInput(e.target.value)}
              className="w-full rounded-[6px] border border-[#D4C8BE] px-3 py-2 text-sm dark:border-[#334155] dark:bg-[var(--brand-ink)] dark:text-white"
            />
          </div>

          <Button
            loading={busy}
            loadingLabel="Generating drafts"
            onClick={onGenerateSocial}
            data-testid="ai-generate-social-btn"
            icon={<Sparkles />}
            fullWidth
          >
            {busy ? "Generating Editable Drafts..." : "Generate Social Drafts"}
          </Button>
        </div>
      </PulseCard>

      <PulseCard
        title="Generated Draft Output & Quick Refinements"
        eyebrow="Saved Directly as Editable DRAFT · Claims Flagged Automatically"
        data-testid="ai-generated-output-card"
        hint={{
          what: "Displays and manages generated draft output & quick refinements controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes generated draft output & quick refinements governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
        {latestCopySummary && (
          <p className="mb-3 rounded bg-[#F0FDFA] px-3 py-2 text-xs font-medium text-[var(--brand-ink)]">
            {latestCopySummary}
          </p>
        )}
        {latestGenerated.length === 0 ? (
          <p className="text-sm text-[#756D65]">
            Run a generation request to inspect multi-platform variants, hashtags, and guardrail notices.
          </p>
        ) : (
          <div className="space-y-4">
            {latestGenerated.map((item) => (
              <div
                key={item.id}
                className="rounded-[6px] border border-[#CBD5E1] p-3 dark:border-[#334155]"
                data-testid={`ai-generated-card-${item.platform}`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-bold text-sm uppercase text-[var(--brand-primary)]">
                    {item.platform} · {item.content_type}
                  </span>
                  <div className="flex items-center gap-2">
                    <StatusBadge status={item.status} />
                    <span className="text-xs text-[#756D65]">v{item.current_version_number}</span>
                  </div>
                </div>
                {item.headline && (
                  <p className="mt-1 font-semibold text-sm text-[var(--brand-ink)] dark:text-white">
                    {item.headline}
                  </p>
                )}
                <p className="mt-2 whitespace-pre-wrap text-sm text-[#3A332D] dark:text-[#CBD5E1]">
                  {item.body_text}
                </p>
                {item.hashtags_json.length > 0 && (
                  <p className="mt-2 text-xs text-[#756D65]">{item.hashtags_json.join(" ")}</p>
                )}
                {item.claims_requiring_verification_json.length > 0 && (
                  <p className="mt-2 rounded bg-[#FFF4E5] px-2 py-1 text-xs text-[#B25E09]">
                    Claims needing verification:{" "}
                    {item.claims_requiring_verification_json.join(", ")}
                  </p>
                )}
                {item.guardrail_warnings_json.length > 0 && (
                  <p className="mt-1 text-xs text-[#B25E09]">
                    {item.guardrail_warnings_json.join(" ")}
                  </p>
                )}
                <div className="mt-2 flex gap-2">
                  <button
                    type="button"
                    onClick={() => onSelectForRefine(item)}
                    className="rounded bg-[var(--brand-ink)] px-2.5 py-1 text-xs font-semibold text-white"
                  >
                    Refine & View Versions
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </PulseCard>
    </div>
  );
}
