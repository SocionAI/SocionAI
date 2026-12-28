"use client";

import type {
  PlatformAlertRuleDTO,
  PlatformIncidentDTO,
  PlatformMaintenanceAnnouncementDTO,
} from "@socion/ts-types";
import { ApiClientError, EmptyState, PulseCard, SearchableSelect, StatusBadge, apiRequest } from "@socion/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
import { useAdminSessionStore } from "@/store/session";

export function AdminIncidentsAlertsPanel(): React.ReactElement {
  const accessToken = useAdminSessionStore((s) => s.accessToken);
  const user = useAdminSessionStore((s) => s.user);
  const queryClient = useQueryClient();

  const [environmentKey, setEnvironmentKey] = useState<"DEV" | "QA" | "PROD">("DEV");
  const [title, setTitle] = useState("");
  const [category, setCategory] = useState("API_FAILURE");
  const [severity, setSeverity] = useState("SEV3_MEDIUM");
  const [summary, setSummary] = useState("");
  const [customerVisible, setCustomerVisible] = useState(false);

  const [maintTitle, setMaintTitle] = useState("");
  const [maintMsg, setMaintMsg] = useState("");
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const incidentsQuery = useQuery({
    queryKey: ["admin-incidents", user?.id],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () =>
      (await apiRequest<PlatformIncidentDTO[]>("/api/v1/platform/incidents", { accessToken })).data,
  });

  const alertRulesQuery = useQuery({
    queryKey: ["admin-alert-rules", user?.id],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () =>
      (
        await apiRequest<PlatformAlertRuleDTO[]>("/api/v1/platform/monitoring/alert-rules", {
          accessToken,
        })
      ).data,
  });

  const maintQuery = useQuery({
    queryKey: ["admin-maintenance", user?.id],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () =>
      (
        await apiRequest<PlatformMaintenanceAnnouncementDTO[]>("/api/v1/platform/maintenance", {
          accessToken,
        })
      ).data,
  });

  const handleCreateIncident = async (e: React.FormEvent<HTMLFormElement>): Promise<void> => {
    e.preventDefault();
    setFeedback(null);
    setErrorMsg(null);
    try {
      const res = await apiRequest<{ incident: PlatformIncidentDTO; deduplicated: boolean }>(
        "/api/v1/platform/incidents",
        {
          method: "POST",
          accessToken,
          includeIdempotencyKey: true,
          body: {
            environment_key: environmentKey,
            title,
            category,
            severity,
            summary,
            is_customer_visible: customerVisible,
            customer_summary: customerVisible ? summary : null,
          },
        },
      );
      setTitle("");
      setSummary("");
      setFeedback(
        res.data.deduplicated
          ? `Linked to existing open incident ${res.data.incident.incident_number}.`
          : `Created incident ${res.data.incident.incident_number}.`,
      );
      await queryClient.invalidateQueries({ queryKey: ["admin-incidents"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to create incident.");
    }
  };

  const handleTransitionIncident = async (id: string, nextStatus: string): Promise<void> => {
    setErrorMsg(null);
    try {
      await apiRequest(`/api/v1/platform/incidents/${id}`, {
        method: "PATCH",
        accessToken,
        includeIdempotencyKey: true,
        body: { status: nextStatus },
      });
      await queryClient.invalidateQueries({ queryKey: ["admin-incidents"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Status transition failed.");
    }
  };

  const handlePublishMaintenance = async (e: React.FormEvent<HTMLFormElement>): Promise<void> => {
    e.preventDefault();
    setFeedback(null);
    setErrorMsg(null);
    const now = new Date();
    const end = new Date(now.getTime() + 60 * 60 * 1000);
    try {
      await apiRequest("/api/v1/platform/maintenance", {
        method: "POST",
        accessToken,
        includeIdempotencyKey: true,
        body: {
          environment_key: environmentKey,
          title: maintTitle,
          message: maintMsg,
          status: "SCHEDULED",
          affected_services: ["backend-api"],
          scheduled_start_at: now.toISOString(),
          scheduled_end_at: end.toISOString(),
          is_public: true,
        },
      });
      setMaintTitle("");
      setMaintMsg("");
      setFeedback("Published maintenance announcement to public status feed.");
      await queryClient.invalidateQueries({ queryKey: ["admin-maintenance"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to schedule maintenance.");
    }
  };

  return (
    <div className="space-y-6" data-testid="admin-incidents-alerts-panel">
      {feedback && (
        <p className="rounded bg-[#E6F4EA] px-4 py-2 text-xs font-bold text-[#137333]">
          {feedback}
        </p>
      )}
      {errorMsg && (
        <p className="rounded bg-[var(--brand-primary)] px-4 py-2 text-xs font-bold text-white">{errorMsg}</p>
      )}

      <PulseCard eyebrow="INCIDENT MANAGEMENT" title="Declare & Track Operational Incidents"
        hint={{
          what: "Displays and manages declare & track operational incidents controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes declare & track operational incidents governance and day-to-day workflow execution.",
        }}
      >
        <form onSubmit={(e) => void handleCreateIncident(e)} className="grid gap-3 md:grid-cols-3 text-xs">
          <input
            type="text"
            required
            minLength={4}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Incident title..."
            className="rounded border px-3 py-2 dark:bg-[var(--brand-ink)]"
          />
          <SearchableSelect
            label="Environment"
            value={environmentKey}
            onChange={(v) => setEnvironmentKey(v as "DEV" | "QA" | "PROD")}
            testId="admin-incident-env-select"
            options={[
              { value: "DEV", label: "DEV" },
              { value: "QA", label: "QA" },
              { value: "PROD", label: "PROD" },
            ]}
          />
          <SearchableSelect
            label="Category"
            value={category}
            onChange={setCategory}
            testId="admin-incident-category-select"
            options={[
              "APPLICATION_OUTAGE",
              "API_FAILURE",
              "DATABASE_ISSUE",
              "INTEGRATION_FAILURE",
              "SECURITY_INCIDENT",
              "PERFORMANCE_DEGRADATION",
              "BACKGROUND_JOB_FAILURE",
              "EMAIL_DELIVERY_FAILURE",
              "STORAGE_ISSUE",
              "DEPLOYMENT_FAILURE",
            ].map((c) => ({ value: c, label: c }))}
          />
          <SearchableSelect
            label="Severity"
            value={severity}
            onChange={setSeverity}
            testId="admin-incident-severity-select"
            options={["SEV1_CRITICAL", "SEV2_HIGH", "SEV3_MEDIUM", "SEV4_LOW"].map((s) => ({
              value: s,
              label: s,
            }))}
          />
          <textarea
            required
            minLength={5}
            rows={2}
            value={summary}
            onChange={(e) => setSummary(e.target.value)}
            placeholder="Impact summary..."
            className="rounded border px-3 py-2 md:col-span-2 dark:bg-[var(--brand-ink)]"
          />
          <div className="flex flex-col justify-between gap-2">
            <label className="inline-flex items-center gap-2 font-bold">
              <input
                type="checkbox"
                checked={customerVisible}
                onChange={(e) => setCustomerVisible(e.target.checked)}
              />
              Publish to Status Page
            </label>
            <button
              type="submit"
              className="rounded-[6px] bg-[var(--brand-primary)] px-4 py-2 font-bold uppercase text-white"
            >
              Create Incident
            </button>
          </div>
        </form>

        <div className="mt-5 space-y-2 text-xs">
          {(incidentsQuery.data ?? []).length === 0 ? (
            <EmptyState title="No incidents recorded" description="Declared and alert-generated incidents appear here." />
          ) : (
            (incidentsQuery.data ?? []).map((inc) => (
              <div
                key={inc.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded border p-3"
              >
                <div>
                  <p className="font-bold">
                    [{inc.incident_number}] {inc.title} · {inc.severity}
                  </p>
                  <p className="opacity-75">{inc.summary}</p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <StatusBadge status={inc.status} />
                  {inc.status === "DETECTED" && (
                    <button
                      type="button"
                      onClick={() => void handleTransitionIncident(inc.id, "ACKNOWLEDGED")}
                      className="rounded border px-2 py-1 font-bold"
                    >
                      Acknowledge
                    </button>
                  )}
                  {inc.status === "ACKNOWLEDGED" && (
                    <button
                      type="button"
                      onClick={() => void handleTransitionIncident(inc.id, "INVESTIGATING")}
                      className="rounded border px-2 py-1 font-bold"
                    >
                      Investigate
                    </button>
                  )}
                  {!["RESOLVED", "CLOSED"].includes(inc.status) && (
                    <button
                      type="button"
                      onClick={() => void handleTransitionIncident(inc.id, "RESOLVED")}
                      className="rounded bg-[#137333] px-2 py-1 font-bold text-white"
                    >
                      Resolve
                    </button>
                  )}
                  {inc.status === "RESOLVED" && (
                    <button
                      type="button"
                      onClick={() => void handleTransitionIncident(inc.id, "CLOSED")}
                      className="rounded bg-[var(--brand-ink)] px-2 py-1 font-bold text-white"
                    >
                      Close
                    </button>
                  )}
                </div>
              </div>
            ))
          )}
        </div>
      </PulseCard>

      <div className="grid gap-6 lg:grid-cols-2">
        <PulseCard eyebrow="ALERT RULES" title="Threshold & Deduplication Policies"
        hint={{
          what: "Displays and manages threshold & deduplication policies controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes threshold & deduplication policies governance and day-to-day workflow execution.",
        }}
      >
          {(alertRulesQuery.data ?? []).length === 0 ? (
            <EmptyState title="No custom alert rules" description="Configure rules via /api/v1/platform/monitoring/alert-rules." />
          ) : (
            <div className="space-y-2 text-xs">
              {(alertRulesQuery.data ?? []).map((rule) => (
                <div key={rule.id} className="flex items-center justify-between rounded border p-2.5">
                  <div>
                    <p className="font-bold">{rule.name}</p>
                    <p className="opacity-70">
                      {rule.condition_type} &gt; {rule.threshold_value} · cooldown{" "}
                      {rule.cooldown_seconds}s
                    </p>
                  </div>
                  <StatusBadge status={rule.is_enabled ? "ACTIVE" : "PAUSED"} />
                </div>
              ))}
            </div>
          )}
        </PulseCard>

        <PulseCard eyebrow="STATUS PAGE & MAINTENANCE" title="Scheduled Maintenance Notices"
        hint={{
          what: "Displays and manages scheduled maintenance notices controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes scheduled maintenance notices governance and day-to-day workflow execution.",
        }}
      >
          <form onSubmit={(e) => void handlePublishMaintenance(e)} className="mb-4 space-y-2 text-xs">
            <input
              type="text"
              required
              minLength={4}
              value={maintTitle}
              onChange={(e) => setMaintTitle(e.target.value)}
              placeholder="Maintenance title..."
              className="w-full rounded border px-3 py-2 dark:bg-[var(--brand-ink)]"
            />
            <textarea
              required
              minLength={5}
              rows={2}
              value={maintMsg}
              onChange={(e) => setMaintMsg(e.target.value)}
              placeholder="Customer-safe notice..."
              className="w-full rounded border px-3 py-2 dark:bg-[var(--brand-ink)]"
            />
            <button
              type="submit"
              className="rounded-[6px] bg-[var(--brand-ink)] px-3 py-1.5 font-bold uppercase text-white dark:bg-white dark:text-[var(--brand-ink)]"
            >
              Schedule Public Maintenance
            </button>
          </form>
          <div className="space-y-2 text-xs">
            {(maintQuery.data ?? []).map((m) => (
              <div key={m.id} className="flex items-center justify-between rounded border p-2.5">
                <div>
                  <p className="font-bold">{m.title}</p>
                  <p className="opacity-70">{m.message}</p>
                </div>
                <StatusBadge status={m.status} />
              </div>
            ))}
          </div>
        </PulseCard>
      </div>
    </div>
  );
}
