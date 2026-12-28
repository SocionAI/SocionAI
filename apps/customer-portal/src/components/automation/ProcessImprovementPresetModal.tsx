"use client";

import type {
  AutomationWorkflowDTO,
  Business,
  SopBaserowConnectionDTO,
  SopImprovementSuggestionDTO,
  SopProcedureDTO,
  SopTaskFeedbackDTO,
} from "@socion/ts-types";
import { apiRequest, EmptyState } from "@socion/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useEffect, useState } from "react";
import { useCustomerSessionStore } from "@/store/session";
import { automationErrorMessage } from "./automationGraph";
import { automationStyles as styles } from "./automationStyles";

interface ProcessImprovementPresetModalProps {
  open: boolean;
  onClose: () => void;
  onCreated: (workflow: AutomationWorkflowDTO) => void;
}

type ModalTab = "preset" | "sops" | "review" | "baserow";

export function ProcessImprovementPresetModal({
  open,
  onClose,
  onCreated,
}: ProcessImprovementPresetModalProps): React.ReactElement | null {
  const { user, accessToken, activeOrgId } = useCustomerSessionStore();
  const queryClient = useQueryClient();

  const [tab, setTab] = useState<ModalTab>("preset");
  const [businessId, setBusinessId] = useState("");
  const [name, setName] = useState("SOP Process Improvement (AI + Baserow)");
  const [cadence, setCadence] = useState<"once" | "daily" | "weekly">("weekly");
  const [includeBaserow, setIncludeBaserow] = useState(true);
  const [activateImmediately, setActivateImmediately] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // SOP & Feedback creation state
  const [procName, setProcName] = useState("");
  const [procCategory, setProcCategory] = useState("Operations");
  const [stepTitle, setStepTitle] = useState("");
  const [stepDesc, setStepDesc] = useState("");
  const [feedbackProcId, setFeedbackProcId] = useState("");
  const [feedbackText, setFeedbackText] = useState("");

  // Baserow state
  const [baserowUrl, setBaserowUrl] = useState("https://api.baserow.io");
  const [baserowToken, setBaserowToken] = useState("");
  const [tasksTableId, setTasksTableId] = useState("");
  const [suggestionsTableId, setSuggestionsTableId] = useState("");

  const businessesQuery = useQuery({
    queryKey: ["customer-businesses", activeOrgId, user?.id],
    enabled: open && Boolean(user && activeOrgId),
    queryFn: async () =>
      (await apiRequest<Business[]>("/api/v1/businesses", { accessToken })).data,
  });
  const businesses = businessesQuery.data ?? [];

  useEffect(() => {
    if (!businessId && businesses[0]) {
      setBusinessId(businesses[0].id);
    }
  }, [businesses, businessId]);

  const proceduresQuery = useQuery({
    queryKey: ["sop-procedures", activeOrgId, businessId],
    enabled: open && Boolean(businessId),
    queryFn: async () =>
      (
        await apiRequest<SopProcedureDTO[]>(
          `/api/v1/automations/sop/procedures?business_id=${businessId}`,
          { accessToken, organizationId: activeOrgId },
        )
      ).data,
  });

  const feedbackQuery = useQuery({
    queryKey: ["sop-feedback", activeOrgId, businessId],
    enabled: open && Boolean(businessId),
    queryFn: async () =>
      (
        await apiRequest<SopTaskFeedbackDTO[]>(
          `/api/v1/automations/sop/feedback?business_id=${businessId}`,
          { accessToken, organizationId: activeOrgId },
        )
      ).data,
  });

  const suggestionsQuery = useQuery({
    queryKey: ["sop-suggestions", activeOrgId, businessId],
    enabled: open && Boolean(businessId),
    queryFn: async () =>
      (
        await apiRequest<SopImprovementSuggestionDTO[]>(
          `/api/v1/automations/sop/suggestions?business_id=${businessId}`,
          { accessToken, organizationId: activeOrgId },
        )
      ).data,
  });

  const baserowQuery = useQuery({
    queryKey: ["sop-baserow", activeOrgId, businessId],
    enabled: open && Boolean(businessId),
    queryFn: async () =>
      (
        await apiRequest<SopBaserowConnectionDTO | null>(
          `/api/v1/automations/sop/baserow?business_id=${businessId}`,
          { accessToken, organizationId: activeOrgId },
        )
      ).data,
  });

  useEffect(() => {
    const procs = proceduresQuery.data ?? [];
    if (!feedbackProcId && procs[0]) {
      setFeedbackProcId(procs[0].id);
    }
  }, [proceduresQuery.data, feedbackProcId]);

  if (!open) return null;

  const handleCreatePreset = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    if (!businessId) return;
    setSubmitting(true);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const res = await apiRequest<AutomationWorkflowDTO>(
        "/api/v1/automations/presets/process-improvement",
        {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          headers: { "Idempotency-Key": crypto.randomUUID() },
          body: {
            business_id: businessId,
            name: name.trim() || "SOP Process Improvement (AI + Baserow)",
            provider_key: "openai",
            model_key: "gpt-4o",
            include_baserow: includeBaserow,
            cadence,
            timezone: Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC",
            hour: 9,
            minute: 0,
            days_of_week: [0],
            activate_immediately: activateImmediately,
          },
        },
      );
      onCreated(res.data);
      onClose();
    } catch (err) {
      setErrorMsg(automationErrorMessage(err, "Unable to create Process Improvement workflow."));
    } finally {
      setSubmitting(false);
    }
  };

  const handleCreateProcedure = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    if (!businessId || !procName.trim()) return;
    setSubmitting(true);
    setErrorMsg(null);
    try {
      await apiRequest<SopProcedureDTO>("/api/v1/automations/sop/procedures", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          business_id: businessId,
          name: procName.trim(),
          category: procCategory.trim() || "Operations",
          steps: stepTitle.trim()
            ? [{ step_order: 1, title: stepTitle.trim(), description: stepDesc.trim() }]
            : [],
        },
      });
      setProcName("");
      setStepTitle("");
      setStepDesc("");
      setStatusMsg("SOP procedure created.");
      await queryClient.invalidateQueries({ queryKey: ["sop-procedures", activeOrgId, businessId] });
    } catch (err) {
      setErrorMsg(automationErrorMessage(err, "Unable to create SOP procedure."));
    } finally {
      setSubmitting(false);
    }
  };

  const handleSubmitFeedback = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    if (!businessId || !feedbackProcId || !feedbackText.trim()) return;
    setSubmitting(true);
    setErrorMsg(null);
    try {
      await apiRequest<SopTaskFeedbackDTO>("/api/v1/automations/sop/feedback", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          business_id: businessId,
          procedure_id: feedbackProcId,
          feedback_text: feedbackText.trim(),
        },
      });
      setFeedbackText("");
      setStatusMsg("Employee feedback logged for AI review.");
      await queryClient.invalidateQueries({ queryKey: ["sop-feedback", activeOrgId, businessId] });
    } catch (err) {
      setErrorMsg(automationErrorMessage(err, "Unable to submit employee feedback."));
    } finally {
      setSubmitting(false);
    }
  };

  const handleReviewSuggestion = async (
    suggestionId: string,
    decision: "APPROVED" | "REJECTED",
  ): Promise<void> => {
    setSubmitting(true);
    setErrorMsg(null);
    try {
      await apiRequest<SopImprovementSuggestionDTO>(
        `/api/v1/automations/sop/suggestions/${suggestionId}/review`,
        {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          body: { decision, apply_immediately: decision === "APPROVED" },
        },
      );
      setStatusMsg(
        decision === "APPROVED"
          ? "Suggestion approved and applied to SOP."
          : "Suggestion rejected.",
      );
      await queryClient.invalidateQueries({ queryKey: ["sop-suggestions", activeOrgId, businessId] });
      await queryClient.invalidateQueries({ queryKey: ["sop-procedures", activeOrgId, businessId] });
      await queryClient.invalidateQueries({ queryKey: ["sop-feedback", activeOrgId, businessId] });
    } catch (err) {
      setErrorMsg(automationErrorMessage(err, "Unable to review SOP suggestion."));
    } finally {
      setSubmitting(false);
    }
  };

  const handleSaveBaserow = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    if (!businessId || !baserowToken.trim()) return;
    setSubmitting(true);
    setErrorMsg(null);
    try {
      await apiRequest<SopBaserowConnectionDTO>("/api/v1/automations/sop/baserow", {
        method: "PUT",
        accessToken,
        organizationId: activeOrgId,
        body: {
          business_id: businessId,
          base_url: baserowUrl.trim() || "https://api.baserow.io",
          api_token: baserowToken.trim(),
          tasks_table_id: tasksTableId.trim() || null,
          suggestions_table_id: suggestionsTableId.trim() || null,
          is_enabled: true,
        },
      });
      setBaserowToken("");
      setStatusMsg("Baserow connection encrypted and saved.");
      await queryClient.invalidateQueries({ queryKey: ["sop-baserow", activeOrgId, businessId] });
    } catch (err) {
      setErrorMsg(automationErrorMessage(err, "Unable to save Baserow connection."));
    } finally {
      setSubmitting(false);
    }
  };

  const procedures = proceduresQuery.data ?? [];
  const feedbackList = feedbackQuery.data ?? [];
  const suggestions = suggestionsQuery.data ?? [];

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="sop-preset-title"
    >
      <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-lg border border-border bg-card p-6 shadow-xl">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <h2 id="sop-preset-title" className="text-lg font-semibold">
              Process Improvement (AI + Baserow)
            </h2>
            <p className={styles.muted}>
              n8n-8677 compatible: collect employee feedback, generate AI SOP updates, and approve
              changes before applying.
            </p>
          </div>
          <button type="button" className={styles.button} onClick={onClose}>
            Close
          </button>
        </div>

        <div className="mt-4 flex flex-wrap gap-2 border-b border-border pb-3">
          {(
            [
              ["preset", "Workflow Preset"],
              ["sops", `SOPs & Feedback (${feedbackList.filter((f) => !f.processed).length})`],
              ["review", `AI Suggestions (${suggestions.filter((s) => s.status === "PENDING").length})`],
              ["baserow", "Baserow Sync"],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              type="button"
              className={tab === key ? styles.primary : styles.button}
              onClick={() => setTab(key)}
            >
              {label}
            </button>
          ))}
        </div>

        {errorMsg && (
          <p role="alert" className="mt-3 rounded border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-700">
            {errorMsg}
          </p>
        )}
        {statusMsg && (
          <p role="status" className="mt-3 rounded border border-emerald-300 bg-emerald-50 px-3 py-2 text-sm text-emerald-700">
            {statusMsg}
          </p>
        )}

        <div className="mt-4">
          <label className="block text-sm font-medium">
            Business
            <select
              className={`${styles.input} mt-1`}
              value={businessId}
              onChange={(e) => setBusinessId(e.target.value)}
            >
              {businesses.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name}
                </option>
              ))}
            </select>
          </label>
        </div>

        {tab === "preset" && (
          <form onSubmit={handleCreatePreset} className="mt-4 space-y-4">
            <label className="block text-sm font-medium">
              Workflow Name
              <input
                type="text"
                className={`${styles.input} mt-1`}
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
              />
            </label>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="block text-sm font-medium">
                Schedule Cadence
                <select
                  className={`${styles.input} mt-1`}
                  value={cadence}
                  onChange={(e) => setCadence(e.target.value as "once" | "daily" | "weekly")}
                >
                  <option value="weekly">Weekly (Monday 09:00)</option>
                  <option value="daily">Daily</option>
                  <option value="once">Manual / On-Demand</option>
                </select>
              </label>
              <div className="flex flex-col justify-end gap-2 pb-1">
                <label className="flex items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    checked={includeBaserow}
                    onChange={(e) => setIncludeBaserow(e.target.checked)}
                  />
                  Sync Baserow when connected
                </label>
                <label className="flex items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    checked={activateImmediately}
                    onChange={(e) => setActivateImmediately(e.target.checked)}
                  />
                  Activate workflow immediately
                </label>
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="submit" className={styles.primary} disabled={submitting || !businessId}>
                {submitting ? "Creating..." : "Create Process Improvement Workflow"}
              </button>
            </div>
          </form>
        )}

        {tab === "sops" && (
          <div className="mt-4 space-y-5">
            <form onSubmit={handleCreateProcedure} className="space-y-3 rounded border border-border p-3">
              <h3 className="text-sm font-semibold">Add SOP Procedure & Initial Step</h3>
              <div className="grid gap-2 sm:grid-cols-2">
                <input
                  type="text"
                  placeholder="SOP name (e.g. Client Onboarding)"
                  className={styles.input}
                  value={procName}
                  onChange={(e) => setProcName(e.target.value)}
                  required
                />
                <input
                  type="text"
                  placeholder="Category (e.g. Operations)"
                  className={styles.input}
                  value={procCategory}
                  onChange={(e) => setProcCategory(e.target.value)}
                />
              </div>
              <div className="grid gap-2 sm:grid-cols-2">
                <input
                  type="text"
                  placeholder="Step 1 title (optional)"
                  className={styles.input}
                  value={stepTitle}
                  onChange={(e) => setStepTitle(e.target.value)}
                />
                <input
                  type="text"
                  placeholder="Step 1 description"
                  className={styles.input}
                  value={stepDesc}
                  onChange={(e) => setStepDesc(e.target.value)}
                />
              </div>
              <button type="submit" className={styles.button} disabled={submitting}>
                Save SOP Procedure
              </button>
            </form>

            <form onSubmit={handleSubmitFeedback} className="space-y-3 rounded border border-border p-3">
              <h3 className="text-sm font-semibold">Submit Employee Task Feedback</h3>
              <select
                className={styles.input}
                value={feedbackProcId}
                onChange={(e) => setFeedbackProcId(e.target.value)}
                required
              >
                <option value="">Select SOP Procedure...</option>
                {procedures.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} ({p.steps.length} steps)
                  </option>
                ))}
              </select>
              <textarea
                rows={3}
                placeholder="Describe friction, bottleneck, or improvement idea..."
                className={styles.input}
                value={feedbackText}
                onChange={(e) => setFeedbackText(e.target.value)}
                required
              />
              <button type="submit" className={styles.primary} disabled={submitting || !feedbackProcId}>
                Submit Feedback
              </button>
            </form>
          </div>
        )}

        {tab === "review" && (
          <div className="mt-4 space-y-3">
            {suggestions.length === 0 ? (
              <EmptyState
                title="No AI suggestions yet"
                description="Run the Process Improvement workflow after submitting employee feedback to generate SOP proposals."
              />
            ) : (
              suggestions.map((s) => (
                <div key={s.id} className="rounded border border-border p-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-xs font-semibold uppercase tracking-wide">
                      {s.action_type} · {s.status}
                    </span>
                    {s.status === "PENDING" && (
                      <div className="flex gap-2">
                        <button
                          type="button"
                          className={styles.primary}
                          disabled={submitting}
                          onClick={() => void handleReviewSuggestion(s.id, "APPROVED")}
                        >
                          Approve & Apply
                        </button>
                        <button
                          type="button"
                          className={styles.button}
                          disabled={submitting}
                          onClick={() => void handleReviewSuggestion(s.id, "REJECTED")}
                        >
                          Reject
                        </button>
                      </div>
                    )}
                  </div>
                  <p className="mt-1 font-medium">{s.proposed_title}</p>
                  <p className="mt-1 text-sm">{s.proposed_description}</p>
                  {s.rationale && <p className={`${styles.muted} mt-1`}>Rationale: {s.rationale}</p>}
                </div>
              ))
            )}
          </div>
        )}

        {tab === "baserow" && (
          <form onSubmit={handleSaveBaserow} className="mt-4 space-y-3">
            {baserowQuery.data && (
              <p className={styles.muted}>
                Connected: {baserowQuery.data.base_url} (Token {baserowQuery.data.api_token_hint})
              </p>
            )}
            <label className="block text-sm font-medium">
              Baserow API Base URL
              <input
                type="url"
                className={`${styles.input} mt-1`}
                value={baserowUrl}
                onChange={(e) => setBaserowUrl(e.target.value)}
                required
              />
            </label>
            <label className="block text-sm font-medium">
              Baserow Database Token (encrypted with AES-256-GCM)
              <input
                type="password"
                className={`${styles.input} mt-1`}
                value={baserowToken}
                onChange={(e) => setBaserowToken(e.target.value)}
                placeholder="Enter Baserow API token"
                required
              />
            </label>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="block text-sm font-medium">
                Tasks / Feedback Table ID
                <input
                  type="text"
                  className={`${styles.input} mt-1`}
                  value={tasksTableId}
                  onChange={(e) => setTasksTableId(e.target.value)}
                  placeholder="e.g. 123456"
                />
              </label>
              <label className="block text-sm font-medium">
                Improvement Suggestions Table ID
                <input
                  type="text"
                  className={`${styles.input} mt-1`}
                  value={suggestionsTableId}
                  onChange={(e) => setSuggestionsTableId(e.target.value)}
                  placeholder="e.g. 123457"
                />
              </label>
            </div>
            <div className="flex justify-end">
              <button type="submit" className={styles.primary} disabled={submitting}>
                Save Baserow Connection
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
