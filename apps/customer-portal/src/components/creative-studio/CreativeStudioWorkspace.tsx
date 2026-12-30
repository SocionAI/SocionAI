"use client";

import type {
  BrandAssetCollectionDTO,
  BrandAssetDTO,
  BrandGuidelineDTO,
  Business,
  CampaignSummary,
  CapableAiModelDTO,
  CreativeAnalyticsResponseDTO,
  CreativeDocumentDTO,
  CreativeExportDTO,
  CreativeProjectDTO,
  CreativeUsageDashboardDTO,
  DesignTemplateDTO,
  PlatformFormatSpecDTO,
} from "@socion/ts-types";
import { PulseCard, StatusBadge, apiRequest } from "@socion/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
import { BrandAssetsAndGuidelinesView } from "./BrandAssetsAndGuidelinesView";
import { CreativeGenerationWizard } from "./CreativeGenerationWizard";
import { CreativeVisualEditor } from "./CreativeVisualEditor";
import { TemplateGalleryAndOpsView } from "./TemplateGalleryAndOpsView";

type CreativeWorkspaceTab =
  | "dashboard"
  | "wizard"
  | "editor"
  | "templates"
  | "brand_assets"
  | "brand_kits"
  | "projects"
  | "exports_analytics";

interface CreativeStudioWorkspaceProps {
  accessToken: string | null;
  activeOrgId: string | null;
  businesses: Business[];
}

