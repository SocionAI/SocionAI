"use client";

import type {
  AiBrandVoiceProfileDTO,
  AiPromptSummaryDTO,
  AiPromptVersionDTO,
} from "@socion/ts-types";
import { PulseCard, apiRequest } from "@socion/ui";
import React from "react";
import { VOICE_PRESETS } from "./constants";

export interface StudioTemplatesVoicesTabProps {
  canManagePrompts: boolean;
  selectedBusinessId: string;
  promptNameInput: string;
  setPromptNameInput: (value: string) => void;
  promptCatInput: string;
  setPromptCatInput: (value: string) => void;
  promptUserTplInput: string;
  setPromptUserTplInput: (value: string) => void;
  promptTestTopic: string;
  setPromptTestTopic: (value: string) => void;
  promptTestPreview: string | null;
  setPromptTestPreview: (value: string | null) => void;
  prompts: AiPromptSummaryDTO[];
  selectedPromptVersions: AiPromptVersionDTO[];
  setSelectedPromptVersions: (value: AiPromptVersionDTO[]) => void;
  voiceNameInput: string;
  setVoiceNameInput: (value: string) => void;
  voicePresetInput: string;
  setVoicePresetInput: (value: string) => void;
  voiceRestrictedInput: string;
  setVoiceRestrictedInput: (value: string) => void;
  voiceClaimsInput: string;
  setVoiceClaimsInput: (value: string) => void;
  voices: AiBrandVoiceProfileDTO[];
  authOpts: { accessToken: string | null; organizationId: string | null };
  onFeedback: (message: string) => void;
  onError: (err: unknown, fallback: string) => void;
  onRefreshStudio: () => Promise<void>;
}

