"use client";

import type { AdminSystemTemplateSummaryDTO, AiAdminOverviewDTO } from "@socion/ts-types";
import { ApiClientError, PulseCard, StatusBadge, apiRequest } from "@socion/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
import { useAdminSessionStore } from "@/store/session";

const TEMPLATE_CATEGORIES = [
  "SOCIAL_POST",
  "STORY",
  "REELS_COVER",
  "YOUTUBE_THUMBNAIL",
  "LINKEDIN_GRAPHIC",
  "PROMOTIONAL_BANNER",
  "PRODUCT_AD",
  "EVENT_ANNOUNCEMENT",
  "FESTIVAL_CREATIVE",
  "OFFER_DISCOUNT",
  "BUSINESS_ANNOUNCEMENT",
  "WEBSITE_BANNER",
  "EMAIL_GRAPHIC",
];

export function AdminCreativeStudioPanel(): React.ReactElement {
  const { accessToken } = useAdminSessionStore();
  const queryClient = useQueryClient();
  const authOpts = { accessToken };

  const [templateKey, setTemplateKey] = useState("sys_custom_promo");
  const [name, setName] = useState("Enterprise Promo Card");
  const [category, setCategory] = useState("PROMOTIONAL_BANNER");
  const [platform, setPlatform] = useState("linkedin");
  const [width, setWidth] = useState(1200);
  const [height, setHeight] = useState(627);
  const [notice, setNotice] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const sysTemplatesQuery = useQuery({
    queryKey: ["admin-creative-sys-templates"],
    queryFn: async () =>
      (
        await apiRequest<AdminSystemTemplateSummaryDTO[]>(
          "/api/v1/platform/creative-studio/system-templates",
          authOpts
        )
      ).data,
  });

  const providersQuery = useQuery({
    queryKey: ["admin-creative-ai-providers"],
    queryFn: async () =>
      (await apiRequest<AiAdminOverviewDTO>("/api/v1/ai/admin/overview", authOpts)).data.providers,
  });

  const handleUpsertTemplate = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    setBusy(true);
    setNotice(null);
    setErrorMsg(null);
    try {
      await apiRequest(`/api/v1/platform/creative-studio/system-templates/${templateKey.trim()}`, {
        method: "PUT",
        ...authOpts,
        body: {
          name: name.trim(),
          category,
          target_platform: platform,
          format_preset: "CUSTOM",
          width,
          height,
          aspect_ratio: `${width}:${height}`,
          tags: [category.toLowerCase(), platform],
        },
      });
      setNotice(`Saved system template '${templateKey.trim()}'.`);
      await queryClient.invalidateQueries({ queryKey: ["admin-creative-sys-templates"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to save system template.");
    } finally {
      setBusy(false);
    }
  };

  const templates = sysTemplatesQuery.data ?? [];
  const providers = providersQuery.data ?? [];

  return (
    <div className="space-y-4" data-testid="admin-creative-studio-panel">
      {notice && (
        <div className="rounded bg-emerald-50 p-3 text-xs font-medium text-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-200">
          {notice}
        </div>
      )}
      {errorMsg && (
        <div className="rounded bg-red-50 p-3 text-xs font-medium text-red-900 dark:bg-red-950/40 dark:text-red-200">
          {errorMsg}
        </div>
      )}

      <PulseCard
        title="Creative Studio System Templates & AI Capabilities"
        eyebrow="Platform Governance · Credentials Masked"
        variant="hero"
      
        hint={{
          what: "Displays and manages creative studio system templates & ai capabilities controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes creative studio system templates & ai capabilities governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
        <p className="text-xs text-[#4A433B] dark:text-neutral-300">
          Manage platform-wide built-in design templates and review verified image/editing model capabilities across providers. Organization-level upload sizes, MIME allowlists, and approval rules are governed per tenant in Studio Settings.
        </p>
      </PulseCard>

      <PulseCard title="Create / Update System Design Template"
        hint={{
          what: "Displays and manages create / update system design template controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes create / update system design template governance and day-to-day workflow execution.",
        }}
      >
        <form onSubmit={(e) => void handleUpsertTemplate(e)} className="grid grid-cols-1 gap-3 text-xs md:grid-cols-3">
          <label className="block">
            <span className="font-bold">Template Key</span>
            <input
              required
              value={templateKey}
              onChange={(e) => setTemplateKey(e.target.value)}
              className="mt-1 min-h-10 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
            />
          </label>
          <label className="block">
            <span className="font-bold">Template Name</span>
            <input
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="mt-1 min-h-10 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
            />
          </label>
          <label className="block">
            <span className="font-bold">Category</span>
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="mt-1 min-h-10 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
            >
              {TEMPLATE_CATEGORIES.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </label>
          <label className="block">
            <span className="font-bold">Target Platform</span>
            <input
              value={platform}
              onChange={(e) => setPlatform(e.target.value)}
              className="mt-1 min-h-10 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
            />
          </label>
          <label className="block">
            <span className="font-bold">Width (px)</span>
            <input
              type="number"
              min={64}
              max={8192}
              value={width}
              onChange={(e) => setWidth(Number(e.target.value) || 1200)}
              className="mt-1 min-h-10 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
            />
          </label>
          <label className="block">
            <span className="font-bold">Height (px)</span>
            <input
              type="number"
              min={64}
              max={8192}
              value={height}
              onChange={(e) => setHeight(Number(e.target.value) || 627)}
              className="mt-1 min-h-10 w-full rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
            />
          </label>
          <div className="md:col-span-3 flex justify-end">
            <button
              type="submit"
              disabled={busy}
              className="min-h-10 rounded bg-[var(--brand-primary)] px-5 font-bold text-white"
            >
              Save System Template
            </button>
          </div>
        </form>
      </PulseCard>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <PulseCard title={`System Design Templates (${templates.length})`}>
          <div className="max-h-72 space-y-2 overflow-y-auto text-xs">
            {templates.map((t) => (
              <div
                key={t.id}
                className="flex items-center justify-between rounded border border-black/15 p-2 dark:border-white/20"
              >
                <div>
                  <div className="font-bold">{t.name}</div>
                  <div className="text-[11px] text-[#4A433B] dark:text-neutral-400">
                    {t.template_key} · {t.category} · {t.width}×{t.height} · v{t.version}
                  </div>
                </div>
                <StatusBadge status={t.is_active ? "ACTIVE" : "INACTIVE"} />
              </div>
            ))}
          </div>
        </PulseCard>

        <PulseCard title={`Image & Creative AI Providers (${providers.length})`}>
          <div className="max-h-72 space-y-2 overflow-y-auto text-xs">
            {providers.map((p) => (
              <div
                key={p.provider_key}
                className="rounded border border-black/15 p-2 dark:border-white/20"
              >
                <div className="flex items-center justify-between">
                  <span className="font-bold">{p.display_name}</span>
                  <StatusBadge status={p.health_status} />
                </div>
                <p className="mt-1 text-[11px] text-[#4A433B] dark:text-neutral-400">
                  Text: {p.supports_text ? "Yes" : "No"} · Image: {p.supports_image ? "Yes" : "No"} · Video:{" "}
                  {p.supports_video ? "Yes" : "No"}
                </p>
              </div>
            ))}
          </div>
        </PulseCard>
      </div>
    </div>
  );
}