export function CreativeStudioWorkspace({
  accessToken,
  activeOrgId,
  businesses,
}: CreativeStudioWorkspaceProps): React.ReactElement {
  const authOpts = { accessToken, organizationId: activeOrgId };
  const queryClient = useQueryClient();

  const [tab, setTab] = useState<CreativeWorkspaceTab>("dashboard");
  const [activeDocument, setActiveDocument] = useState<CreativeDocumentDTO | null>(null);

  const formatsQuery = useQuery({
    queryKey: ["creative-formats", activeOrgId],
    enabled: Boolean(activeOrgId),
    queryFn: async ({ signal }) =>
      (await apiRequest<PlatformFormatSpecDTO[]>("/api/v1/creative-studio/formats", { ...authOpts, signal })).data,
  });

  const capableModelsQuery = useQuery({
    queryKey: ["creative-capable-models", activeOrgId],
    enabled: Boolean(activeOrgId),
    queryFn: async ({ signal }) =>
      (
        await apiRequest<CapableAiModelDTO[]>(
          "/api/v1/creative-studio/capabilities/models?capability=image_generation",
          { ...authOpts, signal }
        )
      ).data,
  });

  const guidelinesQuery = useQuery({
    queryKey: ["creative-guidelines", activeOrgId],
    enabled: Boolean(activeOrgId),
    queryFn: async ({ signal }) =>
      (
        await apiRequest<BrandGuidelineDTO[]>(
          "/api/v1/creative-studio/brand-guidelines",
          { ...authOpts, signal }
        )
      ).data,
  });

  const collectionsQuery = useQuery({
    queryKey: ["creative-collections", activeOrgId],
    enabled: Boolean(activeOrgId),
    queryFn: async ({ signal }) =>
      (
        await apiRequest<BrandAssetCollectionDTO[]>(
          "/api/v1/creative-studio/brand-collections",
          { ...authOpts, signal }
        )
      ).data,
  });

  const assetsQuery = useQuery({
    queryKey: ["creative-brand-assets", activeOrgId],
    enabled: Boolean(activeOrgId),
    queryFn: async ({ signal }) =>
      (
        await apiRequest<BrandAssetDTO[]>(
          "/api/v1/creative-studio/brand-assets?page_size=100",
          { ...authOpts, signal }
        )
      ).data,
  });

  const unusedAssetsQuery = useQuery({
    queryKey: ["creative-unused-assets", activeOrgId],
    enabled: Boolean(activeOrgId),
    queryFn: async ({ signal }) =>
      (await apiRequest<BrandAssetDTO[]>("/api/v1/creative-studio/brand-assets/unused", { ...authOpts, signal }))
        .data,
  });

  const templatesQuery = useQuery({
    queryKey: ["creative-templates", activeOrgId],
    enabled: Boolean(activeOrgId),
    queryFn: async ({ signal }) =>
      (await apiRequest<DesignTemplateDTO[]>("/api/v1/creative-studio/templates", { ...authOpts, signal })).data,
  });

  const projectsQuery = useQuery({
    queryKey: ["creative-projects", activeOrgId],
    enabled: Boolean(activeOrgId),
    queryFn: async ({ signal }) =>
      (
        await apiRequest<CreativeProjectDTO[]>(
          "/api/v1/creative-studio/projects?page_size=50",
          { ...authOpts, signal }
        )
      ).data,
  });

  const documentsQuery = useQuery({
    queryKey: ["creative-documents", activeOrgId],
    enabled: Boolean(activeOrgId),
    queryFn: async ({ signal }) =>
      (
        await apiRequest<CreativeDocumentDTO[]>(
          "/api/v1/creative-studio/documents?page_size=50",
          { ...authOpts, signal }
        )
      ).data,
  });

  const exportsQuery = useQuery({
    queryKey: ["creative-exports", activeOrgId],
    enabled: Boolean(activeOrgId),
    queryFn: async ({ signal }) =>
      (await apiRequest<CreativeExportDTO[]>("/api/v1/creative-studio/exports", { ...authOpts, signal })).data,
  });

  const campaignsQuery = useQuery({
    queryKey: ["creative-campaigns-ref", activeOrgId],
    enabled: Boolean(activeOrgId),
    queryFn: async ({ signal }) =>
      (await apiRequest<CampaignSummary[]>("/api/v1/campaigns?page_size=50", { ...authOpts, signal })).data,
  });

  const analyticsQuery = useQuery({
    queryKey: ["creative-analytics", activeOrgId],
    enabled: Boolean(activeOrgId),
    queryFn: async ({ signal }) =>
      (await apiRequest<CreativeAnalyticsResponseDTO>("/api/v1/creative-studio/analytics", { ...authOpts, signal }))
        .data,
  });

  const usageQuery = useQuery({
    queryKey: ["creative-usage-dashboard", activeOrgId],
    enabled: Boolean(activeOrgId),
    queryFn: async ({ signal }) =>
      (await apiRequest<CreativeUsageDashboardDTO>("/api/v1/creative-studio/usage", { ...authOpts, signal })).data,
  });

  const refreshStudio = async (): Promise<void> => {
    await queryClient.invalidateQueries({ queryKey: ["creative-guidelines", activeOrgId] });
    await queryClient.invalidateQueries({ queryKey: ["creative-collections", activeOrgId] });
    await queryClient.invalidateQueries({ queryKey: ["creative-brand-assets", activeOrgId] });
    await queryClient.invalidateQueries({ queryKey: ["creative-unused-assets", activeOrgId] });
    await queryClient.invalidateQueries({ queryKey: ["creative-templates", activeOrgId] });
    await queryClient.invalidateQueries({ queryKey: ["creative-projects", activeOrgId] });
    await queryClient.invalidateQueries({ queryKey: ["creative-documents", activeOrgId] });
    await queryClient.invalidateQueries({ queryKey: ["creative-exports", activeOrgId] });
    await queryClient.invalidateQueries({ queryKey: ["creative-analytics", activeOrgId] });
    await queryClient.invalidateQueries({ queryKey: ["creative-usage-dashboard", activeOrgId] });
  };

  const formats = formatsQuery.data ?? [];
  const capableModels = capableModelsQuery.data ?? [];
  const guidelines = guidelinesQuery.data ?? [];
  const collections = collectionsQuery.data ?? [];
  const brandAssets = assetsQuery.data ?? [];
  const unusedAssets = unusedAssetsQuery.data ?? [];
  const templates = templatesQuery.data ?? [];
  const projects = projectsQuery.data ?? [];
  const documents = documentsQuery.data ?? [];
  const exportsList = exportsQuery.data ?? [];
  const campaigns = campaignsQuery.data ?? [];
  const analytics = analyticsQuery.data ?? null;
  const usageDashboard = usageQuery.data ?? null;

  const openDocumentInEditor = (doc: CreativeDocumentDTO): void => {
    setActiveDocument(doc);
    setTab("editor");
  };

  const navItems: Array<{ id: CreativeWorkspaceTab; label: string }> = [
    { id: "dashboard", label: "Studio Dashboard" },
    { id: "wizard", label: "AI Creative Wizard" },
    { id: "editor", label: "Visual Design Editor" },
    { id: "templates", label: `Design Templates (${templates.length})` },
    { id: "brand_assets", label: `Brand Assets (${brandAssets.length})` },
    { id: "brand_kits", label: `Brand Guidelines (${guidelines.length})` },
    { id: "projects", label: `Projects & History (${documents.length})` },
    { id: "exports_analytics", label: "Exports, Usage & Analytics" },
  ];

  return (
    <div className="space-y-4" data-testid="enterprise-creative-studio">
      <div className="flex flex-wrap gap-2">
        {navItems.map((item) => (
          <button
            key={item.id}
            type="button"
            data-testid={`creative-subtab-${item.id}`}
            onClick={() => setTab(item.id)}
            className={`min-h-10 rounded-[6px] px-3 text-xs font-bold transition ${
              tab === item.id
                ? "bg-[var(--brand-primary)] text-white"
                : "bg-[#F0FDFA] text-[var(--brand-ink)] hover:bg-[#F4DFC1] dark:bg-[#1E293B] dark:text-white"
            }`}
          >
            {item.label}
          </button>
        ))}
      </div>

      {tab === "dashboard" && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <PulseCard title="Creatives"
        hint={{
          what: "Displays and manages creatives controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes creatives governance and day-to-day workflow execution.",
        }}
      >
              <div className="text-2xl font-bold">{documents.length}</div>
              <p className="text-xs text-[#4A433B] dark:text-neutral-400">
                Approved: {documents.filter((d) => d.approval_status === "APPROVED").length}
              </p>
            </PulseCard>
            <PulseCard title="Brand Assets"
        hint={{
          what: "Displays and manages brand assets controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes brand assets governance and day-to-day workflow execution.",
        }}
      >
              <div className="text-2xl font-bold">{brandAssets.length}</div>
              <p className="text-xs text-[#4A433B] dark:text-neutral-400">
                Unused: {unusedAssets.length}
              </p>
            </PulseCard>
            <PulseCard title="Templates"
        hint={{
          what: "Displays and manages templates controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes templates governance and day-to-day workflow execution.",
        }}
      >
              <div className="text-2xl font-bold">{templates.length}</div>
              <p className="text-xs text-[#4A433B] dark:text-neutral-400">
                System & Tenant
              </p>
            </PulseCard>
            <PulseCard title="Exports"
        hint={{
          what: "Displays and manages exports controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes exports governance and day-to-day workflow execution.",
        }}
      >
              <div className="text-2xl font-bold">{exportsList.length}</div>
              <p className="text-xs text-[#4A433B] dark:text-neutral-400">
                Storage: {usageDashboard?.storage_used_mb ?? 0} MB
              </p>
            </PulseCard>
          </div>

          <PulseCard title="Recent Creative Documents"
        hint={{
          what: "Displays and manages recent creative documents controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes recent creative documents governance and day-to-day workflow execution.",
        }}
      >
            {documents.length === 0 ? (
              <div className="flex flex-wrap items-center justify-between gap-3 text-xs">
                <span>
                  Start with the AI Creative Wizard or choose a Design Template to launch your first creative.
                </span>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => setTab("wizard")}
                    className="min-h-10 rounded bg-[var(--brand-primary)] px-4 font-bold text-white"
                  >
                    Open AI Wizard
                  </button>
                  <button
                    type="button"
                    onClick={() => setTab("templates")}
                    className="min-h-10 rounded bg-[var(--brand-ink)] px-4 font-bold text-white dark:bg-white dark:text-[var(--brand-ink)]"
                  >
                    Browse Templates
                  </button>
                </div>
              </div>
            ) : (
              <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                {documents.slice(0, 6).map((d) => (
                  <div
                    key={d.id}
                    className="flex items-center justify-between rounded border border-black/15 p-3 text-xs dark:border-white/20"
                  >
                    <div>
                      <div className="font-bold">{d.title}</div>
                      <div className="mt-0.5 text-[11px] text-[#4A433B] dark:text-neutral-400">
                        {d.target_platform} · {d.width}×{d.height} · v{d.current_version_number}
                      </div>
                      <div className="mt-1">
                        <StatusBadge status={d.approval_status} />
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() => openDocumentInEditor(d)}
                      className="min-h-9 rounded bg-[var(--brand-primary)] px-3 font-bold text-white"
                    >
                      Edit
                    </button>
                  </div>
                ))}
              </div>
            )}
          </PulseCard>
        </div>
      )}

      {tab === "wizard" && (
        <CreativeGenerationWizard
          accessToken={accessToken}
          activeOrgId={activeOrgId}
          businesses={businesses}
          guidelines={guidelines}
          brandAssets={brandAssets}
          formats={formats}
          projects={projects}
          campaigns={campaigns}
          capableImageModels={capableModels}
          onCreativeCreated={openDocumentInEditor}
          onRefreshStudio={refreshStudio}
        />
      )}

      {tab === "editor" && (
        <CreativeVisualEditor
          accessToken={accessToken}
          activeOrgId={activeOrgId}
          document={activeDocument ?? documents[0] ?? null}
          brandAssets={brandAssets}
          formats={formats}
          campaigns={campaigns}
          onDocumentUpdated={setActiveDocument}
          onRefreshStudio={refreshStudio}
        />
      )}

      {tab === "templates" && (
        <TemplateGalleryAndOpsView
          accessToken={accessToken}
          activeOrgId={activeOrgId}
          mode="templates"
          businesses={businesses}
          templates={templates}
          projects={projects}
          documents={documents}
          exportsList={exportsList}
          analytics={analytics}
          usageDashboard={usageDashboard}
          onOpenDocument={openDocumentInEditor}
          onRefreshStudio={refreshStudio}
        />
      )}

      {(tab === "brand_assets" || tab === "brand_kits") && (
        <BrandAssetsAndGuidelinesView
          key={tab}
          accessToken={accessToken}
          activeOrgId={activeOrgId}
          mode={tab === "brand_assets" ? "assets" : "guidelines"}
          businesses={businesses}
          guidelines={guidelines}
          collections={collections}
          brandAssets={brandAssets}
          unusedAssets={unusedAssets}
          onRefreshStudio={refreshStudio}
        />
      )}

      {(tab === "projects" || tab === "exports_analytics") && (
        <TemplateGalleryAndOpsView
          key={tab}
          accessToken={accessToken}
          activeOrgId={activeOrgId}
          mode={tab === "projects" ? "projects" : "exports_analytics"}
          businesses={businesses}
          templates={templates}
          projects={projects}
          documents={documents}
          exportsList={exportsList}
          analytics={analytics}
          usageDashboard={usageDashboard}
          onOpenDocument={openDocumentInEditor}
          onRefreshStudio={refreshStudio}
        />
      )}
    </div>
  );
}
