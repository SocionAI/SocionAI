"use client";

import type {
  AutomationCapabilitiesDTO,
  AutomationDashboardDTO,
  AutomationRunDTO,
  AutomationWorkflowDTO,
} from "@socion/ts-types";
import {
  ApiClientError,
  ConfirmDialog,
  DataTable,
  ErrorState,
  FilterDropdown,
  LoadingState,
  Pagination,
  SearchInput,
  StatusBadge,
  apiRequest,
  usePaginatedQuery,
  type DataTableColumn,
} from "@socion/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useCallback, useEffect, useRef, useState } from "react";
import { useCustomerSessionStore } from "@/store/session";
import {
  AutomationRunMonitor,
  automationRunStatuses,
  automationTerminalStatuses,
  formatAutomationTime,
} from "./AutomationRunMonitor";
import { AutomationWorkflowEditor } from "./AutomationWorkflowEditor";
import { LandingPageCroPresetModal } from "./LandingPageCroPresetModal";
import { LeadGenerationAgentModal } from "./LeadGenerationAgentModal";
import { LinkedInAutopilotPresetModal } from "./LinkedInAutopilotPresetModal";
import { ProcessImprovementPresetModal } from "./ProcessImprovementPresetModal";
import { ViralVideoPipelineModal } from "./ViralVideoPipelineModal";
import { automationStyles as styles } from "./automationStyles";
import { automationErrorMessage } from "./automationGraph";

interface Selection {
  workflow: string | null;
  run: string | null;
}
const validId =
  /^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i;
function readSelection(): Selection {
  if (typeof window === "undefined") return { workflow: null, run: null };
  const query = new URL(window.location.href).searchParams;
  const workflow = query.get("workflow");
  const run = query.get("run");
  return {
    workflow:
      workflow && (workflow === "new" || validId.test(workflow))
        ? workflow
        : null,
    run: run && validId.test(run) ? run : null,
  };
}

/** Actual tenant API data drives the editor, capability gates and execution monitor. */
export function AutomationWorkspacePanel({
  onDirtyChange,
}: {
  onDirtyChange?: (dirty: boolean) => void;
}): React.ReactElement {
  const { user, activeOrgId } = useCustomerSessionStore();
  return (
    <AutomationWorkspaceContent
      key={`${activeOrgId}-${user?.id}`}
      onDirtyChange={onDirtyChange}
    />
  );
}

