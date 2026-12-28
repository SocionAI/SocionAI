"use client";

import type { AutomationAdminOverviewDTO } from "@socion/ts-types";
import {
  ApiClientError,
  ErrorState,
  LoadingState,
  PulseCard,
  apiRequest,
} from "@socion/ui";
import { useQuery } from "@tanstack/react-query";
import React from "react";
import { useAdminSessionStore } from "@/store/session";

/** Platform monitoring receives counts only; tenant workflows remain tenant scoped. */
export function AdminAutomationMonitorPanel(): React.ReactElement {
  const user = useAdminSessionStore((session) => session.user);
  const overview = useQuery({
    queryKey: ["admin-automation-overview", user?.id, user?.platform_role],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async ({ signal }) =>
      (
        await apiRequest<AutomationAdminOverviewDTO>(
          "/api/v1/automations/admin/overview",
          { signal },
        )
      ).data,
    retry: (count, error) =>
      !(error instanceof ApiClientError && error.status === 403) && count < 1,
    refetchInterval: (query) => (query.state.error ? false : 5000),
    refetchIntervalInBackground: false,
  });
  if (!user?.is_platform_admin)
    return (
      <ErrorState message="Platform monitoring permission is required to view automation totals." />
    );
  if (overview.isPending)
    return <LoadingState message="Loading automation operations..." />;
  if (overview.isError || !overview.data)
    return (
      <ErrorState
        message={
          overview.error instanceof ApiClientError &&
          overview.error.status === 403
            ? "Your platform role does not include automation monitoring. Contact a platform administrator."
            : "We couldn't load automation totals. Refresh to try again."
        }
        onRetry={() => void overview.refetch()}
      />
    );
  const data = overview.data;
  return (
    <section
      data-testid="admin-automation-monitor"
      className="min-w-0 space-y-4"
    >
      <PulseCard
        variant="default"
        eyebrow="PLATFORM OPERATIONS"
        title="Automation oversight"
        actions={
          <button
            type="button"
            disabled={overview.isFetching}
            onClick={() => void overview.refetch()}
            className="min-h-[var(--socion-control-height)] rounded-[var(--socion-radius-control)] border border-[var(--socion-border)] bg-[var(--socion-surface-secondary)] px-3 py-2 text-sm font-semibold text-[var(--socion-text-primary)] focus-visible:outline focus-visible:outline-[var(--socion-focus)] disabled:opacity-60"
          >
            Refresh totals
          </button>
        }
      
        hint={{
          what: "Displays and manages automation oversight controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes automation oversight governance and day-to-day workflow execution.",
        }}
      >
        <p className="mb-4 text-sm text-[var(--socion-text-secondary)]">
          Aggregate execution health across the platform. Customer workflow
          configuration and run details remain available only inside authorized
          workspaces.
        </p>
        {data.partial && (
          <p
            role="status"
            className="mb-4 rounded-[var(--socion-radius-control)] border border-[var(--socion-border)] bg-[var(--socion-surface-secondary)] p-3 text-sm font-semibold text-[var(--socion-text-primary)]"
          >
            Partial platform totals: {data.organizations_scanned} organizations
            were scanned. Additional organizations are not included in these
            counts.
          </p>
        )}
        <dl
          className="grid min-w-0 gap-4 sm:grid-cols-2 lg:grid-cols-3"
          aria-label="Platform automation totals"
        >
          {(
            [
              ["Workflows", data.workflows],
              ["Active workflows", data.active_workflows],
              ["Total runs", data.total_runs],
              ["Queued runs", data.queued_runs],
              ["Pending approvals", data.pending_approvals],
              ["Failed runs", data.failed_runs],
              ["Completed runs", data.completed_runs],
            ] as const
          ).map(([label, value]) => (
            <div
              key={label}
              className="min-w-0 rounded-[var(--socion-radius-control)] border border-[var(--socion-border)] bg-[var(--socion-surface)] p-4 text-[var(--socion-text-primary)]"
            >
              <dt className="text-sm text-[var(--socion-text-secondary)]">
                {label}
              </dt>
              <dd className="mt-2 text-2xl font-semibold">{value}</dd>
            </div>
          ))}
        </dl>
        <p
          role="status"
          className="mt-4 text-sm text-[var(--socion-text-secondary)]"
        >
          Last checked {new Date(overview.dataUpdatedAt).toLocaleTimeString()}.
          Totals refresh while this page is visible.
        </p>
      </PulseCard>
    </section>
  );
}
