"use client";

import type {
  AiGeneratedContentDTO,
  AiGeneratedMediaAssetDTO,
  Business,
  BusinessLocation,
  ContentScheduleDTO,
  MediaPresignResponseDTO,
  PreflightValidationResponseDTO,
  PublishingDestinationDTO,
  PublishingMediaAssetDTO,
} from "@socion/ts-types";
import { ApiClientError, StatusBadge, apiRequest } from "@socion/ui";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useEffect, useMemo, useState } from "react";
import { useCustomerSessionStore } from "@/store/session";

interface Props {
  open: boolean;
  onClose: () => void;
  onSelectProvider?: (providerKey: string) => void;
  defaultBusinessId?: string;
}

const IANA_TIMEZONES = [
  "Asia/Kolkata",
  "UTC",
  "America/New_York",
  "America/Los_Angeles",
  "Europe/London",
  "Asia/Dubai",
  "Australia/Sydney",
];

const CONTENT_TYPES = [
  "SOCIAL_POST",
  "EVENT_POST",
  "OFFER_POST",
  "ARTICLE",
  "VIDEO",
  "SHORT_VIDEO",
  "PIN",
  "THREAD",
  "WHATSAPP_TEMPLATE",
] as const;

const CONTENT_CATEGORIES = [
  "GENERAL",
  "PROMOTION",
  "PRODUCT_LAUNCH",
  "EDUCATIONAL",
  "EVENT",
  "ANNOUNCEMENT",
] as const;

