"use client";

import type { AuditLogEntry, Organization } from "@socion/ts-types";
import {
  apiRequest,
  ApiClientError,
  DataTable,
  FilterBar,
  Pagination,
  PulseCard,
  SearchableMultiSelect,
  SearchInput,
  StatusBadge,
} from "@socion/ui";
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
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<string[]>([]);
  const [sortBy, setSortBy] = useState<"name" | "org_type" | "status" | "country">("name");
  const [sortOrder, setSortOrder] = useState<"asc" | "desc">("asc");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);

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
            className="rounded-[6px] bg-[var(--brand-ink)] px-3.5 py-2 text-xs font-bold uppercase tracking-wider text-white hover:bg-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)]"
          >
            Reload Tenants
          </button>
        }
      
        hint={{
          what: "Displays and manages organizations directory controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes organizations directory governance and day-to-day workflow execution.",
        }}
      >
        {actionMsg && (
          <div className="mb-4 rounded-[6px] bg-[var(--brand-ink)] px-4 py-2.5 text-sm font-bold text-white dark:bg-[#F0FDFA] dark:text-[var(--brand-ink)]">
            {actionMsg}
          </div>
        )}
        {errorMsg && (
          <div className="mb-4 rounded-[6px] bg-[var(--brand-primary)] px-4 py-2.5 text-sm font-bold text-white">
            {errorMsg}
          </div>
        )}

        <div className="space-y-4">
          <FilterBar>
            <SearchInput
              value={search}
              onChange={(v) => {
                setSearch(v);
                setPage(1);
              }}
              placeholder="Search organizations..."
              testId="admin-orgs-search"
              className="min-w-[220px] flex-1"
            />
            <SearchableMultiSelect
              label="Status"
              options={[
                { value: "ACTIVE", label: "Active" },
                { value: "TRIALING", label: "Trialing" },
                { value: "SUSPENDED", label: "Suspended" },
              ]}
              selectedValues={statusFilter}
              onChange={(vals) => {
                setStatusFilter(vals);
                setPage(1);
              }}
              testId="admin-orgs-status-filter"
              className="min-w-[180px]"
            />
          </FilterBar>

          {(() => {
            const q = search.trim().toLowerCase();
            const filtered = (orgsQuery.data ?? []).filter((org) => {
              if (statusFilter.length > 0 && !statusFilter.includes(org.status)) return false;
              if (!q) return true;
              return (
                org.name.toLowerCase().includes(q) ||
                org.id.toLowerCase().includes(q) ||
                org.org_type.toLowerCase().includes(q)
              );
            });
            const sorted = [...filtered].sort((a, b) => {
              const av = String(a[sortBy] ?? "").toLowerCase();
              const bv = String(b[sortBy] ?? "").toLowerCase();
              return sortOrder === "asc" ? av.localeCompare(bv) : bv.localeCompare(av);
            });
            const totalItems = sorted.length;
            const totalPages = Math.max(1, Math.ceil(totalItems / pageSize));
            const safePage = Math.min(page, totalPages);
            const pagedRows = sorted.slice((safePage - 1) * pageSize, safePage * pageSize);

            return (
              <>
                <DataTable
                  testId="admin-orgs-table"
                  exportFilename="organizations"
                  isLoading={orgsQuery.isLoading}
                  rows={pagedRows}
                  rowKey={(org) => org.id}
                  rowTestId={(org) => `admin-org-row-${org.id}`}
                  sortBy={sortBy}
                  sortOrder={sortOrder}
                  onSort={(col) => {
                    const key = col as typeof sortBy;
                    if (sortBy === key) {
                      setSortOrder((prev) => (prev === "asc" ? "desc" : "asc"));
                    } else {
                      setSortBy(key);
                      setSortOrder("asc");
                    }
                  }}
                  emptyTitle="No matching organizations"
                  emptyDescription="Try clearing your search or status filters."
                  columns={[
                    {
                      key: "name",
                      header: "Organization",
                      sortable: true,
                      exportValue: (org) => `${org.name} (${org.id})`,
                      render: (org) => (
                        <div>
                          <div className="font-bold">{org.name}</div>
                          <div className="font-mono text-xs opacity-70">{org.id}</div>
                        </div>
                      ),
                    },
                    {
                      key: "org_type",
                      header: "Type",
                      sortable: true,
                      exportValue: (org) => org.org_type,
                      render: (org) => org.org_type,
                    },
                    {
                      key: "status",
                      header: "Status",
                      sortable: true,
                      exportValue: (org) => org.status,
                      render: (org) => <StatusBadge status={org.status} />,
                    },
                    {
                      key: "country",
                      header: "Country",
                      sortable: true,
                      exportValue: (org) => org.country || "US",
                      render: (org) => org.country || "US",
                    },
                    {
                      key: "governance",
                      header: "Governance",
                      align: "right",
                      exportValue: () => "",
                      render: (org) => (
                        <div className="space-x-2 text-right">
                          <button
                            type="button"
                            data-testid={`inspect-audit-${org.id}`}
                            onClick={() => setSelectedOrgId(org.id)}
                            className="rounded-[6px] border border-[var(--brand-ink)]/30 px-3 py-1 text-xs font-bold uppercase hover:bg-[#F0FDFA] dark:border-white/30 dark:hover:bg-[#1E293B]"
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
                                : "bg-[var(--brand-primary)] hover:bg-[#134E4A]"
                            }`}
                          >
                            {org.status === "SUSPENDED" ? "Reinstate" : "Suspend"}
                          </button>
                        </div>
                      ),
                    },
                  ]}
                />
                <Pagination
                  page={safePage}
                  pageSize={pageSize}
                  totalItems={totalItems}
                  totalPages={totalPages}
                  hasNext={safePage < totalPages}
                  hasPrevious={safePage > 1}
                  onPageChange={setPage}
                  onPageSizeChange={(next) => {
                    setPageSize(next);
                    setPage(1);
                  }}
                />
              </>
            );
          })()}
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
        
        hint={{
          what: "Displays and manages immutable audit trail controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes immutable audit trail governance and day-to-day workflow execution.",
        }}
      >
          <ul className="space-y-2 text-sm" data-testid="admin-audit-log-list">
            {(auditQuery.data ?? []).map((entry) => (
              <li
                key={entry.id}
                className="rounded-[6px] border border-[var(--brand-ink)]/15 bg-white p-3 dark:border-white/15 dark:bg-[var(--brand-ink)]"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-bold text-[var(--brand-primary)]">{entry.action}</span>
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
