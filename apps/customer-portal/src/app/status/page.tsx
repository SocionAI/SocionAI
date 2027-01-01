"use client";

import type { PublicStatusPageDTO } from "@socion/ts-types";
import { ErrorState, Icon3D, PulseCard, SkeletonLoader, StatusBadge, apiRequest } from "@socion/ui";
import { useQuery } from "@tanstack/react-query";
import { RefreshCw } from "lucide-react";
import React, { useMemo } from "react";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

function formatLocalTimestamp(isoString: string | null | undefined): string {
  if (!isoString) {
    return "Not yet recorded";
  }
  const parsed = new Date(isoString);
  if (Number.isNaN(parsed.getTime())) {
    return isoString;
  }
  return new Intl.DateTimeFormat(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
    timeZoneName: "short",
  }).format(parsed);
}

function resolveOverallPresentation(data: PublicStatusPageDTO): {
  heading: string;
  badgeStatus: string;
} {
  const allUnchecked =
    data.services.length > 0 &&
    data.services.every((svc) => !svc.last_checked_at && (svc.status === "PENDING" || svc.status === "UNAVAILABLE"));

  if (data.overall_status === "MAJOR_OUTAGE") {
    return { heading: "Overall Status: Major Outage", badgeStatus: "UNHEALTHY" };
  }
  if (data.overall_status === "DEGRADED_PERFORMANCE") {
    return { heading: "Overall Status: Degraded Performance", badgeStatus: "DEGRADED" };
  }
  if (data.overall_status === "MAINTENANCE") {
    return { heading: "Overall Status: Scheduled Maintenance", badgeStatus: "SCHEDULED" };
  }
  if (data.overall_status === "PENDING" || allUnchecked) {
    return { heading: "Overall Status: Status Pending — Unable to Verify", badgeStatus: "PENDING" };
  }
  return { heading: "Overall Status: Operational", badgeStatus: "HEALTHY" };
}

