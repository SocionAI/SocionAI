"use client";

import { ApiClientError, StatusBadge, apiRequest } from "@damco/ui";
import React, { useState } from "react";
import { useCustomerSessionStore } from "@/store/session";
import { automationStyles as styles } from "./automationStyles";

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
  { key: "tiktok", label: "TikTok" },
  { key: "youtube", label: "YouTube Shorts" },
  { key: "instagram", label: "Instagram Reels" },
] as const;

export function ViralVideoPipelineModal({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  const { activeOrgId, accessToken } = useCustomerSessionStore();
  const [topic, setTopic] = useState("");
  const [niche, setNiche] = useState("lifestyle");
  const [sceneCount, setSceneCount] = useState(3);
  const [autoPublish, setAutoPublish] = useState(true);
  const [platforms, setPlatforms] = useState<string[]>([
    "tiktok",
    "youtube",
    "instagram",
  ]);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ViralVideoRunDTO | null>(null);

  if (!open) return null;

  const togglePlatform = (key: string) => {
    setPlatforms((prev) =>
      prev.includes(key) ? prev.filter((p) => p !== key) : [...prev, key]
    );
  };

  const handleRun = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!topic.trim() || platforms.length === 0) {
      setError("Enter a video topic and select at least one target platform.");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const res = await apiRequest<ViralVideoRunDTO>(
        "/api/v1/automations/viral-videos/run",
        {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          headers: {
            "Idempotency-Key": crypto.randomUUID(),
          },
          body: JSON.stringify({
            business_id: null,
            topic: topic.trim(),
            niche: niche.trim() || "lifestyle",
            aspect_ratio: "9:16",
            scene_count: sceneCount,
            target_platforms: platforms,
            auto_publish: autoPublish,
          }),
        }
      );
      setResult(res.data);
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
              AI Viral Video Pipeline (Seedance)
            </h2>
            <p className={styles.muted}>
              Generate multi-scene 9:16 Seedance clips, Fal AI audio/SFX,
              stitch with FFmpeg, and publish to TikTok, YouTube Shorts, and
              Instagram Reels.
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

        <form onSubmit={handleRun} className="mt-4 space-y-4">
          <div>
            <label className="mb-1 block text-sm font-medium">
              Video topic or hook
            </label>
            <input
              type="text"
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
              placeholder="e.g. 3 morning habits that double founder focus"
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
              required
            />
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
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
          </div>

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

          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={autoPublish}
              onChange={(e) => setAutoPublish(e.target.checked)}
            />
            <span>Auto-publish stitched video to selected channels</span>
          </label>

          {error && (
            <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700 dark:bg-red-950/40 dark:text-red-300">
              {error}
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
              {submitting ? "Generating & Publishing..." : "Run Pipeline"}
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
      </div>
    </div>
  );
}
