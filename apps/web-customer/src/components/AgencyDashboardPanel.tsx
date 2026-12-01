"use client";

import type { AgencyDashboardSummaryDTO } from "@damco/ts-types";
import { PulseCard, StatusBadge, apiRequest } from "@damco/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React from "react";
import { useCustomerSessionStore } from "@/store/session";

export interface AgencyDashboardPanelProps {
  onNavigate: (tab: string) => void;
}

export function AgencyDashboardPanel({
  onNavigate,
}: AgencyDashboardPanelProps): React.ReactElement {
  const accessToken = useCustomerSessionStore((s) => s.accessToken);
  const user = useCustomerSessionStore((s) => s.user);
  const activeOrgId = useCustomerSessionStore((s) => s.activeOrgId);
  const organizations = useCustomerSessionStore((s) => s.organizations);
  const setActiveOrgId = useCustomerSessionStore((s) => s.setActiveOrgId);
  const queryClient = useQueryClient();

  const agencyQuery = useQuery({
    queryKey: ["agency-dashboard-summary", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<AgencyDashboardSummaryDTO>("/api/v1/platform/dashboard/agency", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const switchToOrg = async (orgId: string): Promise<void> => {
    setActiveOrgId(orgId);
    await queryClient.invalidateQueries();
    onNavigate("dashboard");
  };

  const data = agencyQuery.data;

  return (
    <div className="space-y-6" data-testid="agency-dashboard-panel">
      <PulseCard
        variant="cream"
        eyebrow="AGENCY MULTI-CLIENT CONTROL"
        title={data ? `${data.organization_name} — Client Portfolio` : "Agency Portfolio"}
        actions={
          <button
            type="button"
            onClick={() => onNavigate("workspace")}
            className="rounded-[6px] bg-[#100D08] px-3 py-1.5 text-xs font-bold uppercase tracking-wider text-white hover:bg-[#E32200]"
          >
            Manage Client Requests
          </button>
        }
      >
        {agencyQuery.isLoading ? (
          <p className="text-sm opacity-75">Loading agency portfolio...</p>
        ) : data && !data.is_agency_org ? (
          <div className="space-y-3 text-sm">
            <p>
              Your active organization is currently a <strong>STANDARD</strong> workspace. Switch to
              an <strong>AGENCY</strong> organization in the top selector or create one under{" "}
              <strong>Workspace & Team</strong> to manage external client portfolios.
            </p>
            <button
              type="button"
              onClick={() => onNavigate("workspace")}
              className="rounded-[6px] bg-[#E32200] px-4 py-2 text-xs font-bold uppercase tracking-wider text-white"
            >
              Go to Workspace & Team
            </button>
          </div>
        ) : data ? (
          <div className="space-y-5">
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="rounded-[8px] border border-[#E5DDD5] bg-white p-4 dark:border-[#3A322C] dark:bg-[#100D08]">
                <p className="text-xs font-bold uppercase tracking-wider opacity-70">
                  Total Client Relationships
                </p>
                <p className="mt-1 text-2xl font-bold">{data.portfolio_totals.total_clients}</p>
              </div>
              <div className="rounded-[8px] border border-[#E5DDD5] bg-white p-4 dark:border-[#3A322C] dark:bg-[#100D08]">
                <p className="text-xs font-bold uppercase tracking-wider opacity-70">
                  Active Delegations
                </p>
                <p className="mt-1 text-2xl font-bold">
                  {data.portfolio_totals.active_clients ?? 0}
                </p>
              </div>
            </div>

            {data.clients.length === 0 ? (
              <p className="text-xs opacity-75">
                No linked client organizations yet. Request client access from Workspace & Team.
              </p>
            ) : (
              <div className="overflow-x-auto rounded-[6px] border border-[#E5DDD5] bg-white dark:border-[#3A322C] dark:bg-[#100D08]">
                <table className="w-full text-left text-xs">
                  <thead className="bg-[#FAF8F5] dark:bg-[#1E1813]">
                    <tr>
                      <th className="px-3 py-2 font-bold">Client Organization</th>
                      <th className="px-3 py-2 font-bold">Status</th>
                      <th className="px-3 py-2 font-bold">Granted Scopes</th>
                      <th className="px-3 py-2 font-bold">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#E5DDD5] dark:divide-[#3A322C]">
                    {data.clients.map((client) => {
                      const canSwitch = organizations.some(
                        (o) => o.organization_id === client.client_org_id
                      );
                      return (
                        <tr key={client.relationship_id}>
                          <td className="px-3 py-2 font-bold">{client.client_org_name}</td>
                          <td className="px-3 py-2">
                            <StatusBadge status={client.relationship_status} />
                          </td>
                          <td className="px-3 py-2">
                            {client.granted_permissions.slice(0, 4).join(", ") || "Role Default"}
                          </td>
                          <td className="px-3 py-2">
                            {canSwitch ? (
                              <button
                                type="button"
                                onClick={() => void switchToOrg(client.client_org_id)}
                                className="rounded bg-[#E32200] px-2.5 py-1 text-[11px] font-bold text-white"
                              >
                                Switch Context
                              </button>
                            ) : (
                              <span className="opacity-65">Assign staff in Workspace tab</span>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        ) : null}
      </PulseCard>
    </div>
  );
}
