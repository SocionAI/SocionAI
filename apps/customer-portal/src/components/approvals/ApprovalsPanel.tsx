"use client";

import type {
  ApprovalAuditLogDTO,
  ApprovalBulkActionResponseDTO,
  ApprovalInstanceSummaryDTO,
  ApprovalMetricsResponseDTO,
  ApprovalTaskResponseDTO,
  Business,
} from "@socion/ts-types";
import { ApiClientError, Button, PulseCard, StatusBadge, apiRequest } from "@socion/ui";
import { CheckCircle2, XCircle } from "lucide-react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
import { useCustomerSessionStore } from "@/store/session";
import { ContentReviewDrawer } from "./ContentReviewDrawer";
import { DelegationsView } from "./DelegationsView";
import { WorkflowBuilderView } from "./WorkflowBuilderView";

type SectionTab = "tasks" | "submissions" | "workflows" | "delegations" | "audit";

const TASK_CATEGORIES: Array<{ id: string; label: string }> = [
  { id: "pending_my_approval", label: "Pending My Approval" },
  { id: "assigned_to_my_team", label: "Assigned to Team" },
  { id: "awaiting_other_reviewers", label: "Awaiting Others" },
  { id: "overdue", label: "Overdue" },
  { id: "revision_requests", label: "Revision Requests" },
  { id: "completed", label: "Completed" },
  { id: "rejected", label: "Rejected" },
  { id: "delegated", label: "Delegated" },
];

