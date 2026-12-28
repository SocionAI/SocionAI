"use client";

import type {
  ApprovalWorkflowResponseDTO,
  Business,
  OrganizationMember,
  Team,
  WorkflowTemplateDTO,
} from "@socion/ts-types";
import { ApiClientError, Button, PulseCard, StatusBadge, apiRequest } from "@socion/ui";
import { CheckCircle2, FilePlus2, LayoutTemplate } from "lucide-react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
import { useCustomerSessionStore } from "@/store/session";

interface StageDraft {
  stage_order: number;
  stage_key: string;
  name: string;
  stage_type: string;
  is_mandatory: boolean;
  approval_rule: string;
  required_approvals_count: number;
  target_type: string;
  target_user_id: string;
  target_role: string;
  target_team_id: string;
  sla_hours: number;
  reminder_hours_before_due: number;
  condition_keywords: string;
}

const DEFAULT_STAGE: StageDraft = {
  stage_order: 1,
  stage_key: "manager_review",
  name: "Marketing Review",
  stage_type: "SEQUENTIAL",
  is_mandatory: true,
  approval_rule: "ANY_ONE",
  required_approvals_count: 1,
  target_type: "BUSINESS_MANAGER",
  target_user_id: "",
  target_role: "ADMIN",
  target_team_id: "",
  sla_hours: 24,
  reminder_hours_before_due: 4,
  condition_keywords: "",
};

