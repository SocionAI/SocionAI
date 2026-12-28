"use client";

import type {
  ConsolidatedAuditRecordDTO,
  PlatformSecurityEventDTO,
  UrlThreatAnalysisDTO,
} from "@socion/ts-types";
import {
  ApiClientError,
  ConfirmDialog,
  EmptyState,
  PulseCard,
  SearchableSelect,
  SearchInput,
  StatusBadge,
  apiRequest,
} from "@socion/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
import { AdminRoleSimulatorSection } from "@/components/AdminRoleSimulatorSection";
import { useAdminSessionStore } from "@/store/session";

export function AdminSecurityAuditPanel(): React.ReactElement {
  const accessToken = useAdminSessionStore((s) => s.accessToken);
  const user = useAdminSessionStore((s) => s.user);
  const queryClient = useQueryClient();

  const [secSeverity, setSecSeverity] = useState("");
  const [targetUserId, setTargetUserId] = useState("");
  const [actionReason, setActionReason] = useState("");
  const [pendingAction, setPendingAction] = useState<
    "revoke-sessions" | "disable" | "force-password-reset" | null
  >(null);

  const [auditSearch, setAuditSearch] = useState("");
  const [auditAction, setAuditAction] = useState("");
  const [threatUrl, setThreatUrl] = useState("");
  const [threatEngine, setThreatEngine] = useState<"hybrid" | "nixguard_ai" | "socionai_native">(
    "hybrid",
  );
  const [threatScanning, setThreatScanning] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const secEventsQuery = useQuery({
    queryKey: ["admin-security-events", user?.id, secSeverity],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () => {
      const qs = new URLSearchParams();
      if (secSeverity) qs.set("severity", secSeverity);
      return (
        await apiRequest<PlatformSecurityEventDTO[]>(
          `/api/v1/platform/security/events?${qs.toString()}`,
          { accessToken },
        )
      ).data;
    },
  });

  const auditQuery = useQuery({
    queryKey: ["admin-audit-center", user?.id, auditSearch, auditAction],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () => {
      const qs = new URLSearchParams({ limit: "100" });
      if (auditSearch) qs.set("search", auditSearch);
      if (auditAction) qs.set("action", auditAction);
      return (
        await apiRequest<ConsolidatedAuditRecordDTO[]>(
          `/api/v1/platform/audit-center?${qs.toString()}`,
          { accessToken },
        )
      ).data;
    },
  });

  const urlThreatsQuery = useQuery({
    queryKey: ["admin-url-threats", user?.id],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () => {
      return (
        await apiRequest<UrlThreatAnalysisDTO[]>(
          "/api/v1/platform/security/url-threats?page_size=20",
          { accessToken },
        )
      ).data;
    },
  });

  const handleAnalyzeUrl = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    if (!threatUrl.trim()) return;
    setFeedback(null);
    setErrorMsg(null);
    setThreatScanning(true);
    try {
      const res = await apiRequest<UrlThreatAnalysisDTO>(
        "/api/v1/platform/security/url-threats/analyze",
        {
          method: "POST",
          accessToken,
          includeIdempotencyKey: true,
          body: {
            url: threatUrl.trim(),
            engine_mode: threatEngine,
            source_channel: "manual",
            auto_escalate: true,
          },
        },
      );
      setFeedback(
        `URL analyzed (${res.data.verdict}, score ${res.data.risk_score}/100, engine ${res.data.engine_used}).`,
      );
      setThreatUrl("");
      await queryClient.invalidateQueries({ queryKey: ["admin-url-threats"] });
      await queryClient.invalidateQueries({ queryKey: ["admin-security-events"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "URL threat scan failed.");
    } finally {
      setThreatScanning(false);
    }
  };

  const handleEscalateThreat = async (scanId: string): Promise<void> => {
    setFeedback(null);
    setErrorMsg(null);
    try {
      const res = await apiRequest<{ incident_number?: string; already_escalated?: boolean }>(
        `/api/v1/platform/security/url-threats/${scanId}/escalate`,
        { method: "POST", accessToken, includeIdempotencyKey: true },
      );
      setFeedback(
        res.data.already_escalated
          ? "Threat is already linked to a SOC incident."
          : `URL threat escalated to incident ${res.data.incident_number ?? "created"}.`,
      );
      await queryClient.invalidateQueries({ queryKey: ["admin-url-threats"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Threat escalation failed.");
    }
  };

  const runSecurityAction = async (): Promise<void> => {
    if (!pendingAction || !targetUserId.trim()) return;
    setFeedback(null);
    setErrorMsg(null);
    try {
      await apiRequest(`/api/v1/platform/security/users/${targetUserId.trim()}/${pendingAction}`, {
        method: "POST",
        accessToken,
        includeIdempotencyKey: true,
        body: { reason: actionReason.trim() || `Admin SOC ${pendingAction}` },
      });
      setFeedback(`Security action '${pendingAction}' executed and audited.`);
      setActionReason("");
      await queryClient.invalidateQueries({ queryKey: ["admin-security-events"] });
      await queryClient.invalidateQueries({ queryKey: ["admin-audit-center"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Security action failed.");
    } finally {
      setPendingAction(null);
    }
  };

  const handleEscalateEvent = async (eventId: string): Promise<void> => {
    setFeedback(null);
    setErrorMsg(null);
    try {
      const res = await apiRequest<{ incident_number: string }>(
        `/api/v1/platform/security/events/${eventId}/incident`,
        { method: "POST", accessToken, includeIdempotencyKey: true },
      );
      setFeedback(`Escalated to incident ${res.data.incident_number}.`);
      await queryClient.invalidateQueries({ queryKey: ["admin-security-events"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Escalation failed.");
    }
  };

  return (
    <div className="space-y-6" data-testid="admin-security-audit-panel">
      {feedback && (
        <p className="rounded bg-[#E6F4EA] px-4 py-2 text-xs font-bold text-[#137333]">
          {feedback}
        </p>
      )}
      {errorMsg && (
        <p className="rounded bg-[var(--brand-primary)] px-4 py-2 text-xs font-bold text-white">{errorMsg}</p>
      )}

      <PulseCard eyebrow="SECURITY OPERATIONS CENTER (SOC)" title="Events & Privileged Security Actions"
        hint={{
          what: "Displays and manages events & privileged security actions controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes events & privileged security actions governance and day-to-day workflow execution.",
        }}
      >
        <div className="mb-4 grid gap-3 rounded border p-3 md:grid-cols-4 text-xs">
          <input
            type="text"
            value={targetUserId}
            onChange={(e) => setTargetUserId(e.target.value)}
            placeholder="Target User UUID..."
            className="rounded border px-2.5 py-1.5 font-mono dark:bg-[var(--brand-ink)]"
          />
          <input
            type="text"
            value={actionReason}
            onChange={(e) => setActionReason(e.target.value)}
            placeholder="Audit reason (min 4 chars)..."
            className="rounded border px-2.5 py-1.5 dark:bg-[var(--brand-ink)]"
          />
          <div className="flex flex-wrap gap-2 md:col-span-2">
            <button
              type="button"
              disabled={!targetUserId.trim()}
              onClick={() => setPendingAction("revoke-sessions")}
              className="rounded border px-2.5 py-1.5 font-bold disabled:opacity-50"
            >
              Revoke Sessions
            </button>
            <button
              type="button"
              disabled={!targetUserId.trim()}
              onClick={() => setPendingAction("force-password-reset")}
              className="rounded border px-2.5 py-1.5 font-bold disabled:opacity-50"
            >
              Force Reset
            </button>
            <button
              type="button"
              disabled={!targetUserId.trim()}
              onClick={() => setPendingAction("disable")}
              className="rounded bg-[var(--brand-primary)] px-2.5 py-1.5 font-bold text-white disabled:opacity-50"
            >
              Disable Account
            </button>
          </div>
        </div>

        <div className="mb-3 flex items-center gap-2 text-xs">
          <SearchableSelect
            label="Security Severity"
            value={secSeverity}
            onChange={setSecSeverity}
            placeholder="All Severities"
            testId="admin-security-severity-select"
            className="min-w-[160px]"
            options={[
              { value: "", label: "All Severities" },
              ...["LOW", "MEDIUM", "HIGH", "CRITICAL"].map((s) => ({ value: s, label: s })),
            ]}
          />
        </div>

        {(secEventsQuery.data ?? []).length === 0 ? (
          <EmptyState title="No security events" description="Security anomalies and privileged actions are logged here." />
        ) : (
          <div className="space-y-2 text-xs">
            {(secEventsQuery.data ?? []).map((ev) => (
              <div key={ev.id} className="flex flex-wrap items-center justify-between gap-2 rounded border p-2.5">
                <div>
                  <p className="font-bold">
                    [{ev.severity}] {ev.event_type} ({ev.environment_key})
                  </p>
                  <p className="opacity-70">{ev.recorded_at}</p>
                </div>
                <div className="flex items-center gap-2">
                  {ev.related_incident_id ? (
                    <StatusBadge status="ACTIVE" />
                  ) : (
                    <button
                      type="button"
                      onClick={() => void handleEscalateEvent(ev.id)}
                      className="rounded border px-2 py-1 font-bold"
                    >
                      Escalate to Incident
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </PulseCard>

      <PulseCard eyebrow="AUDIT & GOVERNANCE CENTER" title="Consolidated Immutable Audit History"
        hint={{
          what: "Displays and manages consolidated immutable audit history controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes consolidated immutable audit history governance and day-to-day workflow execution.",
        }}
      >
        <div className="mb-4 flex flex-wrap gap-2 text-xs">
          <div className="min-w-[220px] flex-1">
            <SearchInput
              value={auditSearch}
              onChange={setAuditSearch}
              placeholder="Search action, resource, ID..."
            />
          </div>
          <input
            type="text"
            value={auditAction}
            onChange={(e) => setAuditAction(e.target.value)}
            placeholder="Action filter..."
            className="rounded border px-2.5 py-2 dark:bg-[var(--brand-ink)]"
          />
        </div>
        {(auditQuery.data ?? []).length === 0 ? (
          <EmptyState title="No matching audit records" description="Adjust search filters to inspect audit history." />
        ) : (
          <div className="space-y-2 text-xs">
            {(auditQuery.data ?? []).slice(0, 40).map((row) => (
              <div key={`${row.source}-${row.id}`} className="rounded border p-2.5">
                <div className="flex flex-wrap justify-between gap-2">
                  <span className="font-bold">
                    [{row.source}] {row.action}
                  </span>
                  <span className="font-mono opacity-70">{row.created_at}</span>
                </div>
                <p className="opacity-75">
                  Resource: {row.resource_type} {row.resource_id ? `(${row.resource_id})` : ""} ·
                  Actor: {row.actor_user_id || "system"}
                </p>
              </div>
            ))}
          </div>
        )}
      </PulseCard>

      <PulseCard
        eyebrow="PHISHING & THREAT SOAR"
        title="Automated URL Threat & NixGuard AI Analysis"
        hint={{
          what: "Scans suspicious URLs for phishing, malicious redirects, and IOCs using NixGuard AI / Native SocionAI.",
          when: "Runs on demand or via signed SOAR webhooks and auto-escalates HIGH/CRITICAL threats.",
          why: "Eliminates manual link triage and routes verified IOCs to SOC incidents, Slack, and email.",
        }}
      >
        <form onSubmit={(e) => void handleAnalyzeUrl(e)} className="mb-4 grid gap-2 text-xs md:grid-cols-4">
          <input
            type="text"
            value={threatUrl}
            onChange={(e) => setThreatUrl(e.target.value)}
            placeholder="https://suspicious-link.example/login"
            className="rounded border px-2.5 py-1.5 font-mono md:col-span-2 dark:bg-[var(--brand-ink)]"
          />
          <select
            value={threatEngine}
            onChange={(e) =>
              setThreatEngine(e.target.value as "hybrid" | "nixguard_ai" | "socionai_native")
            }
            aria-label="Threat analysis engine"
            className="rounded border px-2.5 py-1.5 dark:bg-[var(--brand-ink)]"
          >
            <option value="hybrid">Hybrid (NixGuard + SocionAI)</option>
            <option value="nixguard_ai">NixGuard AI Only</option>
            <option value="socionai_native">SocionAI Native</option>
          </select>
          <button
            type="submit"
            disabled={threatScanning || !threatUrl.trim()}
            className="rounded bg-[var(--brand-primary)] px-3 py-1.5 font-bold text-white disabled:opacity-50"
          >
            {threatScanning ? "Scanning..." : "Analyze URL"}
          </button>
        </form>

        {(urlThreatsQuery.data ?? []).length === 0 ? (
          <EmptyState
            title="No URL threat scans yet"
            description="Submit a suspicious URL above or ingest links via the SOAR webhook."
          />
        ) : (
          <div className="space-y-2 text-xs">
            {(urlThreatsQuery.data ?? []).map((scan) => (
              <div key={scan.id} className="rounded border p-2.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="min-w-0 flex-1">
                    <p className="truncate font-mono font-bold">{scan.submitted_url}</p>
                    <p className="opacity-75">
                      Verdict: <strong>{scan.verdict}</strong> · Score: {scan.risk_score}/100 ·
                      Severity: {scan.severity} · Engine: {scan.engine_used}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    {scan.related_incident_id ? (
                      <StatusBadge status="ACTIVE" />
                    ) : (
                      <button
                        type="button"
                        onClick={() => void handleEscalateThreat(scan.id)}
                        className="rounded border px-2 py-1 font-bold"
                      >
                        Escalate Threat
                      </button>
                    )}
                  </div>
                </div>
                <p className="mt-1 opacity-85">{scan.ai_summary}</p>
                {(scan.iocs_json?.domains?.length || scan.notified_channels_json.length > 0) && (
                  <p className="mt-1 font-mono text-[11px] opacity-70">
                    IOCs: {(scan.iocs_json?.domains ?? []).join(", ") || "none"} · Routed:{" "}
                    {scan.notified_channels_json.join(", ") || "log-only"}
                  </p>
                )}
              </div>
            ))}
          </div>
        )}
      </PulseCard>

      <AdminRoleSimulatorSection />

      <ConfirmDialog
        open={Boolean(pendingAction)}
        title={`Confirm ${pendingAction ?? ""}`}
        description={`Execute ${pendingAction ?? ""} on user ${targetUserId}? Active sessions will be invalidated immediately.`}
        destructive={pendingAction === "disable"}
        onCancel={() => setPendingAction(null)}
        onConfirm={() => void runSecurityAction()}
      />
    </div>
  );
}
