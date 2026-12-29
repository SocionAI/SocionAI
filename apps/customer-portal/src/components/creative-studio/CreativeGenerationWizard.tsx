"use client";

import type {
  AiCreativeRecommendationsDTO,
  BrandAssetDTO,
  BrandGuidelineDTO,
  Business,
  CampaignSummary,
  CapableAiModelDTO,
  CreativeDocumentDTO,
  CreativeProjectDTO,
  PlatformFormatSpecDTO,
} from "@socion/ts-types";
import { ApiClientError, Button, PulseCard, apiRequest } from "@socion/ui";
import { Sparkles, Wand2 } from "lucide-react";
import Image from "next/image";
import React, { useState } from "react";

interface CreativeGenerationWizardProps {
  accessToken: string | null;
  activeOrgId: string | null;
  businesses: Business[];
  guidelines: BrandGuidelineDTO[];
  brandAssets: BrandAssetDTO[];
  formats: PlatformFormatSpecDTO[];
  projects: CreativeProjectDTO[];
  campaigns: CampaignSummary[];
  capableImageModels: CapableAiModelDTO[];
  onCreativeCreated: (doc: CreativeDocumentDTO) => void;
  onRefreshStudio: () => Promise<void>;
}

const CREATIVE_CATEGORIES = [
  "SOCIAL_MEDIA_CREATIVE",
  "MARKETING_BANNER",
  "ADVERTISEMENT",
  "PROMOTIONAL_GRAPHIC",
  "BUSINESS_ANNOUNCEMENT",
  "EVENT_CREATIVE",
  "PRODUCT_PROMOTION",
  "EMAIL_BANNER",
  "WEBSITE_BANNER",
  "CUSTOM",
];

const DESIGN_STYLES = [
  "editorial_photography",
  "minimalist_studio",
  "bold_typography",
  "warm_lifestyle",
  "corporate_clean",
  "festive_vibrant",
];

