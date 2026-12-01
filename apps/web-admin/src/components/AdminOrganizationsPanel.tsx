"use client";

import type { AuditLogEntry, Organization } from "@damco/ts-types";
import { apiRequest, ApiClientError, PulseCard, StatusBadge } from "@damco/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
import { useAdminSessionStore } from "@/store/session";

export function AdminOrganizationsPanel(): React.ReactElement {
  const accessToken = useAdminSessionStore((s) => s.accessToken);
  const user = useAdminSessionStore((s) => s.user);
  const queryClient = useQueryClient();

  const [selectedOrgId, setSelectedOrgId] = useState<string | null>(null);
  const [actionMsg, setActionMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const orgsQuery = useQuery({
    queryKey: ["admin-organizations", user?.id],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () =>
      (
        await apiRequest<Organization[]>("/api/v1/admin/organizations", {
          accessToken,
        })
      ).data,
  });

  const auditQuery = useQuery({
    queryKey: ["admin-org-audit", selectedOrgId, user?.id],
    enabled: Boolean(user?.is_platform_admin && selectedOrgId),
    queryFn: async () =>
      (
        await apiRequest<AuditLogEntry[]>(
          `/api/v1/organizations/${selectedOrgId}/audit-logs`,
          {
            accessToken,
            organizationId: selectedOrgId,
          }
        )
      ).data,
  });

  const toggleOrgStatus = async (org: Organization): Promise<void> => {
    if (!user?.is_platform_admin) return;
    setErrorMsg(null);
    setActionMsg(null);
    const isSuspended = org.status === "SUSPENDED";
    const endpoint = isSuspended
      ? `/api/v1/organizations/${org.id}/reinstate`
      : `/api/v1/organizations/${org.id}/suspend`;
    try {
      await apiRequest<Organization>(endpoint, {
        method: "POST",
        accessToken,
        organizationId: org.id,
        includeIdempotencyKey: true,
      });
      setActionMsg(
        `Organization "${org.name}" ${isSuspended ? "reinstated" : "suspended"} successfully.`
      );
      await queryClient.invalidateQueries({ queryKey: ["admin-organizations"] });
      if (selectedOrgId === org.id) {
        await queryClient.invalidateQueries({ queryKey: ["admin-org-audit", org.id] });
      }
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Operation failed");
    }
  };

  return (
    <div className="space-y-6">
      <PulseCard
        eyebrow="MULTI-TENANT GOVERNANCE"
        title="Organizations Directory"
        actions={
          <button
            type="button"
            onClick={() => void orgsQuery.refetch()}
            className="rounded-[6px] bg-[#100D08] px-3.5 py-2 text-xs font-bold uppercase tracking-wider text-white hover:bg-[#E32200] dark:bg-white dark:text-[#100D08]"
          >
            Reload Tenants
          </button>
        }
      >
        {actionMsg && (
          <div className="mb-4 rounded-[6px] bg-[#100D08] px-4 py-2.5 text-sm font-bold text-white dark:bg-[#FBEEDB] dark:text-[#100D08]">
            {actionMsg}
          </div>
        )}
        {errorMsg && (
          <div className="mb-4 rounded-[6px] bg-[#E32200] px-4 py-2.5 text-sm font-bold text-white">
            {errorMsg}
          </div>
        )}

        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-sm" data-testid="admin-orgs-table">
            <thead>
              <tr className="border-b-2 border-[#100D08] text-xs font-bold uppercase tracking-wider dark:border-white">
                <th className="py-2.5 pr-4">Organization</th>
                <th className="py-2.5 pr-4">Type</th>
                <th className="py-2.5 pr-4">Status</th>
                <th className="py-2.5 pr-4">Country</th>
                <th className="py-2.5 text-right">Governance</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#100D08]/10 dark:divide-white/10">
              {(orgsQuery.data ?? []).map((org) => (
                <tr key={org.id} data-testid={`admin-org-row-${org.id}`}>
                  <td className="py-3 pr-4">
                    <div className="font-bold">{org.name}</div>
                    <div className="font-mono text-xs opacity-70">{org.id}</div>
                  </td>
                  <td className="py-3 pr-4">{org.org_type}</td>
                  <td className="py-3 pr-4">
                    <StatusBadge status={org.status} />
                  </td>
                  <td className="py-3 pr-4">{org.country || "US"}</td>
                  <td className="space-x-2 py-3 text-right">
                    <button
                      type="button"
                      data-testid={`inspect-audit-${org.id}`}
                      onClick={() => setSelectedOrgId(org.id)}
                      className="rounded-[6px] border border-[#100D08]/30 px-3 py-1 text-xs font-bold uppercase hover:bg-[#FBEEDB] dark:border-white/30 dark:hover:bg-[#241E18]"
                    >
                      Audit Logs
                    </button>
                    <button
                      type="button"
                      data-testid={`toggle-suspend-${org.id}`}
                      onClick={() => void toggleOrgStatus(org)}
                      className={`rounded-[6px] px-3 py-1 text-xs font-bold uppercase text-white ${
                        org.status === "SUSPENDED"
                          ? "bg-[#330033] hover:bg-[#721562]"
                          : "bg-[#E32200] hover:bg-[#94122C]"
                      }`}
                    >
                      {org.status === "SUSPENDED" ? "Reinstate" : "Suspend"}
                    </button>
                  </td>
                </tr>
              ))}
              {!orgsQuery.isLoading && (orgsQuery.data ?? []).length === 0 && (
                <tr>
                  <td colSpan={5} className="py-6 text-center opacity-70">
                    No organizations registered yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </PulseCard>

      {selectedOrgId && (
        <PulseCard
          variant="cream"
          eyebrow="IMMUTABLE AUDIT TRAIL"
          title={`Audit Events for ${selectedOrgId}`}
          actions={
            <button
              type="button"
              onClick={() => setSelectedOrgId(null)}
              className="text-xs font-bold uppercase underline"
            >
              Close
            </button>
          }
        >
          <ul className="space-y-2 text-sm" data-testid="admin-audit-log-list">
            {(auditQuery.data ?? []).map((entry) => (
              <li
                key={entry.id}
                className="rounded-[6px] border border-[#100D08]/15 bg-white p-3 dark:border-white/15 dark:bg-[#100D08]"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-bold text-[#E32200]">{entry.action}</span>
                  <span className="text-xs opacity-70">{entry.created_at}</span>
                </div>
                <div className="mt-1 text-xs opacity-80">
                  Resource: {entry.resource_type} {entry.resource_id ?? ""}
                </div>
              </li>
            ))}
            {!auditQuery.isLoading && (auditQuery.data ?? []).length === 0 && (
              <li className="opacity-70">No audit events recorded for this organization yet.</li>
            )}
          </ul>
        </PulseCard>
      )}
    </div>
  );
}
