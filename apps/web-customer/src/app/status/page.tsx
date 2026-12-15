"use client";

import type { PublicStatusPageDTO } from "@damco/ts-types";
import { BrandLogo, PulseCard, StatusBadge, ThemeToggle, apiRequest } from "@damco/ui";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import React from "react";

export default function PublicSystemStatusPage(): React.ReactElement {
  const statusQuery = useQuery({
    queryKey: ["public-system-status"],
    queryFn: async () =>
      (await apiRequest<PublicStatusPageDTO>("/api/v1/platform/status")).data,
  });

  const data = statusQuery.data;

  return (
    <div className="min-h-screen bg-[#FAF8F5] text-[#100D08] dark:bg-[#100D08] dark:text-white">
      <header className="border-b border-[#E5DDD5] bg-white px-4 py-4 sm:px-6 dark:border-[#3A322C] dark:bg-[#181410]">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-4">
          <div className="flex flex-wrap items-center gap-3 sm:gap-4">
            <BrandLogo size="standard" />
            <div>
              <p className="text-[11px] font-bold uppercase tracking-wider text-[#E32200]">
                System Status & Maintenance
              </p>
              <h1 className="text-lg font-bold">GBS AI Platform Status</h1>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <ThemeToggle />
            <Link
              href="/"
              className="rounded-[6px] bg-[#100D08] px-3 py-1.5 text-xs font-bold uppercase text-white dark:bg-white dark:text-[#100D08]"
            >
              Back to Portal
            </Link>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-5xl space-y-6 p-6">
        <PulseCard
          variant="hero"
          eyebrow="LIVE AVAILABILITY"
          title={data ? `Overall Status: ${data.overall_status}` : "Loading Status..."}
          actions={
            data ? <StatusBadge status={data.overall_status === "OPERATIONAL" ? "HEALTHY" : "DEGRADED"} /> : undefined
          }
        >
          {statusQuery.isLoading ? (
            <p className="text-sm opacity-75">Checking approved service availability...</p>
          ) : data ? (
            <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3 text-xs">
              {data.services.map((svc) => (
                <div
                  key={svc.service_key}
                  className="rounded border border-[#E5DDD5] bg-white p-3.5 dark:border-[#3A322C] dark:bg-[#100D08]"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold">{svc.display_name}</span>
                    <StatusBadge status={svc.status} />
                  </div>
                  <p className="mt-2 opacity-75">
                    Historical availability:{" "}
                    {svc.historical_availability_pct != null
                      ? `${svc.historical_availability_pct}%`
                      : "Unavailable"}
                  </p>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-sm text-[#E32200]">Status feed currently unreachable.</p>
          )}
        </PulseCard>

        <div className="grid gap-6 md:grid-cols-2">
          <PulseCard eyebrow="INCIDENTS" title="Active & Recent Customer-Impacting Incidents">
            {data && (data.active_incidents.length > 0 || data.resolved_incidents.length > 0) ? (
              <div className="space-y-2.5 text-xs">
                {data.active_incidents.map((inc) => (
                  <div key={inc.incident_number} className="rounded border p-3">
                    <div className="flex justify-between gap-2">
                      <span className="font-bold">
                        [{inc.incident_number}] {inc.title}
                      </span>
                      <StatusBadge status={inc.status} />
                    </div>
                    <p className="mt-1 opacity-75">{inc.summary}</p>
                  </div>
                ))}
                {data.resolved_incidents.map((inc) => (
                  <div key={inc.incident_number} className="rounded border p-3 opacity-80">
                    <div className="flex justify-between gap-2">
                      <span className="font-bold">
                        [{inc.incident_number}] {inc.title}
                      </span>
                      <StatusBadge status={inc.status} />
                    </div>
                    <p className="mt-1">{inc.summary}</p>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs opacity-75">No active customer-impacting incidents reported.</p>
            )}
          </PulseCard>

          <PulseCard eyebrow="MAINTENANCE" title="Scheduled Maintenance Windows">
            {data && data.scheduled_maintenance.length > 0 ? (
              <div className="space-y-2.5 text-xs">
                {data.scheduled_maintenance.map((m) => (
                  <div key={m.id} className="rounded border p-3">
                    <div className="flex justify-between gap-2">
                      <span className="font-bold">{m.title}</span>
                      <StatusBadge status={m.status} />
                    </div>
                    <p className="mt-1 opacity-75">{m.message}</p>
                    <p className="mt-1 font-mono text-[11px] opacity-70">
                      {m.scheduled_start_at} → {m.scheduled_end_at}
                    </p>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs opacity-75">No scheduled maintenance windows announced.</p>
            )}
          </PulseCard>
        </div>
      </main>
    </div>
  );
}
