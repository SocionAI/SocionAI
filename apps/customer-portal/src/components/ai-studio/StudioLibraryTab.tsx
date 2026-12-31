"use client";

import type {
  AiContentFolderDTO,
  AiContentVersionDTO,
  AiGeneratedContentDTO,
} from "@socion/ts-types";
import { Button, PulseCard, StatusBadge, apiRequest } from "@socion/ui";
import React from "react";
import { REFINE_ACTIONS, SOCIAL_PLATFORMS } from "./constants";

export interface StudioLibraryTabProps {
  selectedBusinessId: string;
  newFolderName: string;
  setNewFolderName: (value: string) => void;
  librarySearch: string;
  setLibrarySearch: (value: string) => void;
  selectedFolderId: string;
  setSelectedFolderId: (value: string) => void;
  folders: AiContentFolderDTO[];
  libraryPlatformFilter: string;
  setLibraryPlatformFilter: (value: string) => void;
  libraryFavoriteOnly: boolean;
  setLibraryFavoriteOnly: (value: boolean) => void;
  contents: AiGeneratedContentDTO[];
  activeDraft: AiGeneratedContentDTO | null;
  setActiveDraft: (draft: AiGeneratedContentDTO | null) => void;
  draftTitleEdit: string;
  setDraftTitleEdit: (value: string) => void;
  draftBodyEdit: string;
  setDraftBodyEdit: (value: string) => void;
  translateTargetLang: string;
  setTranslateTargetLang: (value: string) => void;
  adaptTargetPlatform: string;
  setAdaptTargetPlatform: (value: string) => void;
  contentVersions: AiContentVersionDTO[];
  busy: boolean;
  setBusy: (value: boolean) => void;
  authOpts: { accessToken: string | null; organizationId: string | null };
  onManualDraftSave: (e: React.FormEvent) => void;
  onRefineActive: (actionKey: string) => void;
  onRestoreVersion: (versionNumber: number) => void;
  onFeedback: (message: string) => void;
  onError: (err: unknown, fallback: string) => void;
  onRefreshStudio: () => Promise<void>;
}

export function StudioLibraryTab({
  selectedBusinessId,
  newFolderName,
  setNewFolderName,
  librarySearch,
  setLibrarySearch,
  selectedFolderId,
  setSelectedFolderId,
  folders,
  libraryPlatformFilter,
  setLibraryPlatformFilter,
  libraryFavoriteOnly,
  setLibraryFavoriteOnly,
  contents,
  activeDraft,
  setActiveDraft,
  draftTitleEdit,
  setDraftTitleEdit,
  draftBodyEdit,
  setDraftBodyEdit,
  translateTargetLang,
  setTranslateTargetLang,
  adaptTargetPlatform,
  setAdaptTargetPlatform,
  contentVersions,
  busy,
  setBusy,
  authOpts,
  onManualDraftSave,
  onRefineActive,
  onRestoreVersion,
  onFeedback,
  onError,
  onRefreshStudio,
}: StudioLibraryTabProps): React.ReactElement {
  return (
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
                    await onRefreshStudio();
                  } catch (err) {
                    onError(err, "Failed to create folder.");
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
                  <Button
                    size="sm"
                    variant="primary"
                    loading={busy}
                    disabled={busy}
                    onClick={() =>
                      void (async () => {
                        setBusy(true);
                        try {
                          await apiRequest("/api/v1/approvals/instances/submit", {
                            method: "POST",
                            ...authOpts,
                            body: {
                              target_type: "AI_CONTENT",
                              ai_content_id: activeDraft.id,
                            },
                          });
                          onFeedback("Submitted AI draft to Approval Workflow.");
                          await onRefreshStudio();
                        } catch (err) {
                          onError(err, "Failed to submit draft for approval.");
                        } finally {
                          setBusy(false);
                        }
                      })()
                    }
                    data-testid="ai-submit-approval-btn"
                  >
                    Submit for Approval
                  </Button>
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
                        await onRefreshStudio();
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
                        await onRefreshStudio();
                      })()
                    }
                    className="rounded border border-[#D4C8BE] px-2.5 py-1 text-xs font-semibold"
                  >
                    Duplicate
                  </button>
                </div>
              </div>

              <form onSubmit={onManualDraftSave} className="space-y-3">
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
                      onClick={() => onRefineActive(a.key)}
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
                  {contentVersions.map((v) => (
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
                          onClick={() => onRestoreVersion(v.version_number)}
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
  );
}
