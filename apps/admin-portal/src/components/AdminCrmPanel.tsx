"use client";

import type { CrmAdminOverviewDTO } from "@socion/ts-types";
import { PulseCard, apiRequest } from "@socion/ui";
import { useQuery } from "@tanstack/react-query";
import React from "react";
import { useAdminSessionStore } from "@/store/session";

export function AdminCrmPanel(): React.ReactElement {
  const accessToken = useAdminSessionStore((s) => s.accessToken);
  const user = useAdminSessionStore((s) => s.user);

  const overviewQuery = useQuery({
    queryKey: ["admin-crm-overview", user?.id],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () =>
      (
        await apiRequest<CrmAdminOverviewDTO>("/api/v1/crm/admin/overview", {
          accessToken,
        })
      ).data,
  });

  const data = overviewQuery.data;

  return (
    <div className="space-y-6" data-testid="admin-crm-panel">
      <PulseCard
        variant="hero"
        eyebrow="ENTERPRISE CRM GOVERNANCE"
        title="Cross-Tenant CRM Adoption & Operational Overview"
      
        hint={{
          what: "Displays and manages cross-tenant crm adoption & operational overview controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes cross-tenant crm adoption & operational overview governance and day-to-day workflow execution.",
        }}
      >
        <p className="mb-4 text-xs opacity-75">
          {data?.privacy_notice ??
            "Displays aggregated non-PII CRM governance metrics across organizations without exposing raw customer PII."}
        </p>
        {overviewQuery.isLoading ? (
          <p className="text-sm opacity-75">Loading CRM governance metrics...</p>
        ) : overviewQuery.isError ? (
          <p className="text-sm text-[var(--brand-primary)]">Unable to load CRM governance metrics.</p>
        ) : data ? (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-[8px] border border-[#CBD5E1] bg-[#F8FAFC] p-4 dark:border-[#334155] dark:bg-[#111827]">
              <p className="text-xs font-bold uppercase opacity-70">CRM Enabled / Orgs</p>
              <p className="mt-1 text-2xl font-bold" data-testid="admin-crm-orgs">
                {data.crm_enabled_organizations} / {data.organizations_total}
              </p>
            </div>
            <div className="rounded-[8px] border border-[#CBD5E1] bg-[#F8FAFC] p-4 dark:border-[#334155] dark:bg-[#111827]">
              <p className="text-xs font-bold uppercase opacity-70">Total Contacts</p>
              <p className="mt-1 text-2xl font-bold" data-testid="admin-crm-contacts">
                {data.total_contacts}
              </p>
            </div>
            <div className="rounded-[8px] border border-[#CBD5E1] bg-[#F8FAFC] p-4 dark:border-[#334155] dark:bg-[#111827]">
              <p className="text-xs font-bold uppercase opacity-70">
                Leads (Qualified / Converted)
              </p>
              <p className="mt-1 text-2xl font-bold" data-testid="admin-crm-leads">
                {data.total_leads} ({data.qualified_leads} / {data.converted_leads})
              </p>
            </div>
            <div className="rounded-[8px] border border-[#CBD5E1] bg-[#F8FAFC] p-4 dark:border-[#334155] dark:bg-[#111827]">
              <p className="text-xs font-bold uppercase opacity-70">
                Opportunities (Won)
              </p>
              <p className="mt-1 text-2xl font-bold" data-testid="admin-crm-opps">
                {data.total_opportunities} ({data.won_opportunities})
              </p>
            </div>
            <div className="rounded-[8px] border border-[#CBD5E1] bg-[#F8FAFC] p-4 dark:border-[#334155] dark:bg-[#111827]">
              <p className="text-xs font-bold uppercase opacity-70">Active Pipelines</p>
              <p className="mt-1 text-2xl font-bold">{data.active_pipelines}</p>
            </div>
            <div className="rounded-[8px] border border-[#CBD5E1] bg-[#F8FAFC] p-4 dark:border-[#334155] dark:bg-[#111827]">
              <p className="text-xs font-bold uppercase opacity-70">Active Segments</p>
              <p className="mt-1 text-2xl font-bold">{data.active_segments}</p>
            </div>
            <div className="rounded-[8px] border border-[#CBD5E1] bg-[#F8FAFC] p-4 dark:border-[#334155] dark:bg-[#111827]">
              <p className="text-xs font-bold uppercase opacity-70">Bulk Import Jobs</p>
              <p className="mt-1 text-2xl font-bold">{data.import_jobs_total}</p>
            </div>
            <div className="rounded-[8px] border border-[#CBD5E1] bg-[#F8FAFC] p-4 dark:border-[#334155] dark:bg-[#111827]">
              <p className="text-xs font-bold uppercase opacity-70">Bulk Export Jobs</p>
              <p className="mt-1 text-2xl font-bold">{data.export_jobs_total}</p>
            </div>
          </div>
        ) : null}
      </PulseCard>
    </div>
  );
}
