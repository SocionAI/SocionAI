"use client";

import type { PublicStatusPageDTO } from "@socion/ts-types";
import { PulseCard, StatusBadge, apiRequest } from "@socion/ui";
import { useQuery } from "@tanstack/react-query";
import React from "react";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function PartnerStatusPage(): React.ReactElement {
  const statusQuery = useQuery({
    queryKey: ["partner-public-status"],
    queryFn: async () =>
      (await apiRequest<PublicStatusPageDTO>("/api/v1/platform/status")).data,
  });
  const data = statusQuery.data;

  return (
    <PublicComplianceLayout title="SocionAI for Partners Service Status" eyebrow="Operations">
      <PulseCard
        variant="hero"
        eyebrow="LIVE AVAILABILITY"
        title={data ? `Overall Status: ${data.overall_status}` : "Loading Status..."}
        actions={
          data ? (
            <StatusBadge status={data.overall_status === "OPERATIONAL" ? "HEALTHY" : "DEGRADED"} />
          ) : undefined
        }
      >
        {statusQuery.isLoading ? (
          <p className="text-sm text-[#475569] dark:text-[#94A3B8]">
            Checking live partner &amp; platform service availability...
          </p>
        ) : data ? (
          <div className="grid gap-3 text-xs md:grid-cols-2 lg:grid-cols-3">
            {data.services.map((svc) => (
              <div
                key={svc.service_key}
                className="rounded border border-[#CBD5E1] bg-white p-3.5 dark:border-[#334155] dark:bg-[#090D16]"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-bold">{svc.display_name}</span>
                  <StatusBadge
                    status={
                      svc.status === "UNAVAILABLE" && !svc.last_checked_at ? "PENDING" : svc.status
                    }
                  />
                </div>
                <p className="mt-2 text-[#475569] dark:text-[#94A3B8]">
                  Historical availability:{" "}
                  {svc.historical_availability_pct != null
                    ? `${svc.historical_availability_pct}%`
                    : "Not yet recorded"}
                </p>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-sm text-[var(--brand-primary)] dark:text-[#2DD4BF]">
            Status feed currently unreachable.
          </p>
        )}
      </PulseCard>

      <div className="grid gap-6 md:grid-cols-2">
        <PulseCard eyebrow="INCIDENTS" title="Active Partner-Impacting Incidents">
          {data && data.active_incidents.length > 0 ? (
            <div className="space-y-2.5 text-xs">
              {data.active_incidents.map((inc) => (
                <div key={inc.incident_number} className="rounded border border-[#CBD5E1] p-3 dark:border-[#334155]">
                  <div className="flex justify-between gap-2">
                    <span className="font-bold">
                      [{inc.incident_number}] {inc.title}
                    </span>
                    <StatusBadge status={inc.status} />
                  </div>
                  <p className="mt-1 text-[#475569] dark:text-[#94A3B8]">{inc.summary}</p>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-[#475569] dark:text-[#94A3B8]">
              No active incidents reported.
            </p>
          )}
        </PulseCard>

        <PulseCard eyebrow="MAINTENANCE" title="Scheduled Maintenance Windows">
          {data && data.scheduled_maintenance.length > 0 ? (
            <div className="space-y-2.5 text-xs">
              {data.scheduled_maintenance.map((m) => (
                <div key={m.id} className="rounded border border-[#CBD5E1] p-3 dark:border-[#334155]">
                  <div className="flex justify-between gap-2">
                    <span className="font-bold">{m.title}</span>
                    <StatusBadge status={m.status} />
                  </div>
                  <p className="mt-1 text-[#475569] dark:text-[#94A3B8]">{m.message}</p>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-[#475569] dark:text-[#94A3B8]">
              No maintenance windows currently scheduled.
            </p>
          )}
        </PulseCard>

        <section className="grid gap-4 md:grid-cols-3">
          <PulseCard eyebrow="PARTNER SERVICES" title="Monitored Workflows">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Live probes track the API gateway, partner KYC verification storage, directory sync
              queues, staff availability rules, and payout ledger services.
            </p>
          </PulseCard>
          <PulseCard eyebrow="ISOLATION" title="Multi-Client Boundaries">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              DEV, QA, and PROD run strictly separated infrastructure. PostgreSQL Row-Level
              Security policies remain enforced during maintenance windows and failover events.
            </p>
          </PulseCard>
          <PulseCard eyebrow="TRANSPARENCY" title="Verified Telemetry Only">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Status data comes directly from the platform health endpoint with zero fabricated
              uptime percentages. Unchecked services appear as pending until probed.
            </p>
          </PulseCard>
        </section>
      </div>
    </PublicComplianceLayout>
  );
}
