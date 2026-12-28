"use client";

import { EmptyState, PulseCard, StatusBadge, apiRequest } from "@socion/ui";
import { useQuery } from "@tanstack/react-query";
import React from "react";
import { useAdminSessionStore } from "@/store/session";

export function AdminSeoSettingsPanel(): React.ReactElement {
  const accessToken = useAdminSessionStore((s) => s.accessToken);
  const user = useAdminSessionStore((s) => s.user);

  const overviewQuery = useQuery({
    queryKey: ["admin-seo-overview", user?.id],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () =>
      (
        await apiRequest<{
          organizations_configured: number;
          active_audit_schedules: number;
          backlink_providers_configured: number;
          providers: Array<{
            id: string;
            provider_key: string;
            display_name: string;
            api_key_masked: string | null;
            is_enabled: boolean;
            status: string;
          }>;
        }>("/api/v1/platform/admin/seo/overview", { accessToken })
      ).data,
  });

  const data = overviewQuery.data;

  return (
    <div className="space-y-6" data-testid="admin-seo-panel">
      <PulseCard
        variant="hero"
        eyebrow="SEARCH, CRAWLER & PROVIDER GOVERNANCE"
        title="SEO & SMO Platform Configuration"
      
        hint={{
          what: "Displays and manages seo & smo platform configuration controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes seo & smo platform configuration governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
        {overviewQuery.isLoading ? (
          <p className="text-xs opacity-75">Loading SEO governance telemetry...</p>
        ) : data ? (
          <div className="grid gap-4 sm:grid-cols-3">
            <div className="rounded-[8px] border p-4">
              <p className="text-xs font-bold uppercase opacity-70">Organizations Configured</p>
              <p className="mt-1 text-2xl font-bold">{data.organizations_configured}</p>
            </div>
            <div className="rounded-[8px] border p-4">
              <p className="text-xs font-bold uppercase opacity-70">Active Crawl Schedules</p>
              <p className="mt-1 text-2xl font-bold">{data.active_audit_schedules}</p>
            </div>
            <div className="rounded-[8px] border p-4">
              <p className="text-xs font-bold uppercase opacity-70">Backlink Providers Enabled</p>
              <p className="mt-1 text-2xl font-bold">{data.backlink_providers_configured}</p>
            </div>
          </div>
        ) : (
          <EmptyState
            title="No SEO telemetry"
            description="Platform SEO configuration overview is unavailable."
          />
        )}
      </PulseCard>

      {data && (
        <PulseCard eyebrow="ENCRYPTED & MASKED CREDENTIALS" title="Configured SEO Backlink Providers"
        hint={{
          what: "Displays and manages configured seo backlink providers controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes configured seo backlink providers governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
          {data.providers.length === 0 ? (
            <p className="text-xs opacity-75">
              No external backlink providers configured yet. API keys remain AES-256-GCM encrypted
              and masked.
            </p>
          ) : (
            <div className="space-y-2">
              {data.providers.map((p) => (
                <div
                  key={p.id}
                  className="flex items-center justify-between rounded-[6px] border p-3 text-xs"
                >
                  <div>
                    <div className="font-bold">
                      {p.display_name} ({p.provider_key})
                    </div>
                    <div className="opacity-75">Masked Key: {p.api_key_masked || "None"}</div>
                  </div>
                  <StatusBadge status={p.status} />
                </div>
              ))}
            </div>
          )}
        </PulseCard>
      )}
    </div>
  );
}