export function PublishingComposerModal({
  open,
  onClose,
  onSelectProvider,
  defaultBusinessId,
}: Props) {
  const { user, accessToken, activeOrgId } = useCustomerSessionStore();
  const queryClient = useQueryClient();
  const authOpts = { accessToken, organizationId: activeOrgId };

  const [businessId, setBusinessId] = useState(defaultBusinessId ?? "");
  const [locationId, setLocationId] = useState("");
  const [title, setTitle] = useState("");
  const [baseBody, setBaseBody] = useState("");
  const [linkUrl, setLinkUrl] = useState("");
  const [hashtagsRaw, setHashtagsRaw] = useState("");
  const [contentType, setContentType] = useState<string>("SOCIAL_POST");
  const [contentCategory, setContentCategory] = useState<string>("GENERAL");
  const [campaignLabel, setCampaignLabel] = useState("");
  const [assignedUserId, setAssignedUserId] = useState("");
  const [timezoneName, setTimezoneName] = useState("Asia/Kolkata");
  const [scheduledAtLocal, setScheduledAtLocal] = useState("");
  const [selectedAiContentId, setSelectedAiContentId] = useState<string>("");

  const [selectedKeys, setSelectedKeys] = useState<string[]>([]);
  const [variantMap, setVariantMap] = useState<Record<string, Record<string, unknown>>>({});
  const [attachedMedia, setAttachedMedia] = useState<PublishingMediaAssetDTO[]>([]);
  const [validationResult, setValidationResult] = useState<PreflightValidationResponseDTO | null>(
    null
  );
  const [previewDestKey, setPreviewDestKey] = useState<string>("");
  const [errorBanner, setErrorBanner] = useState<string | null>(null);
  const [successBanner, setSuccessBanner] = useState<string | null>(null);

  const bizQuery = useQuery({
    queryKey: ["publishing-businesses", activeOrgId],
    enabled: open && Boolean(user && activeOrgId),
    queryFn: async () => {
      const res = await apiRequest<Business[]>("/api/v1/businesses", authOpts);
      return Array.isArray(res.data) ? res.data : [];
    },
  });

  useEffect(() => {
    const first = bizQuery.data?.[0];
    if (!businessId && first) {
      setBusinessId(first.id);
      if (first.timezone) setTimezoneName(first.timezone);
    }
  }, [bizQuery.data, businessId]);

  const locQuery = useQuery({
    queryKey: ["publishing-locations", activeOrgId, businessId],
    enabled: open && Boolean(user && activeOrgId && businessId),
    queryFn: async () => {
      const res = await apiRequest<BusinessLocation[]>(
        `/api/v1/businesses/${businessId}/locations`,
        authOpts
      );
      return Array.isArray(res.data) ? res.data : [];
    },
  });

  useEffect(() => {
    const selectedLoc = locQuery.data?.find((l) => l.id === locationId);
    if (selectedLoc?.timezone) {
      setTimezoneName(selectedLoc.timezone);
    }
  }, [locationId, locQuery.data]);

  const membersQuery = useQuery({
    queryKey: ["publishing-members", activeOrgId],
    enabled: open && Boolean(user && activeOrgId),
    queryFn: async () => {
      try {
        const res = await apiRequest<Array<{ user_id: string; full_name?: string; email?: string }>>(
          `/api/v1/organizations/${activeOrgId}/members`,
          authOpts
        );
        if (!Array.isArray(res.data)) return [];
        return res.data.filter(
          (m): m is { user_id: string; full_name?: string; email?: string } =>
            Boolean(m && typeof m === "object" && typeof m.user_id === "string")
        );
      } catch {
        return [];
      }
    },
  });

  const destQuery = useQuery({
    queryKey: ["publishing-destinations", activeOrgId],
    enabled: open && Boolean(user && activeOrgId),
    queryFn: async () => {
      const res = await apiRequest<PublishingDestinationDTO[]>(
        "/api/v1/publishing/destinations",
        authOpts
      );
      if (!Array.isArray(res.data)) return [];
      return res.data.filter(
        (d): d is PublishingDestinationDTO =>
          Boolean(d && typeof d === "object" && "external_account_ref_id" in d)
      );
    },
  });

  const aiContentsQuery = useQuery({
    queryKey: ["publishing-ai-contents", activeOrgId, businessId],
    enabled: open && Boolean(user && activeOrgId),
    queryFn: async () => {
      const qs = businessId ? `?business_id=${encodeURIComponent(businessId)}` : "";
      const res = await apiRequest<AiGeneratedContentDTO[]>(`/api/v1/ai/contents${qs}`, authOpts);
      return Array.isArray(res.data) ? res.data : [];
    },
  });

  const aiMediaQuery = useQuery({
    queryKey: ["publishing-ai-media", activeOrgId, businessId],
    enabled: open && Boolean(user && activeOrgId),
    queryFn: async () => {
      const qs = businessId ? `?business_id=${encodeURIComponent(businessId)}` : "";
      const res = await apiRequest<AiGeneratedMediaAssetDTO[]>(
        `/api/v1/ai/media${qs}`,
        authOpts
      );
      return Array.isArray(res.data) ? res.data : [];
    },
  });

  const dests = useMemo(() => {
    const raw = destQuery.data ?? [];
    const allowed = businessId
      ? raw.filter((d) => d.business_id === businessId || !d.business_id)
      : raw;
    return [...allowed].sort((a, b) => {
      const aMapped = businessId && a.business_id === businessId ? 0 : 1;
      const bMapped = businessId && b.business_id === businessId ? 0 : 1;
      return aMapped - bMapped;
    });
  }, [destQuery.data, businessId]);
  const destKeyFor = (d: PublishingDestinationDTO) =>
    `${d.provider_key}:${d.external_account_ref_id}`;

  const selectedDestinations = useMemo(
    () => dests.filter((d) => selectedKeys.includes(destKeyFor(d))),
    [dests, selectedKeys]
  );

  const toggleDestination = (d: PublishingDestinationDTO) => {
    const key = destKeyFor(d);
    setValidationResult(null);
    setSelectedKeys((prev) => {
      if (prev.includes(key)) {
        return prev.filter((k) => k !== key);
      }
      setPreviewDestKey(key);
      // Pre-populate required default variant values (e.g., Pinterest first board)
      if (d.provider_key === "pinterest" && Array.isArray(d.metadata?.boards)) {
        const firstBoard = (d.metadata.boards as Array<{ id: string }>)[0];
        if (firstBoard?.id) {
          setVariantMap((vm) => ({
            ...vm,
            [key]: { board_db_id: firstBoard.id, ...(vm[key] ?? {}) },
          }));
        }
      }
      return [...prev, key];
    });
  };

  const handleImportAiCopy = (aiId: string) => {
    setSelectedAiContentId(aiId);
    const doc = aiContentsQuery.data?.find((c) => c.id === aiId);
    if (!doc) return;
    setTitle(doc.title);
    setBaseBody(doc.body_text);
    if (Array.isArray(doc.hashtags_json) && doc.hashtags_json.length > 0) {
      setHashtagsRaw(doc.hashtags_json.map((h) => h.replace(/^#/, "")).join(", "));
    }
  };

  const importAiMediaMutation = useMutation({
    mutationFn: async (aiMediaId: string) => {
      const res = await apiRequest<PublishingMediaAssetDTO>(
        "/api/v1/publishing/media/import-ai",
        {
          ...authOpts,
          method: "POST",
          includeIdempotencyKey: true,
          body: {
            business_id: businessId,
            location_id: locationId || null,
            ai_media_asset_id: aiMediaId,
          },
        }
      );
      return res.data;
    },
    onSuccess: (asset) => {
      setAttachedMedia((prev) =>
        prev.some((m) => m.id === asset.id) ? prev : [...prev, asset]
      );
      setErrorBanner(null);
    },
    onError: (err) => {
      setErrorBanner(err instanceof ApiClientError ? err.message : "Failed to import AI asset.");
    },
  });

  const handleFileUpload = async (ev: React.ChangeEvent<HTMLInputElement>) => {
    const file = ev.target.files?.[0];
    if (!file || !businessId) return;
    setErrorBanner(null);
    const kind = file.type.startsWith("video/")
      ? "VIDEO"
      : file.type === "application/pdf"
        ? "DOCUMENT"
        : "IMAGE";
    try {
      const presign = await apiRequest<MediaPresignResponseDTO>(
        "/api/v1/publishing/media/presign",
        {
          ...authOpts,
          method: "POST",
          includeIdempotencyKey: true,
          body: {
            business_id: businessId,
            location_id: locationId || null,
            media_kind: kind,
            filename: file.name,
            mime_type: file.type || "image/jpeg",
            byte_length: Math.max(1, file.size),
          },
        }
      );
      if (
        presign.data.presigned_upload_url.startsWith("https://") &&
        !presign.data.presigned_upload_url.includes("localhost")
      ) {
        await fetch(presign.data.presigned_upload_url, {
          method: "PUT",
          headers: { "Content-Type": file.type || "application/octet-stream" },
          body: file,
        });
      }
      const completed = await apiRequest<PublishingMediaAssetDTO>(
        `/api/v1/publishing/media/${presign.data.media_asset_id}/complete`,
        {
          ...authOpts,
          method: "POST",
          includeIdempotencyKey: true,
        }
      );
      setAttachedMedia((prev) => [...prev, completed.data]);
    } catch (err) {
      setErrorBanner(err instanceof ApiClientError ? err.message : "Media staging failed.");
    }
  };

  const buildTargetsPayload = () =>
    selectedDestinations.map((d) => {
      const k = destKeyFor(d);
      return {
        provider_key: d.provider_key,
        external_account_ref_id: d.external_account_ref_id,
        destination_label: d.destination_label,
        variant_payload: variantMap[k] ?? {},
      };
    });

  const parseHashtags = () =>
    hashtagsRaw
      .split(",")
      .map((s) => s.trim().replace(/^#/, ""))
      .filter(Boolean);

  const validateMutation = useMutation({
    mutationFn: async () => {
      const res = await apiRequest<PreflightValidationResponseDTO>(
        "/api/v1/publishing/validate",
        {
          ...authOpts,
          method: "POST",
          body: {
            business_id: businessId,
            location_id: locationId || null,
            title: title || "Untitled",
            base_body: baseBody,
            link_url: linkUrl || null,
            hashtags: parseHashtags(),
            media_asset_ids: attachedMedia.map((m) => m.id),
            content_type: contentType,
            targets: buildTargetsPayload(),
          },
        }
      );
      return res.data;
    },
    onSuccess: (res) => {
      setValidationResult(res);
      setErrorBanner(null);
    },
    onError: (err) => {
      setErrorBanner(err instanceof ApiClientError ? err.message : "Validation failed.");
    },
  });

  const submitScheduleMutation = useMutation({
    mutationFn: async (mode: "draft" | "schedule" | "publish_now" | "approval") => {
      const res = await apiRequest<ContentScheduleDTO>("/api/v1/publishing/schedules", {
        ...authOpts,
        method: "POST",
        includeIdempotencyKey: true,
        body: {
          business_id: businessId,
          location_id: locationId || null,
          ai_content_id: selectedAiContentId || null,
          assigned_user_id: assignedUserId || null,
          title: title.trim() || "Omnichannel Post",
          base_body: baseBody,
          link_url: linkUrl.trim() || null,
          hashtags: parseHashtags(),
          media_asset_ids: attachedMedia.map((m) => m.id),
          content_type: contentType,
          content_category: contentCategory,
          campaign_label: campaignLabel.trim() || null,
          timezone: timezoneName,
          scheduled_at: mode === "publish_now" ? null : scheduledAtLocal || null,
          save_as_draft: mode === "draft",
          publish_now: mode === "publish_now",
          submit_for_approval: mode === "approval",
          targets: buildTargetsPayload(),
        },
      });
      return res.data;
    },
    onSuccess: async (created) => {
      setErrorBanner(null);
      setSuccessBanner(
        `Saved schedule "${created.title}" (${created.aggregate_status}) across ${created.targets.length} target(s).`
      );
      await queryClient.invalidateQueries({ queryKey: ["publishing-calendar"] });
      await queryClient.invalidateQueries({ queryKey: ["publishing-queue"] });
      await queryClient.invalidateQueries({ queryKey: ["publishing-history"] });
      await queryClient.invalidateQueries({ queryKey: ["publishing-notifications"] });
      await queryClient.invalidateQueries({ queryKey: ["approval-tasks"] });
      await queryClient.invalidateQueries({ queryKey: ["approval-instances"] });
      onClose();
    },
    onError: (err) => {
      setErrorBanner(
        err instanceof ApiClientError ? err.message : "Failed to save or schedule content."
      );
    },
  });

  if (!open) return null;

  const activePreviewDest =
    selectedDestinations.find((d) => destKeyFor(d) === previewDestKey) ??
    selectedDestinations[0] ??
    null;

  return (
    <div
      className="fixed inset-0 z-40 flex items-center justify-center bg-[var(--brand-ink)]/75 p-4"
      role="dialog"
      aria-modal="true"
      data-testid="publishing-composer-modal"
    >
      <div className="flex max-h-[92vh] w-full max-w-5xl flex-col overflow-hidden rounded-xl border border-[#C8BFB0] bg-white shadow-2xl dark:border-[#3E352B] dark:bg-[#1C1712]">
        <div className="flex items-center justify-between border-b border-[#E5DEC9] px-6 py-4 dark:border-[#3E352B]">
          <div>
            <p className="text-[11px] font-bold uppercase tracking-wider text-[var(--brand-primary)]">
              Omnichannel Post Composer & Scheduler
            </p>
            <h2 className="text-lg font-extrabold text-[var(--brand-ink)] dark:text-white">
              Compose, Validate & Schedule Content
            </h2>
          </div>
          <button
            type="button"
            data-testid="close-composer-modal"
            onClick={onClose}
            className="rounded border border-[#C8BFB0] px-3 py-1.5 text-xs font-bold hover:bg-[#F0FDFA] dark:border-[#3E352B]"
          >
            Close
          </button>
        </div>

        <div className="grid flex-1 gap-6 overflow-y-auto p-6 lg:grid-cols-12">
          {/* Left Form Column */}
          <div className="space-y-4 text-xs lg:col-span-7">
            {errorBanner && (
              <div className="rounded border border-[var(--brand-primary)]/40 bg-[#FEE2E2] p-3 font-semibold text-[#991B1B]">
                {errorBanner}
              </div>
            )}
            {successBanner && (
              <div className="rounded border border-[#16A34A]/40 bg-[#DCFCE7] p-3 font-semibold text-[#166534]">
                {successBanner}
              </div>
            )}

            <div className="grid gap-3 sm:grid-cols-2">
              <label className="flex flex-col gap-1">
                <span className="font-bold">Business *</span>
                <select
                  data-testid="composer-business-select"
                  value={businessId}
                  onChange={(e) => {
                    setBusinessId(e.target.value);
                    setLocationId("");
                  }}
                  className="rounded border border-[#C8BFB0] bg-white px-2.5 py-2 dark:border-[#3E352B] dark:bg-[#14110D]"
                >
                  <option value="">Select Business...</option>
                  {(bizQuery.data ?? []).map((b) => (
                    <option key={b.id} value={b.id}>
                      {b.name}
                    </option>
                  ))}
                </select>
              </label>

              <label className="flex flex-col gap-1">
                <span className="font-bold">Branch / Location</span>
                <select
                  value={locationId}
                  onChange={(e) => setLocationId(e.target.value)}
                  className="rounded border border-[#C8BFB0] bg-white px-2.5 py-2 dark:border-[#3E352B] dark:bg-[#14110D]"
                >
                  <option value="">All Branches / HQ</option>
                  {(locQuery.data ?? []).map((loc) => (
                    <option key={loc.id} value={loc.id}>
                      {loc.name}
                    </option>
                  ))}
                </select>
              </label>
            </div>

            {/* AI Creative Studio Reuse Bar */}
            <div className="rounded-lg border border-[#E5DEC9] bg-[#FDF9F1] p-3 dark:border-[#3E352B] dark:bg-[#1E293B]">
              <div className="mb-2 font-bold uppercase tracking-wider text-[#4F473E] dark:text-[#C8BFB0]">
                Import from AI Creative Studio (Optional)
              </div>
              <div className="grid gap-2 sm:grid-cols-2">
                <select
                  aria-label="Import AI Draft"
                  value={selectedAiContentId}
                  onChange={(e) => handleImportAiCopy(e.target.value)}
                  className="rounded border border-[#C8BFB0] bg-white px-2 py-1.5 dark:border-[#3E352B] dark:bg-[#14110D]"
                >
                  <option value="">Load saved AI draft...</option>
                  {(aiContentsQuery.data ?? []).map((c) => (
                    <option key={c.id} value={c.id}>
                      [{c.platform ?? c.content_type}] {c.title}
                    </option>
                  ))}
                </select>

                <select
                  aria-label="Attach AI Image"
                  value=""
                  onChange={(e) => {
                    if (e.target.value) importAiMediaMutation.mutate(e.target.value);
                  }}
                  className="rounded border border-[#C8BFB0] bg-white px-2 py-1.5 dark:border-[#3E352B] dark:bg-[#14110D]"
                >
                  <option value="">Attach AI generated image...</option>
                  {(aiMediaQuery.data ?? []).map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.title} ({m.media_type})
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <label className="flex flex-col gap-1">
                <span className="font-bold">Title / Internal Headline *</span>
                <input
                  type="text"
                  data-testid="composer-title-input"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="Spring Product Spotlight"
                  className="rounded border border-[#C8BFB0] bg-white px-2.5 py-2 dark:border-[#3E352B] dark:bg-[#14110D]"
                />
              </label>

              <label className="flex flex-col gap-1">
                <span className="font-bold">Content Type</span>
                <select
                  value={contentType}
                  onChange={(e) => setContentType(e.target.value)}
                  className="rounded border border-[#C8BFB0] bg-white px-2.5 py-2 dark:border-[#3E352B] dark:bg-[#14110D]"
                >
                  {CONTENT_TYPES.map((ct) => (
                    <option key={ct} value={ct}>
                      {ct}
                    </option>
                  ))}
                </select>
              </label>
            </div>

            <label className="flex flex-col gap-1">
              <span className="font-bold">Post Copy / Caption</span>
              <textarea
                rows={4}
                data-testid="composer-body-input"
                value={baseBody}
                onChange={(e) => setBaseBody(e.target.value)}
                placeholder="Write omnichannel marketing copy..."
                className="rounded border border-[#C8BFB0] bg-white p-2.5 dark:border-[#3E352B] dark:bg-[#14110D]"
              />
            </label>

            <div className="grid gap-3 sm:grid-cols-3">
              <label className="flex flex-col gap-1">
                <span className="font-bold">HTTPS Link URL</span>
                <input
                  type="url"
                  value={linkUrl}
                  onChange={(e) => setLinkUrl(e.target.value)}
                  placeholder="https://socionai.com/offer"
                  className="rounded border border-[#C8BFB0] bg-white px-2.5 py-2 dark:border-[#3E352B] dark:bg-[#14110D]"
                />
              </label>
              <label className="flex flex-col gap-1">
                <span className="font-bold">Hashtags (comma-separated)</span>
                <input
                  type="text"
                  value={hashtagsRaw}
                  onChange={(e) => setHashtagsRaw(e.target.value)}
                  placeholder="growth, retail, launch"
                  className="rounded border border-[#C8BFB0] bg-white px-2.5 py-2 dark:border-[#3E352B] dark:bg-[#14110D]"
                />
              </label>
              <label className="flex flex-col gap-1">
                <span className="font-bold">Category</span>
                <select
                  value={contentCategory}
                  onChange={(e) => setContentCategory(e.target.value)}
                  className="rounded border border-[#C8BFB0] bg-white px-2.5 py-2 dark:border-[#3E352B] dark:bg-[#14110D]"
                >
                  {CONTENT_CATEGORIES.map((cat) => (
                    <option key={cat} value={cat}>
                      {cat}
                    </option>
                  ))}
                </select>
              </label>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <label className="flex flex-col gap-1">
                <span className="font-bold">Campaign Tag (Optional Label)</span>
                <input
                  type="text"
                  value={campaignLabel}
                  onChange={(e) => setCampaignLabel(e.target.value)}
                  placeholder="Q4 Festive Campaign"
                  className="rounded border border-[#C8BFB0] bg-white px-2.5 py-2 dark:border-[#3E352B] dark:bg-[#14110D]"
                />
              </label>
              <label className="flex flex-col gap-1">
                <span className="font-bold">Assignee</span>
                <select
                  value={assignedUserId}
                  onChange={(e) => setAssignedUserId(e.target.value)}
                  className="rounded border border-[#C8BFB0] bg-white px-2.5 py-2 dark:border-[#3E352B] dark:bg-[#14110D]"
                >
                  <option value="">Unassigned</option>
                  {(membersQuery.data ?? []).map((m) => (
                    <option key={m.user_id} value={m.user_id}>
                      {m.full_name || m.email || m.user_id}
                    </option>
                  ))}
                </select>
              </label>
            </div>

            {/* S3 Staged Media Attachments */}
            <div className="rounded-lg border border-[#C8BFB0] p-3 dark:border-[#3E352B]">
              <div className="mb-2 flex items-center justify-between">
                <span className="font-bold uppercase tracking-wider">
                  Media Attachments ({attachedMedia.length})
                </span>
                <label className="cursor-pointer rounded bg-[var(--brand-ink)] px-2.5 py-1 text-[11px] font-bold text-white hover:bg-[var(--brand-primary)]">
                  Upload Image / Video / PDF
                  <input
                    type="file"
                    accept="image/*,video/*,application/pdf"
                    onChange={handleFileUpload}
                    className="hidden"
                  />
                </label>
              </div>
              {attachedMedia.length > 0 && (
                <div className="flex flex-wrap gap-2">
                  {attachedMedia.map((m) => (
                    <span
                      key={m.id}
                      className="inline-flex items-center gap-2 rounded bg-[#F0FDFA] px-2.5 py-1 font-semibold text-[var(--brand-ink)] dark:bg-[#2A231B] dark:text-white"
                    >
                      {m.filename} ({m.media_kind})
                      <button
                        type="button"
                        onClick={() =>
                          setAttachedMedia((prev) => prev.filter((item) => item.id !== m.id))
                        }
                        className="text-[var(--brand-primary)]"
                      >
                        ×
                      </button>
                    </span>
                  ))}
                </div>
              )}
            </div>

            {/* Scheduling & Timezone */}
            <div className="grid gap-3 rounded-lg border border-[#C8BFB0] p-3 sm:grid-cols-2 dark:border-[#3E352B]">
              <label className="flex flex-col gap-1">
                <span className="font-bold">Scheduled Date & Time (Local)</span>
                <input
                  type="datetime-local"
                  data-testid="composer-scheduled-at-input"
                  value={scheduledAtLocal}
                  onChange={(e) => setScheduledAtLocal(e.target.value)}
                  className="rounded border border-[#C8BFB0] bg-white px-2.5 py-2 dark:border-[#3E352B] dark:bg-[#14110D]"
                />
              </label>
              <label className="flex flex-col gap-1">
                <span className="font-bold">Publishing Timezone</span>
                <select
                  data-testid="composer-timezone-select"
                  value={timezoneName}
                  onChange={(e) => setTimezoneName(e.target.value)}
                  className="rounded border border-[#C8BFB0] bg-white px-2.5 py-2 dark:border-[#3E352B] dark:bg-[#14110D]"
                >
                  {IANA_TIMEZONES.map((tz) => (
                    <option key={tz} value={tz}>
                      {tz}
                    </option>
                  ))}
                </select>
              </label>
            </div>
          </div>

          {/* Right Targets, Variant Controls & Preview Column */}
          <div className="space-y-4 text-xs lg:col-span-5">
            <div className="rounded-lg border border-[#C8BFB0] p-3 dark:border-[#3E352B]">
              <div className="mb-2 flex items-center justify-between">
                <span className="font-extrabold uppercase tracking-wider text-[var(--brand-ink)] dark:text-white">
                  Connected Destinations ({dests.length})
                </span>
                {onSelectProvider && (
                  <button
                    type="button"
                    onClick={() => onSelectProvider("meta")}
                    className="font-semibold text-[var(--brand-primary)] underline"
                  >
                    Connect Accounts
                  </button>
                )}
              </div>

              {dests.length === 0 ? (
                <p className="text-[#6B6257]">
                  No connected channels found for this business. Connect a channel first.
                </p>
              ) : (
                <div className="max-h-56 space-y-2 overflow-y-auto">
                  {dests.map((d) => {
                    const key = destKeyFor(d);
                    const checked = selectedKeys.includes(key);
                    return (
                      <div
                        key={key}
                        className={`rounded border p-2 ${
                          checked
                            ? "border-[var(--brand-primary)] bg-[#FFF5F2] dark:bg-[#2A1B18]"
                            : "border-[#E5DEC9] dark:border-[#3E352B]"
                        }`}
                      >
                        <label className="flex cursor-pointer items-center justify-between gap-2">
                          <div className="flex items-center gap-2">
                            <input
                              type="checkbox"
                              checked={checked}
                              data-testid={`dest-checkbox-${d.provider_key}`}
                              onChange={() => toggleDestination(d)}
                            />
                            <div>
                              <div className="font-bold text-[var(--brand-ink)] dark:text-white">
                                {d.destination_label}
                              </div>
                              <div className="text-[10px] uppercase text-[#6B6257]">
                                {d.provider_key.replace(/_/g, " ")}
                                {businessId && !d.business_id ? " · Org Connected" : ""}
                              </div>
                            </div>
                          </div>
                          <StatusBadge
                            status={d.is_eligible_to_publish ? "ELIGIBLE" : "REQUIRES_ATTENTION"}
                          />
                        </label>
                        {!d.is_eligible_to_publish && d.ineligible_reason && (
                          <p className="mt-1 text-[10px] text-[#991B1B]">{d.ineligible_reason}</p>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            {/* Platform Variant Overrides for Selected Destinations */}
            {selectedDestinations.map((d) => {
              const key = destKeyFor(d);
              const curVar = variantMap[key] ?? {};
              if (d.provider_key === "pinterest") {
                const boards = (d.metadata?.boards as Array<{ id: string; name: string }>) ?? [];
                return (
                  <div
                    key={`var-${key}`}
                    className="rounded border border-[#E5DEC9] p-3 dark:border-[#3E352B]"
                  >
                    <div className="mb-1 font-bold">Pinterest Board ({d.destination_label})</div>
                    <select
                      value={String(curVar.board_db_id ?? "")}
                      onChange={(e) =>
                        setVariantMap((prev) => ({
                          ...prev,
                          [key]: { ...curVar, board_db_id: e.target.value },
                        }))
                      }
                      className="w-full rounded border border-[#C8BFB0] bg-white px-2 py-1.5 dark:border-[#3E352B] dark:bg-[#14110D]"
                    >
                      <option value="">Select Board...</option>
                      {boards.map((b) => (
                        <option key={b.id} value={b.id}>
                          {b.name}
                        </option>
                      ))}
                    </select>
                  </div>
                );
              }
              if (d.provider_key === "whatsapp_business") {
                const templates =
                  (d.metadata?.approved_templates as Array<{ id: string; name: string }>) ?? [];
                const contacts =
                  (d.metadata?.opted_in_contacts as Array<{
                    id: string;
                    phone_e164: string;
                    profile_name?: string;
                  }>) ?? [];
                return (
                  <div
                    key={`var-${key}`}
                    className="space-y-2 rounded border border-[#E5DEC9] p-3 dark:border-[#3E352B]"
                  >
                    <div className="font-bold">
                      WhatsApp Approved Template Dispatch ({d.destination_label})
                    </div>
                    <select
                      value={String(curVar.whatsapp_template_db_id ?? "")}
                      onChange={(e) =>
                        setVariantMap((prev) => ({
                          ...prev,
                          [key]: {
                            ...curVar,
                            whatsapp_phone_db_id: d.external_account_ref_id,
                            whatsapp_template_db_id: e.target.value,
                          },
                        }))
                      }
                      className="w-full rounded border border-[#C8BFB0] bg-white px-2 py-1.5 dark:border-[#3E352B] dark:bg-[#14110D]"
                    >
                      <option value="">Select APPROVED Template...</option>
                      {templates.map((t) => (
                        <option key={t.id} value={t.id}>
                          {t.name}
                        </option>
                      ))}
                    </select>
                    <select
                      value={String(curVar.whatsapp_contact_db_id ?? "")}
                      onChange={(e) =>
                        setVariantMap((prev) => ({
                          ...prev,
                          [key]: {
                            ...curVar,
                            whatsapp_phone_db_id: d.external_account_ref_id,
                            whatsapp_contact_db_id: e.target.value,
                          },
                        }))
                      }
                      className="w-full rounded border border-[#C8BFB0] bg-white px-2 py-1.5 dark:border-[#3E352B] dark:bg-[#14110D]"
                    >
                      <option value="">Select OPTED-IN Contact...</option>
                      {contacts.map((c) => (
                        <option key={c.id} value={c.id}>
                          {c.profile_name || c.phone_e164} ({c.phone_e164})
                        </option>
                      ))}
                    </select>
                  </div>
                );
              }
              return null;
            })}

            {/* Live Channel Structural Preview */}
            <div
              className="rounded-lg border border-[#E5DEC9] bg-[#FDF9F1] p-3 dark:border-[#3E352B] dark:bg-[#1E293B]"
              data-testid="composer-platform-preview"
            >
              <div className="mb-2 flex items-center justify-between">
                <span className="font-extrabold uppercase tracking-wider">
                  Platform Preview
                </span>
                {selectedDestinations[0] && (
                  <select
                    value={previewDestKey || destKeyFor(selectedDestinations[0])}
                    onChange={(e) => setPreviewDestKey(e.target.value)}
                    className="rounded border border-[#C8BFB0] bg-white px-2 py-1 text-[11px] dark:border-[#3E352B] dark:bg-[#14110D]"
                  >
                    {selectedDestinations.map((d) => (
                      <option key={destKeyFor(d)} value={destKeyFor(d)}>
                        {d.provider_key} · {d.destination_label}
                      </option>
                    ))}
                  </select>
                )}
              </div>
              <div className="rounded border border-[#E5DEC9] bg-white p-3 dark:border-[#3E352B] dark:bg-[#14110D]">
                <div className="mb-1 text-[11px] font-bold text-[var(--brand-primary)]">
                  {activePreviewDest
                    ? `${activePreviewDest.destination_label} (${activePreviewDest.provider_key})`
                    : "Select a destination to preview"}
                </div>
                <div className="font-bold text-[var(--brand-ink)] dark:text-white">
                  {title || "Post Headline"}
                </div>
                <p className="mt-1 whitespace-pre-wrap text-[#4F473E] dark:text-[#C8BFB0]">
                  {baseBody || "Your formatted post caption will preview here."}
                </p>
                {hashtagsRaw && (
                  <p className="mt-1 font-semibold text-[var(--brand-primary)]">
                    {parseHashtags()
                      .map((h) => `#${h}`)
                      .join(" ")}
                  </p>
                )}
                {attachedMedia.length > 0 && (
                  <div className="mt-2 rounded bg-[#F0FDFA] px-2 py-1 text-[10px] font-bold text-[#4F473E]">
                    Attached: {attachedMedia.map((m) => m.filename).join(", ")}
                  </div>
                )}
              </div>
            </div>

            {/* Pre-Flight Validation Feedback */}
            {validationResult && (
              <div
                data-testid="preflight-validation-panel"
                className={`rounded-lg border p-3 ${
                  validationResult.is_valid
                    ? "border-[#16A34A]/50 bg-[#DCFCE7] text-[#166534]"
                    : "border-[var(--brand-primary)]/50 bg-[#FEE2E2] text-[#991B1B]"
                }`}
              >
                <div className="mb-1 font-extrabold uppercase">
                  {validationResult.is_valid
                    ? "Pre-Flight Validation Passed"
                    : "Validation Issues Detected"}
                </div>
                <div className="space-y-1">
                  {validationResult.results.map((r) => (
                    <div key={`${r.provider_key}:${r.external_account_ref_id}`}>
                      <span className="font-bold">
                        {r.destination_label || r.provider_key} ({r.character_count}/
                        {r.character_limit} chars):
                      </span>{" "}
                      {r.errors.length === 0 ? "Ready" : r.errors.join(" | ")}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#E5DEC9] bg-[#FDF9F1] px-6 py-4 dark:border-[#3E352B] dark:bg-[#14110D]">
          <button
            type="button"
            disabled={!businessId || selectedDestinations.length === 0 || validateMutation.isPending}
            data-testid="composer-validate-btn"
            onClick={() => validateMutation.mutate()}
            className="rounded-[6px] border border-[var(--brand-ink)] px-4 py-2 text-xs font-bold uppercase tracking-wider text-[var(--brand-ink)] hover:bg-[#F0FDFA] disabled:opacity-40 dark:border-white dark:text-white"
          >
            Pre-Flight Validate
          </button>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={
                !businessId ||
                selectedDestinations.length === 0 ||
                submitScheduleMutation.isPending
              }
              data-testid="composer-draft-btn"
              onClick={() => submitScheduleMutation.mutate("draft")}
              className="rounded-[6px] border border-[#C8BFB0] bg-white px-4 py-2 text-xs font-bold uppercase tracking-wider text-[var(--brand-ink)] hover:bg-[#F0FDFA] disabled:opacity-40 dark:border-[#3E352B] dark:bg-[#1C1712] dark:text-white"
            >
              Save Draft
            </button>
            <button
              type="button"
              disabled={
                !businessId ||
                selectedDestinations.length === 0 ||
                submitScheduleMutation.isPending
              }
              data-testid="composer-submit-approval-btn"
              onClick={() => submitScheduleMutation.mutate("approval")}
              className="rounded-[6px] border border-[#330033] bg-[#330033] px-4 py-2 text-xs font-bold uppercase tracking-wider text-white hover:bg-[#520052] disabled:opacity-40"
            >
              Submit for Approval
            </button>
            <button
              type="button"
              disabled={
                !businessId ||
                selectedDestinations.length === 0 ||
                !scheduledAtLocal ||
                submitScheduleMutation.isPending
              }
              data-testid="composer-schedule-btn"
              onClick={() => submitScheduleMutation.mutate("schedule")}
              className="rounded-[6px] bg-[var(--brand-ink)] px-4 py-2 text-xs font-bold uppercase tracking-wider text-white hover:bg-[#2B241C] disabled:opacity-40 dark:bg-[#F59E0B] dark:text-[var(--brand-ink)]"
            >
              Schedule Post
            </button>
            <button
              type="button"
              disabled={
                !businessId ||
                selectedDestinations.length === 0 ||
                submitScheduleMutation.isPending
              }
              data-testid="composer-publish-now-btn"
              onClick={() => submitScheduleMutation.mutate("publish_now")}
              className="rounded-[6px] bg-[var(--brand-primary)] px-4 py-2 text-xs font-bold uppercase tracking-wider text-white hover:bg-[#B81C00] disabled:opacity-40"
            >
              Publish Now
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
