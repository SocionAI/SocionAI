"use client";

import type { AiGeneratedMediaAssetDTO } from "@socion/ts-types";
import { PulseCard, StatusBadge, apiRequest } from "@socion/ui";
import Image from "next/image";
import React from "react";
import { IMAGE_FORMATS } from "./constants";

export interface StudioImageTabProps {
  imageIdea: string;
  setImageIdea: (value: string) => void;
  imagePrompt: string;
  setImagePrompt: (value: string) => void;
  imageFormat: string;
  setImageFormat: (value: string) => void;
  imageStyle: string;
  setImageStyle: (value: string) => void;
  imageVariations: number;
  setImageVariations: (value: number) => void;
  saveToBrandAssets: boolean;
  setSaveToBrandAssets: (value: boolean) => void;
  mediaAssets: AiGeneratedMediaAssetDTO[];
  busy: boolean;
  authOpts: { accessToken: string | null; organizationId: string | null };
  onEnhanceImagePrompt: () => void;
  onGenerateImages: (e: React.FormEvent) => void;
  onSaveFeedback: (message: string) => void;
  onError: (err: unknown, fallback: string) => void;
  onRefreshStudio: () => Promise<void>;
}

export function StudioImageTab({
  imageIdea,
  setImageIdea,
  imagePrompt,
  setImagePrompt,
  imageFormat,
  setImageFormat,
  imageStyle,
  setImageStyle,
  imageVariations,
  setImageVariations,
  saveToBrandAssets,
  setSaveToBrandAssets,
  mediaAssets,
  busy,
  authOpts,
  onEnhanceImagePrompt,
  onGenerateImages,
  onSaveFeedback,
  onError,
  onRefreshStudio,
}: StudioImageTabProps): React.ReactElement {
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <PulseCard
        title="AI Image Studio (Silo S3 + C2PA Provenance)"
        eyebrow="Aspect Ratio Presets · Customer Brand Palette Prompt Enhancer"
        data-testid="ai-image-studio-card"
        hint={{
          what: "Displays and manages ai image studio (silo s3 + c2pa provenance) controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes ai image studio (silo s3 + c2pa provenance) governance and day-to-day workflow execution.",
        }}
      >
        <form onSubmit={onGenerateImages} className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-bold uppercase">Brief Concept (For Enhancer)</label>
            <div className="flex gap-2">
              <input
                value={imageIdea}
                onChange={(e) => setImageIdea(e.target.value)}
                className="flex-1 rounded-[6px] border border-[#D4C8BE] px-3 py-2 text-sm dark:border-[#334155] dark:bg-[var(--brand-ink)] dark:text-white"
              />
              <button
                type="button"
                disabled={busy}
                onClick={onEnhanceImagePrompt}
                data-testid="ai-enhance-image-prompt-btn"
                className="rounded-[6px] bg-[var(--brand-ink)] px-3 py-2 text-xs font-bold text-white"
              >
                Enhance Prompt
              </button>
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-bold uppercase">Studio Image Prompt</label>
            <textarea
              rows={3}
              value={imagePrompt}
              onChange={(e) => setImagePrompt(e.target.value)}
              data-testid="ai-image-prompt-input"
              className="w-full rounded-[6px] border border-[#D4C8BE] p-2.5 text-sm dark:border-[#334155] dark:bg-[var(--brand-ink)] dark:text-white"
            />
          </div>

          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="mb-1 block text-xs font-bold uppercase">Format Preset</label>
              <select
                value={imageFormat}
                onChange={(e) => setImageFormat(e.target.value)}
                data-testid="ai-image-format-select"
                className="w-full rounded-[6px] border border-[#D4C8BE] px-2 py-2 text-xs dark:border-[#334155] dark:bg-[var(--brand-ink)] dark:text-white"
              >
                {IMAGE_FORMATS.map((f) => (
                  <option key={f} value={f}>
                    {f}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-bold uppercase">Style</label>
              <input
                value={imageStyle}
                onChange={(e) => setImageStyle(e.target.value)}
                className="w-full rounded-[6px] border border-[#D4C8BE] px-2 py-2 text-xs dark:border-[#334155] dark:bg-[var(--brand-ink)] dark:text-white"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-bold uppercase">Count (1-3)</label>
              <input
                type="number"
                min={1}
                max={3}
                value={imageVariations}
                onChange={(e) => setImageVariations(Number(e.target.value) || 1)}
                className="w-full rounded-[6px] border border-[#D4C8BE] px-2 py-2 text-xs dark:border-[#334155] dark:bg-[var(--brand-ink)] dark:text-white"
              />
            </div>
          </div>

          <label className="flex items-center gap-2 text-xs font-semibold">
            <input
              type="checkbox"
              checked={saveToBrandAssets}
              onChange={(e) => setSaveToBrandAssets(e.target.checked)}
            />
            Automatically register output in Business Brand Assets
          </label>

          <button
            type="submit"
            disabled={busy}
            data-testid="ai-generate-image-btn"
            className="w-full rounded-[6px] bg-[var(--brand-primary)] px-4 py-2.5 text-sm font-bold text-white"
          >
            {busy ? "Generating Creative Visual..." : "Generate Creative Image"}
          </button>
        </form>
      </PulseCard>

      <PulseCard
        title={`Creative Visual Gallery (${mediaAssets.length})`}
        eyebrow="Presigned S3 URLs · AI Provenance Tagged"
        data-testid="ai-media-gallery-card"
        hint={{
          what: "Displays and manages presigned s3 urls · ai provenance tagged controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes presigned s3 urls · ai provenance tagged governance and day-to-day workflow execution.",
        }}
      >
        {mediaAssets.length === 0 ? (
          <p className="text-sm text-[#756D65]">No creative images generated yet.</p>
        ) : (
          <div className="grid gap-4 sm:grid-cols-2">
            {mediaAssets.map((m) => (
              <div
                key={m.id}
                className="rounded-[6px] border border-[#CBD5E1] p-3 text-xs dark:border-[#334155]"
                data-testid={`ai-media-item-${m.id}`}
              >
                {m.presigned_url && (
                  <Image
                    src={m.presigned_url}
                    alt={m.title}
                    width={m.width}
                    height={m.height}
                    unoptimized
                    className="mb-2 h-36 w-full rounded object-cover border border-[#CBD5E1]"
                  />
                )}
                <p className="font-bold text-[var(--brand-ink)] dark:text-white">{m.title}</p>
                <p className="text-[#756D65]">
                  {m.format_preset} · {m.width}x{m.height} · {m.provider_key}
                </p>
                <div className="mt-2 flex items-center justify-between gap-2">
                  <StatusBadge status={m.status} />
                  {!m.brand_asset_id && (
                    <button
                      type="button"
                      onClick={() =>
                        void (async () => {
                          try {
                            await apiRequest<AiGeneratedMediaAssetDTO>(
                              `/api/v1/ai/media/${m.id}/save-to-brand-assets`,
                              { method: "POST", ...authOpts }
                            );
                            onSaveFeedback("Saved creative image into Business Brand Assets.");
                            await onRefreshStudio();
                          } catch (err) {
                            onError(err, "Failed to save to Brand Assets.");
                          }
                        })()
                      }
                      className="rounded bg-[var(--brand-ink)] px-2 py-1 font-semibold text-white"
                    >
                      Save to Brand Kit
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </PulseCard>
    </div>
  );
}
