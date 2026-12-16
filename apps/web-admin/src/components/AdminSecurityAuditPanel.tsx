"use client";

import type {
  ConsolidatedAuditRecordDTO,
  PlatformSecurityEventDTO,
} from "@damco/ts-types";
import {
  ApiClientError,
  ConfirmDialog,
  EmptyState,
  PulseCard,
  SearchableSelect,
  SearchInput,
  StatusBadge,
  apiRequest,
} from "@damco/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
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
        <p className="rounded bg-[#E32200] px-4 py-2 text-xs font-bold text-white">{errorMsg}</p>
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
            className="rounded border px-2.5 py-1.5 font-mono dark:bg-[#100D08]"
          />
          <input
            type="text"
            value={actionReason}
            onChange={(e) => setActionReason(e.target.value)}
            placeholder="Audit reason (min 4 chars)..."
            className="rounded border px-2.5 py-1.5 dark:bg-[#100D08]"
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
              className="rounded bg-[#E32200] px-2.5 py-1.5 font-bold text-white disabled:opacity-50"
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
            className="rounded border px-2.5 py-2 dark:bg-[#100D08]"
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
