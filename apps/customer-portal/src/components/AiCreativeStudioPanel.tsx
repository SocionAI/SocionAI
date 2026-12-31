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
import { ApiClientError, PulseCard, apiRequest } from "@socion/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useEffect, useState } from "react";
import { useCustomerSessionStore } from "@/store/session";
import { CreativeStudioWorkspace } from "./creative-studio/CreativeStudioWorkspace";
import { DigitalAssetsLibrarySection } from "./creative-studio/DigitalAssetsLibrarySection";
import { AiContentTypeGrid } from "./AiContentTypeGrid";
import { type StudioSubTab } from "./ai-studio/constants";
import { StudioAiSettingsTab } from "./ai-studio/StudioAiSettingsTab";
import { StudioBlogTab } from "./ai-studio/StudioBlogTab";
import { StudioImageTab } from "./ai-studio/StudioImageTab";
import { StudioLibraryTab } from "./ai-studio/StudioLibraryTab";
import { StudioSeoTab } from "./ai-studio/StudioSeoTab";
import { StudioSocialTab } from "./ai-studio/StudioSocialTab";
import { StudioTemplatesVoicesTab } from "./ai-studio/StudioTemplatesVoicesTab";
import { StudioUsageTab } from "./ai-studio/StudioUsageTab";
import { StudioVideoTab } from "./ai-studio/StudioVideoTab";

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

      {subTab === "social" && (
        <StudioSocialTab
          topic={topic}
          setTopic={setTopic}
          multiPlatformEnabled={multiPlatformEnabled}
          setMultiPlatformEnabled={setMultiPlatformEnabled}
          selectedPromptId={selectedPromptId}
          setSelectedPromptId={setSelectedPromptId}
          prompts={prompts}
          targetPlatforms={targetPlatforms}
          setTargetPlatforms={setTargetPlatforms}
          primaryPlatform={primaryPlatform}
          setPrimaryPlatform={setPrimaryPlatform}
          toneOverride={toneOverride}
          setToneOverride={setToneOverride}
          language={language}
          setLanguage={setLanguage}
          numVariants={numVariants}
          setNumVariants={setNumVariants}
          ctaInput={ctaInput}
          setCtaInput={setCtaInput}
          busy={busy}
          latestCopySummary={latestCopySummary}
          latestGenerated={latestGenerated}
          onGenerateSocial={() =>
            void runCopyGeneration({
              contentType: "SOCIAL_POST",
              category: "SOCIAL_POST",
              platform: primaryPlatform,
              platforms: multiPlatformEnabled ? targetPlatforms : [primaryPlatform],
            })
          }
          onSelectForRefine={(item) => {
            setActiveDraft(item);
            setDraftTitleEdit(item.title);
            setDraftBodyEdit(item.body_text);
            setSubTab("library");
          }}
        />
      )}

      {subTab === "blog" && (
        <StudioBlogTab
          topic={topic}
          setTopic={setTopic}
          seoKeywordsInput={seoKeywordsInput}
          setSeoKeywordsInput={setSeoKeywordsInput}
          busy={busy}
          latestGenerated={latestGenerated}
          onGenerateBlog={() =>
            void runCopyGeneration({
              contentType: "BLOG_ARTICLE",
              category: "BLOG_ARTICLE",
              platform: "blog",
              platforms: ["blog"],
            })
          }
        />
      )}

      {subTab === "seo" && (
        <StudioSeoTab
          seoContentType={seoContentType}
          setSeoContentType={setSeoContentType}
          topic={topic}
          setTopic={setTopic}
          busy={busy}
          onGenerateSeo={() =>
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
        />
      )}

      {subTab === "image" && (
        <StudioImageTab
          imageIdea={imageIdea}
          setImageIdea={setImageIdea}
          imagePrompt={imagePrompt}
          setImagePrompt={setImagePrompt}
          imageFormat={imageFormat}
          setImageFormat={setImageFormat}
          imageStyle={imageStyle}
          setImageStyle={setImageStyle}
          imageVariations={imageVariations}
          setImageVariations={setImageVariations}
          saveToBrandAssets={saveToBrandAssets}
          setSaveToBrandAssets={setSaveToBrandAssets}
          mediaAssets={mediaAssets}
          busy={busy}
          authOpts={authOpts}
          onEnhanceImagePrompt={() => void handleEnhanceImagePrompt()}
          onGenerateImages={(e) => void handleGenerateImages(e)}
          onSaveFeedback={setFeedback}
          onError={handleError}
          onRefreshStudio={invalidateStudio}
        />
      )}

      {subTab === "video" && (
        <StudioVideoTab
          topic={topic}
          setTopic={setTopic}
          scriptDuration={scriptDuration}
          setScriptDuration={setScriptDuration}
          videoPrompt={videoPrompt}
          setVideoPrompt={setVideoPrompt}
          videoNotice={videoNotice}
          busy={busy}
          onGenerateScript={() =>
            void runCopyGeneration({
              contentType: "VIDEO_SCRIPT",
              category: "VIDEO_SCRIPT",
              platform: "youtube",
              platforms: ["youtube"],
            })
          }
          onRequestVideoRender={(e) => void handleRequestVideoRender(e)}
        />
      )}

      {subTab === "library" && (
        <StudioLibraryTab
          selectedBusinessId={selectedBusinessId}
          newFolderName={newFolderName}
          setNewFolderName={setNewFolderName}
          librarySearch={librarySearch}
          setLibrarySearch={setLibrarySearch}
          selectedFolderId={selectedFolderId}
          setSelectedFolderId={setSelectedFolderId}
          folders={folders}
          libraryPlatformFilter={libraryPlatformFilter}
          setLibraryPlatformFilter={setLibraryPlatformFilter}
          libraryFavoriteOnly={libraryFavoriteOnly}
          setLibraryFavoriteOnly={setLibraryFavoriteOnly}
          contents={contents}
          activeDraft={activeDraft}
          setActiveDraft={setActiveDraft}
          draftTitleEdit={draftTitleEdit}
          setDraftTitleEdit={setDraftTitleEdit}
          draftBodyEdit={draftBodyEdit}
          setDraftBodyEdit={setDraftBodyEdit}
          translateTargetLang={translateTargetLang}
          setTranslateTargetLang={setTranslateTargetLang}
          adaptTargetPlatform={adaptTargetPlatform}
          setAdaptTargetPlatform={setAdaptTargetPlatform}
          contentVersions={contentVersionsQuery.data ?? []}
          busy={busy}
          setBusy={setBusy}
          authOpts={authOpts}
          onManualDraftSave={(e) => void handleManualDraftSave(e)}
          onRefineActive={(actionKey) => void handleRefineActive(actionKey)}
          onRestoreVersion={(versionNumber) => void handleRestoreVersion(versionNumber)}
          onFeedback={setFeedback}
          onError={handleError}
          onRefreshStudio={invalidateStudio}
        />
      )}

      {subTab === "prompts" && (
        <StudioTemplatesVoicesTab
          canManagePrompts={canManagePrompts}
          selectedBusinessId={selectedBusinessId}
          promptNameInput={promptNameInput}
          setPromptNameInput={setPromptNameInput}
          promptCatInput={promptCatInput}
          setPromptCatInput={setPromptCatInput}
          promptUserTplInput={promptUserTplInput}
          setPromptUserTplInput={setPromptUserTplInput}
          promptTestTopic={promptTestTopic}
          setPromptTestTopic={setPromptTestTopic}
          promptTestPreview={promptTestPreview}
          setPromptTestPreview={setPromptTestPreview}
          prompts={prompts}
          selectedPromptVersions={selectedPromptVersions}
          setSelectedPromptVersions={setSelectedPromptVersions}
          voiceNameInput={voiceNameInput}
          setVoiceNameInput={setVoiceNameInput}
          voicePresetInput={voicePresetInput}
          setVoicePresetInput={setVoicePresetInput}
          voiceRestrictedInput={voiceRestrictedInput}
          setVoiceRestrictedInput={setVoiceRestrictedInput}
          voiceClaimsInput={voiceClaimsInput}
          setVoiceClaimsInput={setVoiceClaimsInput}
          voices={voices}
          authOpts={authOpts}
          onFeedback={setFeedback}
          onError={handleError}
          onRefreshStudio={invalidateStudio}
        />
      )}

      {subTab === "usage" && <StudioUsageTab usage={usage} />}

      {subTab === "settings" && (
        <StudioAiSettingsTab
          canManageProviders={canManageProviders}
          providers={providers}
          providerKeyToEdit={providerKeyToEdit}
          setProviderKeyToEdit={setProviderKeyToEdit}
          providerSecretInput={providerSecretInput}
          setProviderSecretInput={setProviderSecretInput}
          providerTimeoutInput={providerTimeoutInput}
          setProviderTimeoutInput={setProviderTimeoutInput}
          providerRetriesInput={providerRetriesInput}
          setProviderRetriesInput={setProviderRetriesInput}
          providerBaseUrlInput={providerBaseUrlInput}
          setProviderBaseUrlInput={setProviderBaseUrlInput}
          busy={busy}
          onSaveProviderConfig={(e) => void handleSaveProviderConfig(e)}
          onTestProvider={(providerKey) => void handleTestProvider(providerKey)}
        />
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
