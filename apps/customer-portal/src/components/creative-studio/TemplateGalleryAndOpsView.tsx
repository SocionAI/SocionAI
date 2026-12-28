"use client";

import type {
  Business,
  CreativeAnalyticsResponseDTO,
  CreativeDocumentDTO,
  CreativeExportDTO,
  CreativeProjectDTO,
  CreativeUsageDashboardDTO,
  DesignTemplateDTO,
} from "@socion/ts-types";
import { ApiClientError, Button, PulseCard, StatusBadge, apiRequest } from "@socion/ui";
import { Copy, Edit, Star } from "lucide-react";
import React, { useState } from "react";

interface TemplateGalleryAndOpsViewProps {
  accessToken: string | null;
  activeOrgId: string | null;
  mode: "templates" | "projects" | "exports_analytics";
  businesses: Business[];
  templates: DesignTemplateDTO[];
  projects: CreativeProjectDTO[];
  documents: CreativeDocumentDTO[];
  exportsList: CreativeExportDTO[];
  analytics: CreativeAnalyticsResponseDTO | null;
  usageDashboard: CreativeUsageDashboardDTO | null;
  onOpenDocument: (doc: CreativeDocumentDTO) => void;
  onRefreshStudio: () => Promise<void>;
}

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

export function TemplateGalleryAndOpsView({
  accessToken,
  activeOrgId,
  mode,
  businesses,
  templates,
  projects,
  documents,
  exportsList,
  analytics,
  usageDashboard,
  onOpenDocument,
  onRefreshStudio,
}: TemplateGalleryAndOpsViewProps): React.ReactElement {
  const authOpts = { accessToken, organizationId: activeOrgId };
  const [search, setSearch] = useState("");
  const [catFilter, setCatFilter] = useState("");
  const [platFilter, setPlatFilter] = useState("");
  const [favOnly, setFavOnly] = useState(false);

  const [newProjName, setNewProjName] = useState("");
  const [newProjObjective, setNewProjObjective] = useState("Product Launch");
  const [selectedBizId, setSelectedBizId] = useState(businesses[0]?.id ?? "");

  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const activeBizId = selectedBizId || businesses[0]?.id || "";

  const handleUseTemplate = async (tpl: DesignTemplateDTO): Promise<void> => {
    if (!activeBizId) {
      setErrorMsg("Create or select a business first.");
      return;
    }
    setBusy(true);
    setErrorMsg(null);
    try {
      const res = await apiRequest<CreativeDocumentDTO>("/api/v1/creative-studio/documents", {
        method: "POST",
        ...authOpts,
        body: {
          business_id: activeBizId,
          template_id: tpl.is_system ? null : tpl.id,
          system_template_id: tpl.is_system ? tpl.id : null,
          title: `${tpl.name} — Draft`,
          category: "SOCIAL_MEDIA_CREATIVE",
          target_platform: tpl.target_platform,
          format_preset: tpl.format_preset,
          width: tpl.width,
          height: tpl.height,
          aspect_ratio: tpl.aspect_ratio,
        },
      });
      onOpenDocument(res.data);
      await onRefreshStudio();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to create document.");
    } finally {
      setBusy(false);
    }
  };

  const handleDuplicateTemplate = async (tpl: DesignTemplateDTO): Promise<void> => {
    setBusy(true);
    try {
      await apiRequest(`/api/v1/creative-studio/templates/${tpl.id}/duplicate`, {
        method: "POST",
        ...authOpts,
      });
      setNotice(`Duplicated '${tpl.name}' into tenant templates.`);
      await onRefreshStudio();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to duplicate template.");
    } finally {
      setBusy(false);
    }
  };

  const handleToggleFavorite = async (tpl: DesignTemplateDTO): Promise<void> => {
    if (tpl.is_system) return;
    setBusy(true);
    try {
      await apiRequest(`/api/v1/creative-studio/templates/${tpl.id}`, {
        method: "PATCH",
        ...authOpts,
        body: { is_favorite: !tpl.is_favorite },
      });
      await onRefreshStudio();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to update favorite.");
    } finally {
      setBusy(false);
    }
  };

  const handleCreateProject = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    if (!activeBizId || !newProjName.trim()) return;
    setBusy(true);
    try {
      await apiRequest("/api/v1/creative-studio/projects", {
        method: "POST",
        ...authOpts,
        body: {
          business_id: activeBizId,
          name: newProjName.trim(),
          objective: newProjObjective.trim() || null,
        },
      });
      setNewProjName("");
      setNotice("Created Creative Project.");
      await onRefreshStudio();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to create project.");
    } finally {
      setBusy(false);
    }
  };

  if (mode === "templates") {
    const filtered = templates.filter((t) => {
      if (catFilter && t.category !== catFilter) return false;
      if (platFilter && t.target_platform !== platFilter) return false;
      if (favOnly && !t.is_favorite) return false;
      if (search.trim()) {
        const q = search.trim().toLowerCase();
        return (
          t.name.toLowerCase().includes(q) ||
          (t.description || "").toLowerCase().includes(q)
        );
      }
      return true;
    });

    return (
      <div className="space-y-4">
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

        <PulseCard title={`Design Template Gallery (${filtered.length})`}>
          <div className="mb-3 flex flex-wrap items-center gap-2 text-xs">
            <select
              aria-label="Target business for template"
              value={activeBizId}
              onChange={(e) => setSelectedBizId(e.target.value)}
              className="min-h-10 rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
            >
              {businesses.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name}
                </option>
              ))}
            </select>
            <input
              placeholder="Search templates..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="min-h-10 rounded border border-black/15 px-3 dark:border-white/20 dark:bg-[var(--brand-ink)]"
            />
            <select
              aria-label="Filter template category"
              value={catFilter}
              onChange={(e) => setCatFilter(e.target.value)}
              className="min-h-10 rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
            >
              <option value="">All Categories</option>
              {TEMPLATE_CATEGORIES.map((c) => (
                <option key={c} value={c}>
                  {c.replaceAll("_", " ")}
                </option>
              ))}
            </select>
            <select
              aria-label="Filter template platform"
              value={platFilter}
              onChange={(e) => setPlatFilter(e.target.value)}
              className="min-h-10 rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
            >
              <option value="">All Platforms</option>
              {["instagram", "facebook", "linkedin", "youtube", "pinterest", "website", "email", "general"].map(
                (p) => (
                  <option key={p} value={p}>
                    {p.toUpperCase()}
                  </option>
                )
              )}
            </select>
            <label className="flex items-center gap-1.5 font-bold">
              <input
                type="checkbox"
                checked={favOnly}
                onChange={(e) => setFavOnly(e.target.checked)}
              />
              Favorites Only
            </label>
          </div>

          <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
            {filtered.map((t) => (
              <div
                key={t.id}
                className="flex flex-col justify-between rounded border border-black/15 p-3 text-xs dark:border-white/20"
              >
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold">{t.name}</span>
                    <span className="rounded bg-[#F0FDFA] px-1.5 py-0.5 text-[10px] font-bold text-[var(--brand-ink)] dark:bg-[#1E293B] dark:text-white">
                      {t.is_system ? "SYSTEM" : "TENANT"}
                    </span>
                  </div>
                  <p className="mt-1 text-[11px] text-[#4A433B] dark:text-neutral-400">
                    {t.category.replaceAll("_", " ")} · {t.target_platform} · {t.width}×{t.height}
                  </p>
                  {t.description && <p className="mt-1">{t.description}</p>}
                </div>
                <div className="mt-3 flex flex-wrap gap-1.5">
                  <Button
                    loading={busy}
                    loadingLabel="Opening"
                    onClick={() => void handleUseTemplate(t)}
                    icon={<Edit />}
                    size="sm"
                  >
                    Customize in Editor
                  </Button>
                  <Button
                    loading={busy}
                    loadingLabel="Duplicating"
                    onClick={() => void handleDuplicateTemplate(t)}
                    icon={<Copy />}
                    variant="outline"
                    size="sm"
                  >
                    Duplicate
                  </Button>
                  {!t.is_system && (
                    <Button
                      loading={busy}
                      loadingLabel="Updating"
                      onClick={() => void handleToggleFavorite(t)}
                      icon={<Star />}
                      variant="outline"
                      size="sm"
                    >
                      {t.is_favorite ? "★ Favorited" : "☆ Favorite"}
                    </Button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </PulseCard>
      </div>
    );
  }

  if (mode === "projects") {
    return (
      <div className="space-y-4">
        {notice && (
          <div className="rounded bg-emerald-50 p-3 text-xs font-medium text-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-200">
            {notice}
          </div>
        )}
        <PulseCard title="Create Creative Project"
        hint={{
          what: "Displays and manages create creative project controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes create creative project governance and day-to-day workflow execution.",
        }}
      >
          <form onSubmit={(e) => void handleCreateProject(e)} className="flex flex-wrap gap-2 text-xs">
            <select
              value={activeBizId}
              onChange={(e) => setSelectedBizId(e.target.value)}
              className="min-h-10 rounded border border-black/15 px-2 dark:border-white/20 dark:bg-[var(--brand-ink)]"
            >
              {businesses.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name}
                </option>
              ))}
            </select>
            <input
              required
              placeholder="Project name..."
              value={newProjName}
              onChange={(e) => setNewProjName(e.target.value)}
              className="min-h-10 flex-1 rounded border border-black/15 px-3 dark:border-white/20 dark:bg-[var(--brand-ink)]"
            />
            <input
              placeholder="Objective"
              value={newProjObjective}
              onChange={(e) => setNewProjObjective(e.target.value)}
              className="min-h-10 rounded border border-black/15 px-3 dark:border-white/20 dark:bg-[var(--brand-ink)]"
            />
            <button
              type="submit"
              disabled={busy}
              className="min-h-10 rounded bg-[var(--brand-primary)] px-4 font-bold text-white"
            >
              Create Project
            </button>
          </form>
          {projects.length > 0 && (
            <div className="mt-3 grid grid-cols-1 gap-2 md:grid-cols-3">
              {projects.map((p) => (
                <div key={p.id} className="rounded border border-black/15 p-2.5 text-xs dark:border-white/20">
                  <div className="font-bold">{p.name}</div>
                  <div className="text-[11px] text-[#4A433B] dark:text-neutral-400">
                    {p.objective || "General"} · {p.status}
                  </div>
                </div>
              ))}
            </div>
          )}
        </PulseCard>

        <PulseCard title={`Creative Documents & History (${documents.length})`}>
          {documents.length === 0 ? (
            <p className="text-xs text-[#4A433B] dark:text-neutral-400">
              No visual creative documents created yet.
            </p>
          ) : (
            <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
              {documents.map((d) => (
                <div
                  key={d.id}
                  className="flex items-center justify-between rounded border border-black/15 p-3 text-xs dark:border-white/20"
                >
                  <div>
                    <div className="font-bold">{d.title}</div>
                    <div className="mt-0.5 text-[11px] text-[#4A433B] dark:text-neutral-400">
                      {d.target_platform} · {d.width}×{d.height} · v{d.current_version_number}
                    </div>
                    <div className="mt-1 flex items-center gap-2">
                      <StatusBadge status={d.approval_status} />
                      {d.needs_manual_review && (
                        <span className="rounded bg-[#F59E0B] px-1.5 py-0.5 text-[10px] font-bold text-[var(--brand-ink)]">
                          Review Needed
                        </span>
                      )}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => onOpenDocument(d)}
                    className="min-h-9 rounded bg-[var(--brand-ink)] px-3 font-bold text-white dark:bg-white dark:text-[var(--brand-ink)]"
                  >
                    Open Editor
                  </button>
                </div>
              ))}
            </div>
          )}
        </PulseCard>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <PulseCard title="Creative Usage & Quotas"
        hint={{
          what: "Displays and manages creative usage & quotas controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes creative usage & quotas governance and day-to-day workflow execution.",
          formula: "Net Total = SUM(Settled Line Items) - SUM(Applied Credits / Discounts)",
        }}
      >
          {!usageDashboard ? (
            <p className="text-xs">Loading usage metrics...</p>
          ) : (
            <div className="grid grid-cols-2 gap-2 text-xs">
              <div className="rounded bg-[#F0FDFA] p-2.5 dark:bg-[#1E293B]">
                <div className="font-bold">Projects</div>
                <div>
                  {usageDashboard.projects_count} /{" "}
                  {usageDashboard.plan_allowances["creative.projects.max"] ?? "∞"}
                </div>
              </div>
              <div className="rounded bg-[#F0FDFA] p-2.5 dark:bg-[#1E293B]">
                <div className="font-bold">Brand Assets</div>
                <div>
                  {usageDashboard.brand_assets_count} /{" "}
                  {usageDashboard.plan_allowances["brand.assets.max"] ?? "∞"}
                </div>
              </div>
              <div className="rounded bg-[#F0FDFA] p-2.5 dark:bg-[#1E293B]">
                <div className="font-bold">Storage Used</div>
                <div>
                  {usageDashboard.storage_used_mb} MB /{" "}
                  {usageDashboard.plan_allowances["brand.storage.mb"] ?? "∞"} MB
                </div>
              </div>
              <div className="rounded bg-[#F0FDFA] p-2.5 dark:bg-[#1E293B]">
                <div className="font-bold">Exports This Month</div>
                <div>
                  {usageDashboard.monthly_consumed["creative.exports.monthly"] ?? 0} /{" "}
                  {usageDashboard.plan_allowances["creative.exports.monthly"] ?? "∞"}
                </div>
              </div>
            </div>
          )}
        </PulseCard>

        <PulseCard title="Creative Performance Analytics"
        hint={{
          what: "Displays and manages creative performance analytics controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes creative performance analytics governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
          {!analytics ? (
            <p className="text-xs">Loading creative analytics...</p>
          ) : (
            <div className="space-y-2 text-xs">
              <div className="grid grid-cols-3 gap-2">
                <div>
                  <strong>Total:</strong> {analytics.total_creatives}
                </div>
                <div>
                  <strong>Approved:</strong> {analytics.approved_creatives}
                </div>
                <div>
                  <strong>Asset Reuse:</strong> {analytics.reused_brand_assets}/
                  {analytics.total_brand_assets}
                </div>
              </div>
              <p className="text-[11px] text-[#4A433B] dark:text-neutral-400">
                Avg Approval Turnaround:{" "}
                {analytics.avg_approval_turnaround_seconds !== null
                  ? `${analytics.avg_approval_turnaround_seconds}s`
                  : "UNAVAILABLE"}
              </p>
              <p className="rounded bg-[#F0FDFA] p-2 text-[11px] dark:bg-[#1E293B]">
                {analytics.limitations_note}
              </p>
            </div>
          )}
        </PulseCard>
      </div>

      <PulseCard title={`Export History (${exportsList.length})`}>
        {exportsList.length === 0 ? (
          <p className="text-xs text-[#4A433B] dark:text-neutral-400">No creative exports yet.</p>
        ) : (
          <div className="space-y-2 text-xs">
            {exportsList.map((ex) => (
              <div
                key={ex.id}
                className="flex flex-wrap items-center justify-between rounded border border-black/15 p-2.5 dark:border-white/20"
              >
                <div>
                  <strong>{ex.export_format}</strong> · {ex.width}×{ex.height} · v
                  {ex.document_version_number} · {ex.file_size_bytes} bytes
                </div>
                <a
                  href={`/api/v1/creative-studio/exports/${ex.id}/download`}
                  className="font-bold text-[var(--brand-primary)] underline"
                >
                  Download
                </a>
              </div>
            ))}
          </div>
        )}
      </PulseCard>
    </div>
  );
}
