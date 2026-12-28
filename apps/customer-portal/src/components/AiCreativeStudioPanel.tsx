"use client";

import type {
  AiBrandVoiceProfileDTO,
  AiContentFolderDTO,
  AiContentVersionDTO,
  AiGenerateCopyResultDTO,
  AiGeneratedContentDTO,
  AiGeneratedMediaAssetDTO,
  AiPromptSummaryDTO,
  AiPromptVersionDTO,
  AiProviderDTO,
  AiUsageSummaryDTO,
  Business,
  BusinessLocation,
} from "@socion/ts-types";
import { ApiClientError, Button, PulseCard, StatusBadge, apiRequest } from "@socion/ui";
import { FileText, Sparkles } from "lucide-react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import Image from "next/image";
import React, { useEffect, useState } from "react";
import { useCustomerSessionStore } from "@/store/session";
import { CreativeStudioWorkspace } from "./creative-studio/CreativeStudioWorkspace";
import { DigitalAssetsLibrarySection } from "./creative-studio/DigitalAssetsLibrarySection";
import { AiContentTypeGrid } from "./AiContentTypeGrid";

type StudioSubTab =
  | "creative_studio"
  | "social"
  | "blog"
  | "seo"
  | "image"
  | "video"
  | "library"
  | "prompts"
  | "usage"
  | "settings";

const SOCIAL_PLATFORMS = [
  "instagram",
  "facebook",
  "linkedin",
  "x",
  "youtube",
  "pinterest",
  "google_business_profile",
  "whatsapp",
] as const;

const VOICE_PRESETS = [
  "PROFESSIONAL",
  "FRIENDLY",
  "CONVERSATIONAL",
  "PREMIUM",
  "LUXURY",
  "EDUCATIONAL",
  "PROMOTIONAL",
  "INFORMATIVE",
  "HUMOROUS",
  "INSPIRATIONAL",
  "FORMAL",
  "CUSTOM",
] as const;

const REFINE_ACTIONS = [
  { key: "REWRITE", label: "Rewrite" },
  { key: "IMPROVE_GRAMMAR", label: "Fix Grammar" },
  { key: "SHORTEN", label: "Shorten" },
  { key: "EXPAND", label: "Expand" },
  { key: "SIMPLIFY", label: "Simplify" },
  { key: "MAKE_PROFESSIONAL", label: "Make Professional" },
  { key: "MAKE_CONVERSATIONAL", label: "Make Conversational" },
  { key: "ADD_HASHTAGS", label: "Add Hashtags" },
  { key: "IMPROVE_SEO", label: "Improve SEO" },
  { key: "STRONGER_HEADLINES", label: "Stronger Headlines" },
  { key: "IMPROVE_CTA", label: "Improve CTA" },
  { key: "TRANSLATE", label: "Translate" },
  { key: "ADAPT_PLATFORM", label: "Adapt Platform" },
  { key: "ALTERNATIVE", label: "Alternative Version" },
] as const;

const IMAGE_FORMATS = [
  "SQUARE_SOCIAL",
  "PORTRAIT_SOCIAL",
  "LANDSCAPE_SOCIAL",
  "STORY_REEL_COVER",
  "YOUTUBE_THUMBNAIL",
  "PROMOTIONAL_BANNER",
] as const;

