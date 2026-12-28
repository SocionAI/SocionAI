"use client";

import type {
  ApmSummaryDTO,
  InfrastructureTelemetryDTO,
  OperationalLogQueryResultDTO,
  ServiceProbeDTO,
} from "@socion/ts-types";
import { DataTable, EmptyState, PulseCard, SearchableSelect, SearchInput, StatusBadge, apiRequest } from "@socion/ui";
import { useQuery } from "@tanstack/react-query";
import React, { useState } from "react";
import { useAdminSessionStore } from "@/store/session";

export function AdminMonitoringLogsPanel(): React.ReactElement {
  const accessToken = useAdminSessionStore((s) => s.accessToken);
  const user = useAdminSessionStore((s) => s.user);
  const [subView, setSubView] = useState<"services" | "infra" | "apm" | "logs">("services");
  const [forceRefreshCount, setForceRefreshCount] = useState(0);

  // APM filters
  const [apmEnv, setApmEnv] = useState("");
  const [apmApp, setApmApp] = useState("");
  const [apmEndpoint, setApmEndpoint] = useState("");
  const [apmMinutes, setApmMinutes] = useState(60);

  // Log filters
  const [logSearch, setLogSearch] = useState("");
  const [logCategory, setLogCategory] = useState("");
  const [logSeverity, setLogSeverity] = useState("");
  const [logCorrelation, setLogCorrelation] = useState("");

  const servicesQuery = useQuery({
    queryKey: ["admin-services-health", user?.id, forceRefreshCount],
    enabled: Boolean(user?.is_platform_admin && subView === "services"),
    queryFn: async () =>
      (
        await apiRequest<{
          environment_key: string;
          probe_interval_seconds: number;
          cached: boolean;
          services: ServiceProbeDTO[];
        }>(`/api/v1/platform/monitoring/services?force_refresh=${forceRefreshCount > 0}`, {
          accessToken,
        })
      ).data,
  });

  const infraQuery = useQuery({
    queryKey: ["admin-infra-metrics", user?.id],
    enabled: Boolean(user?.is_platform_admin && subView === "infra"),
    queryFn: async () =>
      (
        await apiRequest<InfrastructureTelemetryDTO>(
          "/api/v1/platform/monitoring/infrastructure",
          { accessToken },
        )
      ).data,
  });

  const apmQuery = useQuery({
    queryKey: ["admin-apm", user?.id, apmEnv, apmApp, apmEndpoint, apmMinutes],
    enabled: Boolean(user?.is_platform_admin && subView === "apm"),
    queryFn: async () => {
      const qs = new URLSearchParams({ minutes: String(apmMinutes) });
      if (apmEnv) qs.set("environment_key", apmEnv);
      if (apmApp) qs.set("application", apmApp);
      if (apmEndpoint) qs.set("endpoint", apmEndpoint);
      return (
        await apiRequest<ApmSummaryDTO>(`/api/v1/platform/monitoring/apm?${qs.toString()}`, {
          accessToken,
        })
      ).data;
    },
  });

  const logsQuery = useQuery({
    queryKey: ["admin-logs", user?.id, logSearch, logCategory, logSeverity, logCorrelation],
    enabled: Boolean(user?.is_platform_admin && subView === "logs"),
    queryFn: async () => {
      const qs = new URLSearchParams({ limit: "100" });
      if (logSearch) qs.set("search", logSearch);
      if (logCategory) qs.set("log_category", logCategory);
      if (logSeverity) qs.set("severity", logSeverity);
      if (logCorrelation) qs.set("correlation_id", logCorrelation);
      return (
        await apiRequest<OperationalLogQueryResultDTO>(
          `/api/v1/platform/logs?${qs.toString()}`,
          { accessToken },
        )
      ).data;
    },
  });

  return (
    <div className="space-y-6" data-testid="admin-monitoring-logs-panel">
      <div className="flex flex-wrap gap-2">
        {(
          [
            ["services", "Service Health & Discovery"],
            ["infra", "Infrastructure & Resources"],
            ["apm", "Application Performance (APM)"],
            ["logs", "Centralized Redacted Logs"],
          ] as const
        ).map(([k, label]) => (
          <button
            key={k}
            type="button"
            onClick={() => setSubView(k)}
            className={`rounded-[6px] px-3.5 py-1.5 text-xs font-bold uppercase ${
              subView === k
                ? "bg-[var(--brand-primary)] text-white"
                : "bg-white text-[var(--brand-ink)] dark:bg-[#090D16] dark:text-white"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {subView === "services" && (
        <PulseCard
          eyebrow="SERVICE DISCOVERY & PROBES"
          title="Live Repository Service Health"
          actions={
            <button
              type="button"
              onClick={() => setForceRefreshCount((c) => c + 1)}
              className="rounded-[6px] bg-[var(--brand-ink)] px-3 py-1.5 text-xs font-bold uppercase text-white dark:bg-white dark:text-[var(--brand-ink)]"
            >
              Run Fresh Probes
            </button>
          }
        
        hint={{
          what: "Displays and manages live repository service health controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes live repository service health governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
          {servicesQuery.data ? (
            <div className="space-y-3">
              <p className="text-xs opacity-75">
                Environment: <strong>{servicesQuery.data.environment_key}</strong> ·
                Configured Probe Interval:{" "}
                <strong>{servicesQuery.data.probe_interval_seconds}s</strong> ·{" "}
                {servicesQuery.data.cached ? "Cached within interval" : "Freshly probed"}
              </p>
              <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
                {servicesQuery.data.services.map((svc) => (
                  <div
                    key={svc.service_key}
                    className="rounded-[8px] border border-[#CBD5E1] p-3.5 text-xs dark:border-[#334155]"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-bold">{svc.service_name}</span>
                      <StatusBadge status={svc.status} />
                    </div>
                    <p className="mt-1 opacity-75">{svc.details}</p>
                    <div className="mt-2 flex flex-wrap gap-3 font-mono text-[11px] opacity-75">
                      <span>
                        Latency:{" "}
                        {svc.response_time_ms != null ? `${svc.response_time_ms}ms` : "N/A"}
                      </span>
                      {svc.queue_depth != null && <span>Queue: {svc.queue_depth}</span>}
                      {svc.error_rate_pct != null && <span>Err: {svc.error_rate_pct}%</span>}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <p className="text-xs opacity-75">Loading service probes...</p>
          )}
        </PulseCard>
      )}

      {subView === "infra" && (
        <PulseCard
          eyebrow="INFRASTRUCTURE TELEMETRY"
          title="Resource & Capacity Visibility"
        
        hint={{
          what: "Displays and manages resource & capacity visibility controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes resource & capacity visibility governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
          {infraQuery.data ? (
            <div className="grid gap-4 md:grid-cols-3 text-xs">
              <div className="rounded border p-4">
                <p className="font-bold uppercase">Disk Storage</p>
                {infraQuery.data.disk.available ? (
                  <p className="mt-2">
                    {infraQuery.data.disk.used_gb} GB / {infraQuery.data.disk.total_gb} GB (
                    {infraQuery.data.disk.used_pct}%)
                  </p>
                ) : (
                  <p className="mt-2 text-[#B36B00]">{infraQuery.data.disk.reason}</p>
                )}
              </div>
              <div className="rounded border p-4">
                <p className="font-bold uppercase">PostgreSQL 16</p>
                {infraQuery.data.database.available ? (
                  <p className="mt-2">
                    Connections: {infraQuery.data.database.active_connections} · Size:{" "}
                    {infraQuery.data.database.database_size_mb} MB
                  </p>
                ) : (
                  <p className="mt-2 text-[#B36B00]">{infraQuery.data.database.reason}</p>
                )}
              </div>
              <div className="rounded border p-4">
                <p className="font-bold uppercase">Redis 7.2 Memory</p>
                {infraQuery.data.redis.available ? (
                  <p className="mt-2">
                    Memory: {infraQuery.data.redis.used_memory_human} (
                    {infraQuery.data.redis.used_memory_mb} MB)
                  </p>
                ) : (
                  <p className="mt-2 text-[#B36B00]">{infraQuery.data.redis.reason}</p>
                )}
              </div>
              <div className="rounded border p-4">
                <p className="font-bold uppercase">Host CPU (Unavailable)</p>
                <p className="mt-2 opacity-75">{infraQuery.data.cpu.reason}</p>
              </div>
              <div className="rounded border p-4">
                <p className="font-bold uppercase">Host Memory (Unavailable)</p>
                <p className="mt-2 opacity-75">{infraQuery.data.memory.reason}</p>
              </div>
              <div className="rounded border p-4">
                <p className="font-bold uppercase">Worker Utilization</p>
                <p className="mt-2 opacity-75">
                  {infraQuery.data.worker_utilization.reason} (
                  {infraQuery.data.worker_utilization.tracked_recent_jobs} tracked)
                </p>
              </div>
            </div>
          ) : (
            <p className="text-xs opacity-75">Loading infrastructure telemetry...</p>
          )}
        </PulseCard>
      )}

      {subView === "apm" && (
        <PulseCard eyebrow="APPLICATION PERFORMANCE" title="Latency, Throughput & Slow Endpoints"
        hint={{
          what: "Displays and manages latency, throughput & slow endpoints controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes latency, throughput & slow endpoints governance and day-to-day workflow execution.",
        }}
      >
          <div className="mb-4 flex flex-wrap gap-2 text-xs">
            <select
              aria-label="Filter APM environment"
              value={apmEnv}
              onChange={(e) => setApmEnv(e.target.value)}
              className="rounded border px-2 py-1.5 dark:bg-[var(--brand-ink)]"
            >
              <option value="">All Environments</option>
              <option value="DEV">DEV</option>
              <option value="QA">QA</option>
              <option value="PROD">PROD</option>
            </select>
            <select
              aria-label="Filter APM application"
              value={apmApp}
              onChange={(e) => setApmApp(e.target.value)}
              className="rounded border px-2 py-1.5 dark:bg-[var(--brand-ink)]"
            >
              <option value="">All Apps</option>
              <option value="backend">backend</option>
              <option value="web-admin">web-admin</option>
              <option value="web-customer">web-customer</option>
            </select>
            <input
              type="text"
              value={apmEndpoint}
              onChange={(e) => setApmEndpoint(e.target.value)}
              placeholder="Endpoint filter..."
              className="rounded border px-2.5 py-1.5 dark:bg-[var(--brand-ink)]"
            />
            <select
              aria-label="APM time window"
              value={apmMinutes}
              onChange={(e) => setApmMinutes(Number(e.target.value))}
              className="rounded border px-2 py-1.5 dark:bg-[var(--brand-ink)]"
            >
              <option value={15}>Last 15m</option>
              <option value={60}>Last 1h</option>
              <option value={360}>Last 6h</option>
              <option value={1440}>Last 24h</option>
            </select>
          </div>
          {apmQuery.data && (
            <div className="space-y-4">
              <div className="grid gap-3 sm:grid-cols-4 text-xs">
                <div className="rounded border p-3">
                  <p className="opacity-70">Request Volume</p>
                  <p className="text-lg font-bold">{apmQuery.data.request_volume}</p>
                </div>
                <div className="rounded border p-3">
                  <p className="opacity-70">Error Rate</p>
                  <p className="text-lg font-bold">{apmQuery.data.error_rate_pct}%</p>
                </div>
                <div className="rounded border p-3">
                  <p className="opacity-70">Avg Latency</p>
                  <p className="text-lg font-bold">{apmQuery.data.avg_latency_ms} ms</p>
                </div>
                <div className="rounded border p-3">
                  <p className="opacity-70">P95 Latency</p>
                  <p className="text-lg font-bold">{apmQuery.data.p95_latency_ms} ms</p>
                </div>
              </div>
              <DataTable
                testId="admin-apm-slow-endpoints-table"
                exportFilename="apm-slow-endpoints"
                rows={apmQuery.data.slow_endpoints}
                rowKey={(ep) => ep.endpoint}
                emptyTitle="No APM samples in window"
                emptyDescription="Traffic metrics populate automatically as requests arrive."
                columns={[
                  {
                    key: "endpoint",
                    header: "Endpoint",
                    exportValue: (ep) => ep.endpoint,
                    render: (ep) => <span className="font-mono text-xs">{ep.endpoint}</span>,
                  },
                  {
                    key: "requests",
                    header: "Requests",
                    exportValue: (ep) => ep.requests,
                    render: (ep) => ep.requests,
                  },
                  {
                    key: "errors",
                    header: "Errors",
                    exportValue: (ep) => ep.errors,
                    render: (ep) => ep.errors,
                  },
                  {
                    key: "avg_ms",
                    header: "Avg ms",
                    exportValue: (ep) => ep.avg_ms,
                    render: (ep) => ep.avg_ms,
                  },
                  {
                    key: "max_ms",
                    header: "Max ms",
                    exportValue: (ep) => ep.max_ms,
                    render: (ep) => ep.max_ms,
                  },
                ]}
              />
            </div>
          )}
        </PulseCard>
      )}

      {subView === "logs" && (
        <PulseCard eyebrow="CENTRALIZED LOGGING" title="Redacted Operational Log Stream"
        hint={{
          what: "Displays and manages redacted operational log stream controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes redacted operational log stream governance and day-to-day workflow execution.",
        }}
      >
          <div className="mb-4 flex flex-wrap items-center gap-2 text-xs">
            <div className="min-w-[220px] flex-1">
              <SearchInput
                value={logSearch}
                onChange={setLogSearch}
                placeholder="Search redacted messages..."
              />
            </div>
            <SearchableSelect
              label="Category"
              value={logCategory}
              onChange={setLogCategory}
              placeholder="All Categories"
              testId="admin-log-category-select"
              className="min-w-[160px]"
              options={[
                { value: "", label: "All Categories" },
                ...["APP", "API", "WORKER", "INTEGRATION", "AUTH", "SECURITY", "DEPLOYMENT", "DATABASE"].map(
                  (c) => ({ value: c, label: c }),
                ),
              ]}
            />
            <SearchableSelect
              label="Severity"
              value={logSeverity}
              onChange={setLogSeverity}
              placeholder="All Severities"
              testId="admin-log-severity-select"
              className="min-w-[160px]"
              options={[
                { value: "", label: "All Severities" },
                ...["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"].map((s) => ({
                  value: s,
                  label: s,
                })),
              ]}
            />
            <input
              type="text"
              value={logCorrelation}
              onChange={(e) => setLogCorrelation(e.target.value)}
              placeholder="Correlation ID..."
              className="rounded border px-2.5 py-2 dark:bg-[var(--brand-ink)]"
            />
          </div>

          {logsQuery.data?.items.length ? (
            <div className="space-y-2 text-xs">
              {logsQuery.data.items.slice(0, 50).map((entry, idx) => (
                <div
                  key={`${entry.recorded_at}-${idx}`}
                  className="rounded border border-[#CBD5E1] p-2.5 dark:border-[#334155]"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span>
                      <strong>[{entry.severity}]</strong> {entry.log_category} ·{" "}
                      <span className="font-mono">{entry.service_key}</span>
                    </span>
                    <span className="font-mono text-[11px] opacity-70">
                      {entry.correlation_id || "system"} · {entry.recorded_at}
                    </span>
                  </div>
                  <p className="mt-1 font-mono">{entry.message}</p>
                </div>
              ))}
            </div>
          ) : (
            <EmptyState title="No matching operational logs" description="Adjust filters or severity to inspect log events." />
          )}
        </PulseCard>
      )}
    </div>
  );
}