export default function PublicSystemStatusPage(): React.ReactElement {
  const statusQuery = useQuery({
    queryKey: ["public-system-status"],
    queryFn: async () => (await apiRequest<PublicStatusPageDTO>("/api/v1/platform/status")).data,
  });

  const data = statusQuery.data;
  const overall = useMemo(() => (data ? resolveOverallPresentation(data) : null), [data]);

  const handleRefresh = (): void => {
    if (statusQuery.isFetching) {
      return;
    }
    void statusQuery.refetch();
  };

  const liveAnnouncement = statusQuery.isFetching
    ? "Refreshing platform status..."
    : statusQuery.isError
      ? "Unable to retrieve platform status. Please retry."
      : overall
        ? `${overall.heading}. Last updated ${formatLocalTimestamp(data?.generated_at)}.`
        : "";

  return (
    <PublicComplianceLayout title="System Status &amp; Maintenance" eyebrow="Live Availability">
      <div className="socion-hero-enter space-y-6">
        <div role="status" aria-live="polite" className="sr-only">
          {liveAnnouncement}
        </div>

        <PulseCard
          variant="hero"
          icon={<Icon3D name="chart" size="h-10 w-10" />}
          eyebrow="LIVE AVAILABILITY"
          title={
            statusQuery.isLoading
              ? "Checking Platform Status..."
              : overall
                ? overall.heading
                : "Unable to Verify Platform Status"
          }
          actions={
            <div className="flex flex-wrap items-center gap-2.5">
              {overall ? <StatusBadge status={overall.badgeStatus} /> : null}
              <button
                type="button"
                onClick={handleRefresh}
                disabled={statusQuery.isFetching}
                aria-busy={statusQuery.isFetching}
                className="inline-flex min-h-11 items-center gap-2 rounded-lg border border-[#CBD5E1] bg-white px-4 py-2 text-xs font-semibold text-[var(--brand-ink)] transition-colors hover:border-[var(--brand-primary)] hover:text-[var(--brand-primary)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] disabled:cursor-not-allowed disabled:opacity-60 dark:border-[#334155] dark:bg-[#111827] dark:text-[#F8FAFC] dark:hover:border-[#2DD4BF] dark:hover:text-[#2DD4BF] dark:focus-visible:outline-[#2DD4BF]"
              >
                <RefreshCw
                  className={`h-4 w-4 ${statusQuery.isFetching ? "animate-spin" : ""}`}
                  aria-hidden="true"
                />
                {statusQuery.isFetching ? "Refreshing..." : "Refresh Status"}
              </button>
            </div>
          }
        >
          {statusQuery.isLoading ? (
            <SkeletonLoader lines={5} />
          ) : statusQuery.isError || !data ? (
            <ErrorState
              title="Status feed currently unreachable"
              message="We could not verify live service health at this time. Please retry."
              onRetry={handleRefresh}
            />
          ) : (
            <div className="space-y-4">
              <p className="text-xs text-[#475569] dark:text-[#94A3B8]">
                Last updated:{" "}
                <span className="font-semibold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
                  {formatLocalTimestamp(data.generated_at)}
                </span>
              </p>

              <div className="grid gap-3 text-xs md:grid-cols-2 lg:grid-cols-2">
                {data.services.map((svc) => {
                  const displayStatus =
                    svc.status === "UNAVAILABLE" && !svc.last_checked_at ? "PENDING" : svc.status;
                  return (
                    <div
                      key={svc.service_key}
                      className="rounded-xl border border-[#CBD5E1] bg-white p-4 transition-colors dark:border-[#334155] dark:bg-[#111827]"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
                          {svc.display_name}
                        </span>
                        <StatusBadge status={displayStatus} />
                      </div>
                      <p className="mt-2 text-[#475569] dark:text-[#94A3B8]">
                        Historical availability:{" "}
                        <span className="font-medium text-[var(--brand-ink)] dark:text-[#F8FAFC]">
                          {svc.historical_availability_pct != null
                            ? `${svc.historical_availability_pct}%`
                            : "Not yet recorded"}
                        </span>
                      </p>
                      <p className="mt-1 text-[#475569] dark:text-[#94A3B8]">
                        Last checked:{" "}
                        <span className="font-medium text-[var(--brand-ink)] dark:text-[#F8FAFC]">
                          {formatLocalTimestamp(svc.last_checked_at)}
                        </span>
                      </p>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </PulseCard>

        <div className="grid gap-6 md:grid-cols-2">
          <PulseCard
            icon={<Icon3D name="bell" size="h-10 w-10" />}
            eyebrow="INCIDENTS"
            title="Active &amp; Recent Customer-Impacting Incidents"
          >
            {statusQuery.isLoading ? (
              <SkeletonLoader lines={3} />
            ) : data && (data.active_incidents.length > 0 || data.resolved_incidents.length > 0) ? (
              <div className="space-y-2.5 text-xs">
                {data.active_incidents.map((inc) => (
                  <div
                    key={inc.incident_number}
                    className="rounded-xl border border-[#CBD5E1] bg-white p-3.5 dark:border-[#334155] dark:bg-[#111827]"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
                        [{inc.incident_number}] {inc.title}
                      </span>
                      <StatusBadge status={inc.status} />
                    </div>
                    <p className="mt-1.5 text-[#475569] dark:text-[#94A3B8]">{inc.summary}</p>
                  </div>
                ))}
                {data.resolved_incidents.map((inc) => (
                  <div
                    key={inc.incident_number}
                    className="rounded-xl border border-[#CBD5E1] bg-white p-3.5 opacity-85 dark:border-[#334155] dark:bg-[#111827]"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
                        [{inc.incident_number}] {inc.title}
                      </span>
                      <StatusBadge status={inc.status} />
                    </div>
                    <p className="mt-1.5 text-[#475569] dark:text-[#94A3B8]">{inc.summary}</p>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-[#475569] dark:text-[#94A3B8]">
                No active customer-impacting incidents reported.
              </p>
            )}
          </PulseCard>

          <PulseCard
            icon={<Icon3D name="calendar" size="h-10 w-10" />}
            eyebrow="MAINTENANCE"
            title="Scheduled Maintenance Windows"
          >
            {statusQuery.isLoading ? (
              <SkeletonLoader lines={3} />
            ) : data && data.scheduled_maintenance.length > 0 ? (
              <div className="space-y-2.5 text-xs">
                {data.scheduled_maintenance.map((m) => (
                  <div
                    key={m.id}
                    className="rounded-xl border border-[#CBD5E1] bg-white p-3.5 dark:border-[#334155] dark:bg-[#111827]"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">{m.title}</span>
                      <StatusBadge status={m.status} />
                    </div>
                    <p className="mt-1.5 text-[#475569] dark:text-[#94A3B8]">{m.message}</p>
                    <p className="mt-1.5 text-[11px] font-medium text-[#475569] dark:text-[#94A3B8]">
                      {formatLocalTimestamp(m.scheduled_start_at)} →{" "}
                      {formatLocalTimestamp(m.scheduled_end_at)}
                    </p>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-[#475569] dark:text-[#94A3B8]">
                No scheduled maintenance windows announced.
              </p>
            )}
          </PulseCard>
        </div>

        <section className="grid gap-4 md:grid-cols-3">
          <PulseCard
            eyebrow="MONITORING SCOPE"
            title="Core Platform Services"
            icon={<Icon3D name="gear" size="h-9 w-9" />}
          >
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Automated probes monitor the FastAPI gateway, PostgreSQL 16 database,
              Redis cache and rate limiter, Celery background workers, and object storage.
            </p>
          </PulseCard>
          <PulseCard
            eyebrow="SECURITY & TENANCY"
            title="Isolation Checks"
            icon={<Icon3D name="shield" size="h-9 w-9" />}
          >
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Environment separation isolates DEV, QA, and PROD workloads. Row-Level
              Security policies remain active during maintenance and failover events.
            </p>
          </PulseCard>
          <PulseCard
            eyebrow="INCIDENT UPDATES"
            title="Transparent Reporting"
            icon={<Icon3D name="doc" size="h-9 w-9" />}
          >
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Status data is fetched directly from the platform health service with no
              fabricated uptime percentages. Missing probes display as pending until verified.
            </p>
          </PulseCard>
        </section>
      </div>
    </PublicComplianceLayout>
  );
}
