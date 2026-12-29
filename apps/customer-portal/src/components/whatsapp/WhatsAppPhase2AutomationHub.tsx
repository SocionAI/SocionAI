"use client";

import type {
  WhatsAppContact,
  WhatsAppDripExecuteSummary,
  WhatsAppDripSequence,
  WhatsAppLeadRadarResponse,
  WhatsAppPhoneAiConfig,
  WhatsAppPhoneAiTestResponse,
  WhatsAppPhoneNumber,
  WhatsAppTemplate,
} from "@socion/ts-types";
import { ApiClientError, PulseCard, StatusBadge, apiRequest } from "@socion/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useMemo, useState } from "react";

interface WhatsAppPhase2AutomationHubProps {
  accessToken: string | null;
  activeOrgId: string | null;
  phones: WhatsAppPhoneNumber[];
  templates: WhatsAppTemplate[];
  contacts: WhatsAppContact[];
  onFeedback: (msg: string | null) => void;
  onError: (msg: string | null) => void;
}

interface KnowledgeBaseRow {
  id: string;
  name: string;
}

export function WhatsAppPhase2AutomationHub({
  accessToken,
  activeOrgId,
  phones,
  templates,
  contacts,
  onFeedback,
  onError,
}: WhatsAppPhase2AutomationHubProps): React.ReactElement {
  const queryClient = useQueryClient();
  const [activeTab, setActiveTab] = useState<"ai" | "drip" | "radar">("ai");

  const approvedTemplates = useMemo(
    () => templates.filter((t) => t.status === "APPROVED"),
    [templates]
  );

  // ── 24/7 RAG AI Agent state ───────────────────────────────────────────────
  const [aiPhoneId, setAiPhoneId] = useState("");
  const effectivePhoneId = aiPhoneId || phones[0]?.id || "";
  const [aiEnabled, setAiEnabled] = useState(false);
  const [aiMode, setAiMode] = useState<"DRAFT_ONLY" | "AUTONOMOUS">("DRAFT_ONLY");
  const [aiKbId, setAiKbId] = useState("");
  const [aiThreshold, setAiThreshold] = useState(0.7);
  const [aiKeywords, setAiKeywords] = useState("agent, human, support, manager");
  const [aiTestMsg, setAiTestMsg] = useState("What are your business hours and refund policy?");
  const [aiTestResult, setAiTestResult] = useState<WhatsAppPhoneAiTestResponse | null>(null);

  // ── Drip sequence state ───────────────────────────────────────────────────
  const [seqName, setSeqName] = useState("3-Day Buyer Follow-Up");
  const [step1Delay, setStep1Delay] = useState(24);
  const [step2Delay, setStep2Delay] = useState(72);
  const [stepTplId, setStepTplId] = useState("");

  // ── Lead radar state ──────────────────────────────────────────────────────
  const [idleHours, setIdleHours] = useState(24);

  const authOpts = useMemo(
    () => ({ accessToken, organizationId: activeOrgId }),
    [accessToken, activeOrgId]
  );

  const kbsQuery = useQuery({
    queryKey: ["ai-kbs-for-wa", activeOrgId],
    enabled: Boolean(activeOrgId),
    queryFn: async () =>
      (await apiRequest<KnowledgeBaseRow[]>("/api/v1/ai/knowledge-bases", authOpts)).data ?? [],
  });

  useQuery({
    queryKey: ["wa-ai-config", activeOrgId, effectivePhoneId],
    enabled: Boolean(activeOrgId && effectivePhoneId),
    queryFn: async () => {
      const cfg = (
        await apiRequest<WhatsAppPhoneAiConfig>(
          `/api/v1/integrations/whatsapp/phone-numbers/${effectivePhoneId}/ai-agent`,
          authOpts
        )
      ).data;
      setAiEnabled(cfg.ai_auto_reply_enabled);
      setAiMode(cfg.ai_mode);
      setAiKbId(cfg.ai_knowledge_base_id ?? "");
      setAiThreshold(cfg.ai_confidence_threshold);
      setAiKeywords((cfg.ai_handoff_keywords_json ?? []).join(", "));
      return cfg;
    },
  });

  const dripsQuery = useQuery({
    queryKey: ["wa-drip-sequences", activeOrgId],
    enabled: Boolean(activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<WhatsAppDripSequence[]>(
          "/api/v1/integrations/whatsapp/drip-sequences",
          authOpts
        )
      ).data ?? [],
  });

  const radarQuery = useQuery({
    queryKey: ["wa-lead-radar", activeOrgId, idleHours],
    enabled: Boolean(activeOrgId && activeTab === "radar"),
    queryFn: async () =>
      (
        await apiRequest<WhatsAppLeadRadarResponse>(
          `/api/v1/integrations/whatsapp/lead-radar?idle_hours=${idleHours}`,
          authOpts
        )
      ).data,
  });

  const handleSaveAiConfig = async (): Promise<void> => {
    if (!effectivePhoneId) return;
    onError(null);
    try {
      await apiRequest(`/api/v1/integrations/whatsapp/phone-numbers/${effectivePhoneId}/ai-agent`, {
        ...authOpts,
        method: "PATCH",
        body: {
          ai_auto_reply_enabled: aiEnabled,
          ai_mode: aiMode,
          ai_knowledge_base_id: aiKbId || null,
          ai_confidence_threshold: aiThreshold,
          ai_handoff_keywords: aiKeywords
            .split(",")
            .map((k) => k.trim())
            .filter(Boolean),
        },
      });
      onFeedback("Saved 24/7 RAG AI Agent configuration.");
      await queryClient.invalidateQueries({ queryKey: ["wa-ai-config"] });
    } catch (err) {
      onError(err instanceof ApiClientError ? err.message : "Failed to save AI config.");
    }
  };

  const handleTestAi = async (): Promise<void> => {
    if (!effectivePhoneId || !aiTestMsg.trim()) return;
    onError(null);
    try {
      const res = await apiRequest<WhatsAppPhoneAiTestResponse>(
        `/api/v1/integrations/whatsapp/phone-numbers/${effectivePhoneId}/ai-agent/test`,
        {
          ...authOpts,
          method: "POST",
          body: { customer_message: aiTestMsg.trim() },
        }
      );
      setAiTestResult(res.data);
    } catch (err) {
      onError(err instanceof ApiClientError ? err.message : "Failed to test AI reply.");
    }
  };

  const handleCreateDrip = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    const tplId = stepTplId || approvedTemplates[0]?.id;
    if (!effectivePhoneId || !tplId) {
      onError("Select a sender phone number and an APPROVED template for drip steps.");
      return;
    }
    onError(null);
    try {
      await apiRequest("/api/v1/integrations/whatsapp/drip-sequences", {
        ...authOpts,
        method: "POST",
        body: {
          whatsapp_phone_db_id: effectivePhoneId,
          name: seqName.trim(),
          stop_on_reply: true,
          stop_on_opt_out: true,
          steps: [
            { step_order: 1, delay_hours: step1Delay, template_db_id: tplId },
            { step_order: 2, delay_hours: step2Delay, template_db_id: tplId },
          ],
        },
      });
      onFeedback(`Created drip follow-up sequence "${seqName}".`);
      await queryClient.invalidateQueries({ queryKey: ["wa-drip-sequences"] });
    } catch (err) {
      onError(err instanceof ApiClientError ? err.message : "Failed to create drip sequence.");
    }
  };

  const handleEnrollAllContacts = async (sequenceId: string): Promise<void> => {
    const ids = contacts.filter((c) => c.opt_in_status === "OPTED_IN").map((c) => c.id);
    if (ids.length === 0) {
      onError("No OPTED_IN contacts available to enroll.");
      return;
    }
    onError(null);
    try {
      await apiRequest(`/api/v1/integrations/whatsapp/drip-sequences/${sequenceId}/enroll`, {
        ...authOpts,
        method: "POST",
        body: { contact_ids: ids },
      });
      onFeedback(`Enrolled ${ids.length} opted-in contacts.`);
      await queryClient.invalidateQueries({ queryKey: ["wa-drip-sequences"] });
    } catch (err) {
      onError(err instanceof ApiClientError ? err.message : "Failed to enroll contacts.");
    }
  };

  const handleRunDueDrip = async (sequenceId: string): Promise<void> => {
    onError(null);
    try {
      const res = await apiRequest<WhatsAppDripExecuteSummary>(
        `/api/v1/integrations/whatsapp/drip-sequences/${sequenceId}/run-due`,
        { ...authOpts, method: "POST" }
      );
      onFeedback(
        `Processed ${res.data.processed}: ${res.data.sent} sent, ${res.data.completed} completed, ${res.data.exited_reply} exited on reply.`
      );
      await queryClient.invalidateQueries({ queryKey: ["wa-drip-sequences"] });
    } catch (err) {
      onError(err instanceof ApiClientError ? err.message : "Failed to run due drip steps.");
    }
  };

  const handleNudge = async (
    conversationId: string,
    recommendedAction: "FREEFORM_NUDGE" | "APPROVED_TEMPLATE"
  ): Promise<void> => {
    onError(null);
    try {
      const tplId = approvedTemplates[0]?.id;
      await apiRequest(`/api/v1/integrations/whatsapp/lead-radar/${conversationId}/nudge`, {
        ...authOpts,
        method: "POST",
        body:
          recommendedAction === "FREEFORM_NUDGE"
            ? {
                message_type: "text",
                text_body: "Hi! Just checking in — would you like help finalizing your request?",
              }
            : { message_type: "template", template_id: tplId },
      });
      onFeedback("Sent Lead Radar follow-up nudge.");
      await queryClient.invalidateQueries({ queryKey: ["wa-lead-radar"] });
    } catch (err) {
      onError(err instanceof ApiClientError ? err.message : "Failed to send nudge.");
    }
  };

  return (
    <PulseCard
      eyebrow="Phase 2 AI & Automation"
      title="24/7 RAG AI Agent, Multi-Day Drip Sequences & Lead Radar"
      actions={
        <div className="flex flex-wrap gap-1.5">
          {(
            [
              ["ai", "AI Agent (RAG)"],
              ["drip", "Drip Sequences"],
              ["radar", "Lead Radar"],
            ] as const
          ).map(([id, label]) => (
            <button
              key={id}
              type="button"
              onClick={() => setActiveTab(id)}
              className={`rounded-[6px] px-2.5 py-1 text-[11px] font-bold ${
                activeTab === id
                  ? "bg-[var(--brand-primary)] text-white"
                  : "border border-[var(--brand-ink)]/20 dark:border-white/20"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      }
      hint={{
        what: "Connects tenant Knowledge Base RAG to WhatsApp auto-replies, automates multi-day approved-template follow-ups, and flags idle buyer chats.",
        when: "Configure per WhatsApp phone number; drips auto-stop on reply or STOP opt-out.",
        why: "Improves speed-to-lead and recovers cold conversations safely within Meta Cloud API policy.",
      }}
    >
      {activeTab === "ai" && (
        <div className="space-y-3 text-xs">
          <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
            <label className="space-y-1">
              <span className="font-bold">WhatsApp Number</span>
              <select
                value={effectivePhoneId}
                onChange={(e) => setAiPhoneId(e.target.value)}
                className="w-full rounded border border-[var(--brand-ink)]/20 bg-white px-2.5 py-1.5 dark:border-white/20 dark:bg-[#1E293B]"
              >
                {phones.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.display_phone_number}
                  </option>
                ))}
              </select>
            </label>
            <label className="space-y-1">
              <span className="font-bold">Knowledge Base (RAG)</span>
              <select
                value={aiKbId}
                onChange={(e) => setAiKbId(e.target.value)}
                className="w-full rounded border border-[var(--brand-ink)]/20 bg-white px-2.5 py-1.5 dark:border-white/20 dark:bg-[#1E293B]"
              >
                <option value="">-- No Knowledge Base Linked --</option>
                {(kbsQuery.data ?? []).map((kb) => (
                  <option key={kb.id} value={kb.id}>
                    {kb.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="space-y-1">
              <span className="font-bold">Reply Mode</span>
              <select
                value={aiMode}
                onChange={(e) => setAiMode(e.target.value as "DRAFT_ONLY" | "AUTONOMOUS")}
                className="w-full rounded border border-[var(--brand-ink)]/20 bg-white px-2.5 py-1.5 dark:border-white/20 dark:bg-[#1E293B]"
              >
                <option value="DRAFT_ONLY">Draft Only (Human Review)</option>
                <option value="AUTONOMOUS">Autonomous 24/7 Auto-Reply</option>
              </select>
            </label>
          </div>

          <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
            <label className="flex items-center gap-2 font-bold">
              <input
                type="checkbox"
                checked={aiEnabled}
                onChange={(e) => setAiEnabled(e.target.checked)}
              />
              Enable AI Assistant for This Number
            </label>
            <label className="space-y-1">
              <span className="font-bold">Confidence Threshold ({aiThreshold.toFixed(2)})</span>
              <input
                type="range"
                min={0.1}
                max={0.95}
                step={0.05}
                value={aiThreshold}
                onChange={(e) => setAiThreshold(Number(e.target.value))}
                className="w-full"
              />
            </label>
            <label className="space-y-1">
              <span className="font-bold">Human Handoff Keywords</span>
              <input
                type="text"
                value={aiKeywords}
                onChange={(e) => setAiKeywords(e.target.value)}
                className="w-full rounded border border-[var(--brand-ink)]/20 bg-white px-2.5 py-1.5 dark:border-white/20 dark:bg-[#1E293B]"
              />
            </label>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => void handleSaveAiConfig()}
              className="rounded-[6px] bg-[var(--brand-primary)] px-3 py-1.5 font-bold text-white"
            >
              Save AI Agent Settings
            </button>
          </div>

          <div className="rounded-[8px] border border-[var(--brand-ink)]/15 bg-[#F8FAFC] p-3 dark:border-white/15 dark:bg-[#0F172A]">
            <p className="mb-1.5 font-bold">Test RAG Grounding &amp; Handoff</p>
            <div className="flex flex-wrap gap-2">
              <input
                type="text"
                value={aiTestMsg}
                onChange={(e) => setAiTestMsg(e.target.value)}
                className="flex-1 rounded border border-[var(--brand-ink)]/20 bg-white px-2.5 py-1.5 text-xs dark:border-white/20 dark:bg-[#1E293B]"
              />
              <button
                type="button"
                onClick={() => void handleTestAi()}
                className="rounded bg-[var(--brand-ink)] px-3 py-1.5 text-xs font-bold text-white dark:bg-white dark:text-[var(--brand-ink)]"
              >
                Simulate Reply
              </button>
            </div>
            {aiTestResult && (
              <div className="mt-2 space-y-1 rounded bg-white p-2.5 dark:bg-[#1E293B]">
                <p>
                  <strong>Confidence:</strong> {aiTestResult.confidence_score} ·{" "}
                  <strong>Handoff:</strong> {aiTestResult.handoff_required ? "YES" : "NO"}
                  {aiTestResult.handoff_reason ? ` (${aiTestResult.handoff_reason})` : ""} ·{" "}
                  <strong>Auto-Send Allowed:</strong>{" "}
                  {aiTestResult.auto_send_allowed ? "YES" : "NO"}
                </p>
                <p className="opacity-85">{aiTestResult.suggested_reply}</p>
              </div>
            )}
          </div>
        </div>
      )}

      {activeTab === "drip" && (
        <div className="space-y-3 text-xs">
          <form onSubmit={(e) => void handleCreateDrip(e)} className="grid grid-cols-1 gap-2 sm:grid-cols-5">
            <input
              type="text"
              value={seqName}
              onChange={(e) => setSeqName(e.target.value)}
              placeholder="Sequence Name"
              className="rounded border border-[var(--brand-ink)]/20 bg-white px-2.5 py-1.5 sm:col-span-2 dark:border-white/20 dark:bg-[#1E293B]"
            />
            <select
              value={stepTplId}
              onChange={(e) => setStepTplId(e.target.value)}
              className="rounded border border-[var(--brand-ink)]/20 bg-white px-2 py-1.5 dark:border-white/20 dark:bg-[#1E293B]"
            >
              {approvedTemplates.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name}
                </option>
              ))}
            </select>
            <div className="flex gap-1">
              <input
                type="number"
                min={0}
                value={step1Delay}
                onChange={(e) => setStep1Delay(Number(e.target.value) || 0)}
                title="Step 1 delay (hours)"
                className="w-1/2 rounded border border-[var(--brand-ink)]/20 bg-white px-2 py-1.5 dark:border-white/20 dark:bg-[#1E293B]"
              />
              <input
                type="number"
                min={1}
                value={step2Delay}
                onChange={(e) => setStep2Delay(Number(e.target.value) || 24)}
                title="Step 2 delay (hours)"
                className="w-1/2 rounded border border-[var(--brand-ink)]/20 bg-white px-2 py-1.5 dark:border-white/20 dark:bg-[#1E293B]"
              />
            </div>
            <button
              type="submit"
              className="rounded bg-[var(--brand-primary)] px-3 py-1.5 font-bold text-white"
            >
              + Create Sequence
            </button>
          </form>

          <div className="space-y-2">
            {(dripsQuery.data ?? []).map((seq) => (
              <div
                key={seq.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded border border-[var(--brand-ink)]/10 p-2.5 dark:border-white/10"
              >
                <div>
                  <p className="font-bold">
                    {seq.name} ({seq.steps_json.length} steps)
                  </p>
                  <p className="text-[11px] opacity-75">
                    Enrolled: {seq.total_enrolled} · Completed: {seq.total_completed} · Replied
                    Exit: {seq.total_exited_reply} · Opt-Out Exit: {seq.total_exited_opt_out}
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-1.5">
                  <StatusBadge status={seq.is_active ? "ACTIVE" : "PAUSED"} />
                  <button
                    type="button"
                    onClick={() => void handleEnrollAllContacts(seq.id)}
                    className="rounded border border-[var(--brand-ink)]/20 px-2 py-1 text-[10px] font-bold dark:border-white/20"
                  >
                    Enroll Opted-In
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleRunDueDrip(seq.id)}
                    className="rounded bg-[var(--brand-ink)] px-2 py-1 text-[10px] font-bold text-white dark:bg-white dark:text-[var(--brand-ink)]"
                  >
                    Run Due Steps
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {activeTab === "radar" && (
        <div className="space-y-3 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="font-bold">Idle Threshold:</span>
              <select
                value={idleHours}
                onChange={(e) => setIdleHours(Number(e.target.value))}
                className="rounded border border-[var(--brand-ink)]/20 bg-white px-2 py-1 dark:border-white/20 dark:bg-[#1E293B]"
              >
                <option value={12}>12+ hours quiet</option>
                <option value={24}>24+ hours quiet</option>
                <option value={48}>48+ hours quiet</option>
                <option value={72}>72+ hours quiet (Cold)</option>
              </select>
            </div>
            {radarQuery.data && (
              <div className="flex gap-2 font-bold">
                <span className="rounded bg-amber-100 px-2 py-0.5 text-amber-900">
                  Warm: {radarQuery.data.warm_count}
                </span>
                <span className="rounded bg-orange-100 px-2 py-0.5 text-orange-900">
                  Cooling: {radarQuery.data.cooling_count}
                </span>
                <span className="rounded bg-red-100 px-2 py-0.5 text-red-900">
                  Cold: {radarQuery.data.cold_count}
                </span>
              </div>
            )}
          </div>

          {(radarQuery.data?.items ?? []).length === 0 ? (
            <p className="rounded border border-dashed p-3 text-center opacity-70">
              No idle buyer chats past {idleHours} hours right now.
            </p>
          ) : (
            <div className="space-y-1.5">
              {(radarQuery.data?.items ?? []).map((item) => (
                <div
                  key={item.conversation_id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded border border-[var(--brand-ink)]/10 px-3 py-2 dark:border-white/10"
                >
                  <div>
                    <p className="font-bold">
                      {item.profile_name || "Customer"}{" "}
                      <span className="font-mono opacity-75">{item.phone_e164}</span>
                    </p>
                    <p className="text-[11px] opacity-75">
                      Idle {item.idle_hours}h · 24h Window:{" "}
                      {item.window_24h_open ? "OPEN" : "CLOSED (Template Required)"}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge status={item.urgency} />
                    <button
                      type="button"
                      onClick={() =>
                        void handleNudge(item.conversation_id, item.recommended_action)
                      }
                      className="rounded bg-[var(--brand-primary)] px-2.5 py-1 text-[10px] font-bold text-white"
                    >
                      {item.window_24h_open ? "Send Nudge" : "Send Template"}
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </PulseCard>
  );
}