function AutomationWorkspaceContent({
  onDirtyChange,
}: {
  onDirtyChange?: (dirty: boolean) => void;
}): React.ReactElement {
  const { user, accessToken, activeOrgId } = useCustomerSessionStore();
  const client = useQueryClient();
  const [selection, setSelection] = useState<Selection>(readSelection);
  const [pendingSelection, setPendingSelection] = useState<Selection | null>(
    null,
  );
  const [dirty, setDirty] = useState(false);
  const [autopilotOpen, setAutopilotOpen] = useState(false);
  const [croPresetOpen, setCroPresetOpen] = useState(false);
  const [viralVideoOpen, setViralVideoOpen] = useState(false);
  const [leadGenOpen, setLeadGenOpen] = useState(false);
  const [processImproveOpen, setProcessImproveOpen] = useState(false);
  const [section, setSection] = useState<"workflows" | "runs">(() =>
    readSelection().run ? "runs" : "workflows",
  );
  const capabilities = useQuery({
    queryKey: ["automation-capabilities", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    retry: false,
    queryFn: async ({ signal }) =>
      (
        await apiRequest<AutomationCapabilitiesDTO>(
          "/api/v1/automations/capabilities",
          { accessToken, organizationId: activeOrgId, signal },
        )
      ).data,
  });
  const canView = Boolean(
    user && activeOrgId && capabilities.data?.permissions.view,
  );
  const dashboard = useQuery({
    queryKey: ["automation-dashboard", activeOrgId, user?.id],
    enabled: canView,
    queryFn: async ({ signal }) =>
      (
        await apiRequest<AutomationDashboardDTO>(
          "/api/v1/automations/dashboard",
          { accessToken, organizationId: activeOrgId, signal },
        )
      ).data,
  });
  const workflows = usePaginatedQuery<AutomationWorkflowDTO>({
    path: "/api/v1/automations/workflows",
    requestOptions: { accessToken, organizationId: activeOrgId },
    enabled: canView && section === "workflows",
    initialPageSize: 10,
    defaultSortBy: "created_at",
    defaultSortOrder: "desc",
  });
  const selectedWorkflow =
    selection.workflow && selection.workflow !== "new"
      ? selection.workflow
      : "";
  const runs = usePaginatedQuery<
    AutomationRunDTO,
    { status: string; workflow_id: string }
  >({
    path: "/api/v1/automations/runs",
    requestOptions: { accessToken, organizationId: activeOrgId },
    enabled: canView && section === "runs",
    initialPageSize: 10,
    defaultSortBy: "created_at",
    defaultSortOrder: "desc",
    initialFilters: { status: "", workflow_id: selectedWorkflow },
  });
  const setRunFilter = runs.table.filters.setFilter;
  const runWorkflow = runs.table.filters.filters.workflow_id;
  useEffect(() => {
    if (runWorkflow !== selectedWorkflow)
      setRunFilter("workflow_id", selectedWorkflow);
  }, [runWorkflow, selectedWorkflow, setRunFilter]);
  const workflowDetail = useQuery({
    queryKey: [
      "automation-workflow",
      activeOrgId,
      user?.id,
      selection.workflow,
    ],
    enabled:
      canView && Boolean(selection.workflow && selection.workflow !== "new"),
    refetchOnWindowFocus: false,
    queryFn: async ({ signal }) =>
      (
        await apiRequest<AutomationWorkflowDTO>(
          `/api/v1/automations/workflows/${encodeURIComponent(selection.workflow ?? "")}`,
          { accessToken, organizationId: activeOrgId, signal },
        )
      ).data,
  });
  useEffect(() => {
    onDirtyChange?.(dirty);
    return () => onDirtyChange?.(false);
  }, [dirty, onDirtyChange]);
  useEffect(() => {
    const restore = (): void => {
      setSelection(readSelection());
      setSection(readSelection().run ? "runs" : "workflows");
    };
    window.addEventListener("popstate", restore);
    return () => window.removeEventListener("popstate", restore);
  }, []);
  const refreshWorkflows = workflows.refetch;
  const refreshRuns = runs.refetch;
  const runsFetchingRef = useRef(runs.isFetching);
  runsFetchingRef.current = runs.isFetching;
  const pendingRunsRefreshRef = useRef(false);
  const requestRunsRefresh = useCallback((): void => {
    if (runsFetchingRef.current) {
      pendingRunsRefreshRef.current = true;
      return;
    }
    refreshRuns();
  }, [refreshRuns]);
  useEffect(() => {
    if (!runs.isFetching && pendingRunsRefreshRef.current) {
      pendingRunsRefreshRef.current = false;
      refreshRuns();
    }
  }, [runs.isFetching, refreshRuns]);
  useEffect(() => {
    if (
      !canView ||
      section !== "runs" ||
      !runs.items.some(
        (run) =>
          !automationTerminalStatuses.has(run.status) &&
          run.status !== "PAUSED",
      )
    )
      return;
    const timer = window.setInterval(() => {
      if (document.visibilityState === "visible" && !runsFetchingRef.current)
        refreshRuns();
    }, 5000);
    return () => window.clearInterval(timer);
  }, [canView, section, runs.items, refreshRuns]);
  const applySelection = (next: Selection): void => {
    const url = new URL(window.location.href);
    url.searchParams.set("tab", "automations");
    for (const key of ["workflow", "run"] as const) {
      if (next[key]) url.searchParams.set(key, next[key]);
      else url.searchParams.delete(key);
    }
    window.history.replaceState(null, "", url);
    setSelection(next);
    setDirty(false);
    setSection(next.run ? "runs" : "workflows");
  };
  const select = (next: Selection): void => {
    if (
      dirty &&
      (next.workflow !== selection.workflow || next.run !== selection.run)
    )
      setPendingSelection(next);
    else applySelection(next);
  };
  const saved = (workflow: AutomationWorkflowDTO): void => {
    client.setQueryData(
      ["automation-workflow", activeOrgId, user?.id, workflow.id],
      workflow,
    );
    void client.invalidateQueries({ queryKey: ["automation-dashboard"] });
    refreshWorkflows();
    applySelection({ workflow: workflow.id, run: null });
  };
  const startedRun = (run: AutomationRunDTO): void => {
    void client.invalidateQueries({ queryKey: ["automation-dashboard"] });
    requestRunsRefresh();
    applySelection({ workflow: run.workflow_id, run: run.id });
  };
  if (capabilities.isPending)
    return <LoadingState message="Loading automation capabilities..." />;
  if (capabilities.isError || !capabilities.data)
    return (
      <ErrorState
        message={automationErrorMessage(
          capabilities.error,
          "We couldn't load automation capabilities. Try again before making changes.",
        )}
        onRetry={
          capabilities.error instanceof ApiClientError &&
          capabilities.error.status === 403
            ? undefined
            : () => void capabilities.refetch()
        }
      />
    );
  if (!canView)
    return (
      <section className={styles.panel} aria-label="Marketing automation">
        <h2 className="text-xl font-semibold">Marketing automation</h2>
        <p className={styles.muted}>
          You do not have permission to view automation in this workspace.
          Contact your workspace administrator.
        </p>
      </section>
    );
  const caps = capabilities.data;
  const workflowColumns: DataTableColumn<AutomationWorkflowDTO>[] = [
    {
      key: "name",
      header: "Workflow",
      render: (workflow) => (
        <button
          type="button"
          className={`${styles.button} max-w-full break-words text-left`}
          onClick={() => select({ workflow: workflow.id, run: null })}
        >
          {workflow.name}
        </button>
      ),
    },
    {
      key: "status",
      header: "Status",
      render: (workflow) => <StatusBadge status={workflow.status} />,
    },
    {
      key: "revision",
      header: "Revision",
      render: (workflow) => workflow.revision,
    },
    {
      key: "created_at",
      header: "Created",
      sortable: true,
      render: (workflow) => formatAutomationTime(workflow.created_at),
    },
  ];
  const runColumns: DataTableColumn<AutomationRunDTO>[] = [
    {
      key: "status",
      header: "Status",
      render: (run) => <StatusBadge status={run.status} />,
    },
    {
      key: "created_at",
      header: "Requested",
      sortable: true,
      render: (run) => formatAutomationTime(run.created_at),
    },
    { key: "retry_count", header: "Retries", render: (run) => run.retry_count },
    {
      key: "inspect",
      header: "Details",
      render: (run) => (
        <button
          type="button"
          className={styles.button}
          onClick={() => select({ workflow: run.workflow_id, run: run.id })}
        >
          View run
        </button>
      ),
    },
  ];
  const table = section === "workflows" ? workflows : runs;
  return (
    <div
      className="min-w-0 space-y-6 text-[var(--socion-text-primary)]"
      data-testid="automation-workspace-panel"
    >
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">Marketing automation</h1>
          <p className={styles.muted}>
            Build controlled workflows and follow every execution from start to
            finish.
          </p>
        </div>
        {caps.permissions.manage && (
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              className={styles.button}
              data-testid="open-lead-gen-agent-btn"
              onClick={() => setLeadGenOpen(true)}
            >
              Lead Generation Agent
            </button>
            <button
              type="button"
              className={styles.button}
              data-testid="open-viral-video-btn"
              onClick={() => setViralVideoOpen(true)}
            >
              AI Viral Video (Seedance)
            </button>
            <button
              type="button"
              className={styles.button}
              data-testid="open-linkedin-autopilot-btn"
              onClick={() => setAutopilotOpen(true)}
            >
              LinkedIn AI Autopilot
            </button>
            <button
              type="button"
              className={styles.button}
              data-testid="open-landing-page-cro-preset-btn"
              onClick={() => setCroPresetOpen(true)}
            >
              Landing Page CRO
            </button>
            <button
              type="button"
              className={styles.button}
              data-testid="open-process-improvement-preset-btn"
              onClick={() => setProcessImproveOpen(true)}
            >
              SOP Improvement (AI)
            </button>
            <button
              type="button"
              className={styles.primary}
              onClick={() => select({ workflow: "new", run: null })}
            >
              New workflow
            </button>
          </div>
        )}
      </header>
      {dashboard.data && (
        <dl
          className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4"
          aria-label="Automation summary"
        >
          {[
            ["Workflows", dashboard.data.workflows],
            ["Active workflows", dashboard.data.active_workflows],
            ["Completed runs", dashboard.data.completed_runs],
            ["Failed runs", dashboard.data.failed_runs],
            ["Pending approvals", dashboard.data.pending_approvals],
            ["Total runs", dashboard.data.total_runs],
          ].map(([label, value]) => (
            <div className={styles.panel} key={label}>
              <dt className={styles.muted}>{label}</dt>
              <dd className="mt-2 text-2xl font-semibold">{value}</dd>
            </div>
          ))}
        </dl>
      )}
      {dashboard.isError && (
        <p role="status" className={styles.muted}>
          Automation totals could not be loaded.{" "}
          <button
            type="button"
            className={styles.button}
            onClick={() => void dashboard.refetch()}
          >
            Refresh summary
          </button>
        </p>
      )}
      <details className={styles.panel}>
        <summary className="cursor-pointer font-semibold">
          Available triggers and actions
        </summary>
        <div className="mt-3 grid gap-4 sm:grid-cols-2">
          {[
            ["Triggers", caps.triggers],
            ["Actions", caps.actions],
          ].map(([label, entries]) => (
            <section key={String(label)}>
              <h2 className="font-semibold">{String(label)}</h2>
              <ul className="space-y-2 text-sm">
                {(entries as AutomationCapabilitiesDTO["actions"]).map(
                  (entry) => (
                    <li key={entry.key}>
                      <span className="font-medium">{entry.label}</span> —{" "}
                      {entry.available
                        ? "Available"
                        : entry.reason || "Unavailable in this workspace"}
                    </li>
                  ),
                )}
              </ul>
            </section>
          ))}
        </div>
      </details>
      {selection.workflow && (
        <section className={styles.panel}>
          <div className="mb-4 flex flex-wrap gap-2">
            <button
              type="button"
              className={styles.button}
              onClick={() => select({ workflow: null, run: null })}
            >
              Back to all workflows
            </button>
            {selection.workflow !== "new" && (
              <button
                type="button"
                className={styles.button}
                onClick={() => setSection("runs")}
              >
                Workflow runs
              </button>
            )}
          </div>
          {selection.workflow === "new" ? (
            caps.permissions.manage ? (
              <AutomationWorkflowEditor
                key="new"
                workflow={null}
                capabilities={caps}
                onSaved={saved}
                onRun={startedRun}
                onDirtyChange={setDirty}
              />
            ) : (
              <p className={styles.muted}>
                You do not have permission to create workflows.
              </p>
            )
          ) : workflowDetail.isPending ? (
            <LoadingState message="Loading workflow..." />
          ) : workflowDetail.isError || !workflowDetail.data ? (
            <ErrorState
              message="We couldn't load this workflow. It may not be available in this workspace."
              onRetry={() => void workflowDetail.refetch()}
            />
          ) : (
            <AutomationWorkflowEditor
              key={workflowDetail.data.id}
              workflow={workflowDetail.data}
              capabilities={caps}
              onSaved={saved}
              onRun={startedRun}
              onDirtyChange={setDirty}
            />
          )}
        </section>
      )}
      {selection.run && (
        <AutomationRunMonitor
          key={selection.run}
          runId={selection.run}
          capabilities={caps}
          onUpdated={requestRunsRefresh}
        />
      )}
      <section
        className={`${styles.panel} space-y-4`}
        aria-label="Automation records"
      >
        <div
          className="flex flex-wrap items-center gap-2"
          role="group"
          aria-label="Automation record view"
        >
          <button
            type="button"
            className={styles.button}
            aria-pressed={section === "workflows"}
            onClick={() => setSection("workflows")}
          >
            Workflows
          </button>
          <button
            type="button"
            className={styles.button}
            aria-pressed={section === "runs"}
            onClick={() => setSection("runs")}
          >
            Runs
          </button>
          <button
            type="button"
            className={styles.button}
            onClick={() => table.refetch()}
          >
            Refresh records
          </button>
        </div>
        {section === "workflows" ? (
          <SearchInput
            value={workflows.table.search.query}
            onChange={workflows.table.search.setQuery}
            ariaLabel="Search workflows"
            placeholder="Search workflow names..."
          />
        ) : (
          <FilterDropdown
            label="Run status"
            value={runs.table.filters.filters.status ?? ""}
            onChange={(value) => runs.table.filters.setFilter("status", value)}
            options={automationRunStatuses.map((status) => ({
              value: status,
              label: status.replaceAll("_", " "),
            }))}
            allLabel="All statuses"
          />
        )}
        {section === "workflows" ? (
          <DataTable
            columns={workflowColumns}
            rows={workflows.items}
            rowKey={(workflow) => workflow.id}
            isLoading={workflows.isLoading}
            error={
              workflows.error ? "We couldn't load workflows. Try again." : null
            }
            onRetry={refreshWorkflows}
            sortBy={workflows.table.sorting.sortBy}
            sortOrder={workflows.table.sorting.sortOrder}
            onSort={workflows.table.sorting.toggleSort}
            emptyTitle="No workflows found"
            emptyDescription="Create a workflow to connect a trigger with controlled actions, or clear your search."
            testId="automation-workflows-table"
          />
        ) : (
          <DataTable
            columns={runColumns}
            rows={runs.items}
            rowKey={(run) => run.id}
            isLoading={runs.isLoading}
            error={
              runs.error ? "We couldn't load workflow runs. Try again." : null
            }
            onRetry={refreshRuns}
            sortBy={runs.table.sorting.sortBy}
            sortOrder={runs.table.sorting.sortOrder}
            onSort={runs.table.sorting.toggleSort}
            emptyTitle="No runs found"
            emptyDescription="Run an active workflow or choose a different status filter."
            testId="automation-runs-table"
          />
        )}
        <Pagination
          page={table.pagination.page}
          pageSize={table.pagination.page_size}
          totalItems={table.pagination.total_items}
          totalPages={table.pagination.total_pages}
          hasNext={table.pagination.has_next}
          hasPrevious={table.pagination.has_previous}
          onPageChange={table.table.pagination.setPage}
          onPageSizeChange={table.table.pagination.setPageSize}
        />
      </section>
      <ConfirmDialog
        open={pendingSelection !== null}
        title="Discard unsaved workflow changes?"
        description="Your saved draft will remain available. Changes made since the last save will be discarded."
        confirmLabel="Discard changes"
        destructive
        onCancel={() => setPendingSelection(null)}
        onConfirm={() => {
          if (pendingSelection) applySelection(pendingSelection);
          setPendingSelection(null);
        }}
      />
      <LinkedInAutopilotPresetModal
        open={autopilotOpen}
        onClose={() => setAutopilotOpen(false)}
        onCreated={(workflow) => {
          saved(workflow);
        }}
      />
      <LandingPageCroPresetModal
        open={croPresetOpen}
        onClose={() => setCroPresetOpen(false)}
        onCreated={(workflow) => {
          saved(workflow);
        }}
      />
      <ViralVideoPipelineModal
        open={viralVideoOpen}
        onClose={() => setViralVideoOpen(false)}
        onWorkflowCreated={() => {
          void client.invalidateQueries({ queryKey: ["automation"] });
        }}
      />
      <LeadGenerationAgentModal
        open={leadGenOpen}
        onClose={() => setLeadGenOpen(false)}
        onWorkflowCreated={(workflow) => {
          saved(workflow);
        }}
      />
      <ProcessImprovementPresetModal
        open={processImproveOpen}
        onClose={() => setProcessImproveOpen(false)}
        onCreated={(workflow) => {
          saved(workflow);
        }}
      />
    </div>
  );
}
