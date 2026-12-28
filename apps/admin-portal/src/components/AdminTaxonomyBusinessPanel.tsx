"use client";

import type { Business } from "@socion/ts-types";
import { apiRequest, ApiClientError, PulseCard, StatusBadge } from "@socion/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
import { useAdminSessionStore } from "@/store/session";

interface TaxonomyItem {
  id: string;
  name: string;
  code?: string;
  slug?: string;
}

export function AdminTaxonomyBusinessPanel(): React.ReactElement {
  const accessToken = useAdminSessionStore((s) => s.accessToken);
  const user = useAdminSessionStore((s) => s.user);
  const activeOrgId = useAdminSessionStore((s) => s.activeOrgId);
  const queryClient = useQueryClient();

  const [msg, setMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const categoriesQuery = useQuery({
    queryKey: ["admin-categories", user?.id],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () =>
      (await apiRequest<TaxonomyItem[]>("/api/v1/businesses/categories")).data,
  });

  const industriesQuery = useQuery({
    queryKey: ["admin-industries", user?.id],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () =>
      (await apiRequest<TaxonomyItem[]>("/api/v1/businesses/industries")).data,
  });

  const businessesQuery = useQuery({
    queryKey: ["admin-org-businesses", user?.id, activeOrgId],
    enabled: Boolean(user?.is_platform_admin && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<Business[]>("/api/v1/businesses", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const seedTaxonomy = async (): Promise<void> => {
    if (!user?.is_platform_admin || !activeOrgId) return;
    setMsg(null);
    setErrorMsg(null);
    try {
      await apiRequest<Record<string, unknown>>("/api/v1/businesses/taxonomy/seed", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
      });
      setMsg("Business categories & industries seeded successfully.");
      await queryClient.invalidateQueries({ queryKey: ["admin-categories"] });
      await queryClient.invalidateQueries({ queryKey: ["admin-industries"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to seed taxonomy");
    }
  };

  return (
    <div className="space-y-6">
      {msg && (
        <div
          data-testid="taxonomy-seed-feedback"
          className="rounded-[6px] bg-[var(--brand-ink)] px-4 py-2.5 text-sm font-bold text-white dark:bg-[#F0FDFA] dark:text-[var(--brand-ink)]"
        >
          {msg}
        </div>
      )}
      {errorMsg && (
        <div className="rounded-[6px] bg-[var(--brand-primary)] px-4 py-2.5 text-sm font-bold text-white">
          {errorMsg}
        </div>
      )}

      <PulseCard
        eyebrow="BUSINESS TAXONOMY"
        title="Platform Categories & Industries"
        actions={
          <button
            type="button"
            data-testid="seed-taxonomy-btn"
            onClick={() => void seedTaxonomy()}
            className="rounded-[6px] bg-[var(--brand-primary)] px-4 py-2 text-xs font-bold uppercase tracking-wider text-white hover:bg-[#134E4A]"
          >
            Seed Default Taxonomy
          </button>
        }
      
        hint={{
          what: "Displays and manages platform categories & industries controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes platform categories & industries governance and day-to-day workflow execution.",
        }}
      >
        <div className="grid gap-6 md:grid-cols-2">
          <div>
            <h3 className="mb-2 text-xs font-bold uppercase tracking-wider">
              Categories ({categoriesQuery.data?.length ?? 0})
            </h3>
            <div className="flex flex-wrap gap-2" data-testid="taxonomy-categories-list">
              {(categoriesQuery.data ?? []).map((cat) => (
                <span
                  key={cat.id}
                  className="rounded-[6px] bg-[#F0FDFA] px-3 py-1 text-xs font-bold text-[var(--brand-ink)] dark:bg-[#1E293B] dark:text-white"
                >
                  {cat.name}
                </span>
              ))}
              {(categoriesQuery.data ?? []).length === 0 && (
                <span className="text-sm opacity-70">No categories yet — click Seed Default Taxonomy.</span>
              )}
            </div>
          </div>

          <div>
            <h3 className="mb-2 text-xs font-bold uppercase tracking-wider">
              Industries ({industriesQuery.data?.length ?? 0})
            </h3>
            <div className="flex flex-wrap gap-2" data-testid="taxonomy-industries-list">
              {(industriesQuery.data ?? []).map((ind) => (
                <span
                  key={ind.id}
                  className="rounded-[6px] border border-[var(--brand-ink)]/20 px-3 py-1 text-xs font-bold dark:border-white/20"
                >
                  {ind.name}
                </span>
              ))}
              {(industriesQuery.data ?? []).length === 0 && (
                <span className="text-sm opacity-70">No industries yet.</span>
              )}
            </div>
          </div>
        </div>
      </PulseCard>

      <PulseCard
        variant="cream"
        eyebrow="ACTIVE ORGANIZATION SCOPE"
        title="Business Profiles in Platform Org"
      
        hint={{
          what: "Displays and manages business profiles in platform org controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes business profiles in platform org governance and day-to-day workflow execution.",
        }}
      >
        <div className="space-y-2 text-sm">
          {(businessesQuery.data ?? []).map((b) => (
            <div
              key={b.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-[6px] border border-[var(--brand-ink)]/15 bg-white p-3 dark:border-white/15 dark:bg-[var(--brand-ink)]"
            >
              <div>
                <div className="font-bold">{b.name}</div>
                <div className="text-xs opacity-75">
                  {b.country} &middot; {b.timezone}
                </div>
              </div>
              <StatusBadge status={b.verification_status} />
            </div>
          ))}
          {(businessesQuery.data ?? []).length === 0 && (
            <p className="opacity-70">No businesses attached to the platform admin workspace.</p>
          )}
        </div>
      </PulseCard>
    </div>
  );
}