export function WorkflowBuilderView() {
  const { user, accessToken, activeOrgId } = useCustomerSessionStore();
  const queryClient = useQueryClient();
  const authOpts = { accessToken, organizationId: activeOrgId };

  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [businessId, setBusinessId] = useState("");
  const [platformsCsv, setPlatformsCsv] = useState("*");
  const [contentTypesCsv, setContentTypesCsv] = useState("*");
  const [isDefault, setIsDefault] = useState(false);
  const [allowBulk, setAllowBulk] = useState(true);
  const [allowSelf, setAllowSelf] = useState(false);
  const [rejectionBehavior, setRejectionBehavior] = useState("STOP_WORKFLOW");
  const [revisionBehavior, setRevisionBehavior] = useState("RESET_ALL_STAGES");
  const [stages, setStages] = useState<StageDraft[]>([{ ...DEFAULT_STAGE }]);
  const [validationMsg, setValidationMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const workflowsQuery = useQuery({
    queryKey: ["approval-workflows", activeOrgId],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () => {
      const res = await apiRequest<ApprovalWorkflowResponseDTO[]>(
        "/api/v1/approvals/workflows",
        authOpts
      );
      return Array.isArray(res.data) ? res.data : [];
    },
  });

  const templatesQuery = useQuery({
    queryKey: ["approval-workflow-templates", activeOrgId],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () => {
      const res = await apiRequest<WorkflowTemplateDTO[]>(
        "/api/v1/approvals/workflows/templates",
        authOpts
      );
      return Array.isArray(res.data) ? res.data : [];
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

  const membersQuery = useQuery({
    queryKey: ["approval-members", activeOrgId],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () => {
      const res = await apiRequest<OrganizationMember[]>(
        `/api/v1/organizations/${activeOrgId}/members`,
        authOpts
      );
      return Array.isArray(res.data) ? res.data : [];
    },
  });

  const teamsQuery = useQuery({
    queryKey: ["approval-teams", activeOrgId],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () => {
      const res = await apiRequest<Team[]>(
        `/api/v1/organizations/${activeOrgId}/teams`,
        authOpts
      );
      return Array.isArray(res.data) ? res.data : [];
    },
  });

  const buildWorkflowPayload = () => ({
    name: name.trim() || "Custom Content Approval Workflow",
    description: description.trim() || null,
    business_id: businessId || null,
    applicable_content_types: contentTypesCsv
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean),
    applicable_platforms: platformsCsv
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean),
    is_active: true,
    is_default: isDefault,
    allow_self_approval: allowSelf,
    allow_bulk_approval: allowBulk,
    rejection_behavior: rejectionBehavior,
    revision_behavior: revisionBehavior,
    stages: stages.map((st, idx) => ({
      stage_order: idx + 1,
      stage_key: st.stage_key.trim() || `stage_${idx + 1}`,
      name: st.name.trim() || `Stage ${idx + 1}`,
      stage_type: st.stage_type,
      is_mandatory: st.stage_type === "OPTIONAL" ? false : st.is_mandatory,
      approval_rule: st.approval_rule,
      required_approvals_count: st.required_approvals_count,
      condition: {
        requires_keywords: st.condition_keywords
          .split(",")
          .map((k) => k.trim())
          .filter(Boolean),
      },
      reviewer_targets: [
        {
          target_type: st.target_type,
          target_id:
            st.target_type === "USER"
              ? st.target_user_id || null
              : st.target_type === "TEAM"
                ? st.target_team_id || null
                : null,
          role: st.target_type === "ROLE" ? st.target_role : null,
          is_optional: st.stage_type === "OPTIONAL" || !st.is_mandatory,
        },
      ],
      sla_hours: st.sla_hours,
      reminder_hours_before_due: st.reminder_hours_before_due,
    })),
  });

  const validateMutation = useMutation({
    mutationFn: async () => {
      const res = await apiRequest<{ is_valid: boolean; errors: string[]; warnings: string[] }>(
        "/api/v1/approvals/workflows/validate",
        {
          ...authOpts,
          method: "POST",
          body: buildWorkflowPayload(),
        }
      );
      return res.data;
    },
    onSuccess: (res) => {
      if (res.is_valid) {
        setErrorMsg(null);
        setValidationMsg(
          `Validation passed.${res.warnings.length ? ` Warnings: ${res.warnings.join(" | ")}` : ""}`
        );
      } else {
        setValidationMsg(null);
        setErrorMsg(`Validation failed: ${res.errors.join(" | ")}`);
      }
    },
    onError: (err) => {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Validation request failed.");
    },
  });

  const createMutation = useMutation({
    mutationFn: async () => {
      return apiRequest<ApprovalWorkflowResponseDTO>("/api/v1/approvals/workflows", {
        ...authOpts,
        method: "POST",
        body: buildWorkflowPayload(),
      });
    },
    onSuccess: async () => {
      setName("");
      setDescription("");
      setErrorMsg(null);
      setValidationMsg("Approval workflow created and activated.");
      await queryClient.invalidateQueries({ queryKey: ["approval-workflows"] });
    },
    onError: (err) => {
      setValidationMsg(null);
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to save workflow.");
    },
  });

  const instantiateTplMutation = useMutation({
    mutationFn: async (templateKey: string) => {
      return apiRequest<ApprovalWorkflowResponseDTO>(
        `/api/v1/approvals/workflows/from-template/${templateKey}`,
        {
          ...authOpts,
          method: "POST",
          body: { business_id: businessId || null, is_active: true },
        }
      );
    },
    onSuccess: async (res) => {
      setErrorMsg(null);
      setValidationMsg(`Created workflow "${res.data.name}" from template.`);
      await queryClient.invalidateQueries({ queryKey: ["approval-workflows"] });
    },
    onError: (err) => {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to instantiate template.");
    },
  });

  const toggleActiveMutation = useMutation({
    mutationFn: async ({ id, isActive }: { id: string; isActive: boolean }) => {
      return apiRequest<ApprovalWorkflowResponseDTO>(`/api/v1/approvals/workflows/${id}`, {
        ...authOpts,
        method: "PATCH",
        body: { is_active: isActive },
      });
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["approval-workflows"] });
    },
  });

  return (
    <div className="space-y-6 text-xs" data-testid="workflow-builder-view">
      {errorMsg && (
        <div className="rounded border border-[var(--brand-primary)]/40 bg-[#FEE2E2] p-3 font-semibold text-[#991B1B]">
          {errorMsg}
        </div>
      )}
      {validationMsg && (
        <div className="rounded border border-[#16A34A]/40 bg-[#DCFCE7] p-3 font-semibold text-[#166534]">
          {validationMsg}
        </div>
      )}

      <PulseCard
        title="Starter Workflow Templates"
        eyebrow="One-Click Enterprise Topologies"
      
        hint={{
          what: "Displays and manages starter workflow templates controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes starter workflow templates governance and day-to-day workflow execution.",
        }}
      >
        <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-4">
          {(templatesQuery.data ?? []).map((tpl) => (
            <div
              key={tpl.template_key}
              className="flex flex-col justify-between rounded-lg border border-[#E5DEC9] bg-[#FDF9F1] p-3 dark:border-[#3E352B] dark:bg-[#14110D]"
            >
              <div>
                <p className="text-[10px] font-extrabold uppercase text-[var(--brand-primary)]">
                  {tpl.category} · {tpl.stages.length} Stage(s)
                </p>
                <h4 className="mt-0.5 font-bold text-[var(--brand-ink)] dark:text-white">{tpl.name}</h4>
                <p className="mt-1 text-[11px] text-[#6B6257]">{tpl.description}</p>
              </div>
              <Button
                loading={instantiateTplMutation.isPending}
                loadingLabel="Loading template"
                data-testid={`instantiate-tpl-${tpl.template_key}`}
                onClick={() => instantiateTplMutation.mutate(tpl.template_key)}
                icon={<LayoutTemplate />}
                size="sm"
                className="mt-3"
              >
                Use Template
              </Button>
            </div>
          ))}
        </div>
      </PulseCard>

      <PulseCard
        title="Custom Multi-Stage Workflow Designer"
        eyebrow="Sequential · Parallel · Conditional · Optional"
      
        hint={{
          what: "Displays and manages custom multi-stage workflow designer controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes custom multi-stage workflow designer governance and day-to-day workflow execution.",
        }}
      >
        <div className="grid gap-3 md:grid-cols-3">
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Workflow name (e.g. Global Brand Compliance)"
            data-testid="wf-name-input"
            className="rounded border border-[#C8BFB0] px-3 py-2 dark:border-[#3E352B] dark:bg-[#14110D]"
          />
          <select
            value={businessId}
            onChange={(e) => setBusinessId(e.target.value)}
            data-testid="wf-business-select"
            className="rounded border border-[#C8BFB0] px-3 py-2 dark:border-[#3E352B] dark:bg-[#14110D]"
          >
            <option value="">All Businesses (Organization Default Scope)</option>
            {(businessesQuery.data ?? []).map((b) => (
              <option key={b.id} value={b.id}>
                {b.name}
              </option>
            ))}
          </select>
          <input
            value={platformsCsv}
            onChange={(e) => setPlatformsCsv(e.target.value)}
            placeholder="Platforms (* or facebook,instagram,linkedin)"
            className="rounded border border-[#C8BFB0] px-3 py-2 dark:border-[#3E352B] dark:bg-[#14110D]"
          />
          <input
            value={contentTypesCsv}
            onChange={(e) => setContentTypesCsv(e.target.value)}
            placeholder="Content Types (* or SOCIAL_POST,BLOG_ARTICLE)"
            className="rounded border border-[#C8BFB0] px-3 py-2 dark:border-[#3E352B] dark:bg-[#14110D]"
          />
          <select
            value={rejectionBehavior}
            onChange={(e) => setRejectionBehavior(e.target.value)}
            className="rounded border border-[#C8BFB0] px-3 py-2 dark:border-[#3E352B] dark:bg-[#14110D]"
          >
            <option value="STOP_WORKFLOW">Rejection: Stop Workflow</option>
            <option value="RETURN_TO_CREATOR">Rejection: Return to Creator</option>
          </select>
          <select
            value={revisionBehavior}
            onChange={(e) => setRevisionBehavior(e.target.value)}
            className="rounded border border-[#C8BFB0] px-3 py-2 dark:border-[#3E352B] dark:bg-[#14110D]"
          >
            <option value="RESET_ALL_STAGES">Revision: Reset All Stages</option>
            <option value="RESET_CURRENT_STAGE">Revision: Resume Current Stage</option>
          </select>
        </div>

        <div className="mt-3 flex flex-wrap gap-4">
          <label className="flex items-center gap-1.5 font-semibold">
            <input
              type="checkbox"
              checked={isDefault}
              onChange={(e) => setIsDefault(e.target.checked)}
            />
            Default Workflow
          </label>
          <label className="flex items-center gap-1.5 font-semibold">
            <input
              type="checkbox"
              checked={allowBulk}
              onChange={(e) => setAllowBulk(e.target.checked)}
            />
            Allow Guarded Bulk Approval
          </label>
          <label className="flex items-center gap-1.5 font-semibold">
            <input
              type="checkbox"
              checked={allowSelf}
              onChange={(e) => setAllowSelf(e.target.checked)}
            />
            Allow Creator Self-Approval
          </label>
        </div>

        <div className="mt-4 space-y-3">
          <div className="flex items-center justify-between">
            <h4 className="font-extrabold uppercase">Approval Stages ({stages.length})</h4>
            <button
              type="button"
              onClick={() =>
                setStages((prev) => [
                  ...prev,
                  {
                    ...DEFAULT_STAGE,
                    stage_order: prev.length + 1,
                    stage_key: `stage_${prev.length + 1}`,
                    name: `Stage ${prev.length + 1}`,
                  },
                ])
              }
              className="rounded border border-[var(--brand-ink)] px-3 py-1 font-bold hover:bg-[#F0FDFA]"
            >
              + Add Stage
            </button>
          </div>

          {stages.map((st, idx) => (
            <div
              key={`${st.stage_key}-${idx}`}
              className="grid gap-2 rounded-lg border border-[#E5DEC9] bg-[#FDF9F1] p-3 dark:border-[#3E352B] dark:bg-[#14110D] md:grid-cols-4"
            >
              <input
                value={st.name}
                onChange={(e) =>
                  setStages((prev) =>
                    prev.map((x, i) => (i === idx ? { ...x, name: e.target.value } : x))
                  )
                }
                placeholder="Stage Name"
                className="rounded border border-[#C8BFB0] px-2 py-1.5 dark:bg-[#1C1712]"
              />
              <select
                value={st.stage_type}
                onChange={(e) =>
                  setStages((prev) =>
                    prev.map((x, i) => (i === idx ? { ...x, stage_type: e.target.value } : x))
                  )
                }
                className="rounded border border-[#C8BFB0] px-2 py-1.5 dark:bg-[#1C1712]"
              >
                <option value="SINGLE">SINGLE</option>
                <option value="SEQUENTIAL">SEQUENTIAL</option>
                <option value="PARALLEL">PARALLEL</option>
                <option value="CONDITIONAL">CONDITIONAL</option>
                <option value="OPTIONAL">OPTIONAL (Non-Blocking)</option>
              </select>
              <select
                value={st.approval_rule}
                onChange={(e) =>
                  setStages((prev) =>
                    prev.map((x, i) => (i === idx ? { ...x, approval_rule: e.target.value } : x))
                  )
                }
                className="rounded border border-[#C8BFB0] px-2 py-1.5 dark:bg-[#1C1712]"
              >
                <option value="ANY_ONE">Any One Reviewer</option>
                <option value="ALL_REVIEWERS">All Reviewers</option>
                <option value="MIN_COUNT">Minimum Count</option>
                <option value="MANDATORY_FINAL">Mandatory Final Approver</option>
              </select>
              <select
                value={st.target_type}
                onChange={(e) =>
                  setStages((prev) =>
                    prev.map((x, i) => (i === idx ? { ...x, target_type: e.target.value } : x))
                  )
                }
                className="rounded border border-[#C8BFB0] px-2 py-1.5 dark:bg-[#1C1712]"
              >
                <option value="BUSINESS_MANAGER">Business Managers</option>
                <option value="BRANCH_MANAGER">Branch Managers</option>
                <option value="ROLE">Organization Role</option>
                <option value="TEAM">Team</option>
                <option value="USER">Specific User</option>
              </select>

              {st.target_type === "USER" && (
                <select
                  value={st.target_user_id}
                  onChange={(e) =>
                    setStages((prev) =>
                      prev.map((x, i) =>
                        i === idx ? { ...x, target_user_id: e.target.value } : x
                      )
                    )
                  }
                  className="rounded border border-[#C8BFB0] px-2 py-1.5 dark:bg-[#1C1712]"
                >
                  <option value="">Select Member...</option>
                  {(membersQuery.data ?? []).map((m) => (
                    <option key={m.user_id} value={m.user_id}>
                      {m.user_full_name || m.user_email} ({m.role})
                    </option>
                  ))}
                </select>
              )}
              {st.target_type === "ROLE" && (
                <select
                  value={st.target_role}
                  onChange={(e) =>
                    setStages((prev) =>
                      prev.map((x, i) => (i === idx ? { ...x, target_role: e.target.value } : x))
                    )
                  }
                  className="rounded border border-[#C8BFB0] px-2 py-1.5 dark:bg-[#1C1712]"
                >
                  <option value="OWNER">OWNER</option>
                  <option value="ADMIN">ADMIN</option>
                  <option value="MARKETING_MANAGER">MARKETING_MANAGER</option>
                  <option value="BUSINESS_OWNER">BUSINESS_OWNER</option>
                </select>
              )}
              {st.target_type === "TEAM" && (
                <select
                  value={st.target_team_id}
                  onChange={(e) =>
                    setStages((prev) =>
                      prev.map((x, i) =>
                        i === idx ? { ...x, target_team_id: e.target.value } : x
                      )
                    )
                  }
                  className="rounded border border-[#C8BFB0] px-2 py-1.5 dark:bg-[#1C1712]"
                >
                  <option value="">Select Team...</option>
                  {(teamsQuery.data ?? []).map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.name}
                    </option>
                  ))}
                </select>
              )}
              {st.stage_type === "CONDITIONAL" && (
                <input
                  value={st.condition_keywords}
                  onChange={(e) =>
                    setStages((prev) =>
                      prev.map((x, i) =>
                        i === idx ? { ...x, condition_keywords: e.target.value } : x
                      )
                    )
                  }
                  placeholder="Condition keywords (comma-sep)"
                  className="rounded border border-[#C8BFB0] px-2 py-1.5 dark:bg-[#1C1712]"
                />
              )}
              {stages.length > 1 && (
                <button
                  type="button"
                  onClick={() => setStages((prev) => prev.filter((_, i) => i !== idx))}
                  className="rounded border border-[var(--brand-primary)] px-2 py-1 font-bold text-[var(--brand-primary)]"
                >
                  Remove Stage
                </button>
              )}
            </div>
          ))}
        </div>

        <div className="mt-4 flex flex-wrap gap-2">
          <Button
            loading={validateMutation.isPending}
            loadingLabel="Validating"
            data-testid="wf-validate-btn"
            onClick={() => validateMutation.mutate()}
            icon={<CheckCircle2 />}
            variant="outline"
          >
            Validate Config
          </Button>
          <Button
            disabled={!name.trim()}
            loading={createMutation.isPending}
            loadingLabel="Saving workflow"
            data-testid="wf-create-btn"
            onClick={() => createMutation.mutate()}
            icon={<FilePlus2 />}
          >
            Save & Activate Workflow
          </Button>
        </div>
      </PulseCard>

      <PulseCard title="Configured Approval Workflows" eyebrow="Active & Versioned Definitions"
        hint={{
          what: "Displays and manages configured approval workflows controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes configured approval workflows governance and day-to-day workflow execution.",
        }}
      >
        <div className="space-y-3">
          {(workflowsQuery.data ?? []).map((wf) => (
            <div
              key={wf.id}
              data-testid={`workflow-row-${wf.id}`}
              className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#E5DEC9] p-3 dark:border-[#3E352B]"
            >
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-bold text-[var(--brand-ink)] dark:text-white">{wf.name}</span>
                  <StatusBadge status={wf.is_active ? "ACTIVE" : "PAUSED"} />
                  {wf.is_default && (
                    <span className="rounded bg-[#F0FDFA] px-2 py-0.5 text-[10px] font-bold">
                      DEFAULT
                    </span>
                  )}
                  <span className="text-[11px] text-[#6B6257]">v{wf.current_version_number}</span>
                </div>
                <p className="mt-1 text-[11px] text-[#6B6257]">
                  Stages: {wf.stages.map((s) => `${s.stage_order}. ${s.name} (${s.stage_type})`).join(" -> ")}
                </p>
              </div>
              <button
                type="button"
                onClick={() =>
                  toggleActiveMutation.mutate({ id: wf.id, isActive: !wf.is_active })
                }
                className="rounded border border-[#C8BFB0] px-3 py-1 font-bold hover:bg-[#F0FDFA]"
              >
                {wf.is_active ? "Pause Workflow" : "Activate"}
              </button>
            </div>
          ))}
        </div>
      </PulseCard>
    </div>
  );
}
