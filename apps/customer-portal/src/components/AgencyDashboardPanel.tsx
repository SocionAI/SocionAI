"use client";

import type { AgencyDashboardSummaryDTO } from "@socion/ts-types";
import { DataTable, PulseCard, StatusBadge, apiRequest } from "@socion/ui";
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
            className="rounded-[6px] bg-[var(--brand-ink)] px-3 py-1.5 text-xs font-bold uppercase tracking-wider text-white hover:bg-[var(--brand-primary)]"
          >
            Manage Client Requests
          </button>
        }
      
        hint={{
          what: "Displays and manages agency multi-client control controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes agency multi-client control governance and day-to-day workflow execution.",
        }}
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
              className="rounded-[6px] bg-[var(--brand-primary)] px-4 py-2 text-xs font-bold uppercase tracking-wider text-white"
            >
              Go to Workspace & Team
            </button>
          </div>
        ) : data ? (
          <div className="space-y-5">
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="rounded-[8px] border border-[#CBD5E1] bg-white p-4 dark:border-[#334155] dark:bg-[var(--brand-ink)]">
                <p className="text-xs font-bold uppercase tracking-wider opacity-70">
                  Total Client Relationships
                </p>
                <p className="mt-1 text-2xl font-bold">{data.portfolio_totals.total_clients}</p>
              </div>
              <div className="rounded-[8px] border border-[#CBD5E1] bg-white p-4 dark:border-[#334155] dark:bg-[var(--brand-ink)]">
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
              <DataTable
                testId="agency-clients-table"
                exportFilename="agency-clients"
                rows={data.clients}
                rowKey={(client) => client.relationship_id}
                columns={[
                  {
                    key: "client_org_name",
                    header: "Client Organization",
                    exportValue: (c) => c.client_org_name,
                    render: (c) => <span className="font-bold">{c.client_org_name}</span>,
                  },
                  {
                    key: "relationship_status",
                    header: "Status",
                    exportValue: (c) => c.relationship_status,
                    render: (c) => <StatusBadge status={c.relationship_status} />,
                  },
                  {
                    key: "granted_permissions",
                    header: "Granted Scopes",
                    exportValue: (c) =>
                      c.granted_permissions.slice(0, 4).join(", ") || "Role Default",
                    render: (c) =>
                      c.granted_permissions.slice(0, 4).join(", ") || "Role Default",
                  },
                  {
                    key: "actions",
                    header: "Actions",
                    exportValue: () => "",
                    render: (client) => {
                      const canSwitch = organizations.some(
                        (o) => o.organization_id === client.client_org_id
                      );
                      return canSwitch ? (
                        <button
                          type="button"
                          onClick={() => void switchToOrg(client.client_org_id)}
                          className="rounded bg-[var(--brand-primary)] px-2.5 py-1 text-[11px] font-bold text-white"
                        >
                          Switch Context
                        </button>
                      ) : (
                        <span className="opacity-65">Assign staff in Workspace tab</span>
                      );
                    },
                  },
                ]}
              />
            )}
          </div>
        ) : null}
      </PulseCard>
    </div>
  );
}
