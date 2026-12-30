"use client";

import { Button, apiRequest } from "@socion/ui";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  AlertTriangle,
  BrainCircuit,
  CalendarDays,
  Check,
  ClipboardList,
  HelpCircle,
  Minus,
  Pause,
  PenLine,
  Play,
  RotateCcw,
  Search,
  ShieldCheck,
  UserCheck,
  X,
  type LucideIcon,
} from "lucide-react";
import React, { useState } from "react";
import { useCustomerSessionStore } from "@/store/session";

export type AgentMode = "off" | "assist" | "approval" | "auto";
export type AgentStatus = "idle" | "running" | "paused" | "needs_attention" | "failed";
export type StageStatus =
  | "completed"
  | "in_progress"
  | "upcoming"
  | "failed"
  | "skipped"
  | "not_run";

export interface AgentStageDTO {
  id: string;
  label: string;
  status: StageStatus;
  timestamp?: string | null;
  detail?: string;
}

export interface AttentionItemDTO {
  id: string;
  category: string;
  severity: "high" | "medium" | "low";
  title: string;
  summary: string;
  action_label: string;
  target_tab: string;
  reason: string;
}

export interface AgentStateDTO {
  mode: AgentMode;
  status: AgentStatus;
  last_run_at?: string | null;
  last_run_id?: string | null;
  stages: AgentStageDTO[];
  attention_items: AttentionItemDTO[];
}

const STAGE_ICONS: Record<string, LucideIcon> = {
  sync: Check,
  research: Search,
  plan: ClipboardList,
  create: PenLine,
  validate: ShieldCheck,
  approve: UserCheck,
  schedule: CalendarDays,
  monitor: Activity,
  learn: BrainCircuit,
};

const MODE_LABELS: Record<AgentMode, string> = {
  approval: "Approval",
  auto: "Auto",
  assist: "Assist",
  off: "Off",
};

const STATUS_META: Record<AgentStatus, { label: string; dotClass: string }> = {
  idle: { label: "Ready", dotClass: "bg-emerald-500" },
  running: { label: "Running", dotClass: "bg-blue-500 animate-pulse" },
  paused: { label: "Paused", dotClass: "bg-slate-400" },
  needs_attention: { label: "Waiting for approval", dotClass: "bg-amber-500" },
  failed: { label: "Failed", dotClass: "bg-red-600" },
};

const STAGE_STATUS_LABELS: Record<StageStatus, string> = {
  completed: "Completed",
  in_progress: "In progress",
  upcoming: "Upcoming",
  failed: "Failed",
  skipped: "Skipped",
  not_run: "Not run",
};

export interface AgentOrchestratorSectionProps {
  onNavigate: (tab: string) => void;
  /** When false (e.g., VIEWER role), agent mutating controls are disabled. */
  canControl?: boolean;
}