export function CreativeGenerationWizard({
  accessToken,
  activeOrgId,
  businesses,
  guidelines,
  brandAssets,
  formats,
  projects,
  campaigns,
  capableImageModels,
  onCreativeCreated,
  onRefreshStudio,
}: CreativeGenerationWizardProps): React.ReactElement {
  const authOpts = { accessToken, organizationId: activeOrgId };
  const [step, setStep] = useState<number>(1);
  const [businessId, setBusinessId] = useState<string>(businesses[0]?.id ?? "");
  const [guidelineId, setGuidelineId] = useState<string>("");
  const [creativeCategory, setCreativeCategory] = useState<string>("SOCIAL_MEDIA_CREATIVE");
  const [formatKey, setFormatKey] = useState<string>("INSTAGRAM_POST_SQUARE");
  const [customWidth, setCustomWidth] = useState<number>(1080);
  const [customHeight, setCustomHeight] = useState<number>(1080);
  const [useCustomDimensions, setUseCustomDimensions] = useState<boolean>(false);
  const [projectId, setProjectId] = useState<string>("");
  const [campaignId, setCampaignId] = useState<string>("");
  const [purpose, setPurpose] = useState<string>("Product Promotion");
  const [brief, setBrief] = useState<string>(
    "Launch our seasonal signature blend with warm natural lighting and crisp call-to-action."
  );
  const [designStyle, setDesignStyle] = useState<string>("editorial_photography");
  const [selectedAssetIds, setSelectedAssetIds] = useState<string[]>([]);
  const [headlineOverride, setHeadlineOverride] = useState<string>("");
  const [bodyOverride, setBodyOverride] = useState<string>("");
  const [ctaOverride, setCtaOverride] = useState<string>("Shop Collection");
  const [selectedModelKey, setSelectedModelKey] = useState<string>(
    capableImageModels[0]?.model_key ?? ""
  );
  const [generateImage, setGenerateImage] = useState<boolean>(true);
  const [saveToLibrary, setSaveToLibrary] = useState<boolean>(true);

  const [recs, setRecs] = useState<AiCreativeRecommendationsDTO | null>(null);
  const [generatedDoc, setGeneratedDoc] = useState<CreativeDocumentDTO | null>(null);
  const [generatedUrl, setGeneratedUrl] = useState<string | null>(null);
  const [busy, setBusy] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const activeBizId = businessId || businesses[0]?.id || "";
  const activeFormat = formats.find((f) => f.format_key === formatKey) ?? formats[0];
  const selectedModel = capableImageModels.find((m) => m.model_key === selectedModelKey);

  const toggleAsset = (id: string): void => {
    setSelectedAssetIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const handleGetRecommendations = async (): Promise<void> => {
    if (!activeBizId) return;
    setBusy(true);
    setErrorMsg(null);
    try {
      const res = await apiRequest<AiCreativeRecommendationsDTO>(
        "/api/v1/creative-studio/ai/recommendations",
        {
          method: "POST",
          ...authOpts,
          body: {
            business_id: activeBizId,
            brand_guideline_id: guidelineId || null,
            target_platform: activeFormat?.platform ?? "instagram",
            creative_category: creativeCategory,
            brief: brief.trim(),
            current_headline: headlineOverride || null,
            current_cta: ctaOverride || null,
          },
        }
      );
      setRecs(res.data);
      setNotice("AI creative recommendations generated using customer brand profile.");
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to fetch recommendations.");
    } finally {
      setBusy(false);
    }
  };

  const handleGenerate = async (): Promise<void> => {
    if (!activeBizId) return;
    setBusy(true);
    setErrorMsg(null);
    setNotice(null);
    try {
      const res = await apiRequest<{
        document: CreativeDocumentDTO;
        generated_media_url: string | null;
        ai_provider_key: string;
        ai_model_key: string;
      }>("/api/v1/creative-studio/wizard/generate", {
        method: "POST",
        ...authOpts,
        body: {
          business_id: activeBizId,
          brand_guideline_id: guidelineId || null,
          project_id: projectId || null,
          campaign_id: campaignId || null,
          creative_category: creativeCategory,
          target_platform: activeFormat?.platform ?? "instagram",
          purpose,
          brief: brief.trim(),
          design_style: designStyle,
          format_preset: useCustomDimensions ? "CUSTOM" : (activeFormat?.format_key ?? "INSTAGRAM_POST_SQUARE"),
          custom_width: useCustomDimensions ? customWidth : null,
          custom_height: useCustomDimensions ? customHeight : null,
          selected_brand_asset_ids: selectedAssetIds,
          headline_override: headlineOverride.trim() || null,
          body_override: bodyOverride.trim() || null,
          cta_override: ctaOverride.trim() || null,
          provider_key: selectedModel?.provider_key ?? null,
          model_key: selectedModel?.model_key ?? null,
          generate_ai_background_image: generateImage,
          save_to_media_library: saveToLibrary,
        },
      });
      setGeneratedDoc(res.data.document);
      setGeneratedUrl(res.data.generated_media_url);
      setStep(5);
      setNotice(`Generated creative '${res.data.document.title}' via ${res.data.ai_provider_key}.`);
      await onRefreshStudio();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to generate creative.");
    } finally {
      setBusy(false);
    }
  };

  const handleSubmitApproval = async (): Promise<void> => {
    if (!generatedDoc) return;
    setBusy(true);
    try {
      await apiRequest("/api/v1/approvals/instances/submit", {
        method: "POST",
        ...authOpts,
        body: {
          target_type: "CREATIVE_DOCUMENT",
          channel_entity_id: generatedDoc.id,
          submission_notes: `Submitted from AI Creative Wizard: ${generatedDoc.title}`,
        },
      });
      setNotice("Submitted generated creative for approval.");
      await onRefreshStudio();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Approval submission failed.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <PulseCard title="AI Creative Generation Wizard"
        hint={{
          what: "Displays and manages ai creative generation wizard controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes ai creative generation wizard governance and day-to-day workflow execution.",
        }}
      >
      <div className="mb-4 flex flex-wrap gap-2">
        {[
          { n: 1, label: "1. Brand & Format" },
          { n: 2, label: "2. Brief & Style" },
          { n: 3, label: "3. Assets & Copy" },
          { n: 4, label: "4. AI Model & Generate" },
          { n: 5, label: "5. Preview & Action" },
        ].map((item) => (
          <button
            key={item.n}
            type="button"
            onClick={() => setStep(item.n)}
            className={`min-h-10 rounded-md px-3 text-xs font-bold ${
              step === item.n
                ? "bg-[var(--brand-primary)] text-white"
                : "bg-[#F0FDFA] text-[var(--brand-ink)] dark:bg-[#1E293B] dark:text-white"
            }`}
          >
            {item.label}
          </button>
        ))}
      </div>

      {notice && (
        <div className="mb-3 rounded bg-emerald-50 p-2.5 text-xs font-medium text-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-200">
          {notice}
        </div>
      )}
      {errorMsg && (
        <div className="mb-3 rounded bg-red-50 p-2.5 text-xs font-medium text-red-900 dark:bg-red-950/40 dark:text-red-200">
          {errorMsg}
        </div>
      )}

      {step === 1 && (
        <div className="grid grid-cols-1 gap-3 text-xs md:grid-cols-2">
          <label className="block">
            <span className="font-bold">Business</span>
            <select
              value={activeBizId}
              onChange={(e) => setBusinessId(e.target.value)}
              className="mt-1 min-h-10 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
            >
              {businesses.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name}
                </option>
              ))}
            </select>
          </label>
          <label className="block">
            <span className="font-bold">Brand Guideline Kit</span>
            <select
              value={guidelineId}
              onChange={(e) => setGuidelineId(e.target.value)}
              className="mt-1 min-h-10 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
            >
              <option value="">Default Business Brand Profile</option>
              {guidelines.map((g) => (
                <option key={g.id} value={g.id}>
                  {g.brand_name}
                </option>
              ))}
            </select>
          </label>
          <label className="block">
            <span className="font-bold">Creative Category</span>
            <select
              value={creativeCategory}
              onChange={(e) => setCreativeCategory(e.target.value)}
              className="mt-1 min-h-10 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
            >
              {CREATIVE_CATEGORIES.map((c) => (
                <option key={c} value={c}>
                  {c.replaceAll("_", " ")}
                </option>
              ))}
            </select>
          </label>
          <label className="block">
            <span className="font-bold">Target Platform & Dimensions</span>
            <select
              value={formatKey}
              onChange={(e) => setFormatKey(e.target.value)}
              className="mt-1 min-h-10 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
            >
              {formats.map((f) => (
                <option key={f.format_key} value={f.format_key}>
                  {f.label}
                </option>
              ))}
            </select>
          </label>
          <div className="md:col-span-2 flex flex-wrap items-center gap-4">
            <label className="flex items-center gap-1.5 font-bold">
              <input
                type="checkbox"
                checked={useCustomDimensions}
                onChange={(e) => setUseCustomDimensions(e.target.checked)}
              />
              Use Custom Dimensions
            </label>
            {useCustomDimensions && (
              <div className="flex items-center gap-2">
                <input
                  type="number"
                  min={64}
                  max={8192}
                  value={customWidth}
                  onChange={(e) => setCustomWidth(Number(e.target.value) || 1080)}
                  className="min-h-9 w-24 rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
                />
                <span>×</span>
                <input
                  type="number"
                  min={64}
                  max={8192}
                  value={customHeight}
                  onChange={(e) => setCustomHeight(Number(e.target.value) || 1080)}
                  className="min-h-9 w-24 rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
                />
              </div>
            )}
          </div>
          <label className="block">
            <span className="font-bold">Creative Project (Optional)</span>
            <select
              value={projectId}
              onChange={(e) => setProjectId(e.target.value)}
              className="mt-1 min-h-10 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
            >
              <option value="">None</option>
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          </label>
          <label className="block">
            <span className="font-bold">Campaign Association (Optional)</span>
            <select
              value={campaignId}
              onChange={(e) => setCampaignId(e.target.value)}
              className="mt-1 min-h-10 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
            >
              <option value="">None</option>
              {campaigns.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </label>
        </div>
      )}

      {step === 2 && (
        <div className="space-y-3 text-xs">
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            <label className="block">
              <span className="font-bold">Campaign Purpose</span>
              <input
                value={purpose}
                onChange={(e) => setPurpose(e.target.value)}
                className="mt-1 min-h-10 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
              />
            </label>
            <label className="block">
              <span className="font-bold">Visual Design Style</span>
              <select
                value={designStyle}
                onChange={(e) => setDesignStyle(e.target.value)}
                className="mt-1 min-h-10 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
              >
                {DESIGN_STYLES.map((s) => (
                  <option key={s} value={s}>
                    {s.replaceAll("_", " ")}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <label className="block">
            <span className="font-bold">Creative Brief</span>
            <textarea
              rows={3}
              value={brief}
              onChange={(e) => setBrief(e.target.value)}
              className="mt-1 w-full rounded border border-black/15 p-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
            />
          </label>
          <Button
            loading={busy}
            loadingLabel="Improving brief"
            onClick={() => void handleGetRecommendations()}
            icon={<Wand2 />}
            variant="dark"
            fullWidth
          >
            AI Improve Brief & Recommend Concepts
          </Button>
          {recs && (
            <div className="space-y-2 rounded border border-black/10 bg-[#F0FDFA] p-3 dark:border-white/15 dark:bg-[#1E293B]">
              <p>
                <strong>Improved Brief:</strong> {recs.improved_brief}{" "}
                <button
                  type="button"
                  onClick={() => setBrief(recs.improved_brief)}
                  className="font-bold text-[var(--brand-primary)] underline"
                >
                  Apply
                </button>
              </p>
              <p>
                <strong>Rationale:</strong> {recs.explanation}
              </p>
              {recs.headlines.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  <span className="font-bold">Headlines:</span>
                  {recs.headlines.map((h) => (
                    <button
                      key={h}
                      type="button"
                      onClick={() => setHeadlineOverride(h)}
                      className="rounded border border-black/15 bg-white px-2 py-0.5 text-[11px] dark:bg-[var(--brand-ink)]"
                    >
                      Use: {h}
                    </button>
                  ))}
                </div>
              )}
              {recs.ctas.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  <span className="font-bold">CTAs:</span>
                  {recs.ctas.map((c) => (
                    <button
                      key={c}
                      type="button"
                      onClick={() => setCtaOverride(c)}
                      className="rounded border border-black/15 bg-white px-2 py-0.5 text-[11px] dark:bg-[var(--brand-ink)]"
                    >
                      Use: {c}
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {step === 3 && (
        <div className="space-y-3 text-xs">
          <div>
            <span className="font-bold">Select Brand Assets to Include</span>
            <div className="mt-1.5 grid max-h-40 grid-cols-1 gap-2 overflow-y-auto md:grid-cols-3">
              {brandAssets.map((ba) => (
                <label
                  key={ba.id}
                  className="flex items-center gap-2 rounded border border-black/15 p-2 dark:border-white/20"
                >
                  <input
                    type="checkbox"
                    checked={selectedAssetIds.includes(ba.id)}
                    onChange={() => toggleAsset(ba.id)}
                  />
                  <span className="truncate">
                    {ba.name} ({ba.category})
                  </span>
                </label>
              ))}
            </div>
          </div>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
            <label className="block">
              <span className="font-bold">Headline Override</span>
              <input
                value={headlineOverride}
                onChange={(e) => setHeadlineOverride(e.target.value)}
                placeholder="Auto-generated if blank"
                className="mt-1 min-h-10 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
              />
            </label>
            <label className="block">
              <span className="font-bold">Body Copy Override</span>
              <input
                value={bodyOverride}
                onChange={(e) => setBodyOverride(e.target.value)}
                placeholder="Auto-generated if blank"
                className="mt-1 min-h-10 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
              />
            </label>
            <label className="block">
              <span className="font-bold">CTA Label</span>
              <input
                value={ctaOverride}
                onChange={(e) => setCtaOverride(e.target.value)}
                className="mt-1 min-h-10 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
              />
            </label>
          </div>
        </div>
      )}

      {step === 4 && (
        <div className="space-y-3 text-xs">
          <label className="block">
            <span className="font-bold">Available AI Image Model (Capability-Filtered)</span>
            <select
              value={selectedModelKey}
              onChange={(e) => setSelectedModelKey(e.target.value)}
              className="mt-1 min-h-10 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
            >
              {capableImageModels.map((m) => (
                <option key={`${m.provider_key}-${m.model_key}`} value={m.model_key}>
                  {m.provider_name} — {m.display_name}{" "}
                  {m.is_sandbox_fallback ? "(Sandbox Mode)" : ""}
                </option>
              ))}
            </select>
          </label>
          <div className="flex flex-wrap gap-4">
            <label className="flex items-center gap-1.5 font-bold">
              <input
                type="checkbox"
                checked={generateImage}
                onChange={(e) => setGenerateImage(e.target.checked)}
              />
              Generate AI Visual Layer
            </label>
            <label className="flex items-center gap-1.5 font-bold">
              <input
                type="checkbox"
                checked={saveToLibrary}
                onChange={(e) => setSaveToLibrary(e.target.checked)}
              />
              Save Generated Visual to Media Library
            </label>
          </div>
          <Button
            loading={busy}
            loadingLabel="Generating creative"
            disabled={!activeBizId}
            onClick={() => void handleGenerate()}
            icon={<Sparkles />}
            fullWidth
          >
            {busy ? "Generating Creative..." : "Generate Creative Design"}
          </Button>
        </div>
      )}

      {step === 5 && (
        <div className="space-y-3 text-xs">
          {!generatedDoc ? (
            <p>Generate a creative in Step 4 to preview it here.</p>
          ) : (
            <div className="rounded border border-black/15 p-4 dark:border-white/20">
              <h4 className="text-sm font-bold">{generatedDoc.title}</h4>
              <p className="mt-1 text-[#4A433B] dark:text-neutral-300">
                Format: {generatedDoc.width}×{generatedDoc.height} ({generatedDoc.target_platform}) · Status:{" "}
                {generatedDoc.status}
              </p>
              {generatedUrl && (
                <div className="mt-2">
                  <Image
                    unoptimized
                    src={generatedUrl}
                    alt={generatedDoc.title}
                    width={320}
                    height={224}
                    className="max-h-56 w-auto rounded border border-black/10 object-contain"
                  />
                </div>
              )}
              <div className="mt-3 flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => onCreativeCreated(generatedDoc)}
                  className="min-h-10 rounded bg-[var(--brand-primary)] px-4 font-bold text-white"
                >
                  Edit in Visual Editor
                </button>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void handleGenerate()}
                  className="min-h-10 rounded border border-black/15 px-4 font-bold dark:border-white/20"
                >
                  Regenerate
                </button>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void handleSubmitApproval()}
                  className="min-h-10 rounded bg-[var(--brand-ink)] px-4 font-bold text-white dark:bg-white dark:text-[var(--brand-ink)]"
                >
                  Submit for Approval
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      <div className="mt-4 flex justify-between">
        <button
          type="button"
          disabled={step <= 1}
          onClick={() => setStep((s) => Math.max(1, s - 1))}
          className="min-h-9 rounded border border-black/15 px-3 text-xs font-bold disabled:opacity-40 dark:border-white/20"
        >
          Previous
        </button>
        <button
          type="button"
          disabled={step >= 5}
          onClick={() => setStep((s) => Math.min(5, s + 1))}
          className="min-h-9 rounded border border-black/15 px-3 text-xs font-bold disabled:opacity-40 dark:border-white/20"
        >
          Next Step
        </button>
      </div>
    </PulseCard>
  );
}
