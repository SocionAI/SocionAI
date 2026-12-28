"use client";

import type {
  PlatformFeatureFlagDTO,
  PlatformMonitoringAlertDTO,
  PlatformTestRunDTO,
  PlatformTestSuiteCatalogDTO,
  PlatformUserDirectoryDTO,
  SupportTicketDTO,
} from "@socion/ts-types";
import { ApiClientError, DataTable, PulseCard, StatusBadge, apiRequest } from "@socion/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
import { useAdminSessionStore } from "@/store/session";

export function AdminOpsTelemetryPanel(): React.ReactElement {
  const accessToken = useAdminSessionStore((s) => s.accessToken);
  const user = useAdminSessionStore((s) => s.user);
  const queryClient = useQueryClient();

  const [subView, setSubView] = useState<
    "tests_monitoring" | "users_integrations" | "support_flags"
  >("tests_monitoring");
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const monitoringQuery = useQuery({
    queryKey: ["admin-monitoring", user?.id],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () =>
      (
        await apiRequest<{
          environment_tier: string;
          probes: { postgresql: { healthy: boolean; latency_ms: number }; redis: { healthy: boolean; latency_ms: number } };
          celery_queues: Record<string, number>;
          open_alerts_count: number;
          alerts: PlatformMonitoringAlertDTO[];
        }>("/api/v1/platform/monitoring", { accessToken })
      ).data,
  });

  const testsQuery = useQuery({
    queryKey: ["admin-tests", user?.id],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () =>
      (
        await apiRequest<{
          catalog: PlatformTestSuiteCatalogDTO[];
          runs: PlatformTestRunDTO[];
        }>("/api/v1/platform/tests", { accessToken })
      ).data,
  });

  const usersQuery = useQuery({
    queryKey: ["admin-users-dir", user?.id],
    enabled: Boolean(user?.is_platform_admin && subView === "users_integrations"),
    queryFn: async () =>
      (
        await apiRequest<PlatformUserDirectoryDTO>("/api/v1/platform/admin/users", {
          accessToken,
        })
      ).data,
  });

  const integrationsQuery = useQuery({
    queryKey: ["admin-integrations-summary", user?.id],
    enabled: Boolean(user?.is_platform_admin && subView === "users_integrations"),
    queryFn: async () =>
      (
        await apiRequest<{
          total_providers: number;
          total_connections: number;
          connected_connections: number;
          attention_connections: number;
          failed_webhook_events: number;
          providers: Array<{
            provider_key: string;
            name: string;
            category: string;
            total_connections: number;
            connected_connections: number;
            attention_connections: number;
          }>;
        }>("/api/v1/integrations/admin/overview", { accessToken })
      ).data,
  });

  const flagsQuery = useQuery({
    queryKey: ["admin-feature-flags", user?.id],
    enabled: Boolean(user?.is_platform_admin && subView === "support_flags"),
    queryFn: async () =>
      (
        await apiRequest<PlatformFeatureFlagDTO[]>("/api/v1/platform/feature-flags", {
          accessToken,
        })
      ).data,
  });

  const supportQuery = useQuery({
    queryKey: ["admin-support-tickets", user?.id],
    enabled: Boolean(user?.is_platform_admin && subView === "support_flags"),
    queryFn: async () =>
      (
        await apiRequest<SupportTicketDTO[]>("/api/v1/platform/admin/support-tickets", {
          accessToken,
        })
      ).data,
  });

  const handleToggleFlag = async (flag: PlatformFeatureFlagDTO): Promise<void> => {
    setFeedback(null);
    setErrorMsg(null);
    try {
      await apiRequest("/api/v1/platform/feature-flags", {
        method: "PUT",
        accessToken,
        includeIdempotencyKey: true,
        body: {
          flag_key: flag.flag_key,
          environment_key: flag.environment_key,
          display_name: flag.display_name,
          is_enabled: !flag.is_enabled,
          rollout_percentage: !flag.is_enabled ? 100 : 0,
        },
      });
      setFeedback(`Updated flag ${flag.flag_key} (${flag.environment_key}).`);
      await queryClient.invalidateQueries({ queryKey: ["admin-feature-flags"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Flag update failed.");
    }
  };

  const handleTransitionAlert = async (alertId: string, action: "acknowledge" | "resolve"): Promise<void> => {
    try {
      await apiRequest(`/api/v1/platform/monitoring/alerts/${alertId}/${action}`, {
        method: "POST",
        accessToken,
        includeIdempotencyKey: true,
      });
      await queryClient.invalidateQueries({ queryKey: ["admin-monitoring"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Alert update failed.");
    }
  };

  return (
    <div className="space-y-6" data-testid="admin-ops-telemetry-panel">
      <div className="flex flex-wrap gap-2">
        {(
          [
            ["tests_monitoring", "Tests & Live Monitoring"],
            ["users_integrations", "Users, Roles & Integrations"],
            ["support_flags", "Feature Flags & Support"],
          ] as const
        ).map(([key, label]) => (
          <button
            key={key}
            type="button"
            onClick={() => setSubView(key)}
            className={`rounded-[6px] px-3.5 py-1.5 text-xs font-bold uppercase ${
              subView === key
                ? "bg-[var(--brand-primary)] text-white"
                : "bg-white text-[var(--brand-ink)] dark:bg-[#090D16] dark:text-white"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {feedback && (
        <p className="rounded bg-[#E6F4EA] px-4 py-2 text-xs font-bold text-[#137333]">
          {feedback}
        </p>
      )}
      {errorMsg && (
        <p className="rounded bg-[var(--brand-primary)] px-4 py-2 text-xs font-bold text-white">{errorMsg}</p>
      )}

      {subView === "tests_monitoring" && (
        <>
          <PulseCard
            variant="default"
            eyebrow="MONITORING & CELERY TELEMETRY"
            title="Live Service Latency, Queue Depth & Alert Stream"
          
        hint={{
          what: "Displays and manages live service latency, queue depth & alert stream controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes live service latency, queue depth & alert stream governance and day-to-day workflow execution.",
        }}
      >
            {monitoringQuery.data && (
              <div className="space-y-4">
                <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-6">
                  <div className="rounded border p-3 text-xs">
                    <p className="font-bold uppercase opacity-70">PostgreSQL 16</p>
                    <p className="mt-1 font-mono font-bold">
                      {monitoringQuery.data.probes.postgresql.latency_ms} ms
                    </p>
                    <StatusBadge
                      status={monitoringQuery.data.probes.postgresql.healthy ? "HEALTHY" : "UNHEALTHY"}
                    />
                  </div>
                  <div className="rounded border p-3 text-xs">
                    <p className="font-bold uppercase opacity-70">Redis 7.2</p>
                    <p className="mt-1 font-mono font-bold">
                      {monitoringQuery.data.probes.redis.latency_ms} ms
                    </p>
                    <StatusBadge
                      status={monitoringQuery.data.probes.redis.healthy ? "HEALTHY" : "UNHEALTHY"}
                    />
                  </div>
                  {Object.entries(monitoringQuery.data.celery_queues).map(([q, depth]) => (
                    <div key={q} className="rounded border p-3 text-xs">
                      <p className="font-bold uppercase opacity-70">Queue: {q}</p>
                      <p className="mt-1 text-lg font-bold">{depth}</p>
                    </div>
                  ))}
                </div>

                {monitoringQuery.data.alerts.length > 0 && (
                  <div className="space-y-2">
                    <h4 className="text-xs font-bold uppercase">Active Alerts</h4>
                    {monitoringQuery.data.alerts.map((a) => (
                      <div
                        key={a.id}
                        className="flex flex-wrap items-center justify-between gap-2 rounded border p-2.5 text-xs"
                      >
                        <div>
                          <span className="font-bold">[{a.severity}]</span> {a.title} ({a.environment_key})
                        </div>
                        <div className="flex items-center gap-2">
                          <StatusBadge status={a.status} />
                          {a.status === "OPEN" && (
                            <button
                              type="button"
                              onClick={() => void handleTransitionAlert(a.id, "acknowledge")}
                              className="rounded border px-2 py-0.5 font-bold"
                            >
                              Acknowledge
                            </button>
                          )}
                          {a.status !== "RESOLVED" && (
                            <button
                              type="button"
                              onClick={() => void handleTransitionAlert(a.id, "resolve")}
                              className="rounded bg-[#137333] px-2 py-0.5 font-bold text-white"
                            >
                              Resolve
                            </button>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </PulseCard>

          <PulseCard variant="cream" eyebrow="TEST GATES" title="Test Suite Catalog & Executions"
        hint={{
          what: "Displays and manages test suite catalog & executions controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes test suite catalog & executions governance and day-to-day workflow execution.",
        }}
      >
            <div className="grid gap-3 md:grid-cols-2">
              {(testsQuery.data?.catalog ?? []).map((s) => (
                <div
                  key={s.suite_key}
                  className="rounded border border-[#CBD5E1] bg-white p-3 text-xs dark:border-[#334155] dark:bg-[var(--brand-ink)]"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-bold">{s.display_name}</span>
                    <StatusBadge status={s.blocks_prod ? "MANDATORY" : "READY"} />
                  </div>
                  <p className="mt-1 font-mono text-[11px] opacity-75">{s.command}</p>
                </div>
              ))}
            </div>
          </PulseCard>
        </>
      )}

      {subView === "users_integrations" && (
        <>
          <PulseCard variant="default" eyebrow="RBAC DIRECTORY" title="Platform Users & Admin Roles"
        hint={{
          what: "Displays and manages platform users & admin roles controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes platform users & admin roles governance and day-to-day workflow execution.",
        }}
      >
            <DataTable
              testId="admin-ops-users-table"
              exportFilename="platform-users-directory"
              isLoading={usersQuery.isLoading}
              rows={usersQuery.data?.items ?? []}
              rowKey={(u) => u.id}
              columns={[
                {
                  key: "email",
                  header: "Email",
                  exportValue: (u) => u.email,
                  render: (u) => <span className="font-mono text-xs">{u.email}</span>,
                },
                {
                  key: "full_name",
                  header: "Name",
                  exportValue: (u) => u.full_name,
                  render: (u) => u.full_name,
                },
                {
                  key: "platform_role",
                  header: "Platform Role",
                  exportValue: (u) => u.platform_role || "CUSTOMER",
                  render: (u) => u.platform_role || "CUSTOMER",
                },
                {
                  key: "organizations_count",
                  header: "Orgs",
                  exportValue: (u) => u.organizations_count,
                  render: (u) => u.organizations_count,
                },
                {
                  key: "status",
                  header: "Status",
                  exportValue: (u) => (u.is_active ? "ACTIVE" : "SUSPENDED"),
                  render: (u) => (
                    <StatusBadge status={u.is_active ? "ACTIVE" : "SUSPENDED"} />
                  ),
                },
              ]}
            />
          </PulseCard>

          <PulseCard
            variant="cream"
            eyebrow="FLEET INTEGRATIONS"
            title="Provider Connection Health Across Platform"
          
        hint={{
          what: "Displays and manages provider connection health across platform controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes provider connection health across platform governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
            <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
              {(integrationsQuery.data?.providers ?? []).map((p) => (
                <div
                  key={p.provider_key}
                  className="rounded border bg-white p-3 text-xs dark:bg-[var(--brand-ink)]"
                >
                  <p className="font-bold">{p.name}</p>
                  <p className="opacity-70">{p.category}</p>
                  <p className="mt-1">
                    Connected: <strong>{p.connected_connections}</strong> / {p.total_connections} (
                    {p.attention_connections} attention)
                  </p>
                </div>
              ))}
            </div>
          </PulseCard>
        </>
      )}

      {subView === "support_flags" && (
        <>
          <PulseCard variant="default" eyebrow="CONFIGURATION" title="Environment Feature Flags"
        hint={{
          what: "Displays and manages environment feature flags controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes environment feature flags governance and day-to-day workflow execution.",
        }}
      >
            <div className="space-y-2">
              {(flagsQuery.data ?? []).map((f) => (
                <div
                  key={f.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded border p-2.5 text-xs"
                >
                  <div>
                    <span className="font-bold">{f.display_name}</span>{" "}
                    <span className="font-mono opacity-70">
                      ({f.flag_key} @ {f.environment_key})
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge status={f.is_enabled ? "ACTIVE" : "PAUSED"} />
                    <button
                      type="button"
                      onClick={() => void handleToggleFlag(f)}
                      className="rounded bg-[var(--brand-ink)] px-2.5 py-1 text-[10px] font-bold text-white"
                    >
                      Toggle
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </PulseCard>

          <PulseCard variant="cream" eyebrow="SUPPORT DESK" title="Tenant Support & Diagnostic Cases"
        hint={{
          what: "Displays and manages tenant support & diagnostic cases controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes tenant support & diagnostic cases governance and day-to-day workflow execution.",
        }}
      >
            {(supportQuery.data ?? []).length === 0 ? (
              <p className="text-xs opacity-70">No open customer support tickets.</p>
            ) : (
              <div className="space-y-2">
                {(supportQuery.data ?? []).map((t) => (
                  <div key={t.id} className="rounded border bg-white p-3 text-xs dark:bg-[var(--brand-ink)]">
                    <div className="flex items-center justify-between">
                      <span className="font-bold">
                        [{t.ticket_number}] {t.subject}
                      </span>
                      <StatusBadge status={t.status} />
                    </div>
                    <p className="mt-1 opacity-75">{t.description}</p>
                  </div>
                ))}
              </div>
            )}
          </PulseCard>
        </>
      )}
    </div>
  );
}