export function ApprovalsPanel({ initialInstanceId }: { initialInstanceId?: string | null }) {
  const { user, accessToken, activeOrgId } = useCustomerSessionStore();
  const queryClient = useQueryClient();
  const authOpts = { accessToken, organizationId: activeOrgId };

  const [sectionTab, setSectionTab] = useState<SectionTab>("tasks");
  const [taskCategory, setTaskCategory] = useState("pending_my_approval");
  const [businessFilter, setBusinessFilter] = useState("");
  const [platformFilter, setPlatformFilter] = useState("");
  const [selectedTaskIds, setSelectedTaskIds] = useState<string[]>([]);
  const [bulkComment, setBulkComment] = useState("");
  const [bulkResult, setBulkResult] = useState<ApprovalBulkActionResponseDTO | null>(null);
  const [activeInstanceId, setActiveInstanceId] = useState<string | null>(
    initialInstanceId ?? null
  );
  const [bannerError, setBannerError] = useState<string | null>(null);

  const metricsQuery = useQuery({
    queryKey: ["approval-metrics", activeOrgId, businessFilter],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () => {
      const qs = businessFilter ? `?business_id=${encodeURIComponent(businessFilter)}` : "";
      const res = await apiRequest<ApprovalMetricsResponseDTO>(
        `/api/v1/approvals/metrics${qs}`,
        authOpts
      );
      return res.data;
    },
  });

  const businessesQuery = useQuery({
    queryKey: ["approval-businesses", activeOrgId],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () => {
      const res = await apiRequest<Business[]>("/api/v1/businesses", authOpts);
      return Array.isArray(res.data) ? res.data : [];
    },
  });

  const tasksQuery = useQuery({
    queryKey: ["approval-tasks", activeOrgId, taskCategory, businessFilter, platformFilter],
    enabled: Boolean(user && activeOrgId && sectionTab === "tasks"),
    queryFn: async () => {
      const qs = new URLSearchParams({ category: taskCategory });
      if (businessFilter) qs.set("business_id", businessFilter);
      if (platformFilter) qs.set("platform", platformFilter);
      const res = await apiRequest<ApprovalTaskResponseDTO[]>(
        `/api/v1/approvals/tasks?${qs.toString()}`,
        authOpts
      );
      return Array.isArray(res.data) ? res.data : [];
    },
  });

  const instancesQuery = useQuery({
    queryKey: ["approval-instances", activeOrgId, businessFilter],
    enabled: Boolean(user && activeOrgId && sectionTab === "submissions"),
    queryFn: async () => {
      const qs = businessFilter ? `?business_id=${encodeURIComponent(businessFilter)}` : "";
      const res = await apiRequest<ApprovalInstanceSummaryDTO[]>(
        `/api/v1/approvals/instances${qs}`,
        authOpts
      );
      return Array.isArray(res.data) ? res.data : [];
    },
  });

  const auditQuery = useQuery({
    queryKey: ["approval-audit-logs", activeOrgId, businessFilter],
    enabled: Boolean(user && activeOrgId && sectionTab === "audit"),
    queryFn: async () => {
      const qs = businessFilter ? `?business_id=${encodeURIComponent(businessFilter)}` : "";
      const res = await apiRequest<ApprovalAuditLogDTO[]>(
        `/api/v1/approvals/audit-logs${qs}`,
        authOpts
      );
      return Array.isArray(res.data) ? res.data : [];
    },
  });

  const bulkMutation = useMutation({
    mutationFn: async (action: "APPROVE" | "REJECT") => {
      const res = await apiRequest<ApprovalBulkActionResponseDTO>(
        "/api/v1/approvals/tasks/bulk",
        {
          ...authOpts,
          method: "POST",
          body: {
            task_ids: selectedTaskIds,
            action,
            comment: bulkComment.trim() || null,
          },
        }
      );
      return res.data;
    },
    onSuccess: async (res) => {
      setBannerError(null);
      setBulkResult(res);
      setSelectedTaskIds([]);
      setBulkComment("");
      await queryClient.invalidateQueries({ queryKey: ["approval-tasks"] });
      await queryClient.invalidateQueries({ queryKey: ["approval-instances"] });
      await queryClient.invalidateQueries({ queryKey: ["approval-metrics"] });
    },
    onError: (err) => {
      setBannerError(err instanceof ApiClientError ? err.message : "Bulk operation failed.");
    },
  });

  const m = metricsQuery.data;
  const tasks = tasksQuery.data ?? [];

  return (
    <div className="space-y-6" data-testid="approvals-panel">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-[11px] font-bold uppercase tracking-wider text-[var(--brand-primary)]">
            Enterprise Governance & Team Collaboration
          </p>
          <h2 className="text-2xl font-extrabold text-[var(--brand-ink)] dark:text-white">
            Content Approval Workflows
          </h2>
        </div>
        <div className="flex flex-wrap gap-2 text-xs">
          <select
            aria-label="Filter by Business"
            value={businessFilter}
            onChange={(e) => setBusinessFilter(e.target.value)}
            className="rounded border border-[#CBD5E1] bg-white px-3 py-1.5 font-semibold dark:border-[#334155] dark:bg-[#111827]"
          >
            <option value="">All Businesses</option>
            {(businessesQuery.data ?? []).map((b) => (
              <option key={b.id} value={b.id}>
                {b.name}
              </option>
            ))}
          </select>
          <select
            aria-label="Filter by Platform"
            value={platformFilter}
            onChange={(e) => setPlatformFilter(e.target.value)}
            className="rounded border border-[#CBD5E1] bg-white px-3 py-1.5 font-semibold dark:border-[#334155] dark:bg-[#111827]"
          >
            <option value="">All Platforms</option>
            <option value="facebook">Facebook</option>
            <option value="instagram">Instagram</option>
            <option value="linkedin">LinkedIn</option>
            <option value="x">X</option>
            <option value="youtube">YouTube</option>
            <option value="pinterest">Pinterest</option>
          </select>
        </div>
      </div>

      {/* Metrics Summary */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <PulseCard title="Pending Queue"
        hint={{
          what: "Displays and manages pending queue controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes pending queue governance and day-to-day workflow execution.",
        }}
      >
          <div className="text-2xl font-extrabold">{m?.pending_count ?? 0}</div>
        </PulseCard>
        <PulseCard title="Overdue Tasks"
        hint={{
          what: "Displays and manages overdue tasks controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes overdue tasks governance and day-to-day workflow execution.",
        }}
      >
          <div className="text-2xl font-extrabold text-[var(--brand-primary)]">
            {m?.overdue_tasks_count ?? 0}
          </div>
        </PulseCard>
        <PulseCard title="Revision Requests"
        hint={{
          what: "Displays and manages revision requests controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes revision requests governance and day-to-day workflow execution.",
        }}
      >
          <div className="text-2xl font-extrabold text-[#D97706]">
            {m?.revision_requested_count ?? 0}
          </div>
        </PulseCard>
        <PulseCard title="Approved"
        hint={{
          what: "Displays and manages approved controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes approved governance and day-to-day workflow execution.",
        }}
      >
          <div className="text-2xl font-extrabold text-[#16A34A]">{m?.approved_count ?? 0}</div>
        </PulseCard>
        <PulseCard title="Avg Turnaround"
        hint={{
          what: "Displays and manages avg turnaround controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes avg turnaround governance and day-to-day workflow execution.",
        }}
      >
          <div className="text-2xl font-extrabold">{m?.average_turnaround_hours ?? 0}h</div>
        </PulseCard>
      </div>

      <div className="flex flex-wrap gap-2 border-b border-[#E2E8F0] pb-2 dark:border-[#334155]">
        {(
          [
            ["tasks", "Approval Tasks Inbox"],
            ["submissions", "All Submissions"],
            ["workflows", "Workflows & Templates"],
            ["delegations", "Delegations"],
            ["audit", "Metrics & Audit Logs"],
          ] as Array<[SectionTab, string]>
        ).map(([key, label]) => (
          <button
            key={key}
            type="button"
            data-testid={`approvals-subtab-${key}`}
            onClick={() => setSectionTab(key)}
            className={`rounded px-3.5 py-2 text-xs font-bold uppercase tracking-wider ${
              sectionTab === key
                ? "bg-[var(--brand-primary)] text-white"
                : "bg-[#F0FDFA] text-[var(--brand-ink)] dark:bg-[#1E293B] dark:text-white"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {bannerError && (
        <div className="rounded border border-[var(--brand-primary)]/40 bg-[#FEE2E2] p-3 text-xs font-semibold text-[#991B1B]">
          {bannerError}
        </div>
      )}

      {bulkResult && (
        <div
          data-testid="bulk-action-result-banner"
          className="space-y-1 rounded border border-[#CBD5E1] bg-[#F8FAFC] p-3 text-xs dark:border-[#334155] dark:bg-[#111827]"
        >
          <p className="font-bold">
            Bulk Action Summary: {bulkResult.succeeded_count} succeeded, {bulkResult.failed_count}{" "}
            failed out of {bulkResult.total_requested}.
          </p>
          {bulkResult.results
            .filter((r) => !r.success)
            .map((r) => (
              <p key={r.task_id} className="text-[var(--brand-primary)]">
                Task {r.task_id.slice(0, 8)}: [{r.error_code}] {r.error_message}
              </p>
            ))}
        </div>
      )}

      {sectionTab === "tasks" && (
        <div className="space-y-4">
          <div className="flex flex-wrap gap-1.5">
            {TASK_CATEGORIES.map((cat) => (
              <button
                key={cat.id}
                type="button"
                data-testid={`task-category-${cat.id}`}
                onClick={() => {
                  setTaskCategory(cat.id);
                  setSelectedTaskIds([]);
                }}
                className={`rounded border px-2.5 py-1 text-xs font-bold ${
                  taskCategory === cat.id
                    ? "border-[var(--brand-ink)] bg-[var(--brand-ink)] text-white"
                    : "border-[#CBD5E1] bg-white text-[var(--brand-ink)] dark:border-[#334155] dark:bg-[#111827] dark:text-white"
                }`}
              >
                {cat.label}
              </button>
            ))}
          </div>

          {selectedTaskIds.length > 0 && (
            <div className="flex flex-wrap items-center gap-2 rounded-lg border border-[#E2E8F0] bg-[#F0FDFA]/60 p-3 text-xs dark:border-[#334155] dark:bg-[#1E293B]">
              <span className="font-bold">{selectedTaskIds.length} selected</span>
              <input
                value={bulkComment}
                onChange={(e) => setBulkComment(e.target.value)}
                placeholder="Bulk rationale (required for Reject)..."
                className="flex-1 rounded border border-[#CBD5E1] bg-white px-2.5 py-1 dark:bg-[#0F172A]"
              />
              <Button
                loading={bulkMutation.isPending}
                loadingLabel="Approving"
                data-testid="bulk-approve-btn"
                onClick={() => bulkMutation.mutate("APPROVE")}
                icon={<CheckCircle2 />}
                size="sm"
                variant="custom"
                className="bg-[#16A34A] text-white"
              >
                Bulk Approve
              </Button>
              <Button
                disabled={!bulkComment.trim()}
                loading={bulkMutation.isPending}
                loadingLabel="Rejecting"
                data-testid="bulk-reject-btn"
                onClick={() => bulkMutation.mutate("REJECT")}
                icon={<XCircle />}
                size="sm"
              >
                Bulk Reject
              </Button>
            </div>
          )}

          <PulseCard title="Approval Responsibilities" eyebrow={`View: ${taskCategory}`}
        hint={{
          what: "Displays and manages approval responsibilities controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes approval responsibilities governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
            {tasks.length === 0 ? (
              <p className="text-xs text-[#6B6257]">No approval tasks match this category.</p>
            ) : (
              <div className="space-y-2">
                {tasks.map((t) => {
                  const checked = selectedTaskIds.includes(t.id);
                  return (
                    <div
                      key={t.id}
                      data-testid={`approval-task-row-${t.id}`}
                      className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#E2E8F0] p-3 text-xs dark:border-[#334155]"
                    >
                      <div className="flex items-start gap-3">
                        <input
                          type="checkbox"
                          checked={checked}
                          aria-label={`Select task ${t.content_title}`}
                          onChange={(e) =>
                            setSelectedTaskIds((prev) =>
                              e.target.checked
                                ? [...prev, t.id]
                                : prev.filter((id) => id !== t.id)
                            )
                          }
                          className="mt-1"
                        />
                        <div>
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="font-bold text-[var(--brand-ink)] dark:text-white">
                              {t.content_title}
                            </span>
                            <StatusBadge status={t.is_overdue ? "OVERDUE" : t.approval_status} />
                            <span className="rounded bg-[#F0FDFA] px-1.5 py-0.5 text-[10px] font-bold">
                              Stage {t.stage_order}: {t.stage_name}
                            </span>
                          </div>
                          <p className="mt-1 text-[11px] text-[#6B6257]">
                            {t.business_name || "Business"}
                            {t.location_name ? ` · ${t.location_name}` : ""} ·{" "}
                            {t.target_platforms.join(", ") || t.content_type} · Creator:{" "}
                            {t.creator_name || "Member"}
                            {t.due_at ? ` · Due: ${new Date(t.due_at).toLocaleString()}` : ""}
                          </p>
                          {t.latest_comment && (
                            <p className="mt-1 text-[11px] italic text-[#475569] dark:text-[#CBD5E1]">
                              Latest comment: {t.latest_comment}
                            </p>
                          )}
                        </div>
                      </div>
                      <button
                        type="button"
                        data-testid={`open-review-btn-${t.instance_id}`}
                        onClick={() => setActiveInstanceId(t.instance_id)}
                        className="rounded bg-[var(--brand-ink)] px-3 py-1.5 font-bold text-white hover:bg-[var(--brand-primary)]"
                      >
                        Review Content
                      </button>
                    </div>
                  );
                })}
              </div>
            )}
          </PulseCard>
        </div>
      )}

      {sectionTab === "submissions" && (
        <PulseCard title="Submitted Content Instances"
        hint={{
          what: "Displays and manages submitted content instances controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes submitted content instances governance and day-to-day workflow execution.",
        }}
      >
          <div className="space-y-2 text-xs">
            {(instancesQuery.data ?? []).map((inst) => (
              <div
                key={inst.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded border border-[#E2E8F0] p-3 dark:border-[#334155]"
              >
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-bold">
                      {String((inst.content_snapshot_json ?? {}).title ?? inst.target_type)}
                    </span>
                    <StatusBadge status={inst.is_overdue ? "OVERDUE" : inst.status} />
                    <span className="text-[10px] text-[#6B6257]">
                      v{inst.submitted_version_number}
                    </span>
                  </div>
                  <p className="mt-1 text-[11px] text-[#6B6257]">
                    Workflow: {inst.workflow_name} · Stage {inst.current_stage_order}/
                    {inst.total_stages} · Submitted{" "}
                    {new Date(inst.submitted_at).toLocaleString()}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => setActiveInstanceId(inst.id)}
                  className="rounded bg-[var(--brand-ink)] px-3 py-1.5 font-bold text-white hover:bg-[var(--brand-primary)]"
                >
                  Open Review
                </button>
              </div>
            ))}
          </div>
        </PulseCard>
      )}

      {sectionTab === "workflows" && <WorkflowBuilderView />}
      {sectionTab === "delegations" && <DelegationsView />}

      {sectionTab === "audit" && (
        <PulseCard title="Immutable Approval Audit Trail & Bottlenecks"
        hint={{
          what: "Displays and manages immutable approval audit trail & bottlenecks controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes immutable approval audit trail & bottlenecks governance and day-to-day workflow execution.",
        }}
      >
          <div className="mb-4 grid gap-3 sm:grid-cols-3 text-xs">
            <div className="rounded border border-[#E2E8F0] p-3 dark:border-[#334155]">
              <p className="font-bold text-[#6B6257]">Approval Rate</p>
              <p className="text-xl font-extrabold text-[#16A34A]">
                {m?.approval_rate_percent ?? 0}%
              </p>
            </div>
            <div className="rounded border border-[#E2E8F0] p-3 dark:border-[#334155]">
              <p className="font-bold text-[#6B6257]">Rejection Rate</p>
              <p className="text-xl font-extrabold text-[var(--brand-primary)]">
                {m?.rejection_rate_percent ?? 0}%
              </p>
            </div>
            <div className="rounded border border-[#E2E8F0] p-3 dark:border-[#334155]">
              <p className="font-bold text-[#6B6257]">Revision Request Rate</p>
              <p className="text-xl font-extrabold text-[#D97706]">
                {m?.revision_rate_percent ?? 0}%
              </p>
            </div>
          </div>
          <div className="max-h-96 space-y-2 overflow-y-auto text-xs">
            {(auditQuery.data ?? []).map((row) => (
              <div
                key={row.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded border border-[#E2E8F0] p-2.5 dark:border-[#334155]"
              >
                <div>
                  <span className="font-bold text-[var(--brand-ink)] dark:text-white">{row.action}</span>{" "}
                  <span className="text-[#6B6257]">
                    ({row.resource_type}) · {JSON.stringify(row.details_json)}
                  </span>
                </div>
                <span className="text-[10px] text-[#6B6257]">
                  {new Date(row.created_at).toLocaleString()}
                </span>
              </div>
            ))}
          </div>
        </PulseCard>
      )}

      <ContentReviewDrawer
        instanceId={activeInstanceId}
        onClose={() => setActiveInstanceId(null)}
      />
    </div>
  );
}