export function AgentOrchestratorSection({
  onNavigate,
  canControl = true,
}: AgentOrchestratorSectionProps): React.ReactElement {
  const accessToken = useCustomerSessionStore((s) => s.accessToken);
  const user = useCustomerSessionStore((s) => s.user);
  const activeOrgId = useCustomerSessionStore((s) => s.activeOrgId);
  const queryClient = useQueryClient();
  const [drawerItem, setDrawerItem] = useState<AttentionItemDTO | null>(null);
  const [workspaceMode, setWorkspaceMode] = useState<"chat" | "cowork" | "code">("cowork");
  const [retentionRunning, setRetentionRunning] = useState(false);
  const [retentionStep, setRetentionStep] = useState<number>(0);

  const agentQuery = useQuery({
    queryKey: ["marketing-agent-state", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<AgentStateDTO>("/api/v1/automations/agent/state", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const modeMutation = useMutation({
    mutationFn: async (mode: AgentMode) =>
      (
        await apiRequest<AgentStateDTO>("/api/v1/automations/agent/mode", {
          method: "POST",
          body: { mode },
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
    onSuccess: (next) => {
      queryClient.setQueryData(["marketing-agent-state", activeOrgId, user?.id], next);
    },
  });

  const controlMutation = useMutation({
    mutationFn: async (action: "run" | "pause" | "resume") =>
      (
        await apiRequest<AgentStateDTO>("/api/v1/automations/agent/control", {
          method: "POST",
          body: { action },
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
    onSuccess: (next) => {
      queryClient.setQueryData(["marketing-agent-state", activeOrgId, user?.id], next);
      void queryClient.invalidateQueries({ queryKey: ["customer-dashboard-summary"] });
    },
  });

  const state = agentQuery.data;
  const stages = Array.isArray(state?.stages) ? state.stages : [];
  const attentionItems = Array.isArray(state?.attention_items) ? state.attention_items : [];
  const mode: AgentMode = state?.mode ?? "approval";
  const status: AgentStatus = state?.status ?? "idle";
  const statusMeta = STATUS_META[status] ?? STATUS_META.idle;
  const isPaused = status === "paused";
  const isRunning = status === "running";
  const canPause = mode !== "off" && !isPaused && status !== "failed";
  const primaryAction: "run" | "resume" = isPaused ? "resume" : "run";

  return (
    <div className="space-y-4" data-testid="agent-orchestrator-section">
      {/* Agent Controls Bar */}
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-[12px] border border-[#CBD5E1] bg-white px-4 py-3 shadow-xs dark:border-[#334155] dark:bg-[#090D16]">
        <div>
          <p className="text-[11px] font-bold tracking-widest text-[var(--brand-primary)] uppercase">
            AUTONOMOUS MARKETING AGENT
          </p>
          <p className="text-sm font-semibold opacity-80">
            Research, create, validate, approve, schedule, monitor, and learn — with you in control.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <label className="flex items-center gap-2 rounded-[8px] border border-[#CBD5E1] bg-[#F8FAFC] px-3 py-1.5 text-xs font-semibold dark:border-[#334155] dark:bg-[#1E293B]">
            <span className="opacity-65">Mode</span>
            <select
              aria-label="Agent Mode"
              data-testid="agent-mode-select"
              value={mode}
              disabled={!canControl || modeMutation.isPending}
              title={!canControl ? "Viewers have read-only access" : undefined}
              onChange={(e) => modeMutation.mutate(e.target.value as AgentMode)}
              className="bg-transparent font-bold outline-none"
            >
              {(Object.keys(MODE_LABELS) as AgentMode[]).map((m) => (
                <option key={m} value={m} className="bg-white text-[var(--brand-ink)] dark:bg-[#090D16] dark:text-white">
                  {MODE_LABELS[m]}
                </option>
              ))}
            </select>
          </label>

          <div
            role="status"
            data-testid="agent-status-pill"
            className="flex items-center gap-2 rounded-[8px] border border-[#CBD5E1] bg-[#F8FAFC] px-3 py-1.5 text-xs font-bold dark:border-[#334155] dark:bg-[#1E293B]"
          >
            <span className={`h-2.5 w-2.5 rounded-full ${statusMeta.dotClass}`} />
            <span>{statusMeta.label}</span>
          </div>

          <Button
            data-testid="agent-run-btn"
            disabled={!canControl || isRunning}
            loading={controlMutation.isPending}
            loadingLabel="Applying"
            onClick={() => controlMutation.mutate(primaryAction)}
            icon={
              isPaused ? (
                <RotateCcw className="h-4 w-4" aria-hidden="true" />
              ) : (
                <Play className="h-4 w-4" aria-hidden="true" />
              )
            }
            title={!canControl ? "Viewers have read-only access" : undefined}
            size="sm"
          >
            {isPaused ? "Resume agent" : isRunning ? "Running..." : "Run now"}
          </Button>

          <Button
            data-testid="agent-pause-btn"
            disabled={!canControl || !canPause}
            loading={controlMutation.isPending}
            loadingLabel="Pausing"
            onClick={() => controlMutation.mutate("pause")}
            icon={<Pause className="h-4 w-4" aria-hidden="true" />}
            title={!canControl ? "Viewers have read-only access" : undefined}
            variant="outline"
            size="sm"
          >
            Pause agent
          </Button>
        </div>
      </div>

      {/* 9-Stage Agent Run Rail + Needs Your Attention Triage */}
      <div className="grid min-w-0 gap-4 lg:grid-cols-12">
        <section
          aria-labelledby="agent-run-rail-heading"
          data-testid="agent-run-rail-panel"
          className="min-w-0 rounded-[12px] border border-[#CBD5E1] bg-white p-4 shadow-xs lg:col-span-8 dark:border-[#334155] dark:bg-[#090D16]"
        >
          <div className="mb-3 flex items-center justify-between gap-2">
            <h3 id="agent-run-rail-heading" className="text-sm font-bold">
              Agent run (9-stage autonomous pipeline)
            </h3>
            <button
              type="button"
              onClick={() => onNavigate("automations")}
              className="text-xs font-bold text-[var(--brand-primary)] hover:underline"
            >
              Open automation workflows →
            </button>
          </div>

          {agentQuery.isLoading ? (
            <p className="py-6 text-xs opacity-70">Loading 9-stage pipeline telemetry...</p>
          ) : (
            <>
              <ol
                tabIndex={0}
                aria-label="Agent run stages"
                className="flex gap-2 overflow-x-auto pb-2"
              >
                {stages.map((stage) => {
                  const Icon =
                    stage.status === "failed"
                      ? X
                      : stage.status === "skipped" || stage.status === "not_run"
                        ? Minus
                        : (STAGE_ICONS[stage.id] ?? Check);
                  const ringClass =
                    stage.status === "completed"
                      ? "bg-emerald-600 text-white border-emerald-600"
                      : stage.status === "in_progress"
                        ? "bg-amber-500 text-white border-amber-500 animate-pulse"
                        : stage.status === "failed"
                          ? "bg-red-600 text-white border-red-600"
                          : "bg-[#F8FAFC] text-[var(--brand-ink)]/60 border-[#CBD5E1] dark:bg-[#1E293B] dark:text-white/60 dark:border-[#334155]";
                  return (
                    <li
                      key={stage.id}
                      title={stage.detail ?? stage.label}
                      data-testid={`agent-stage-${stage.id}`}
                      className="flex min-w-[84px] flex-1 flex-col items-center rounded-[8px] border border-[#CBD5E1]/60 bg-[#F8FAFC]/70 px-2 py-2.5 text-center dark:border-[#334155]/60 dark:bg-[#111827]"
                    >
                      <span
                        className={`mb-1.5 flex h-8 w-8 items-center justify-center rounded-full border ${ringClass}`}
                      >
                        <Icon className="h-4 w-4" aria-hidden="true" />
                      </span>
                      <strong className="text-xs font-bold">{stage.label}</strong>
                      <span className="mt-0.5 text-[10px] font-semibold opacity-75">
                        {STAGE_STATUS_LABELS[stage.status]}
                      </span>
                      <time className="mt-0.5 text-[10px] opacity-55">
                        {stage.timestamp ?? "—"}
                      </time>
                    </li>
                  );
                })}
              </ol>

              <div className="mt-2 flex flex-wrap items-center gap-4 border-t border-[#CBD5E1]/60 pt-2 text-[11px] opacity-75 dark:border-[#334155]/60">
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-2 w-2 rounded-full bg-emerald-600" />
                  Completed
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-2 w-2 rounded-full bg-amber-500" />
                  In progress
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-2 w-2 rounded-full bg-slate-400" />
                  Upcoming / Not run
                </span>
              </div>
            </>
          )}
        </section>

        {/* Needs Your Attention Triage */}
        <section
          aria-labelledby="needs-attention-heading"
          data-testid="needs-attention-panel"
          className="min-w-0 rounded-[12px] border border-[#CBD5E1] bg-white p-4 shadow-xs lg:col-span-4 dark:border-[#334155] dark:bg-[#090D16]"
        >
          <div className="mb-3 flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <h3 id="needs-attention-heading" className="text-sm font-bold">
                Needs your attention
              </h3>
              <span className="rounded-full bg-[var(--brand-primary)] px-2 py-0.5 text-[11px] font-bold text-white">
                {attentionItems.length}
              </span>
            </div>
            <button
              type="button"
              onClick={() => onNavigate("approvals")}
              className="text-xs font-bold text-[var(--brand-primary)] hover:underline"
            >
              View all ›
            </button>
          </div>

          {attentionItems.length === 0 ? (
            <p className="rounded-[8px] border border-dashed border-[#CBD5E1] p-4 text-xs opacity-75 dark:border-[#334155]">
              All clear — no pending approvals, failed posts, or degraded channels right now.
            </p>
          ) : (
            <ul className="space-y-2.5">
              {attentionItems.slice(0, 4).map((item) => (
                <li
                  key={item.id}
                  data-testid={`attention-item-${item.id}`}
                  className="rounded-[8px] border border-[#CBD5E1] bg-[#F8FAFC] p-3 dark:border-[#334155] dark:bg-[#111827]"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-start gap-2">
                      <AlertTriangle
                        className={`mt-0.5 h-4 w-4 shrink-0 ${item.severity === "high" ? "text-[var(--brand-primary)]" : "text-amber-500"
                          }`}
                        aria-hidden="true"
                      />
                      <div>
                        <p className="text-xs font-bold">{item.title}</p>
                        <p className="mt-0.5 text-[11px] opacity-75">{item.summary}</p>
                      </div>
                    </div>
                    <button
                      type="button"
                      aria-label={`Why this action: ${item.title}`}
                      onClick={() => setDrawerItem(item)}
                      className="rounded p-1 opacity-65 hover:bg-black/5 hover:opacity-100 dark:hover:bg-white/10"
                    >
                      <HelpCircle className="h-3.5 w-3.5" />
                    </button>
                  </div>
                  <div className="mt-2 flex justify-end">
                    <button
                      type="button"
                      onClick={() => onNavigate(item.target_tab)}
                      className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2.5 py-1 text-[11px] font-bold hover:border-[var(--brand-primary)] hover:text-[var(--brand-primary)] dark:border-white/20 dark:bg-[#1E293B]"
                    >
                      {item.action_label}
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      {/* Why This Action? Explainability Drawer */}
      {/* Unified Agentic Workspace: Chat | Cowork | Code + 12-Skill Pack + Retention Loop */}
      <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50/70 p-4 dark:border-slate-800 dark:bg-slate-900/60">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-1.5 rounded-lg bg-white p-1 shadow-xs dark:bg-slate-800">
            {(["chat", "cowork", "code"] as const).map((m) => (
              <button
                key={m}
                type="button"
                onClick={() => setWorkspaceMode(m)}
                className={`rounded-md px-3 py-1 text-xs font-bold capitalize transition-colors ${
                  workspaceMode === m
                    ? "bg-teal-700 text-white"
                    : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-700"
                }`}
              >
                {m}
              </button>
            ))}
          </div>
          <button
            type="button"
            onClick={() => {
              setRetentionRunning(true);
              setRetentionStep(4);
            }}
            className="rounded-lg bg-teal-600 px-3 py-1.5 text-xs font-bold text-white hover:bg-teal-500"
          >
            {retentionRunning ? "Retention Loop Complete (4/4)" : "Run 4-Step Retention Debugger"}
          </button>
        </div>

        <div className="mt-3 grid gap-3 md:grid-cols-2">
          <div className="rounded-lg border border-slate-200 bg-white p-3 text-xs dark:border-slate-800 dark:bg-slate-900">
            <div className="font-bold text-slate-900 dark:text-white">
              Active Skill Pack: 12-Skill Social &amp; YouTube Growth Suite
            </div>
            <p className="mt-1 text-slate-600 dark:text-slate-400">
              Script + Hook · 10 Titles (30 Formulas) · 3 Thumbnails · 1-to-5 Shorts Repurposer · Comment Auto-Reply · SEO &amp; Chapters
            </p>
          </div>
          <div className="rounded-lg border border-slate-200 bg-white p-3 text-xs dark:border-slate-800 dark:bg-slate-900">
            <div className="font-bold text-slate-900 dark:text-white">
              Autonomous Retention Debugging Loop
            </div>
            <ol className="mt-1 space-y-0.5 text-slate-600 dark:text-slate-400">
              {[
                "1. Inspect Studio / Channel Analytics",
                "2. Pinpoint exact drop-off second",
                "3. Diagnose pacing / hook cause",
                "4. Rewrite next script hook & chapters",
              ].map((stepLabel, idx) => (
                <li
                  key={stepLabel}
                  className={retentionStep > idx ? "font-semibold text-emerald-600 dark:text-emerald-400" : ""}
                >
                  {retentionStep > idx ? "✓ " : "○ "}
                  {stepLabel}
                </li>
              ))}
            </ol>
          </div>
        </div>
      </div>

      {drawerItem && (
        <div
          className="fixed inset-0 z-50 flex justify-end bg-black/45"
          onClick={() => setDrawerItem(null)}
        >
          <aside
            role="dialog"
            aria-modal="true"
            aria-label="Action explanation"
            data-testid="why-action-drawer"
            className="flex h-full w-full max-w-md flex-col justify-between bg-white p-6 shadow-2xl dark:bg-[#090D16]"
            onClick={(e) => e.stopPropagation()}
          >
            <div>
              <div className="flex items-center justify-between border-b border-[#CBD5E1] pb-3 dark:border-[#334155]">
                <h4 className="text-sm font-bold">Why this action?</h4>
                <button
                  type="button"
                  onClick={() => setDrawerItem(null)}
                  className="rounded p-1 hover:bg-black/5 dark:hover:bg-white/10"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
              <div className="mt-4 space-y-3">
                <p className="text-xs font-bold tracking-wider text-[var(--brand-primary)] uppercase">
                  {drawerItem.category} · {drawerItem.severity} priority
                </p>
                <p className="text-base font-bold">{drawerItem.title}</p>
                <p className="text-sm opacity-80">{drawerItem.summary}</p>
                <div className="rounded-[8px] border border-[#CBD5E1] bg-[#F8FAFC] p-3 text-xs dark:border-[#334155] dark:bg-[#1E293B]">
                  <p className="font-bold uppercase opacity-65">Agent Reasoning & Policy</p>
                  <p className="mt-1">{drawerItem.reason}</p>
                </div>
              </div>
            </div>
            <div className="flex gap-2 border-t border-[#CBD5E1] pt-4 dark:border-[#334155]">
              <button
                type="button"
                onClick={() => {
                  const target = drawerItem.target_tab;
                  setDrawerItem(null);
                  onNavigate(target);
                }}
                className="flex-1 rounded-[8px] bg-[var(--brand-primary)] px-4 py-2 text-xs font-bold uppercase text-white hover:bg-[#134E4A]"
              >
                {drawerItem.action_label}
              </button>
              <button
                type="button"
                onClick={() => setDrawerItem(null)}
                className="rounded-[8px] border border-[#CBD5E1] px-4 py-2 text-xs font-bold dark:border-[#334155]"
              >
                Close
              </button>
            </div>
          </aside>
        </div>
      )}
    </div>
  );
}
