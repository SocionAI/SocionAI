"use client";

import { ApiClientError, StatusBadge, apiRequest } from "@damco/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useEffect, useState } from "react";
import { useCustomerSessionStore } from "@/store/session";
import { automationStyles as styles } from "./automationStyles";

interface BusinessOption {
  id: string;
  name: string;
}

interface ViralVideoRunDTO {
  id: string;
  topic: string;
  niche: string;
  aspect_ratio: string;
  scene_count: number;
  status: string;
  concept_title: string | null;
  caption: string | null;
  hashtags_json: string[];
  scene_prompts_json: string[];
  scene_video_urls_json: string[];
  audio_url: string | null;
  final_video_url: string | null;
  target_platforms_json: string[];
  publish_results_json: Record<
    string,
    {
      status?: string;
      external_post_id?: string | null;
      external_post_url?: string | null;
      error_message?: string | null;
      message?: string | null;
    }
  >;
  is_sandbox: boolean;
  error_message: string | null;
  created_at: string;
}

const TARGET_PLATFORMS = [
  { key: "youtube", label: "YouTube Shorts" },
  { key: "tiktok", label: "TikTok" },
  { key: "instagram", label: "Instagram Reels" },
] as const;

export function ViralVideoPipelineModal({
  open,
  onClose,
  onWorkflowCreated,
}: {
  open: boolean;
  onClose: () => void;
  onWorkflowCreated?: () => void;
}) {
  const { activeOrgId, accessToken } = useCustomerSessionStore();
  const queryClient = useQueryClient();
  const [businessId, setBusinessId] = useState("");
  const [presetMode, setPresetMode] = useState<"asmr_youtube_shorts" | "general">(
    "asmr_youtube_shorts"
  );
  const [topic, setTopic] = useState("");
  const [niche, setNiche] = useState("asmr");
  const [sceneCount, setSceneCount] = useState(3);
  const [privacyStatus, setPrivacyStatus] = useState<"public" | "unlisted" | "private">("public");
  const [audioModel, setAudioModel] = useState<"fal-ai/stable-audio" | "fal-ai/mmaudio-v2">(
    "fal-ai/stable-audio"
  );
  const [autoPublish, setAutoPublish] = useState(true);
  const [scheduleRecurring, setScheduleRecurring] = useState(false);
  const [cadence, setCadence] = useState<"daily" | "weekly">("daily");
  const [platforms, setPlatforms] = useState<string[]>(["youtube"]);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ViralVideoRunDTO | null>(null);
  const [scheduledMessage, setScheduledMessage] = useState<string | null>(null);

  const businessesQuery = useQuery({
    queryKey: ["customer-businesses", activeOrgId],
    enabled: Boolean(open && activeOrgId && accessToken),
    queryFn: async () =>
      (
        await apiRequest<{ items?: BusinessOption[] } | BusinessOption[]>(
          "/api/v1/businesses",
          { accessToken, organizationId: activeOrgId }
        )
      ).data,
  });

  const businesses: BusinessOption[] = Array.isArray(businessesQuery.data)
    ? businessesQuery.data
    : (businessesQuery.data?.items ?? []);

  useEffect(() => {
    if (!businessId && businesses[0]) {
      setBusinessId(businesses[0].id);
    }
  }, [businessId, businesses]);

  const historyQuery = useQuery({
    queryKey: ["viral-video-runs", activeOrgId],
    enabled: Boolean(open && activeOrgId && accessToken),
    queryFn: async () =>
      (
        await apiRequest<ViralVideoRunDTO[]>(
          "/api/v1/automations/viral-videos/runs?limit=10",
          {
            accessToken,
            organizationId: activeOrgId,
          }
        )
      ).data,
  });

  if (!open) return null;

  const applyPreset = (mode: "asmr_youtube_shorts" | "general") => {
    setPresetMode(mode);
    if (mode === "asmr_youtube_shorts") {
      setNiche("asmr");
      setPlatforms(["youtube"]);
    } else {
      setNiche("lifestyle");
      setPlatforms(["tiktok", "youtube", "instagram"]);
    }
  };

  const togglePlatform = (key: string) => {
    setPlatforms((prev) =>
      prev.includes(key) ? prev.filter((p) => p !== key) : [...prev, key]
    );
  };

  const handleRun = async (e: React.FormEvent) => {
    e.preventDefault();
    if (platforms.length === 0) {
      setError("Select at least one target platform.");
      return;
    }
    if (presetMode === "general" && !topic.trim()) {
      setError("Enter a video topic for General Viral mode.");
      return;
    }
    if (scheduleRecurring && !businessId) {
      setError("Select a business in the workspace before creating a recurring schedule.");
      return;
    }
    setSubmitting(true);
    setError(null);
    setScheduledMessage(null);
    try {
      if (scheduleRecurring && businessId) {
        await apiRequest("/api/v1/automations/presets/asmr-youtube-shorts", {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          headers: { "Idempotency-Key": crypto.randomUUID() },
          body: JSON.stringify({
            business_id: businessId,
            topic: topic.trim() || "auto",
            niche: niche.trim() || "asmr",
            scene_count: sceneCount,
            target_platforms: platforms,
            privacy_status: privacyStatus,
            audio_model: audioModel,
            cadence,
            activate_immediately: true,
          }),
        });
        setScheduledMessage(
          `Scheduled ${cadence} ASMR YouTube Shorts workflow created and activated.`
        );
        onWorkflowCreated?.();
      } else {
        const res = await apiRequest<ViralVideoRunDTO>(
          "/api/v1/automations/viral-videos/run",
          {
            method: "POST",
            accessToken,
            organizationId: activeOrgId,
            headers: { "Idempotency-Key": crypto.randomUUID() },
            body: JSON.stringify({
              business_id: businessId || null,
              topic: topic.trim() || "auto",
              niche: niche.trim() || "asmr",
              preset_mode: presetMode,
              aspect_ratio: "9:16",
              scene_count: sceneCount,
              target_platforms: platforms,
              auto_publish: autoPublish,
              privacy_status: privacyStatus,
              use_llm_planner: true,
              audio_model: audioModel,
            }),
          }
        );
        setResult(res.data);
        void queryClient.invalidateQueries({ queryKey: ["viral-video-runs", activeOrgId] });
      }
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Failed to run viral video pipeline."
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="viral-video-modal-title"
    >
      <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl border border-slate-200 bg-white p-5 shadow-xl dark:border-slate-700 dark:bg-slate-900">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2
              id="viral-video-modal-title"
              className="text-lg font-semibold text-slate-900 dark:text-slate-100"
            >
              AI ASMR &amp; Viral Shorts Pipeline (Seedance + Fal AI + GPT-4)
            </h2>
            <p className={styles.muted}>
              Two-stage GPT-4 ideation, 9:16 Seedance clips, Fal AI ASMR audio, FFmpeg
              stitching, S3 staging, and YouTube Shorts upload.
            </p>
          </div>
          <button
            type="button"
            className={styles.button}
            onClick={onClose}
            aria-label="Close modal"
          >
            Close
          </button>
        </div>

        <div className="mt-3 flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => applyPreset("asmr_youtube_shorts")}
            className={`rounded-lg border px-3 py-1.5 text-xs font-semibold ${
              presetMode === "asmr_youtube_shorts"
                ? "border-blue-600 bg-blue-50 text-blue-700 dark:bg-blue-950/50 dark:text-blue-300"
                : "border-slate-300 text-slate-600 dark:border-slate-700 dark:text-slate-300"
            }`}
          >
            ASMR YouTube Shorts (n8n #5110)
          </button>
          <button
            type="button"
            onClick={() => applyPreset("general")}
            className={`rounded-lg border px-3 py-1.5 text-xs font-semibold ${
              presetMode === "general"
                ? "border-blue-600 bg-blue-50 text-blue-700 dark:bg-blue-950/50 dark:text-blue-300"
                : "border-slate-300 text-slate-600 dark:border-slate-700 dark:text-slate-300"
            }`}
          >
            Multi-Platform Viral Shorts
          </button>
        </div>

        <form onSubmit={handleRun} className="mt-4 space-y-4">
          <div>
            <label className="mb-1 block text-sm font-medium">
              {presetMode === "asmr_youtube_shorts"
                ? "ASMR concept (leave blank for GPT-4 auto-ideation)"
                : "Video topic or hook"}
            </label>
            <input
              type="text"
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
              placeholder={
                presetMode === "asmr_youtube_shorts"
                  ? "Optional — e.g. Crystal glass fruit slicing (or leave blank for auto)"
                  : "e.g. 3 morning habits that double founder focus"
              }
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
            />
          </div>

          <div className="grid gap-3 sm:grid-cols-3">
            <div>
              <label className="mb-1 block text-sm font-medium">Niche</label>
              <input
                type="text"
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                value={niche}
                onChange={(e) => setNiche(e.target.value)}
              />
            </div>
            <div>
              <label className="mb-1 block text-sm font-medium">
                Seedance scenes (9:16)
              </label>
              <select
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                value={sceneCount}
                onChange={(e) => setSceneCount(Number(e.target.value))}
              >
                {[1, 2, 3, 4, 5, 6].map((n) => (
                  <option key={n} value={n}>
                    {n} {n === 1 ? "scene" : "scenes"} ({n * 5}s)
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-sm font-medium">Fal Audio Model</label>
              <select
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                value={audioModel}
                onChange={(e) =>
                  setAudioModel(
                    e.target.value as "fal-ai/stable-audio" | "fal-ai/mmaudio-v2"
                  )
                }
              >
                <option value="fal-ai/stable-audio">Stable Audio (SFX)</option>
                <option value="fal-ai/mmaudio-v2">MMAudio v2 (Video-Synced)</option>
              </select>
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <span className="mb-1.5 block text-sm font-medium">
                Target distribution channels
              </span>
              <div className="flex flex-wrap gap-2">
                {TARGET_PLATFORMS.map((p) => {
                  const active = platforms.includes(p.key);
                  return (
                    <button
                      key={p.key}
                      type="button"
                      onClick={() => togglePlatform(p.key)}
                      className={`rounded-lg border px-3 py-1.5 text-sm font-medium transition ${
                        active
                          ? "border-blue-600 bg-blue-50 text-blue-700 dark:bg-blue-950/50 dark:text-blue-300"
                          : "border-slate-300 text-slate-600 dark:border-slate-700 dark:text-slate-300"
                      }`}
                    >
                      {p.label}
                    </button>
                  );
                })}
              </div>
            </div>
            <div>
              <label className="mb-1.5 block text-sm font-medium">
                YouTube Privacy
              </label>
              <select
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                value={privacyStatus}
                onChange={(e) =>
                  setPrivacyStatus(e.target.value as "public" | "unlisted" | "private")
                }
              >
                <option value="public">Public</option>
                <option value="unlisted">Unlisted</option>
                <option value="private">Private</option>
              </select>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-4">
            <label className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={autoPublish}
                onChange={(e) => setAutoPublish(e.target.checked)}
                disabled={scheduleRecurring}
              />
              <span>Auto-publish stitched video to selected channels</span>
            </label>
            <label className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={scheduleRecurring}
                onChange={(e) => setScheduleRecurring(e.target.checked)}
              />
              <span>Save as recurring scheduled workflow</span>
            </label>
            {scheduleRecurring && (
              <select
                className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-sm dark:border-slate-700 dark:bg-slate-800"
                value={cadence}
                onChange={(e) => setCadence(e.target.value as "daily" | "weekly")}
              >
                <option value="daily">Daily</option>
                <option value="weekly">Weekly</option>
              </select>
            )}
          </div>

          {error && (
            <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 dark:bg-red-950/40 dark:text-red-300">
              {error}
            </p>
          )}
          {scheduledMessage && (
            <p className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-300">
              {scheduledMessage}
            </p>
          )}

          <div className="flex flex-wrap justify-end gap-2">
            <button type="button" className={styles.button} onClick={onClose}>
              Cancel
            </button>
            <button
              type="submit"
              className={styles.primary}
              disabled={submitting}
              data-testid="run-viral-video-submit"
            >
              {submitting
                ? "Processing..."
                : scheduleRecurring
                ? "Create Scheduled Workflow"
                : "Run Pipeline"}
            </button>
          </div>
        </form>

        {result && (
          <div className="mt-5 space-y-3 rounded-xl border border-slate-200 bg-slate-50 p-4 dark:border-slate-700 dark:bg-slate-800/60">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-sm font-semibold">
                {result.concept_title || result.topic}
              </span>
              <StatusBadge status={result.status} />
            </div>
            {result.final_video_url && (
              <p className="break-all text-xs text-slate-600 dark:text-slate-300">
                Final stitched MP4: <code>{result.final_video_url}</code>
              </p>
            )}
            <div className="grid gap-2 sm:grid-cols-3">
              {Object.entries(result.publish_results_json || {}).map(
                ([plat, info]) => (
                  <div
                    key={plat}
                    className="rounded-lg border border-slate-200 bg-white p-2.5 text-xs dark:border-slate-700 dark:bg-slate-900"
                  >
                    <div className="font-semibold uppercase">{plat}</div>
                    <div className="mt-1 text-slate-600 dark:text-slate-300">
                      {info.status}
                    </div>
                    {info.external_post_url && (
                      <div className="mt-1 truncate text-blue-600 dark:text-blue-400">
                        {info.external_post_url}
                      </div>
                    )}
                  </div>
                )
              )}
            </div>
          </div>
        )}

        <div className="mt-6 border-t border-slate-200 pt-4 dark:border-slate-700">
          <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">
            Recent Runs Ledger
          </h3>
          {historyQuery.isLoading ? (
            <p className="mt-2 text-xs text-slate-500">Loading run history...</p>
          ) : (historyQuery.data ?? []).length === 0 ? (
            <p className="mt-2 text-xs text-slate-500">No runs recorded yet.</p>
          ) : (
            <div className="mt-2 space-y-2" data-testid="viral-video-history-list">
              {(historyQuery.data ?? []).map((item) => (
                <div
                  key={item.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 px-3 py-2 text-xs dark:border-slate-700"
                >
                  <div className="min-w-0 flex-1">
                    <div className="truncate font-medium text-slate-900 dark:text-slate-100">
                      {item.concept_title || item.topic}
                    </div>
                    <div className="text-slate-500">
                      {item.niche} • {item.scene_count} scenes •{" "}
                      {item.target_platforms_json.join(", ")}
                    </div>
                  </div>
                  <StatusBadge status={item.status} />
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