export function AiCreativeStudioPanel(): React.ReactElement {
  const { user, accessToken, activeOrgId, organizations } = useCustomerSessionStore();
  const queryClient = useQueryClient();

  const currentOrgRole =
    organizations.find((o) => o.organization_id === activeOrgId)?.role ?? "VIEWER";
  const canManageProviders = currentOrgRole === "OWNER" || currentOrgRole === "ADMIN";
  const canManagePrompts =
    currentOrgRole === "OWNER" || currentOrgRole === "ADMIN" || currentOrgRole === "MANAGER";

  const [subTab, setSubTab] = useState<StudioSubTab>("social");
  const [selectedBusinessId, setSelectedBusinessId] = useState("");
  const [selectedLocationId, setSelectedLocationId] = useState("");
  const [selectedVoiceId, setSelectedVoiceId] = useState("");
  const [selectedPromptId, setSelectedPromptId] = useState("");
  const [selectedFolderId, setSelectedFolderId] = useState("");
  const [selectedProviderKey, setSelectedProviderKey] = useState("");

  // Text / Multi-platform / Blog / SEO / Video Script generator form
  const [topic, setTopic] = useState(
    "Autumn Espresso Seasonal Tasting Menu & Early Morning Pastry Combo"
  );
  const [primaryPlatform, setPrimaryPlatform] = useState("instagram");
  const [targetPlatforms, setTargetPlatforms] = useState<string[]>(["instagram", "linkedin"]);
  const [multiPlatformEnabled, setMultiPlatformEnabled] = useState(true);
  const [seoContentType, setSeoContentType] = useState("SEO_COPY");
  const [toneOverride, setToneOverride] = useState("PROFESSIONAL");
  const [language, setLanguage] = useState("en");
  const [ctaInput, setCtaInput] = useState("Reserve your tasting flight online");
  const [seoKeywordsInput, setSeoKeywordsInput] = useState("specialty coffee, autumn roast, local cafe");
  const [extraInstructions] = useState("");
  const [numVariants, setNumVariants] = useState(1);
  const [scriptDuration, setScriptDuration] = useState(30);
  const [latestGenerated, setLatestGenerated] = useState<AiGeneratedContentDTO[]>([]);
  const [latestCopySummary, setLatestCopySummary] = useState<string | null>(null);

  // Image Studio state
  const [imageIdea, setImageIdea] = useState(
    "Minimalist pour-over coffee carafe on warm oak counter in morning sunlight"
  );
  const [imagePrompt, setImagePrompt] = useState(
    "Photorealistic warm editorial photo of ceramic coffee pour-over on natural oak bar"
  );
  const [imageNegativePrompt] = useState("blurry, watermark, distorted text");
  const [imageFormat, setImageFormat] = useState<string>("SQUARE_SOCIAL");
  const [imageStyle, setImageStyle] = useState("editorial_photography");
  const [imageVariations, setImageVariations] = useState(1);
  const [saveToBrandAssets, setSaveToBrandAssets] = useState(false);

  // Honest Video render request state
  const [videoPrompt, setVideoPrompt] = useState("15-second artisan espresso crema slow-motion reel");
  const [videoNotice, setVideoNotice] = useState<string | null>(null);

  // Library editing, refine & version restore state
  const [librarySearch, setLibrarySearch] = useState("");
  const [libraryPlatformFilter, setLibraryPlatformFilter] = useState("");
  const [libraryFavoriteOnly, setLibraryFavoriteOnly] = useState(false);
  const [activeDraft, setActiveDraft] = useState<AiGeneratedContentDTO | null>(null);
  const [draftTitleEdit, setDraftTitleEdit] = useState("");
  const [draftBodyEdit, setDraftBodyEdit] = useState("");
  const [translateTargetLang, setTranslateTargetLang] = useState("es");
  const [adaptTargetPlatform, setAdaptTargetPlatform] = useState("x");
  const [newFolderName, setNewFolderName] = useState("");

  // Custom Prompt & Brand Voice creation state
  const [promptNameInput, setPromptNameInput] = useState("");
  const [promptCatInput, setPromptCatInput] = useState("SOCIAL_POST");
  const [promptUserTplInput, setPromptUserTplInput] = useState(
    "Write a {tone} {platform} draft about {topic} for {audience}."
  );
  const [promptTestTopic, setPromptTestTopic] = useState("Weekend Roastery Tour");
  const [promptTestPreview, setPromptTestPreview] = useState<string | null>(null);
  const [selectedPromptVersions, setSelectedPromptVersions] = useState<AiPromptVersionDTO[]>([]);

  const [voiceNameInput, setVoiceNameInput] = useState("");
  const [voicePresetInput, setVoicePresetInput] = useState("CONVERSATIONAL");
  const [voiceRestrictedInput, setVoiceRestrictedInput] = useState("cheap, guaranteed cure");
  const [voiceClaimsInput, setVoiceClaimsInput] = useState("Small-batch roasted daily");

  // Provider BYOK Config state
  const [providerKeyToEdit, setProviderKeyToEdit] = useState("gemini");
  const [providerSecretInput, setProviderSecretInput] = useState("");
  const [providerBaseUrlInput, setProviderBaseUrlInput] = useState("");
  const [providerTimeoutInput, setProviderTimeoutInput] = useState(20);
  const [providerRetriesInput, setProviderRetriesInput] = useState(2);

  // Common UX messages
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const authOpts = { accessToken, organizationId: activeOrgId };

  const businessesQuery = useQuery({
    queryKey: ["ai-studio-businesses", activeOrgId],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () => (await apiRequest<Business[]>("/api/v1/businesses", authOpts)).data,
  });

  useEffect(() => {
    const list = businessesQuery.data ?? [];
    if (!selectedBusinessId && list.length > 0 && list[0]) {
      setSelectedBusinessId(list[0].id);
    }
  }, [businessesQuery.data, selectedBusinessId]);

  const locationsQuery = useQuery({
    queryKey: ["ai-studio-locations", activeOrgId, selectedBusinessId],
    enabled: Boolean(user && activeOrgId && selectedBusinessId),
    queryFn: async () =>
      (
        await apiRequest<BusinessLocation[]>(
          `/api/v1/businesses/${selectedBusinessId}/locations`,
          authOpts
        )
      ).data,
  });

  const brandContextQuery = useQuery({
    queryKey: [
      "ai-studio-brand-context",
      activeOrgId,
      selectedBusinessId,
      selectedLocationId,
      selectedVoiceId,
    ],
    enabled: Boolean(user && activeOrgId && selectedBusinessId),
    queryFn: async () => {
      const qs = new URLSearchParams();
      if (selectedLocationId) qs.set("location_id", selectedLocationId);
      if (selectedVoiceId) qs.set("brand_voice_profile_id", selectedVoiceId);
      const qStr = qs.toString() ? `?${qs.toString()}` : "";
      return (
        await apiRequest<Record<string, unknown>>(
          `/api/v1/ai/businesses/${selectedBusinessId}/brand-context${qStr}`,
          authOpts
        )
      ).data;
    },
  });

  const providersQuery = useQuery({
    queryKey: ["ai-studio-providers", activeOrgId],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (await apiRequest<AiProviderDTO[]>("/api/v1/ai/providers", authOpts)).data,
  });

  const brandVoicesQuery = useQuery({
    queryKey: ["ai-studio-voices", activeOrgId, selectedBusinessId],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () => {
      const qs = selectedBusinessId ? `?business_id=${selectedBusinessId}` : "";
      return (
        await apiRequest<AiBrandVoiceProfileDTO[]>(`/api/v1/ai/brand-voices${qs}`, authOpts)
      ).data;
    },
  });

  const promptsQuery = useQuery({
    queryKey: ["ai-studio-prompts", activeOrgId, selectedBusinessId],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () => {
      const qs = selectedBusinessId ? `?business_id=${selectedBusinessId}` : "";
      return (await apiRequest<AiPromptSummaryDTO[]>(`/api/v1/ai/prompts${qs}`, authOpts)).data;
    },
  });

  const foldersQuery = useQuery({
    queryKey: ["ai-studio-folders", activeOrgId, selectedBusinessId],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (await apiRequest<AiContentFolderDTO[]>("/api/v1/ai/folders", authOpts)).data,
  });

  const contentsQuery = useQuery({
    queryKey: [
      "ai-studio-contents",
      activeOrgId,
      selectedBusinessId,
      selectedFolderId,
      librarySearch,
      libraryPlatformFilter,
      libraryFavoriteOnly,
    ],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () => {
      const qs = new URLSearchParams();
      if (selectedBusinessId) qs.set("business_id", selectedBusinessId);
      if (selectedFolderId) qs.set("folder_id", selectedFolderId);
      if (librarySearch.trim()) qs.set("search", librarySearch.trim());
      if (libraryPlatformFilter) qs.set("platform", libraryPlatformFilter);
      if (libraryFavoriteOnly) qs.set("is_favorite", "true");
      return (
        await apiRequest<AiGeneratedContentDTO[]>(
          `/api/v1/ai/contents?${qs.toString()}`,
          authOpts
        )
      ).data;
    },
  });

  const contentVersionsQuery = useQuery({
    queryKey: ["ai-studio-content-versions", activeOrgId, activeDraft?.id],
    enabled: Boolean(user && activeOrgId && activeDraft?.id),
    queryFn: async () =>
      (
        await apiRequest<AiContentVersionDTO[]>(
          `/api/v1/ai/contents/${activeDraft?.id}/versions`,
          authOpts
        )
      ).data,
  });

  const mediaQuery = useQuery({
    queryKey: ["ai-studio-media", activeOrgId, selectedBusinessId],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () => {
      const qs = selectedBusinessId ? `?business_id=${selectedBusinessId}` : "";
      return (
        await apiRequest<AiGeneratedMediaAssetDTO[]>(`/api/v1/ai/media${qs}`, authOpts)
      ).data;
    },
  });

  const usageQuery = useQuery({
    queryKey: ["ai-studio-usage", activeOrgId, selectedBusinessId],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () => {
      const qs = selectedBusinessId ? `?business_id=${selectedBusinessId}` : "";
      return (await apiRequest<AiUsageSummaryDTO>(`/api/v1/ai/usage${qs}`, authOpts)).data;
    },
  });

  const invalidateStudio = async (): Promise<void> => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ["ai-studio-contents"] }),
      queryClient.invalidateQueries({ queryKey: ["ai-studio-content-versions"] }),
      queryClient.invalidateQueries({ queryKey: ["ai-studio-media"] }),
      queryClient.invalidateQueries({ queryKey: ["ai-studio-usage"] }),
      queryClient.invalidateQueries({ queryKey: ["ai-studio-prompts"] }),
      queryClient.invalidateQueries({ queryKey: ["ai-studio-voices"] }),
      queryClient.invalidateQueries({ queryKey: ["ai-studio-folders"] }),
      queryClient.invalidateQueries({ queryKey: ["ai-studio-providers"] }),
    ]);
  };

  const handleError = (err: unknown, fallback: string): void => {
    if (err instanceof ApiClientError) {
      setErrorMsg(`${err.message} (${err.code})`);
    } else if (err instanceof Error) {
      setErrorMsg(err.message);
    } else {
      setErrorMsg(fallback);
    }
  };

  const runCopyGeneration = async (opts: {
    contentType: string;
    category: string;
    platform: string;
    platforms?: string[];
  }): Promise<void> => {
    if (!selectedBusinessId) {
      setErrorMsg("Select or create a Customer Business before generating AI content.");
      return;
    }
    setBusy(true);
    setFeedback(null);
    setErrorMsg(null);
    try {
      const res = await apiRequest<AiGenerateCopyResultDTO>("/api/v1/ai/generate/copy", {
        method: "POST",
        ...authOpts,
        includeIdempotencyKey: true,
        body: {
          business_id: selectedBusinessId,
          location_id: selectedLocationId || null,
          folder_id: selectedFolderId || null,
          prompt_template_id: selectedPromptId || null,
          brand_voice_profile_id: selectedVoiceId || null,
          content_type: opts.contentType,
          category: opts.category,
          platform: opts.platform,
          target_platforms: opts.platforms ?? [],
          topic: topic.trim(),
          additional_instructions: extraInstructions.trim() || null,
          tone_override: toneOverride || null,
          language,
          call_to_action: ctaInput.trim() || null,
          seo_keywords: seoKeywordsInput
            .split(",")
            .map((k) => k.trim())
            .filter(Boolean),
          num_variants: numVariants,
          duration_seconds:
            opts.contentType === "VIDEO_SCRIPT" ? scriptDuration : null,
          provider_key: selectedProviderKey || null,
          save_to_library: true,
        },
      });
      setLatestGenerated(res.data.items);
      if (res.data.items[0]) {
        setActiveDraft(res.data.items[0]);
        setDraftTitleEdit(res.data.items[0].title);
        setDraftBodyEdit(res.data.items[0].body_text);
      }
      setLatestCopySummary(
        `Generated ${res.data.items.length} editable draft(s) via ${
          res.data.job.provider_key ?? "gateway"
        } (${res.data.total_tokens} tokens${
          res.data.cost_configured && res.data.estimated_cost_usd
            ? `, est. $${res.data.estimated_cost_usd}`
            : ", model USD rate unconfigured"
        }). Human review required before any publishing.`
      );
      setFeedback("Drafts generated cleanly and saved to Content Library.");
      await invalidateStudio();
    } catch (err) {
      handleError(err, "AI content generation failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleRefineActive = async (action: string): Promise<void> => {
    if (!activeDraft) return;
    setBusy(true);
    setFeedback(null);
    setErrorMsg(null);
    try {
      const res = await apiRequest<AiGeneratedContentDTO>(
        `/api/v1/ai/contents/${activeDraft.id}/refine`,
        {
          method: "POST",
          ...authOpts,
          body: {
            action,
            target_language: action === "TRANSLATE" ? translateTargetLang : null,
            target_platform: action === "ADAPT_PLATFORM" ? adaptTargetPlatform : null,
            provider_key: selectedProviderKey || null,
          },
        }
      );
      setActiveDraft(res.data);
      setDraftTitleEdit(res.data.title);
      setDraftBodyEdit(res.data.body_text);
      setFeedback(`Applied ${action} (Version v${res.data.current_version_number} saved).`);
      await invalidateStudio();
    } catch (err) {
      handleError(err, "Failed to refine draft.");
    } finally {
      setBusy(false);
    }
  };

  const handleManualDraftSave = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    if (!activeDraft) return;
    setBusy(true);
    setFeedback(null);
    setErrorMsg(null);
    try {
      const res = await apiRequest<AiGeneratedContentDTO>(
        `/api/v1/ai/contents/${activeDraft.id}`,
        {
          method: "PATCH",
          ...authOpts,
          body: {
            title: draftTitleEdit.trim(),
            body_text: draftBodyEdit.trim(),
          },
        }
      );
      setActiveDraft(res.data);
      setFeedback(`Manual edit recorded as Version v${res.data.current_version_number}.`);
      await invalidateStudio();
    } catch (err) {
      handleError(err, "Failed to save draft changes.");
    } finally {
      setBusy(false);
    }
  };

  const handleRestoreVersion = async (versionNumber: number): Promise<void> => {
    if (!activeDraft) return;
    setBusy(true);
    setFeedback(null);
    setErrorMsg(null);
    try {
      const res = await apiRequest<AiGeneratedContentDTO>(
        `/api/v1/ai/contents/${activeDraft.id}/restore`,
        {
          method: "POST",
          ...authOpts,
          body: { version_number: versionNumber },
        }
      );
      setActiveDraft(res.data);
      setDraftTitleEdit(res.data.title);
      setDraftBodyEdit(res.data.body_text);
      setFeedback(`Restored v${versionNumber} as new v${res.data.current_version_number}.`);
      await invalidateStudio();
    } catch (err) {
      handleError(err, "Failed to restore version.");
    } finally {
      setBusy(false);
    }
  };

  const handleEnhanceImagePrompt = async (): Promise<void> => {
    if (!selectedBusinessId) return;
    setBusy(true);
    setFeedback(null);
    setErrorMsg(null);
    try {
      const res = await apiRequest<{ enhanced_prompt: string }>(
        "/api/v1/ai/generate/image-prompt",
        {
          method: "POST",
          ...authOpts,
          body: {
            business_id: selectedBusinessId,
            location_id: selectedLocationId || null,
            idea: imageIdea.trim(),
            style_preset: imageStyle,
            format_preset: imageFormat,
            brand_voice_profile_id: selectedVoiceId || null,
          },
        }
      );
      setImagePrompt(res.data.enhanced_prompt);
      setFeedback("Enhanced visual prompt using verified customer business brand palette.");
      await invalidateStudio();
    } catch (err) {
      handleError(err, "Prompt enhancer failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleGenerateImages = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    if (!selectedBusinessId) {
      setErrorMsg("Select a business first.");
      return;
    }
    setBusy(true);
    setFeedback(null);
    setErrorMsg(null);
    try {
      const res = await apiRequest<AiGeneratedMediaAssetDTO[]>("/api/v1/ai/generate/image", {
        method: "POST",
        ...authOpts,
        includeIdempotencyKey: true,
        body: {
          business_id: selectedBusinessId,
          location_id: selectedLocationId || null,
          prompt: imagePrompt.trim(),
          negative_prompt: imageNegativePrompt.trim() || null,
          format_preset: imageFormat,
          style_preset: imageStyle,
          num_variations: imageVariations,
          save_to_brand_assets: saveToBrandAssets,
        },
      });
      setFeedback(
        `Generated ${res.data.length} image asset(s) stored in Silo S3 with C2PA provenance metadata.`
      );
      await invalidateStudio();
    } catch (err) {
      handleError(err, "Image generation failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleRequestVideoRender = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    if (!selectedBusinessId) return;
    setVideoNotice(null);
    setErrorMsg(null);
    const loadedProviders = providersQuery.data;
    if (
      loadedProviders &&
      !loadedProviders.some((p) => p.supports_video && p.is_configured && p.is_enabled)
    ) {
      setVideoNotice(
        "AI_VIDEO_CAPABILITY_UNAVAILABLE: Video generation is currently unavailable: no video-capable AI provider is configured. Use Video Scripts & Storyboards or configure a licensed video provider."
      );
      return;
    }
    setBusy(true);
    try {
      await apiRequest<Record<string, unknown>>("/api/v1/ai/generate/video", {
        method: "POST",
        ...authOpts,
        body: {
          business_id: selectedBusinessId,
          prompt: videoPrompt.trim(),
          aspect_ratio: "16:9",
          duration_seconds: 5,
        },
      });
      setVideoNotice("Video generation request accepted by configured video provider.");
    } catch (err) {
      if (err instanceof ApiClientError) {
        setVideoNotice(`${err.code}: ${err.message}`);
      } else {
        setVideoNotice("Video rendering is currently unavailable on configured providers.");
      }
    } finally {
      setBusy(false);
    }
  };

  const handleSaveProviderConfig = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    setBusy(true);
    setFeedback(null);
    setErrorMsg(null);
    try {
      await apiRequest<AiProviderDTO>(`/api/v1/ai/providers/${providerKeyToEdit}`, {
        method: "PUT",
        ...authOpts,
        body: {
          api_key: providerSecretInput.trim() || null,
          custom_base_url: providerBaseUrlInput.trim() || null,
          timeout_seconds: providerTimeoutInput,
          max_retries: providerRetriesInput,
          is_enabled: true,
        },
      });
      setProviderSecretInput("");
      setFeedback(
        `Saved AES-256-GCM encrypted provider settings for ${providerKeyToEdit}. Raw keys are never returned.`
      );
      await invalidateStudio();
    } catch (err) {
      handleError(err, "Failed to save provider configuration.");
    } finally {
      setBusy(false);
    }
  };

  const handleTestProvider = async (pkey: string): Promise<void> => {
    setBusy(true);
    setFeedback(null);
    setErrorMsg(null);
    try {
      const res = await apiRequest<{
        provider_key: string;
        healthy: boolean;
        status: string;
        sanitized_message: string;
      }>(`/api/v1/ai/providers/${pkey}/test`, {
        method: "POST",
        ...authOpts,
      });
      setFeedback(
        `Provider ${res.data.provider_key} check -> ${res.data.status}: ${res.data.sanitized_message}`
      );
      await invalidateStudio();
    } catch (err) {
      handleError(err, "Provider health test failed.");
    } finally {
      setBusy(false);
    }
  };

  const businesses = businessesQuery.data ?? [];
  const locations = locationsQuery.data ?? [];
  const providers = providersQuery.data ?? [];
  const prompts = promptsQuery.data ?? [];
  const voices = brandVoicesQuery.data ?? [];
  const folders = foldersQuery.data ?? [];
  const contents = contentsQuery.data ?? [];
  const mediaAssets = mediaQuery.data ?? [];
  const usage = usageQuery.data;

  const subTabs: Array<{ id: StudioSubTab; label: string }> = [
    { id: "creative_studio", label: "Design Studio & Brand Assets" },
    { id: "social", label: "Social & Multi-Platform" },
    { id: "blog", label: "Blog & Articles" },
    { id: "seo", label: "SEO, Ads & WhatsApp Drafts" },
    { id: "image", label: "Image Studio" },
    { id: "video", label: "Video Scripts & Capability" },
    { id: "library", label: `Content Library (${contents.length})` },
    { id: "prompts", label: "Prompts & Brand Voices" },
    { id: "usage", label: "AI Usage & Quotas" },
    { id: "settings", label: "AI Settings" },
  ];

  return (
    <div className="space-y-6" data-testid="ai-creative-studio-panel">
      <DigitalAssetsLibrarySection />
      {/* Studio Context Bar: Strict Customer Business Context + Sub-Nav */}
      <PulseCard
        title="AI Content Generation & Creative Studio"
        eyebrow="Brand-Governed Draft Creation · Human Review Required Before Publishing"
        variant="hero"
        data-testid="ai-studio-context-card"
      
        hint={{
          what: "Displays and manages ai content generation & creative studio controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes ai content generation & creative studio governance and day-to-day workflow execution.",
        }}
      >
        <div className="grid gap-3 md:grid-cols-4">
          <div>
            <label className="mb-1 block text-xs font-bold uppercase text-[#4A433D] dark:text-[#C8C0B8]">
              Customer Business
            </label>
            <select
              value={selectedBusinessId}
              onChange={(e) => {
                setSelectedBusinessId(e.target.value);
                setSelectedLocationId("");
              }}
              data-testid="ai-studio-business-select"
              className="w-full rounded-[6px] border border-[#D4C8BE] bg-white px-3 py-2 text-sm text-[var(--brand-ink)] dark:border-[#334155] dark:bg-[var(--brand-ink)] dark:text-white"
            >
              <option value="">-- Select Business --</option>
              {businesses.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1 block text-xs font-bold uppercase text-[#4A433D] dark:text-[#C8C0B8]">
              Branch / Location
            </label>
            <select
              value={selectedLocationId}
              onChange={(e) => setSelectedLocationId(e.target.value)}
              data-testid="ai-studio-location-select"
              className="w-full rounded-[6px] border border-[#D4C8BE] bg-white px-3 py-2 text-sm text-[var(--brand-ink)] dark:border-[#334155] dark:bg-[var(--brand-ink)] dark:text-white"
            >
              <option value="">All / Organization-Wide</option>
              {locations.map((loc) => (
                <option key={loc.id} value={loc.id}>
                  {loc.name} ({loc.city})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1 block text-xs font-bold uppercase text-[#4A433D] dark:text-[#C8C0B8]">
              Brand Voice Profile
            </label>
            <select
              value={selectedVoiceId}
              onChange={(e) => setSelectedVoiceId(e.target.value)}
              data-testid="ai-studio-voice-select"
              className="w-full rounded-[6px] border border-[#D4C8BE] bg-white px-3 py-2 text-sm text-[var(--brand-ink)] dark:border-[#334155] dark:bg-[var(--brand-ink)] dark:text-white"
            >
              <option value="">Auto / Business Default</option>
              {voices.map((v) => (
                <option key={v.id} value={v.id}>
                  {v.name} ({v.voice_preset})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1 block text-xs font-bold uppercase text-[#4A433D] dark:text-[#C8C0B8]">
              Provider Override
            </label>
            <select
              value={selectedProviderKey}
              onChange={(e) => setSelectedProviderKey(e.target.value)}
              data-testid="ai-studio-provider-select"
              className="w-full rounded-[6px] border border-[#D4C8BE] bg-white px-3 py-2 text-sm text-[var(--brand-ink)] dark:border-[#334155] dark:bg-[var(--brand-ink)] dark:text-white"
            >
              <option value="">Auto Failover Gateway</option>
              {providers.map((p) => (
                <option key={p.provider_key} value={p.provider_key}>
                  {p.display_name}{" "}
                  {p.is_configured
                    ? "(Key Ready)"
                    : p.is_sandbox_fallback_active
                      ? "(Sandbox Mode)"
                      : "(Unconfigured)"}
                </option>
              ))}
            </select>
          </div>
        </div>

        {brandContextQuery.data && (
          <div
            className="mt-4 rounded-[6px] border border-[#CBD5E1] bg-[#F8FAFC] p-3 text-xs text-[#4A433D] dark:border-[#334155] dark:bg-[#171310] dark:text-[#C8C0B8]"
            data-testid="ai-brand-context-preview"
          >
            <span className="font-bold text-[var(--brand-ink)] dark:text-white">
              Verified Customer Brand Context:
            </span>{" "}
            <span>{String(brandContextQuery.data.business_name ?? "")}</span> · Voice:{" "}
            <span className="font-semibold">
              {String(brandContextQuery.data.voice_preset ?? "")}
            </span>{" "}
            · Language:{" "}
            <span className="uppercase">
              {String(brandContextQuery.data.preferred_language ?? "en")}
            </span>{" "}
            · Products loaded:{" "}
            {Array.isArray(brandContextQuery.data.products_and_services)
              ? brandContextQuery.data.products_and_services.length
              : 0}
          </div>
        )}

        <div className="mt-4">
          <AiContentTypeGrid usage={usage} onSelectSubTab={(tab) => setSubTab(tab)} />
        </div>

        <div className="mt-4 flex flex-wrap gap-2">
          {subTabs.map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => setSubTab(t.id)}
              data-testid={`ai-studio-subtab-${t.id}`}
              className={`rounded-[6px] px-3 py-1.5 text-xs font-bold uppercase tracking-wider transition-colors ${
                subTab === t.id
                  ? "bg-[var(--brand-primary)] text-white"
                  : "bg-[#F0FDFA] text-[var(--brand-ink)] hover:bg-[var(--brand-ink)] hover:text-white dark:bg-[#1E293B] dark:text-white"
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>
      </PulseCard>

      {feedback && (
        <div
          className="rounded-[6px] border border-[#137333]/40 bg-[#E6F4EA] px-4 py-3 text-sm font-medium text-[#137333]"
          data-testid="ai-studio-feedback"
        >
          {feedback}
        </div>
      )}
      {errorMsg && (
        <div
          className="rounded-[6px] border border-[var(--brand-primary)]/40 bg-[#FCE8E6] px-4 py-3 text-sm font-medium text-[#C5221F]"
          data-testid="ai-studio-error"
        >
          {errorMsg}
        </div>
      )}

      {/* ── SUB-TAB 1: SOCIAL & MULTI-PLATFORM COPY ── */}
      {subTab === "social" && (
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
                onClick={() =>
                  void runCopyGeneration({
                    contentType: "SOCIAL_POST",
                    category: "SOCIAL_POST",
                    platform: primaryPlatform,
                    platforms: multiPlatformEnabled ? targetPlatforms : [primaryPlatform],
                  })
                }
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
                        onClick={() => {
                          setActiveDraft(item);
                          setDraftTitleEdit(item.title);
                          setDraftBodyEdit(item.body_text);
                          setSubTab("library");
                        }}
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
      )}

      {/* ── SUB-TAB 2: BLOG & ARTICLES ── */}
      {subTab === "blog" && (
        <PulseCard
          title="Long-Form Blog & Article Studio"
          eyebrow="Structured H1/H2/H3 Markdown · Outline · Meta Tags · FAQs"
          data-testid="ai-blog-studio-card"
        
        hint={{
          what: "Displays and manages long-form blog & article studio controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes long-form blog & article studio governance and day-to-day workflow execution.",
        }}
      >
          <div className="grid gap-4 md:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-bold uppercase">Article Topic</label>
              <input
                value={topic}
                onChange={(e) => setTopic(e.target.value)}
                data-testid="ai-blog-topic-input"
                className="w-full rounded-[6px] border border-[#D4C8BE] px-3 py-2 text-sm dark:border-[#334155] dark:bg-[var(--brand-ink)] dark:text-white"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-bold uppercase">Target SEO Keywords (comma-separated)</label>
              <input
                value={seoKeywordsInput}
                onChange={(e) => setSeoKeywordsInput(e.target.value)}
                className="w-full rounded-[6px] border border-[#D4C8BE] px-3 py-2 text-sm dark:border-[#334155] dark:bg-[var(--brand-ink)] dark:text-white"
              />
            </div>
          </div>
          <div className="mt-4">
            <Button
              loading={busy}
              loadingLabel="Generating blog draft"
              onClick={() =>
                void runCopyGeneration({
                  contentType: "BLOG_ARTICLE",
                  category: "BLOG_ARTICLE",
                  platform: "blog",
                  platforms: ["blog"],
                })
              }
              data-testid="ai-generate-blog-btn"
              icon={<FileText />}
            >
              Generate Structured Blog Draft
            </Button>
          </div>
          {latestGenerated.some((x) => x.content_type === "BLOG_ARTICLE") && (
            <div className="mt-4 space-y-3 rounded border border-[#CBD5E1] p-4 dark:border-[#334155]">
              {latestGenerated
                .filter((x) => x.content_type === "BLOG_ARTICLE")
                .map((b) => (
                  <div key={b.id}>
                    <h4 className="font-bold text-base text-[var(--brand-ink)] dark:text-white">{b.title}</h4>
                    {b.seo_meta_title && (
                      <p className="text-xs text-[#756D65]">
                        Meta Title: {b.seo_meta_title} | Meta Desc: {b.seo_meta_description}
                      </p>
                    )}
                    <pre className="mt-2 whitespace-pre-wrap font-sans text-sm text-[#3A332D] dark:text-[#CBD5E1]">
                      {b.body_text}
                    </pre>
                  </div>
                ))}
            </div>
          )}
        </PulseCard>
      )}

      {/* ── SUB-TAB 3: SEO, ADS & WHATSAPP DRAFTS ── */}
      {subTab === "seo" && (
        <PulseCard
          title="SEO, Advertising & WhatsApp Template Suggestions"
          eyebrow="WhatsApp Outputs Are Editable Drafts Only — Require Meta Business Template Approval Before Broadcast"
          data-testid="ai-seo-studio-card"
        
        hint={{
          what: "Displays and manages seo, advertising & whatsapp template suggestions controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes seo, advertising & whatsapp template suggestions governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
          <div className="grid gap-4 md:grid-cols-3">
            <div>
              <label className="mb-1 block text-xs font-bold uppercase">Copy Format</label>
              <select
                value={seoContentType}
                onChange={(e) => setSeoContentType(e.target.value)}
                data-testid="ai-seo-type-select"
                className="w-full rounded-[6px] border border-[#D4C8BE] px-3 py-2 text-sm dark:border-[#334155] dark:bg-[var(--brand-ink)] dark:text-white"
              >
                <option value="SEO_COPY">SEO Metadata & Landing Copy</option>
                <option value="ADVERTISING_COPY">Google Ads & Paid Social Copy</option>
                <option value="PRODUCT_DESCRIPTION">Product Description</option>
                <option value="SERVICE_DESCRIPTION">Service Description</option>
                <option value="WHATSAPP_DRAFT">WhatsApp Broadcast / Reply Draft Suggestion</option>
              </select>
            </div>
            <div className="md:col-span-2">
              <label className="mb-1 block text-xs font-bold uppercase">Topic / Offering Details</label>
              <input
                value={topic}
                onChange={(e) => setTopic(e.target.value)}
                className="w-full rounded-[6px] border border-[#D4C8BE] px-3 py-2 text-sm dark:border-[#334155] dark:bg-[var(--brand-ink)] dark:text-white"
              />
            </div>
          </div>
          {seoContentType === "WHATSAPP_DRAFT" && (
            <p className="mt-3 rounded bg-[#FFF4E5] px-3 py-2 text-xs font-semibold text-[#B25E09]">
              WhatsApp Policy Notice: Generated copy is strictly an editable draft or template suggestion. Business-initiated broadcasts still require Meta WhatsApp template approval and prepaid wallet confirmation.
            </p>
          )}
          <button
            type="button"
            disabled={busy}
            onClick={() =>
              void runCopyGeneration({
                contentType: seoContentType,
                category:
                  seoContentType === "SEO_COPY"
                    ? "SEO_CONTENT"
                    : seoContentType === "WHATSAPP_DRAFT"
                      ? "WHATSAPP_DRAFT"
                      : seoContentType,
                platform: seoContentType === "WHATSAPP_DRAFT" ? "whatsapp" : "seo",
                platforms: [seoContentType === "WHATSAPP_DRAFT" ? "whatsapp" : "seo"],
              })
            }
            data-testid="ai-generate-seo-btn"
            className="mt-4 rounded-[6px] bg-[var(--brand-primary)] px-4 py-2 text-sm font-bold text-white"
          >
            Generate Marketing Draft
          </button>
        </PulseCard>
      )}

      {/* ── SUB-TAB 4: IMAGE STUDIO ── */}
      {subTab === "image" && (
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
            <form onSubmit={(e) => void handleGenerateImages(e)} className="space-y-4">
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
                    onClick={() => void handleEnhanceImagePrompt()}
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
                                setFeedback("Saved creative image into Business Brand Assets.");
                                await invalidateStudio();
                              } catch (err) {
                                handleError(err, "Failed to save to Brand Assets.");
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
      )}

      {/* ── SUB-TAB 5: VIDEO SCRIPTS & CAPABILITY GATE ── */}
      {subTab === "video" && (
        <div className="grid gap-6 lg:grid-cols-2">
          <PulseCard
            title="Video Scripts, Hooks & Scene-by-Scene Storyboards"
            eyebrow="Reels, Shorts & YouTube Creative Planning"
            data-testid="ai-video-script-card"
          
        hint={{
          what: "Displays and manages video scripts, hooks & scene-by-scene storyboards controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes video scripts, hooks & scene-by-scene storyboards governance and day-to-day workflow execution.",
        }}
      >
            <div className="space-y-4">
              <div>
                <label className="mb-1 block text-xs font-bold uppercase">Video Concept / Topic</label>
                <input
                  value={topic}
                  onChange={(e) => setTopic(e.target.value)}
                  className="w-full rounded-[6px] border border-[#D4C8BE] px-3 py-2 text-sm dark:border-[#334155] dark:bg-[var(--brand-ink)] dark:text-white"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-bold uppercase">Target Duration (sec)</label>
                <input
                  type="number"
                  min={15}
                  max={180}
                  value={scriptDuration}
                  onChange={(e) => setScriptDuration(Number(e.target.value) || 30)}
                  className="w-full rounded-[6px] border border-[#D4C8BE] px-3 py-2 text-sm dark:border-[#334155] dark:bg-[var(--brand-ink)] dark:text-white"
                />
              </div>
              <button
                type="button"
                disabled={busy}
                onClick={() =>
                  void runCopyGeneration({
                    contentType: "VIDEO_SCRIPT",
                    category: "VIDEO_SCRIPT",
                    platform: "youtube",
                    platforms: ["youtube"],
                  })
                }
                data-testid="ai-generate-video-script-btn"
                className="rounded-[6px] bg-[var(--brand-primary)] px-4 py-2 text-sm font-bold text-white"
              >
                Generate Video Script & Storyboard
              </button>
            </div>
          </PulseCard>

          <PulseCard
            title="Direct AI Video Rendering Status"
            eyebrow="Honest Provider Capability Gate · Zero Video Quota Charged If Unavailable"
            data-testid="ai-video-capability-card"
          
        hint={{
          what: "Displays and manages direct ai video rendering status controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes direct ai video rendering status governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
            <form onSubmit={(e) => void handleRequestVideoRender(e)} className="space-y-4">
              <p className="text-xs text-[#4A433D] dark:text-[#C8C0B8]">
                Direct video synthesis executes only when a verified video provider (e.g. licensed Replicate video token) is explicitly enabled. Otherwise the gateway truthfully reports unavailability and refunds any quota reservation.
              </p>
              <input
                value={videoPrompt}
                onChange={(e) => setVideoPrompt(e.target.value)}
                data-testid="ai-video-render-prompt"
                className="w-full rounded-[6px] border border-[#D4C8BE] px-3 py-2 text-sm dark:border-[#334155] dark:bg-[var(--brand-ink)] dark:text-white"
              />
              <button
                type="submit"
                disabled={busy}
                data-testid="ai-request-video-render-btn"
                className="rounded-[6px] border border-[var(--brand-ink)] bg-white px-4 py-2 text-sm font-bold text-[var(--brand-ink)] hover:bg-[var(--brand-ink)] hover:text-white"
              >
                Check & Request Video Render
              </button>
              {videoNotice && (
                <div
                  className="rounded bg-[#FFF4E5] px-3 py-2 text-xs font-medium text-[#B25E09]"
                  data-testid="ai-video-capability-notice"
                >
                  {videoNotice}
                </div>
              )}
            </form>
          </PulseCard>
        </div>
      )}

      {/* ── SUB-TAB 6: CONTENT LIBRARY, REFINE & VERSION HISTORY ── */}
      {subTab === "library" && (
        <div className="grid gap-6 lg:grid-cols-3">
          <PulseCard
            title="Saved Draft Library & Folders"
            eyebrow="Filter, Favorite, Search & Duplicate"
            data-testid="ai-library-list-card"
          
        hint={{
          what: "Displays and manages saved draft library & folders controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes saved draft library & folders governance and day-to-day workflow execution.",
        }}
      >
            <div className="space-y-3">
              <div className="flex gap-2">
                <input
                  value={newFolderName}
                  onChange={(e) => setNewFolderName(e.target.value)}
                  placeholder="New folder name..."
                  className="flex-1 rounded-[6px] border border-[#D4C8BE] px-2.5 py-1.5 text-xs dark:border-[#334155] dark:bg-[var(--brand-ink)] dark:text-white"
                />
                <button
                  type="button"
                  onClick={() =>
                    void (async () => {
                      if (!newFolderName.trim()) return;
                      try {
                        await apiRequest<AiContentFolderDTO>("/api/v1/ai/folders", {
                          method: "POST",
                          ...authOpts,
                          body: {
                            business_id: selectedBusinessId || null,
                            name: newFolderName.trim(),
                          },
                        });
                        setNewFolderName("");
                        await invalidateStudio();
                      } catch (err) {
                        handleError(err, "Failed to create folder.");
                      }
                    })()
                  }
                  data-testid="ai-create-folder-btn"
                  className="rounded bg-[var(--brand-ink)] px-3 py-1.5 text-xs font-bold text-white"
                >
                  Add Folder
                </button>
              </div>

              <div className="grid grid-cols-2 gap-2">
                <input
                  value={librarySearch}
                  onChange={(e) => setLibrarySearch(e.target.value)}
                  placeholder="Search drafts..."
                  data-testid="ai-library-search-input"
                  className="rounded-[6px] border border-[#D4C8BE] px-2.5 py-1.5 text-xs dark:border-[#334155] dark:bg-[var(--brand-ink)] dark:text-white"
                />
                <select
                  value={selectedFolderId}
                  onChange={(e) => setSelectedFolderId(e.target.value)}
                  className="rounded-[6px] border border-[#D4C8BE] px-2 py-1.5 text-xs dark:border-[#334155] dark:bg-[var(--brand-ink)] dark:text-white"
                >
                  <option value="">All Folders</option>
                  {folders.map((f) => (
                    <option key={f.id} value={f.id}>
                      {f.name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="flex items-center justify-between text-xs">
                <select
                  value={libraryPlatformFilter}
                  onChange={(e) => setLibraryPlatformFilter(e.target.value)}
                  className="rounded border border-[#D4C8BE] px-2 py-1 dark:border-[#334155] dark:bg-[var(--brand-ink)]"
                >
                  <option value="">All Platforms</option>
                  {SOCIAL_PLATFORMS.map((p) => (
                    <option key={p} value={p}>
                      {p}
                    </option>
                  ))}
                </select>
                <label className="flex items-center gap-1">
                  <input
                    type="checkbox"
                    checked={libraryFavoriteOnly}
                    onChange={(e) => setLibraryFavoriteOnly(e.target.checked)}
                  />
                  Favorites Only
                </label>
              </div>

              <div className="max-h-96 space-y-2 overflow-y-auto">
                {contents.map((c) => (
                  <button
                    key={c.id}
                    type="button"
                    onClick={() => {
                      setActiveDraft(c);
                      setDraftTitleEdit(c.title);
                      setDraftBodyEdit(c.body_text);
                    }}
                    data-testid={`ai-library-item-${c.id}`}
                    className={`w-full rounded-[6px] border p-2.5 text-left text-xs transition ${
                      activeDraft?.id === c.id
                        ? "border-[var(--brand-primary)] bg-[#FCE8E6]/40"
                        : "border-[#CBD5E1] dark:border-[#334155]"
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-[var(--brand-ink)] dark:text-white truncate">
                        {c.is_favorite ? "★ " : ""}
                        {c.title}
                      </span>
                      <StatusBadge status={c.status} />
                    </div>
                    <p className="mt-1 text-[11px] text-[#756D65]">
                      {c.platform} · {c.content_type} · v{c.current_version_number}
                    </p>
                  </button>
                ))}
              </div>
            </div>
          </PulseCard>

          <div className="lg:col-span-2">
            <PulseCard
              title={activeDraft ? `Draft Workspace: ${activeDraft.title}` : "Select a Saved Draft"}
              eyebrow="Manual Edits · 14 One-Click AI Refinements · Immutable Version Rollback"
              data-testid="ai-draft-workspace-card"
            
        hint={{
          what: "Displays and manages manual edits · 14 one-click ai refinements · immutable version rollback controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes manual edits · 14 one-click ai refinements · immutable version rollback governance and day-to-day workflow execution.",
        }}
      >
              {!activeDraft ? (
                <p className="text-sm text-[#756D65]">
                  Select any draft from the Content Library list to edit, refine with AI, favorite, duplicate, or restore a prior version.
                </p>
              ) : (
                <div className="space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <StatusBadge status={activeDraft.status} />
                      <span className="text-xs text-[#756D65]">
                        Version v{activeDraft.current_version_number} · {activeDraft.platform}
                      </span>
                    </div>
                    <div className="flex gap-2">
                      <button
                        type="button"
                        onClick={() =>
                          void (async () => {
                            try {
                              await apiRequest("/api/v1/approvals/instances/submit", {
                                method: "POST",
                                ...authOpts,
                                body: {
                                  target_type: "AI_CONTENT",
                                  ai_content_id: activeDraft.id,
                                },
                              });
                              setFeedback("Submitted AI draft to Approval Workflow.");
                              await invalidateStudio();
                            } catch (err) {
                              handleError(err, "Failed to submit draft for approval.");
                            }
                          })()
                        }
                        data-testid="ai-submit-approval-btn"
                        className="rounded bg-[#330033] px-2.5 py-1 text-xs font-bold text-white"
                      >
                        Submit for Approval
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          void (async () => {
                            const updated = await apiRequest<AiGeneratedContentDTO>(
                              `/api/v1/ai/contents/${activeDraft.id}`,
                              {
                                method: "PATCH",
                                ...authOpts,
                                body: { is_favorite: !activeDraft.is_favorite },
                              }
                            );
                            setActiveDraft(updated.data);
                            await invalidateStudio();
                          })()
                        }
                        className="rounded border border-[#D4C8BE] px-2.5 py-1 text-xs font-semibold"
                      >
                        {activeDraft.is_favorite ? "Unfavorite" : "Favorite"}
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          void (async () => {
                            const dup = await apiRequest<AiGeneratedContentDTO>(
                              `/api/v1/ai/contents/${activeDraft.id}/duplicate`,
                              { method: "POST", ...authOpts }
                            );
                            setActiveDraft(dup.data);
                            setDraftTitleEdit(dup.data.title);
                            setDraftBodyEdit(dup.data.body_text);
                            await invalidateStudio();
                          })()
                        }
                        className="rounded border border-[#D4C8BE] px-2.5 py-1 text-xs font-semibold"
                      >
                        Duplicate
                      </button>
                    </div>
                  </div>

                  <form onSubmit={(e) => void handleManualDraftSave(e)} className="space-y-3">
                    <input
                      value={draftTitleEdit}
                      onChange={(e) => setDraftTitleEdit(e.target.value)}
                      data-testid="ai-draft-title-input"
                      className="w-full rounded-[6px] border border-[#D4C8BE] px-3 py-2 text-sm font-semibold dark:border-[#334155] dark:bg-[var(--brand-ink)] dark:text-white"
                    />
                    <textarea
                      rows={5}
                      value={draftBodyEdit}
                      onChange={(e) => setDraftBodyEdit(e.target.value)}
                      data-testid="ai-draft-body-input"
                      className="w-full rounded-[6px] border border-[#D4C8BE] p-3 text-sm dark:border-[#334155] dark:bg-[var(--brand-ink)] dark:text-white"
                    />
                    <button
                      type="submit"
                      disabled={busy}
                      data-testid="ai-draft-save-btn"
                      className="rounded-[6px] bg-[var(--brand-ink)] px-4 py-1.5 text-xs font-bold text-white"
                    >
                      Save Manual Edit (New Version)
                    </button>
                  </form>

                  <div className="border-t border-[#CBD5E1] pt-3 dark:border-[#334155]">
                    <p className="mb-2 text-xs font-bold uppercase text-[#4A433D] dark:text-[#C8C0B8]">
                      AI One-Click Improvement Actions
                    </p>
                    <div className="mb-2 flex flex-wrap gap-2 text-xs">
                      <select
                        value={translateTargetLang}
                        onChange={(e) => setTranslateTargetLang(e.target.value)}
                        className="rounded border border-[#D4C8BE] px-2 py-1 dark:border-[#334155] dark:bg-[var(--brand-ink)]"
                      >
                        <option value="es">Translate: Spanish (es)</option>
                        <option value="fr">Translate: French (fr)</option>
                        <option value="de">Translate: German (de)</option>
                      </select>
                      <select
                        value={adaptTargetPlatform}
                        onChange={(e) => setAdaptTargetPlatform(e.target.value)}
                        className="rounded border border-[#D4C8BE] px-2 py-1 dark:border-[#334155] dark:bg-[var(--brand-ink)]"
                      >
                        {SOCIAL_PLATFORMS.map((p) => (
                          <option key={p} value={p}>
                            Adapt: {p}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {REFINE_ACTIONS.map((a) => (
                        <button
                          key={a.key}
                          type="button"
                          disabled={busy}
                          onClick={() => void handleRefineActive(a.key)}
                          data-testid={`ai-refine-btn-${a.key}`}
                          className="rounded bg-[#F0FDFA] px-2.5 py-1 text-xs font-semibold text-[var(--brand-ink)] hover:bg-[var(--brand-primary)] hover:text-white"
                        >
                          {a.label}
                        </button>
                      ))}
                    </div>
                  </div>

                  <div className="border-t border-[#CBD5E1] pt-3 dark:border-[#334155]">
                    <p className="mb-2 text-xs font-bold uppercase text-[#4A433D] dark:text-[#C8C0B8]">
                      Immutable Version History
                    </p>
                    <div className="max-h-48 space-y-2 overflow-y-auto">
                      {(contentVersionsQuery.data ?? []).map((v) => (
                        <div
                          key={v.id}
                          className="flex items-start justify-between gap-2 rounded border border-[#CBD5E1] p-2 text-xs dark:border-[#334155]"
                        >
                          <div>
                            <p className="font-bold">
                              v{v.version_number} · {v.edit_action}
                            </p>
                            <p className="line-clamp-2 text-[#756D65]">{v.body_text}</p>
                          </div>
                          {v.version_number !== activeDraft.current_version_number && (
                            <button
                              type="button"
                              onClick={() => void handleRestoreVersion(v.version_number)}
                              data-testid={`ai-restore-version-${v.version_number}`}
                              className="shrink-0 rounded bg-[var(--brand-ink)] px-2 py-1 text-[11px] font-bold text-white"
                            >
                              Restore
                            </button>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              )}
            </PulseCard>
          </div>
        </div>
      )}

      {/* ── SUB-TAB 7: PROMPT TEMPLATES & BRAND VOICES ── */}
      {subTab === "prompts" && (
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
                          setFeedback("Custom prompt template created (v1).");
                          await invalidateStudio();
                        } catch (err) {
                          handleError(err, "Failed to create prompt template.");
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
                            handleError(err, "Prompt test failed.");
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
                        setFeedback("Brand voice profile saved.");
                        await invalidateStudio();
                      } catch (err) {
                        handleError(err, "Failed to save brand voice profile.");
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
      )}

      {/* ── SUB-TAB 8: AI USAGE & QUOTAS ── */}
      {subTab === "usage" && (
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
      )}

      {/* ── SUB-TAB 9: AI SETTINGS (OWNER / ADMIN ONLY) ── */}
      {subTab === "settings" && (
        <PulseCard
          title="Organization AI Provider Keys & Fallback Settings"
          eyebrow="AES-256-GCM Encrypted Secrets · Owner & Admin Access Only"
          data-testid="ai-settings-card"
        
        hint={{
          what: "Displays and manages organization ai provider keys & fallback settings controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes organization ai provider keys & fallback settings governance and day-to-day workflow execution.",
        }}
      >
          {!canManageProviders ? (
            <p
              className="rounded bg-[#FFF4E5] px-4 py-3 text-sm font-medium text-[#B25E09]"
              data-testid="ai-settings-rbac-restricted"
            >
              Restricted: Only organization Owners and Administrators can manage external AI provider keys, fallback ordering, and vendor connectivity checks.
            </p>
          ) : (
            <div className="grid gap-6 lg:grid-cols-2">
              <form onSubmit={(e) => void handleSaveProviderConfig(e)} className="space-y-3">
                <div>
                  <label className="mb-1 block text-xs font-bold uppercase">Target Provider</label>
                  <select
                    value={providerKeyToEdit}
                    onChange={(e) => setProviderKeyToEdit(e.target.value)}
                    data-testid="ai-settings-provider-select"
                    className="w-full rounded-[6px] border border-[#D4C8BE] px-3 py-2 text-sm dark:border-[#334155] dark:bg-[var(--brand-ink)]"
                  >
                    {providers.map((p) => (
                      <option key={p.provider_key} value={p.provider_key}>
                        {p.display_name} ({p.provider_key})
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-bold uppercase">
                    API Key (Stored Encrypted via AES-256-GCM; Leave Blank to Keep Existing)
                  </label>
                  <input
                    type="password"
                    value={providerSecretInput}
                    onChange={(e) => setProviderSecretInput(e.target.value)}
                    placeholder="sk-... / AIza..."
                    data-testid="ai-settings-apikey-input"
                    className="w-full rounded-[6px] border border-[#D4C8BE] px-3 py-2 text-sm dark:border-[#334155] dark:bg-[var(--brand-ink)]"
                  />
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="mb-1 block text-xs font-bold uppercase">Timeout (sec)</label>
                    <input
                      type="number"
                      min={2}
                      max={120}
                      value={providerTimeoutInput}
                      onChange={(e) => setProviderTimeoutInput(Number(e.target.value) || 20)}
                      className="w-full rounded-[6px] border border-[#D4C8BE] px-3 py-2 text-sm dark:border-[#334155] dark:bg-[var(--brand-ink)]"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-bold uppercase">Max Retries</label>
                    <input
                      type="number"
                      min={0}
                      max={5}
                      value={providerRetriesInput}
                      onChange={(e) => setProviderRetriesInput(Number(e.target.value) || 2)}
                      className="w-full rounded-[6px] border border-[#D4C8BE] px-3 py-2 text-sm dark:border-[#334155] dark:bg-[var(--brand-ink)]"
                    />
                  </div>
                </div>
                <input
                  value={providerBaseUrlInput}
                  onChange={(e) => setProviderBaseUrlInput(e.target.value)}
                  placeholder="Optional HTTPS custom gateway base URL..."
                  className="w-full rounded-[6px] border border-[#D4C8BE] px-3 py-2 text-sm dark:border-[#334155] dark:bg-[var(--brand-ink)]"
                />
                <button
                  type="submit"
                  disabled={busy}
                  data-testid="ai-settings-save-btn"
                  className="rounded-[6px] bg-[var(--brand-primary)] px-4 py-2 text-sm font-bold text-white"
                >
                  Save Encrypted Provider Settings
                </button>
              </form>

              <div className="space-y-2">
                {providers.map((p) => (
                  <div
                    key={p.provider_key}
                    className="flex items-center justify-between gap-2 rounded border border-[#CBD5E1] p-3 text-xs dark:border-[#334155]"
                  >
                    <div>
                      <p className="font-bold">
                        {p.display_name}{" "}
                        {p.api_key_masked && (
                          <span className="font-mono text-[#756D65]">({p.api_key_masked})</span>
                        )}
                      </p>
                      <p className="text-[#756D65]">
                        Timeout {p.timeout_seconds}s · Retries {p.max_retries} ·{" "}
                        {p.is_configured
                          ? "Key Configured"
                          : p.is_sandbox_fallback_active
                            ? "Deterministic Sandbox Fallback"
                            : "Unconfigured"}
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <StatusBadge status={p.health_status} />
                      <button
                        type="button"
                        onClick={() => void handleTestProvider(p.provider_key)}
                        data-testid={`ai-test-provider-${p.provider_key}`}
                        className="rounded bg-[var(--brand-ink)] px-2.5 py-1 font-semibold text-white"
                      >
                        Test
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </PulseCard>
      )}

      {subTab === "creative_studio" && (
        <CreativeStudioWorkspace
          accessToken={accessToken}
          activeOrgId={activeOrgId}
          businesses={businesses}
        />
      )}
    </div>
  );
}
