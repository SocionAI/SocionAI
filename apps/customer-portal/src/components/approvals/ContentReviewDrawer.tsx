"use client";

import type {
  ApprovalCommentResponseDTO,
  ApprovalInstanceDetailDTO,
  ApprovalMentionCandidateDTO,
  ContentVersionDiffResponseDTO,
} from "@socion/ts-types";
import { ApiClientError, Button, ConfirmDialog, StatusBadge, apiRequest } from "@socion/ui";
import { CheckCircle2, RotateCcw, Send, Undo2, XCircle } from "lucide-react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
import { useCustomerSessionStore } from "@/store/session";

interface Props {
  instanceId: string | null;
  onClose: () => void;
}

type DrawerTab = "review" | "versions" | "comments" | "timeline";

export function ContentReviewDrawer({ instanceId, onClose }: Props) {
  const { accessToken, activeOrgId, user } = useCustomerSessionStore();
  const queryClient = useQueryClient();

  const [tab, setTab] = useState<DrawerTab>("review");
  const [commentText, setCommentText] = useState("");
  const [commentType, setCommentType] = useState<"GENERAL" | "REVIEW" | "REVISION">("REVIEW");
  const [replyParentId, setReplyParentId] = useState<string | null>(null);
  const [selectedMentionIds, setSelectedMentionIds] = useState<string[]>([]);
  const [editingCommentId, setEditingCommentId] = useState<string | null>(null);
  const [editingBody, setEditingBody] = useState("");
  const [actionComment, setActionComment] = useState("");
  const [resubmitNotes, setResubmitNotes] = useState("");
  const [fromVer, setFromVer] = useState<number>(1);
  const [toVer, setToVer] = useState<number>(2);
  const [restoreConfirmVer, setRestoreConfirmVer] = useState<number | null>(null);
  const [bannerError, setBannerError] = useState<string | null>(null);
  const [bannerInfo, setBannerInfo] = useState<string | null>(null);

  const authOpts = { accessToken, organizationId: activeOrgId };

  const detailQuery = useQuery({
    queryKey: ["approval-instance-detail", activeOrgId, instanceId],
    enabled: Boolean(user && activeOrgId && instanceId),
    queryFn: async () => {
      const res = await apiRequest<ApprovalInstanceDetailDTO>(
        `/api/v1/approvals/instances/${instanceId}`,
        authOpts
      );
      return res.data;
    },
  });

  const detail = detailQuery.data;

  const mentionsQuery = useQuery({
    queryKey: ["approval-mention-candidates", activeOrgId, detail?.business_id],
    enabled: Boolean(user && activeOrgId && detail?.business_id),
    queryFn: async () => {
      const res = await apiRequest<ApprovalMentionCandidateDTO[]>(
        `/api/v1/approvals/mentions/candidates?business_id=${detail?.business_id}`,
        authOpts
      );
      return Array.isArray(res.data) ? res.data : [];
    },
  });

  const diffQuery = useQuery({
    queryKey: ["approval-version-diff", activeOrgId, instanceId, fromVer, toVer],
    enabled: Boolean(
      user &&
        activeOrgId &&
        instanceId &&
        tab === "versions" &&
        detail &&
        detail.versions.length >= 2 &&
        fromVer >= 1 &&
        toVer >= 1
    ),
    queryFn: async () => {
      const res = await apiRequest<ContentVersionDiffResponseDTO>(
        `/api/v1/approvals/instances/${instanceId}/versions/compare?from_version=${fromVer}&to_version=${toVer}`,
        authOpts
      );
      return res.data;
    },
  });

  const invalidateAll = async () => {
    // Invalidate related queries concurrently so metrics/lists settle without a waterfall gap.
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ["approval-instance-detail"] }),
      queryClient.invalidateQueries({ queryKey: ["approval-tasks"] }),
      queryClient.invalidateQueries({ queryKey: ["approval-instances"] }),
      queryClient.invalidateQueries({ queryKey: ["approval-metrics"] }),
      queryClient.invalidateQueries({ queryKey: ["publishing-calendar"] }),
      queryClient.invalidateQueries({ queryKey: ["publishing-queue"] }),
      queryClient.invalidateQueries({ queryKey: ["publishing-notifications"] }),
    ]);
  };

  const decisionMutation = useMutation({
    mutationFn: async (action: "APPROVE" | "REJECT" | "REQUEST_REVISION") => {
      const res = await apiRequest<ApprovalInstanceDetailDTO>(
        `/api/v1/approvals/instances/${instanceId}/act`,
        {
          ...authOpts,
          method: "POST",
          includeIdempotencyKey: true,
          body: {
            action,
            comment: actionComment.trim() || null,
            expected_version_number: detail?.submitted_version_number ?? null,
          },
        }
      );
      return res.data;
    },
    onSuccess: async (updated) => {
      setBannerError(null);
      setActionComment("");
      setBannerInfo(`Workflow updated: status is now ${updated.status}.`);
      await invalidateAll();
    },
    onError: (err) => {
      setBannerError(err instanceof ApiClientError ? err.message : "Approval action failed.");
    },
  });

  const resubmitMutation = useMutation({
    mutationFn: async () => {
      const res = await apiRequest<ApprovalInstanceDetailDTO>(
        `/api/v1/approvals/instances/${instanceId}/resubmit`,
        {
          ...authOpts,
          method: "POST",
          includeIdempotencyKey: true,
          body: { submission_notes: resubmitNotes.trim() || null },
        }
      );
      return res.data;
    },
    onSuccess: async (updated) => {
      setBannerError(null);
      setResubmitNotes("");
      setBannerInfo(`Resubmitted v${updated.submitted_version_number} for review.`);
      await invalidateAll();
    },
    onError: (err) => {
      setBannerError(err instanceof ApiClientError ? err.message : "Resubmission failed.");
    },
  });

  const withdrawMutation = useMutation({
    mutationFn: async () => {
      const res = await apiRequest<ApprovalInstanceDetailDTO>(
        `/api/v1/approvals/instances/${instanceId}/withdraw`,
        {
          ...authOpts,
          method: "POST",
          body: { reason: actionComment.trim() || "Withdrawn by submitter" },
        }
      );
      return res.data;
    },
    onSuccess: async () => {
      setBannerError(null);
      setBannerInfo("Approval request withdrawn.");
      await invalidateAll();
    },
    onError: (err) => {
      setBannerError(err instanceof ApiClientError ? err.message : "Failed to withdraw.");
    },
  });

  const commentMutation = useMutation({
    mutationFn: async () => {
      const res = await apiRequest<ApprovalCommentResponseDTO>("/api/v1/approvals/comments", {
        ...authOpts,
        method: "POST",
        body: {
          instance_id: instanceId,
          parent_comment_id: replyParentId,
          comment_type: commentType,
          body: commentText,
          mentioned_user_ids: selectedMentionIds,
        },
      });
      return res.data;
    },
    onSuccess: async () => {
      setCommentText("");
      setReplyParentId(null);
      setSelectedMentionIds([]);
      setBannerError(null);
      await invalidateAll();
    },
    onError: (err) => {
      setBannerError(err instanceof ApiClientError ? err.message : "Failed to post comment.");
    },
  });

  const commentEditMutation = useMutation({
    mutationFn: async ({ cid, body }: { cid: string; body: string }) => {
      return apiRequest<ApprovalCommentResponseDTO>(`/api/v1/approvals/comments/${cid}`, {
        ...authOpts,
        method: "PATCH",
        body: { body },
      });
    },
    onSuccess: async () => {
      setEditingCommentId(null);
      setEditingBody("");
      await invalidateAll();
    },
    onError: (err) => {
      setBannerError(err instanceof ApiClientError ? err.message : "Failed to edit comment.");
    },
  });

  const commentResolveMutation = useMutation({
    mutationFn: async ({ cid, resolved }: { cid: string; resolved: boolean }) => {
      return apiRequest<ApprovalCommentResponseDTO>(
        `/api/v1/approvals/comments/${cid}/resolve?resolved=${resolved}`,
        { ...authOpts, method: "POST" }
      );
    },
    onSuccess: invalidateAll,
  });

  const commentDeleteMutation = useMutation({
    mutationFn: async (cid: string) => {
      return apiRequest<ApprovalCommentResponseDTO>(`/api/v1/approvals/comments/${cid}`, {
        ...authOpts,
        method: "DELETE",
      });
    },
    onSuccess: invalidateAll,
  });

  const restoreMutation = useMutation({
    mutationFn: async (versionNumber: number) => {
      return apiRequest<{ restored_to_version: number }>(
        `/api/v1/approvals/instances/${instanceId}/versions/${versionNumber}/restore`,
        { ...authOpts, method: "POST" }
      );
    },
    onSuccess: async (res) => {
      setRestoreConfirmVer(null);
      setBannerInfo(`Restored content cleanly to v${res.data.restored_to_version}.`);
      await invalidateAll();
    },
    onError: (err) => {
      setRestoreConfirmVer(null);
      setBannerError(err instanceof ApiClientError ? err.message : "Restore failed.");
    },
  });

  if (!instanceId) return null;

  const snap = detail?.content_snapshot_json ?? {};
  const snapTitle = String(snap.title ?? "Untitled Content");
  const snapBody = String(snap.base_body ?? "");
  const snapLink = snap.link_url ? String(snap.link_url) : null;
  const snapHashtags = Array.isArray(snap.hashtags) ? (snap.hashtags as string[]) : [];
  const snapPlatforms = Array.isArray(snap.platforms) ? (snap.platforms as string[]) : [];
  const snapMedia = Array.isArray(snap.media_asset_ids) ? (snap.media_asset_ids as string[]) : [];
  const snapTargets = Array.isArray(snap.targets)
    ? (snap.targets as Array<Record<string, unknown>>)
    : [];

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-[var(--brand-ink)]/65"
      role="dialog"
      aria-modal="true"
      data-testid="content-review-drawer"
    >
      <div className="flex h-full w-full max-w-3xl flex-col overflow-y-auto border-l border-[#CBD5E1] bg-white p-6 shadow-2xl dark:border-[#334155] dark:bg-[#111827]">
        <div className="mb-4 flex items-start justify-between gap-3 border-b border-[#E2E8F0] pb-3 dark:border-[#334155]">
          <div>
            <p className="text-[11px] font-bold uppercase tracking-wider text-[var(--brand-primary)]">
              Content Review & Collaboration Workspace
            </p>
            <h3 className="text-lg font-extrabold text-[var(--brand-ink)] dark:text-white">
              {detail ? snapTitle : "Loading review details..."}
            </h3>
            {detail && (
              <div className="mt-1 flex flex-wrap items-center gap-2 text-xs">
                <StatusBadge status={detail.status} />
                <span className="rounded bg-[#F0FDFA] px-2 py-0.5 font-bold text-[#475569] dark:bg-[#1E293B] dark:text-[#CBD5E1]">
                  Stage {detail.current_stage_order}/{detail.total_stages}
                </span>
                <span className="rounded bg-[#F0FDFA] px-2 py-0.5 font-bold text-[#475569] dark:bg-[#1E293B] dark:text-[#CBD5E1]">
                  v{detail.submitted_version_number} (Current: v{detail.current_content_version_number})
                </span>
                {detail.business_name && (
                  <span className="text-[#6B6257]">
                    {detail.business_name}
                    {detail.location_name ? ` · ${detail.location_name}` : ""}
                  </span>
                )}
              </div>
            )}
          </div>
          <button
            type="button"
            data-testid="close-review-drawer"
            onClick={onClose}
            className="rounded border border-[#CBD5E1] px-3 py-1.5 text-xs font-bold hover:bg-[#F0FDFA] dark:border-[#334155]"
          >
            Close
          </button>
        </div>

        {bannerError && (
          <div className="mb-3 rounded border border-[var(--brand-primary)]/40 bg-[#FEE2E2] p-3 text-xs font-semibold text-[#991B1B]">
            {bannerError}
          </div>
        )}
        {bannerInfo && (
          <div className="mb-3 rounded border border-[#16A34A]/40 bg-[#DCFCE7] p-3 text-xs font-semibold text-[#166534]">
            {bannerInfo}
          </div>
        )}

        {detail && !detail.version_is_current && (
          <div
            data-testid="stale-version-warning"
            className="mb-3 rounded border border-[#D97706]/50 bg-[#FEF3C7] p-3 text-xs font-bold text-[#92400E]"
          >
            Content modified (v{detail.current_content_version_number}) since submission (v
            {detail.submitted_version_number}).{" "}
            {detail.invalidated_reason ? `(${detail.invalidated_reason}) ` : ""}
            Resubmission is required before final approval or publishing.
          </div>
        )}

        {detail && !detail.publish_gate_allowed && detail.publish_gate_reason && (
          <div
            data-testid="publish-gate-blocked-banner"
            className="mb-3 rounded border border-[var(--brand-primary)]/30 bg-[#F8FAFC] p-2.5 text-xs font-semibold text-[var(--brand-primary)] dark:bg-[#1E293B]"
          >
            Publishing Gate Enforced: {detail.publish_gate_reason}
          </div>
        )}

        <div className="mb-4 flex flex-wrap gap-2 border-b border-[#E2E8F0] pb-2 dark:border-[#334155]">
          {(
            [
              ["review", "Review & Preview"],
              ["versions", `Versions & Diff (${detail?.versions.length ?? 0})`],
              ["comments", `Comments & Mentions (${detail?.comments.length ?? 0})`],
              ["timeline", `Timeline (${detail?.timeline.length ?? 0})`],
            ] as Array<[DrawerTab, string]>
          ).map(([key, label]) => (
            <button
              key={key}
              type="button"
              data-testid={`review-tab-${key}`}
              onClick={() => setTab(key)}
              className={`rounded px-3 py-1.5 text-xs font-bold uppercase ${
                tab === key
                  ? "bg-[var(--brand-primary)] text-white"
                  : "bg-[#F0FDFA] text-[var(--brand-ink)] dark:bg-[#1E293B] dark:text-white"
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        {detail && tab === "review" && (
          <div className="space-y-5 text-xs">
            <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-4 dark:border-[#334155] dark:bg-[#1E293B]">
              <div className="mb-2 flex flex-wrap justify-between gap-2 text-[11px] font-bold uppercase text-[#6B6257]">
                <span>Target Platforms: {snapPlatforms.join(", ") || "General"}</span>
                {typeof snap.scheduled_at_utc === "string" && (
                  <span>Scheduled / Reserved: {new Date(snap.scheduled_at_utc).toLocaleString()}</span>
                )}
              </div>
              <p className="whitespace-pre-wrap text-sm font-medium text-[var(--brand-ink)] dark:text-white">
                {snapBody || "No caption copy provided."}
              </p>
              {snapHashtags.length > 0 && (
                <p className="mt-2 font-bold text-[var(--brand-primary)]">
                  {snapHashtags.map((h) => `#${h.replace(/^#/, "")}`).join(" ")}
                </p>
              )}
              {snapLink && (
                <p className="mt-1 break-all text-[#6B6257]">Link: {snapLink}</p>
              )}
              {snapMedia.length > 0 && (
                <div className="mt-3 rounded border border-[#E2E8F0] bg-white p-2.5 dark:border-[#334155] dark:bg-[#0F172A]">
                  <p className="font-bold uppercase text-[10px] text-[#6B6257]">
                    Attached Media Assets ({snapMedia.length})
                  </p>
                  <div className="mt-1 flex flex-wrap gap-2">
                    {snapMedia.map((m) => (
                      <span
                        key={m}
                        className="rounded bg-[#F0FDFA] px-2 py-1 font-semibold text-[var(--brand-ink)]"
                      >
                        Media Asset · {m.slice(0, 8)}...
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>

            {snapTargets.length > 0 && (
              <div className="space-y-2">
                <h4 className="font-extrabold uppercase tracking-wider">
                  Platform-Specific Previews ({snapTargets.length})
                </h4>
                <div className="grid gap-3 md:grid-cols-2">
                  {snapTargets.map((tgt, idx) => (
                    <div
                      key={`${String(tgt.provider_key)}-${idx}`}
                      className="rounded-lg border border-[#CBD5E1] p-3 dark:border-[#334155]"
                    >
                      <div className="mb-1 text-[11px] font-bold uppercase text-[var(--brand-primary)]">
                        {String(tgt.provider_key)} · {String(tgt.destination_label ?? "Destination")}
                      </div>
                      <p className="font-bold text-[var(--brand-ink)] dark:text-white">{snapTitle}</p>
                      <p className="mt-1 line-clamp-4 whitespace-pre-wrap text-[#475569] dark:text-[#CBD5E1]">
                        {snapBody}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <div className="space-y-2">
              <h4 className="font-extrabold uppercase tracking-wider">
                Assigned Reviewers & Decisions ({detail.tasks.length})
              </h4>
              {detail.tasks.map((t) => (
                <div
                  key={t.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded border border-[#E2E8F0] p-2.5 dark:border-[#334155]"
                >
                  <div>
                    <span className="font-bold">
                      Stage {t.stage_order} ({t.stage_name}):
                    </span>{" "}
                    <span>
                      {t.assigned_user_name || t.assigned_team_name || t.assigned_role || t.assignment_type}
                    </span>
                    {t.is_optional_reviewer && (
                      <span className="ml-1 rounded bg-[#F0FDFA] px-1.5 py-0.5 text-[10px]">
                        Optional
                      </span>
                    )}
                    {t.is_mandatory_final && (
                      <span className="ml-1 rounded bg-[var(--brand-primary)]/15 px-1.5 py-0.5 text-[10px] font-bold text-[var(--brand-primary)]">
                        Mandatory Final
                      </span>
                    )}
                    {t.decision_comment && (
                      <p className="mt-1 text-[#6B6257]">Comment: {t.decision_comment}</p>
                    )}
                  </div>
                  <StatusBadge status={t.is_overdue ? "OVERDUE" : t.status} />
                </div>
              ))}
            </div>

            {detail.status !== "APPROVED" &&
              detail.status !== "REJECTED" &&
              detail.status !== "WITHDRAWN" &&
              detail.status !== "CANCELLED" && (
                <div className="space-y-3 rounded-lg border border-[#CBD5E1] p-4 dark:border-[#334155]">
                  <h4 className="font-extrabold uppercase tracking-wider">Review Decision</h4>
                  <textarea
                    rows={3}
                    value={actionComment}
                    onChange={(e) => setActionComment(e.target.value)}
                    data-testid="review-action-comment-input"
                    placeholder="Add review notes (required for Reject or Request Revisions)..."
                    className="w-full rounded border border-[#CBD5E1] p-2.5 text-xs dark:border-[#334155] dark:bg-[#0F172A]"
                  />
                  <div className="flex flex-wrap gap-2">
                    {detail.status !== "REVISION_REQUESTED" && (
                      <>
                        <Button
                          loading={decisionMutation.isPending}
                          loadingLabel="Saving decision"
                          data-testid="review-approve-btn"
                          onClick={() => decisionMutation.mutate("APPROVE")}
                          icon={<CheckCircle2 />}
                          variant="custom"
                          className="bg-[#16A34A] text-white hover:bg-[#15803D]"
                        >
                          Approve v{detail.submitted_version_number}
                        </Button>
                        <Button
                          loading={decisionMutation.isPending}
                          loadingLabel="Saving decision"
                          data-testid="review-request-revision-btn"
                          onClick={() => decisionMutation.mutate("REQUEST_REVISION")}
                          icon={<RotateCcw />}
                          variant="custom"
                          className="bg-[#F59E0B] text-[var(--brand-ink)]"
                        >
                          Request Revisions
                        </Button>
                        <Button
                          loading={decisionMutation.isPending}
                          loadingLabel="Saving decision"
                          data-testid="review-reject-btn"
                          onClick={() => decisionMutation.mutate("REJECT")}
                          icon={<XCircle />}
                          variant="custom"
                          className="bg-[var(--brand-primary)] text-white"
                        >
                          Reject Content
                        </Button>
                      </>
                    )}
                    {detail.status === "REVISION_REQUESTED" && (
                      <div className="flex w-full flex-col gap-2">
                        <input
                          value={resubmitNotes}
                          onChange={(e) => setResubmitNotes(e.target.value)}
                          placeholder="Summary of changes addressed..."
                          data-testid="resubmit-notes-input"
                          className="rounded border border-[#CBD5E1] px-3 py-1.5 text-xs dark:border-[#334155] dark:bg-[#0F172A]"
                        />
                        <Button
                          loading={resubmitMutation.isPending}
                          loadingLabel="Resubmitting"
                          data-testid="review-resubmit-btn"
                          onClick={() => resubmitMutation.mutate()}
                          icon={<Send />}
                          variant="custom"
                          className="bg-[var(--brand-ink)] text-white"
                          fullWidth
                        >
                          Resubmit Updated Version (v{detail.current_content_version_number})
                        </Button>
                      </div>
                    )}
                    <Button
                      loading={withdrawMutation.isPending}
                      loadingLabel="Withdrawing"
                      data-testid="review-withdraw-btn"
                      onClick={() => withdrawMutation.mutate()}
                      icon={<Undo2 />}
                      variant="outline"
                    >
                      Withdraw
                    </Button>
                  </div>
                </div>
              )}
          </div>
        )}

        {detail && tab === "versions" && (
          <div className="space-y-4 text-xs" data-testid="review-versions-panel">
            {detail.versions.length >= 2 && (
              <div className="space-y-3 rounded-lg border border-[#E2E8F0] p-3 dark:border-[#334155]">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-bold uppercase">Compare Versions:</span>
                  <select
                    value={fromVer}
                    onChange={(e) => setFromVer(Number(e.target.value))}
                    className="rounded border border-[#CBD5E1] px-2 py-1 dark:bg-[#0F172A]"
                  >
                    {detail.versions.map((v) => (
                      <option key={`from-${v.version_number}`} value={v.version_number}>
                        v{v.version_number} ({v.edit_action})
                      </option>
                    ))}
                  </select>
                  <span>-&gt;</span>
                  <select
                    value={toVer}
                    onChange={(e) => setToVer(Number(e.target.value))}
                    className="rounded border border-[#CBD5E1] px-2 py-1 dark:bg-[#0F172A]"
                  >
                    {detail.versions.map((v) => (
                      <option key={`to-${v.version_number}`} value={v.version_number}>
                        v{v.version_number} ({v.edit_action})
                      </option>
                    ))}
                  </select>
                </div>
                {diffQuery.data && (
                  <div className="space-y-2">
                    {diffQuery.data.fields
                      .filter((f) => f.changed)
                      .map((f) => (
                        <div
                          key={f.field}
                          className="rounded border border-[#E2E8F0] bg-[#F8FAFC] p-2 dark:border-[#334155] dark:bg-[#0F172A]"
                        >
                          <p className="font-bold uppercase text-[var(--brand-primary)]">{f.field}</p>
                          {f.unified_diff.length > 0 ? (
                            <pre className="mt-1 overflow-x-auto text-[11px]">
                              {f.unified_diff.join("\n")}
                            </pre>
                          ) : (
                            <p className="mt-1">
                              {JSON.stringify(f.from_value)} -&gt; {JSON.stringify(f.to_value)}
                            </p>
                          )}
                        </div>
                      ))}
                    {!diffQuery.data.has_changes && (
                      <p className="text-[#6B6257]">Selected versions have identical content.</p>
                    )}
                  </div>
                )}
              </div>
            )}

            <div className="space-y-2">
              {detail.versions.map((v) => (
                <div
                  key={v.version_number}
                  className="flex items-start justify-between gap-3 rounded border border-[#E2E8F0] p-3 dark:border-[#334155]"
                >
                  <div>
                    <p className="font-bold">
                      v{v.version_number} · {v.edit_action}
                    </p>
                    <p className="mt-1 text-[#475569] dark:text-[#CBD5E1]">{v.body_text}</p>
                    <p className="mt-1 text-[10px] text-[#6B6257]">
                      {new Date(v.created_at).toLocaleString()} · Hash {v.snapshot_hash.slice(0, 12)}
                    </p>
                  </div>
                  {v.version_number !== detail.current_content_version_number && (
                    <button
                      type="button"
                      onClick={() => setRestoreConfirmVer(v.version_number)}
                      data-testid={`restore-ver-${v.version_number}`}
                      className="shrink-0 rounded bg-[var(--brand-ink)] px-2.5 py-1 text-[11px] font-bold text-white"
                    >
                      Restore
                    </button>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}

        {detail && tab === "comments" && (
          <div className="space-y-4 text-xs" data-testid="review-comments-panel">
            <div className="space-y-2 rounded-lg border border-[#E2E8F0] p-3 dark:border-[#334155]">
              <div className="flex flex-wrap items-center gap-2">
                <select
                  value={commentType}
                  onChange={(e) =>
                    setCommentType(e.target.value as "GENERAL" | "REVIEW" | "REVISION")
                  }
                  className="rounded border border-[#CBD5E1] px-2 py-1 dark:bg-[#0F172A]"
                >
                  <option value="REVIEW">Review Comment</option>
                  <option value="REVISION">Revision Note</option>
                  <option value="GENERAL">General Discussion</option>
                </select>
                {replyParentId && (
                  <button
                    type="button"
                    onClick={() => setReplyParentId(null)}
                    className="rounded bg-[#F0FDFA] px-2 py-1 text-[10px] font-bold"
                  >
                    Replying to thread ×
                  </button>
                )}
              </div>
              <textarea
                rows={3}
                value={commentText}
                onChange={(e) => setCommentText(e.target.value)}
                data-testid="collaboration-comment-input"
                placeholder="Write a review comment or @mention a teammate..."
                className="w-full rounded border border-[#CBD5E1] p-2.5 dark:border-[#334155] dark:bg-[#0F172A]"
              />
              {(mentionsQuery.data ?? []).length > 0 && (
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="font-bold text-[#6B6257]">@Mention:</span>
                  {(mentionsQuery.data ?? []).map((cand) => {
                    const active = selectedMentionIds.includes(cand.user_id);
                    return (
                      <button
                        key={cand.user_id}
                        type="button"
                        onClick={() =>
                          setSelectedMentionIds((prev) =>
                            active
                              ? prev.filter((id) => id !== cand.user_id)
                              : [...prev, cand.user_id]
                          )
                        }
                        className={`rounded-full border px-2 py-0.5 text-[10px] font-bold ${
                          active
                            ? "border-[var(--brand-primary)] bg-[var(--brand-primary)] text-white"
                            : "border-[#CBD5E1] bg-white text-[var(--brand-ink)] dark:bg-[#0F172A] dark:text-white"
                        }`}
                      >
                        @{cand.full_name}
                      </button>
                    );
                  })}
                </div>
              )}
              <button
                type="button"
                disabled={!commentText.trim() || commentMutation.isPending}
                data-testid="collaboration-comment-submit"
                onClick={() => commentMutation.mutate()}
                className="rounded bg-[var(--brand-ink)] px-4 py-1.5 font-bold uppercase text-white hover:bg-[var(--brand-primary)]"
              >
                Post Comment
              </button>
            </div>

            <div className="space-y-2">
              {detail.comments.map((c) => (
                <div
                  key={c.id}
                  className={`rounded border p-3 ${
                    c.parent_comment_id ? "ml-6 border-l-4 border-l-[var(--brand-primary)]" : ""
                  } border-[#E2E8F0] dark:border-[#334155]`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="font-bold">
                      {c.author_name || c.author_email || "Member"}{" "}
                      <span className="rounded bg-[#F0FDFA] px-1.5 py-0.5 text-[10px]">
                        {c.comment_type}
                      </span>
                      {c.is_resolved && (
                        <span className="ml-1 rounded bg-[#DCFCE7] px-1.5 py-0.5 text-[10px] text-[#166534]">
                          Resolved
                        </span>
                      )}
                    </div>
                    <span className="text-[10px] text-[#6B6257]">
                      {new Date(c.created_at).toLocaleString()}
                    </span>
                  </div>
                  {editingCommentId === c.id ? (
                    <div className="mt-2 space-y-2">
                      <textarea
                        rows={2}
                        value={editingBody}
                        onChange={(e) => setEditingBody(e.target.value)}
                        className="w-full rounded border border-[#CBD5E1] p-2 dark:bg-[#0F172A]"
                      />
                      <div className="flex gap-2">
                        <button
                          type="button"
                          onClick={() =>
                            commentEditMutation.mutate({ cid: c.id, body: editingBody })
                          }
                          className="rounded bg-[var(--brand-ink)] px-2.5 py-1 text-[11px] font-bold text-white"
                        >
                          Save
                        </button>
                        <button
                          type="button"
                          onClick={() => setEditingCommentId(null)}
                          className="rounded border px-2.5 py-1 text-[11px]"
                        >
                          Cancel
                        </button>
                      </div>
                    </div>
                  ) : (
                    <p className="mt-1 whitespace-pre-wrap text-[var(--brand-ink)] dark:text-[#EAE2D6]">
                      {c.body}
                    </p>
                  )}
                  {!c.is_deleted && (
                    <div className="mt-2 flex flex-wrap gap-2 text-[10px] font-bold">
                      <button
                        type="button"
                        onClick={() => setReplyParentId(c.id)}
                        className="text-[var(--brand-primary)] underline"
                      >
                        Reply
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          commentResolveMutation.mutate({ cid: c.id, resolved: !c.is_resolved })
                        }
                        className="text-[#6B6257] underline"
                      >
                        {c.is_resolved ? "Reopen" : "Resolve"}
                      </button>
                      {c.author_user_id === user?.id && (
                        <>
                          <button
                            type="button"
                            onClick={() => {
                              setEditingCommentId(c.id);
                              setEditingBody(c.body);
                            }}
                            className="text-[#6B6257] underline"
                          >
                            Edit
                          </button>
                          <button
                            type="button"
                            onClick={() => commentDeleteMutation.mutate(c.id)}
                            className="text-[var(--brand-primary)] underline"
                          >
                            Delete
                          </button>
                        </>
                      )}
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}

        {detail && tab === "timeline" && (
          <div className="space-y-2 text-xs" data-testid="review-timeline-panel">
            {detail.timeline.map((ev) => (
              <div
                key={ev.event_id}
                className="flex items-start justify-between gap-3 rounded border border-[#E2E8F0] p-3 dark:border-[#334155]"
              >
                <div>
                  <p className="font-bold text-[var(--brand-ink)] dark:text-white">{ev.title}</p>
                  <p className="text-[#475569] dark:text-[#CBD5E1]">{ev.description}</p>
                  {ev.actor_name && (
                    <p className="text-[10px] text-[#6B6257]">Actor: {ev.actor_name}</p>
                  )}
                </div>
                <span className="shrink-0 text-[10px] text-[#6B6257]">
                  {new Date(ev.timestamp).toLocaleString()}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>

      <ConfirmDialog
        open={restoreConfirmVer !== null}
        title="Restore Previous Content Version"
        description={`Restore content to v${restoreConfirmVer}? Existing approval grants on newer versions will be invalidated and require re-approval before publishing.`}
        confirmLabel="Restore Version"
        busy={restoreMutation.isPending}
        onCancel={() => setRestoreConfirmVer(null)}
        onConfirm={() => restoreConfirmVer !== null && restoreMutation.mutate(restoreConfirmVer)}
      />
    </div>
  );
}