export function StudioTemplatesVoicesTab({
  canManagePrompts,
  selectedBusinessId,
  promptNameInput,
  setPromptNameInput,
  promptCatInput,
  setPromptCatInput,
  promptUserTplInput,
  setPromptUserTplInput,
  promptTestTopic,
  setPromptTestTopic,
  promptTestPreview,
  setPromptTestPreview,
  prompts,
  selectedPromptVersions,
  setSelectedPromptVersions,
  voiceNameInput,
  setVoiceNameInput,
  voicePresetInput,
  setVoicePresetInput,
  voiceRestrictedInput,
  setVoiceRestrictedInput,
  voiceClaimsInput,
  setVoiceClaimsInput,
  voices,
  authOpts,
  onFeedback,
  onError,
  onRefreshStudio,
}: StudioTemplatesVoicesTabProps): React.ReactElement {
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <PulseCard
        title="Prompt Template Library"
        eyebrow="Confidential Built-in System Instructions Hidden · Tenant Versioning & Rollback"
        data-testid="ai-prompts-card"
        hint={{
          what: "Displays and manages prompt template library controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes prompt template library governance and day-to-day workflow execution.",
        }}
      >
        {canManagePrompts && (
          <div className="mb-4 space-y-2 rounded border border-[#CBD5E1] p-3 dark:border-[#334155]">
            <input
              value={promptNameInput}
              onChange={(e) => setPromptNameInput(e.target.value)}
              placeholder="Custom template name..."
              data-testid="ai-prompt-name-input"
              className="w-full rounded border border-[#D4C8BE] px-2.5 py-1.5 text-xs dark:border-[#334155] dark:bg-[var(--brand-ink)]"
            />
            <div className="grid grid-cols-2 gap-2">
              <select
                value={promptCatInput}
                onChange={(e) => setPromptCatInput(e.target.value)}
                className="rounded border border-[#D4C8BE] px-2 py-1.5 text-xs dark:border-[#334155] dark:bg-[var(--brand-ink)]"
              >
                <option value="SOCIAL_POST">SOCIAL_POST</option>
                <option value="BLOG_ARTICLE">BLOG_ARTICLE</option>
                <option value="SEO_CONTENT">SEO_CONTENT</option>
                <option value="ADVERTISING_COPY">ADVERTISING_COPY</option>
                <option value="WHATSAPP_DRAFT">WHATSAPP_DRAFT</option>
                <option value="VIDEO_SCRIPT">VIDEO_SCRIPT</option>
              </select>
              <button
                type="button"
                onClick={() =>
                  void (async () => {
                    if (!promptNameInput.trim()) return;
                    try {
                      await apiRequest<AiPromptSummaryDTO>("/api/v1/ai/prompts", {
                        method: "POST",
                        ...authOpts,
                        body: {
                          business_id: selectedBusinessId || null,
                          name: promptNameInput.trim(),
                          category: promptCatInput,
                          user_instructions: promptUserTplInput,
                          variables: ["topic", "platform", "audience", "tone"],
                        },
                      });
                      setPromptNameInput("");
                      onFeedback("Custom prompt template created (v1).");
                      await onRefreshStudio();
                    } catch (err) {
                      onError(err, "Failed to create prompt template.");
                    }
                  })()
                }
                data-testid="ai-create-prompt-btn"
                className="rounded bg-[var(--brand-primary)] px-3 py-1.5 text-xs font-bold text-white"
              >
                Save Prompt Template
              </button>
            </div>
            <textarea
              rows={2}
              value={promptUserTplInput}
              onChange={(e) => setPromptUserTplInput(e.target.value)}
              className="w-full rounded border border-[#D4C8BE] p-2 text-xs dark:border-[#334155] dark:bg-[var(--brand-ink)]"
            />
          </div>
        )}

        <div className="mb-3 flex gap-2">
          <input
            value={promptTestTopic}
            onChange={(e) => setPromptTestTopic(e.target.value)}
            placeholder="Dry-run test topic..."
            className="flex-1 rounded border border-[#D4C8BE] px-2.5 py-1 text-xs dark:border-[#334155] dark:bg-[var(--brand-ink)]"
          />
        </div>

        {promptTestPreview && (
          <div className="mb-3 rounded bg-[#F0FDFA] p-2.5 text-xs text-[var(--brand-ink)]">
            <p className="font-bold">Dry-Run Output:</p>
            <p className="mt-1">{promptTestPreview}</p>
          </div>
        )}

        <div className="max-h-72 space-y-2 overflow-y-auto">
          {prompts.map((pr) => (
            <div
              key={pr.id}
              className="rounded border border-[#CBD5E1] p-2.5 text-xs dark:border-[#334155]"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-bold">{pr.name}</span>
                <span className="rounded bg-[#F3EFEA] px-2 py-0.5 text-[10px]">
                  {pr.is_system_builtin ? "Built-in · Sys Prompt Protected" : `Custom v${pr.active_version_number}`}
                </span>
              </div>
              <p className="mt-1 text-[#756D65]">{pr.user_instructions}</p>
              <div className="mt-2 flex gap-2">
                <button
                  type="button"
                  onClick={() =>
                    void (async () => {
                      if (!selectedBusinessId) return;
                      try {
                        const res = await apiRequest<{ preview_text: string }>(
                          `/api/v1/ai/prompts/${pr.id}/test`,
                          {
                            method: "POST",
                            ...authOpts,
                            body: {
                              business_id: selectedBusinessId,
                              variables: { topic: promptTestTopic, platform: "instagram" },
                            },
                          }
                        );
                        setPromptTestPreview(res.data.preview_text);
                      } catch (err) {
                        onError(err, "Prompt test failed.");
                      }
                    })()
                  }
                  className="rounded bg-[var(--brand-ink)] px-2 py-1 text-[11px] font-semibold text-white"
                >
                  Dry-Run Test
                </button>
                {!pr.is_system_builtin && (
                  <button
                    type="button"
                    onClick={() =>
                      void (async () => {
                        const vers = await apiRequest<AiPromptVersionDTO[]>(
                          `/api/v1/ai/prompts/${pr.id}/versions`,
                          authOpts
                        );
                        setSelectedPromptVersions(vers.data);
                      })()
                    }
                    className="rounded border border-[#D4C8BE] px-2 py-1 text-[11px]"
                  >
                    Versions
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
        {selectedPromptVersions.length > 0 && (
          <p className="mt-2 text-xs text-[#756D65]">
            Loaded {selectedPromptVersions.length} immutable prompt template version(s).
          </p>
        )}
      </PulseCard>

      <PulseCard
        title="Brand Voice & Terminology Guardrails"
        eyebrow="Restricted Forbidden Words · Approved Claims · Voice Presets"
        data-testid="ai-brand-voices-card"
        hint={{
          what: "Displays and manages brand voice & terminology guardrails controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes brand voice & terminology guardrails governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
        {canManagePrompts && (
          <div className="mb-4 space-y-2 rounded border border-[#CBD5E1] p-3 dark:border-[#334155]">
            <div className="grid grid-cols-2 gap-2">
              <input
                value={voiceNameInput}
                onChange={(e) => setVoiceNameInput(e.target.value)}
                placeholder="Voice profile name..."
                data-testid="ai-voice-name-input"
                className="rounded border border-[#D4C8BE] px-2.5 py-1.5 text-xs dark:border-[#334155] dark:bg-[var(--brand-ink)]"
              />
              <select
                value={voicePresetInput}
                onChange={(e) => setVoicePresetInput(e.target.value)}
                className="rounded border border-[#D4C8BE] px-2 py-1.5 text-xs dark:border-[#334155] dark:bg-[var(--brand-ink)]"
              >
                {VOICE_PRESETS.map((v) => (
                  <option key={v} value={v}>
                    {v}
                  </option>
                ))}
              </select>
            </div>
            <input
              value={voiceRestrictedInput}
              onChange={(e) => setVoiceRestrictedInput(e.target.value)}
              placeholder="Forbidden words (comma-separated)..."
              className="w-full rounded border border-[#D4C8BE] px-2.5 py-1.5 text-xs dark:border-[#334155] dark:bg-[var(--brand-ink)]"
            />
            <input
              value={voiceClaimsInput}
              onChange={(e) => setVoiceClaimsInput(e.target.value)}
              placeholder="Approved claims (comma-separated)..."
              className="w-full rounded border border-[#D4C8BE] px-2.5 py-1.5 text-xs dark:border-[#334155] dark:bg-[var(--brand-ink)]"
            />
            <button
              type="button"
              onClick={() =>
                void (async () => {
                  if (!selectedBusinessId || !voiceNameInput.trim()) return;
                  try {
                    await apiRequest<AiBrandVoiceProfileDTO>("/api/v1/ai/brand-voices", {
                      method: "POST",
                      ...authOpts,
                      body: {
                        business_id: selectedBusinessId,
                        name: voiceNameInput.trim(),
                        voice_preset: voicePresetInput,
                        restricted_terminology: voiceRestrictedInput
                          .split(",")
                          .map((x) => x.trim())
                          .filter(Boolean),
                        approved_claims: voiceClaimsInput
                          .split(",")
                          .map((x) => x.trim())
                          .filter(Boolean),
                      },
                    });
                    setVoiceNameInput("");
                    onFeedback("Brand voice profile saved.");
                    await onRefreshStudio();
                  } catch (err) {
                    onError(err, "Failed to save brand voice profile.");
                  }
                })()
              }
              data-testid="ai-create-voice-btn"
              className="rounded bg-[var(--brand-primary)] px-3 py-1.5 text-xs font-bold text-white"
            >
              Save Brand Voice Profile
            </button>
          </div>
        )}

        <div className="space-y-2">
          {voices.map((v) => (
            <div
              key={v.id}
              className="rounded border border-[#CBD5E1] p-2.5 text-xs dark:border-[#334155]"
            >
              <p className="font-bold">
                {v.name} ({v.voice_preset})
              </p>
              <p className="text-[#756D65]">
                Forbidden Terms: {v.restricted_terminology_json.join(", ") || "None"} ·
                Approved Claims: {v.approved_claims_json.join(", ") || "None"}
              </p>
            </div>
          ))}
        </div>
      </PulseCard>
    </div>
  );
}
