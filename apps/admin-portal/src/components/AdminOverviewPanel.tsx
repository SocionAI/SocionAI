"use client";

import type { EnterpriseControlCenterDTO } from "@socion/ts-types";
import {
  ErrorState,
  KpiStatCard,
  PageLoader,
  PulseCard,
  StatusBadge,
  apiRequest,
} from "@socion/ui";
import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  AlertTriangle,
  Building2,
  CreditCard,
  Database,
  DollarSign,
  HardDrive,
  LayoutDashboard,
  Megaphone,
  Server,
  Share2,
  ShieldAlert,
  Users,
} from "lucide-react";
import React from "react";
import { useAdminSessionStore } from "@/store/session";

export interface AdminOverviewPanelProps {
  onNavigate: (tab: string) => void;
}

export function AdminOverviewPanel({
  onNavigate,
}: AdminOverviewPanelProps): React.ReactElement {
  const accessToken = useAdminSessionStore((s) => s.accessToken);
  const user = useAdminSessionStore((s) => s.user);
  const overviewQuery = useQuery({
    queryKey: ["admin-platform-overview", user?.id],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () =>
      (
        await apiRequest<EnterpriseControlCenterDTO>(
          "/api/v1/platform/admin/control-center",
          { accessToken },
        )
      ).data,
  });

  const data = overviewQuery.data;

  return (
    <div className="space-y-6" data-testid="admin-platform-overview-panel">
      <PulseCard
        variant="hero"
        eyebrow="ENTERPRISE CONTROL CENTER"
        title="Platform-Wide Governance & Telemetry Overview"
        icon={<LayoutDashboard className="h-5 w-5" />}
        hint={{
          what: "Cross-tenant platform telemetry summarizing active organizations, API health, background Celery queues, AI spend, and open incidents.",
          when: "Refreshes on dashboard load and every 30s query stale window or manual workspace navigation.",
          why: "Gives platform operators a single pane to spot SLA degradation, queue backlogs, or tenant anomalies early.",
          formula: "SLA Uptime % = ((Total Probes - Failed Probes) / Total Probes) * 100",
        }}
        actions={
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              data-testid="admin-overview-banner-btn"
              onClick={() => onNavigate("support_dr")}
              className="inline-flex items-center gap-1.5 rounded-[6px] border border-[var(--brand-primary)]/30 bg-[#F0FDFA] px-3 py-1.5 text-xs font-bold uppercase text-[#134E4A] hover:bg-[var(--brand-primary)] hover:text-white dark:bg-[#1E293B] dark:text-[#F59E0B]"
            >
              <Megaphone className="h-3.5 w-3.5" aria-hidden="true" />
              Configure Top Banner
            </button>
            <button
              type="button"
              onClick={() => onNavigate("monitoring_logs")}
              className="rounded-[6px] bg-[var(--brand-ink)] px-3 py-1.5 text-xs font-bold uppercase text-white dark:bg-white dark:text-[var(--brand-ink)]"
            >
              Monitoring & Logs
            </button>
            <button
              type="button"
              onClick={() => onNavigate("incidents_alerts")}
              className="rounded-[6px] bg-[var(--brand-primary)] px-3 py-1.5 text-xs font-bold uppercase text-white"
            >
              Incidents & Alerts
            </button>
            <button
              type="button"
              onClick={() => onNavigate("releases")}
              className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-1.5 text-xs font-bold uppercase text-[var(--brand-ink)] dark:border-white/20 dark:bg-[var(--brand-ink)] dark:text-white"
            >
              Releases &amp; Approvals
            </button>
          </div>
        }
      >
        {overviewQuery.isLoading ? (
          <PageLoader title="Loading live platform telemetry..." />
        ) : data ? (
          <div className="space-y-6">
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <KpiStatCard
                title="Organizations & Agencies"
                value={data.tenancy.total_organizations}
                valueTestId="admin-kpi-orgs"
                icon={<Building2 className="h-4 w-4" />}
                subtitle={`${data.tenancy.active_organizations} active · ${data.tenancy.agency_organizations} agencies`}
                hint={{
                  what: "Total provisioned tenant organizations, active workspaces, and multi-client agency accounts.",
                  when: "Updated immediately on organization onboarding, suspension, or agency conversion.",
                  why: "Tracks SaaS customer growth and tenant activation across Option C tenancy.",
                  formula: "Activation Rate % = (Active Orgs / Total Orgs) * 100",
                }}
              />
              <KpiStatCard
                title="Users & Active Campaigns"
                value={data.users.active_users}
                icon={<Users className="h-4 w-4" />}
                subtitle={`${data.users.total_users} total · ${data.platform_overview?.active_campaigns ?? 0} active campaigns`}
                hint={{
                  what: "Active authenticated platform users and currently running marketing campaigns across tenants.",
                  when: "Recalculated on user sign-in, invite acceptance, or campaign status transitions.",
                  why: "Measures daily platform engagement and active campaign workload.",
                  formula: "Active User Ratio % = (Active Users / Total Users) * 100",
                }}
              />
              <KpiStatCard
                title="Subscriptions & AI Usage"
                value={data.billing.subscriptions_active}
                icon={<CreditCard className="h-4 w-4" />}
                subtitle={`${data.billing.subscriptions_trialing} trialing · ${data.ai_totals.total_tokens.toLocaleString()} AI tokens`}
                hint={{
                  what: "Active paid subscriptions, trialing tenants, and cumulative AI token consumption.",
                  when: "Updated on Stripe billing webhooks and two-phase FinOps AI token settlement.",
                  why: "Correlates recurring revenue base with AI compute consumption.",
                  formula: "Tokens per Sub = Total AI Tokens / MAX(Active + Trialing Subs, 1)",
                }}
              />
              <KpiStatCard
                title="Storage & Governance"
                value={
                  data.platform_overview?.storage_consumption?.available
                    ? `${Math.round((data.platform_overview.storage_consumption.bytes ?? 0) / (1024 * 1024))} MB`
                    : "Unavailable"
                }
                icon={<HardDrive className="h-4 w-4" />}
                subtitle={`${data.release_governance.pending_promotions} pending promos · ${data.release_governance.open_alerts} open alerts`}
                hint={{
                  what: "Object storage footprint (MinIO/S3) alongside pending release promotions and open governance alerts.",
                  when: "Polled from storage health probes and release governance records.",
                  why: "Prevents media bucket exhaustion and highlights blocked release approvals.",
                  formula: "Storage MB = ROUND(Total Bucket Bytes / (1024 * 1024))",
                }}
              />
            </div>

            {data.system_health && data.system_health.length > 0 && (
              <div>
                <h3 className="mb-3 flex items-center gap-2 text-sm font-bold uppercase tracking-wider">
                  <Server className="h-4 w-4 text-[var(--brand-primary)]" aria-hidden="true" />
                  System Health Probes
                </h3>
                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
                  {data.system_health.map((svc) => (
                    <KpiStatCard
                      key={svc.service_key}
                      tone="surface"
                      title={svc.service_name}
                      icon={<Activity className="h-4 w-4" />}
                      badge={<StatusBadge status={svc.status} />}
                      value={
                        svc.response_time_ms != null ? (
                          <span className="font-mono text-base">{svc.response_time_ms} ms</span>
                        ) : (
                          <span className="text-sm">Live</span>
                        )
                      }
                      subtitle={svc.details}
                      hint={{
                        what: `Live dependency probe for ${svc.service_name} (${svc.service_key}).`,
                        when: "Executed on each control-center telemetry poll.",
                        why: "Verifies core infrastructure availability and latency before tenant requests fail.",
                        formula: "Probe Latency (ms) = ROUND((t_response - t_request) * 1000)",
                      }}
                    />
                  ))}
                </div>
              </div>
            )}

            {data.operational_activity && (
              <div>
                <h3 className="mb-3 flex items-center gap-2 text-sm font-bold uppercase tracking-wider">
                  <Activity className="h-4 w-4 text-[var(--brand-primary)]" aria-hidden="true" />
                  Operational Activity Summary
                </h3>
                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                  <KpiStatCard
                    tone="surface"
                    title="Open Incidents & Tickets"
                    icon={<AlertTriangle className="h-4 w-4" />}
                    value={`${data.operational_activity.open_incidents} / ${data.operational_activity.open_support_tickets}`}
                    subtitle="incidents · support tickets"
                    hint={{
                      what: "Unresolved platform incidents and open customer support tickets.",
                      when: "Updated whenever an incident or ticket is opened, escalated, or resolved.",
                      why: "Tracks operational support backlog and SLA response pressure.",
                    }}
                  />
                  <KpiStatCard
                    tone="surface"
                    title="Failures & Errors"
                    icon={<AlertTriangle className="h-4 w-4" />}
                    value={`${data.operational_activity.failed_background_jobs} / ${data.operational_activity.failed_integrations}`}
                    subtitle={`${data.operational_activity.system_errors_in_buffer} buffered system errors`}
                    hint={{
                      what: "Failed Celery background jobs, failing OAuth/webhook integrations, and recent buffered server errors.",
                      when: "Aggregated from Celery task state, integration health, and ring-buffer logs.",
                      why: "Pinpoints asynchronous worker or third-party connector failures.",
                    }}
                  />
                  <KpiStatCard
                    tone="surface"
                    title="Security Alerts"
                    icon={<ShieldAlert className="h-4 w-4" />}
                    value={data.operational_activity.security_alerts}
                    subtitle="high/critical alerts"
                    hint={{
                      what: "High and critical security events (SSRF blocks, replay rejections, auth anomalies).",
                      when: "Recorded in real time by security middleware and audit loggers.",
                      why: "Enables immediate triage of potential tenant or perimeter threats.",
                    }}
                  />
                  <KpiStatCard
                    tone="surface"
                    title="Latest Backup"
                    icon={<Database className="h-4 w-4" />}
                    value={
                      data.operational_activity.latest_backup
                        ? data.operational_activity.latest_backup.status
                        : "None"
                    }
                    subtitle={
                      data.operational_activity.latest_backup
                        ? `Env: ${data.operational_activity.latest_backup.environment_key}`
                        : "No backup recorded yet"
                    }
                    hint={{
                      what: "Status and target environment of the most recent PostgreSQL backup snapshot.",
                      when: "Updated by scheduled backups and pre-deploy promotion gates.",
                      why: "Confirms rollback readiness prior to QA or PROD schema migrations.",
                    }}
                  />
                </div>
              </div>
            )}

            <div>
              <h3 className="mb-3 text-sm font-bold uppercase tracking-wider">
                Environment Release & Lock State (DEV / QA / PROD)
              </h3>
              <div className="grid gap-4 md:grid-cols-3">
                {data.release_governance.environments.map((env) => (
                  <KpiStatCard
                    key={env.env_key}
                    tone="surface"
                    title={env.env_key}
                    icon={<Server className="h-4 w-4" />}
                    badge={
                      <StatusBadge
                        status={
                          env.is_deployment_locked
                            ? "PAUSED"
                            : env.sandbox_mode_enabled
                              ? "TRIALING"
                              : "ACTIVE"
                        }
                      />
                    }
                    value={
                      <span className="font-mono text-base">
                        {env.current_version ? `v${env.current_version}` : "Unpinned"}
                      </span>
                    }
                    subtitle={
                      <span className="font-mono">SHA: {env.current_commit_sha || "—"}</span>
                    }
                    testId={`admin-overview-env-${env.env_key}`}
                    hint={{
                      what: `Current deployed version, commit SHA, sandbox flag, and lock state for ${env.env_key}.`,
                      when: "Updated on release promotion, rollback, or deployment lock toggle.",
                      why: "Enforces strict DEV -> QA -> PROD isolation and promotion governance.",
                    }}
                  />
                ))}
              </div>
            </div>

            <div className="grid gap-4 md:grid-cols-2">
              <KpiStatCard
                tone="surface"
                title="Social Fleet & Webhooks"
                icon={<Share2 className="h-4 w-4" />}
                value={`${data.integrations.connected_connections} / ${data.integrations.total_connections}`}
                subtitle={`${data.integrations.total_providers} platforms · ${data.integrations.attention_connections} reauth · ${data.integrations.failed_webhook_events} failed webhooks`}
                hint={{
                  what: "Connected social/marketing accounts across supported providers and webhook delivery health.",
                  when: "Updated on OAuth connection, token refresh, or webhook ingestion.",
                  why: "Highlights expiring OAuth tokens or webhook signature failures.",
                  formula: "Fleet Health % = (Connected / MAX(Total Connections, 1)) * 100",
                }}
              />
              <KpiStatCard
                tone="surface"
                title="Verified Paid Billing Revenue"
                icon={<DollarSign className="h-4 w-4" />}
                value={
                  Object.keys(data.billing.revenue_by_currency).length === 0
                    ? "$0"
                    : Object.entries(data.billing.revenue_by_currency)
                        .map(([cur, stats]) => `${cur} ${stats.total_amount}`)
                        .join(" · ")
                }
                subtitle={
                  Object.keys(data.billing.revenue_by_currency).length === 0
                    ? "No paid invoices recorded yet."
                    : Object.entries(data.billing.revenue_by_currency)
                        .map(([cur, stats]) => `${cur}: ${stats.paid_invoices} paid invoice(s)`)
                        .join(" · ")
                }
                hint={{
                  what: "Settled subscription and usage revenue grouped by billing currency.",
                  when: "Updated from verified Stripe invoice.paid webhook ledger entries.",
                  why: "Tracks net realized platform revenue with currency accuracy.",
                  formula: "Revenue(Currency) = SUM(paid_invoice.amount_paid)",
                }}
              />
            </div>
          </div>
        ) : (
          <ErrorState message="Unable to fetch overview telemetry." onRetry={() => void overviewQuery.refetch()} />
        )}
      </PulseCard>
    </div>
  );
}
