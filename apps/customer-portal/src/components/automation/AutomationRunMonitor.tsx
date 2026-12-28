"use client";

import type {
  AutomationCapabilitiesDTO,
  AutomationRunDetailDTO,
  AutomationRunStepDTO,
} from "@socion/ts-types";
import {
  Button,
  ConfirmDialog,
  DataTable,
  ErrorState,
  FormErrorBanner,
  LoadingState,
  StatusBadge,
  apiRequest,
  type DataTableColumn,
} from "@socion/ui";
import { Ban, Pause, Play, RefreshCw, RotateCcw } from "lucide-react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
import { useCustomerSessionStore } from "@/store/session";
import { automationErrorMessage } from "./automationGraph";
import { automationStyles as styles } from "./automationStyles";
import { useAutomationCommand } from "./useAutomationCommand";

export const automationTerminalStatuses = new Set([
  "COMPLETED",
  "FAILED",
  "DEAD_LETTER",
  "CANCELLED",
  "BLOCKED",
]);
export const automationRunStatuses = [
  "QUEUED",
  "RUNNING",
  "WAITING",
  "WAITING_APPROVAL",
  "RETRYING",
  "PAUSED",
  "CANCELLED",
  "COMPLETED",
  "FAILED",
  "DEAD_LETTER",
  "BLOCKED",
];
export function formatAutomationTime(value: string | null): string {
  return value && Number.isFinite(Date.parse(value))
    ? new Date(value).toLocaleString()
    : "Not yet";
}
export function AutomationRunMonitor({
  runId,
  capabilities,
  onUpdated,
}: {
  runId: string;
  capabilities: AutomationCapabilitiesDTO;
  onUpdated?: () => void;
}): React.ReactElement {
  const { user, activeOrgId, accessToken } = useCustomerSessionStore();
  const client = useQueryClient();
  const command = useAutomationCommand();
  const [control, setControl] = useState<
    "pause" | "resume" | "cancel" | "retry" | null
  >(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const queryKey = ["automation-run", activeOrgId, user?.id, runId];
  const detail = useQuery({
    queryKey,
    enabled: Boolean(
      user && activeOrgId && runId && capabilities.permissions.view,
    ),
    queryFn: async () =>
      (
        await apiRequest<AutomationRunDetailDTO>(
          `/api/v1/automations/runs/${encodeURIComponent(runId)}`,
          { accessToken, organizationId: activeOrgId },
        )
      ).data,
    refetchInterval: (query) => {
      const status = query.state.data?.run.status;
      return control ||
        busy ||
        query.state.error ||
        (status &&
          (automationTerminalStatuses.has(status) || status === "PAUSED"))
        ? false
        : 2000;
    },
    refetchIntervalInBackground: false,
  });
  const applyControl = async (): Promise<void> => {
    if (!control || !capabilities.permissions.execute || busy) return;
    setBusy(true);
    setError(null);
    try {
      await command(
        `/api/v1/automations/runs/${encodeURIComponent(runId)}/control`,
        { action: control },
      );
      onUpdated?.();
      await Promise.all([
        client.invalidateQueries({ queryKey }),
        client.invalidateQueries({ queryKey: ["automation-dashboard"] }),
      ]);
      setControl(null);
    } catch (failure) {
      setError(
        automationErrorMessage(
          failure,
          "We couldn't update this run. Refresh its status and try again.",
          "This run changed while the action was being submitted. Refresh its status before trying another control.",
        ),
      );
      setControl(null);
    } finally {
      setBusy(false);
    }
  };
  if (detail.isPending)
    return <LoadingState message="Loading workflow run..." />;
  if (detail.isError || !detail.data)
    return (
      <ErrorState
        message="We couldn't load this run. It may no longer be available in this workspace."
        onRetry={() => void detail.refetch()}
      />
    );
  const { run, steps } = detail.data;
  const terminal = automationTerminalStatuses.has(run.status);
  const uncertainOutcome = steps.some(
    (step) => step.error_code === "ACTION_OUTCOME_UNCERTAIN",
  );
  const columns: DataTableColumn<AutomationRunStepDTO>[] = [
    {
      key: "node",
      header: "Step",
      render: (step) => (
        <span>{step.node_label || step.node_type.replaceAll("_", " ")}</span>
      ),
    },
    {
      key: "status",
      header: "Status",
      render: (step) => <StatusBadge status={step.status} />,
    },
    { key: "attempts", header: "Attempts", render: (step) => step.attempts },
    {
      key: "time",
      header: "Finished",
      render: (step) => formatAutomationTime(step.completed_at),
    },
  ];
  return (
    <section
      className={`${styles.panel} space-y-4`}
      aria-label="Workflow run details"
      data-testid="automation-run-monitor"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold">Run details</h2>
          <p className={styles.muted}>
            Started {formatAutomationTime(run.started_at)} · Retries{" "}
            {run.retry_count}
            {run.workflow_revision !== undefined &&
              ` · Workflow revision ${run.workflow_revision}`}
          </p>
        </div>
        <StatusBadge status={run.status} />
      </div>
      <FormErrorBanner message={error} />
      {run.error_code && (
        <p role="status" className={styles.muted}>
          {run.status === "BLOCKED"
            ? "This run was blocked. Check the workflow's permissions, capabilities and approval requirements."
            : "This run could not finish. Review its step statuses before retrying."}
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        <Button
          className={styles.button}
          onClick={() => void detail.refetch()}
          icon={<RefreshCw />}
          variant="outline"
          size="sm"
          loading={detail.isFetching}
          loadingLabel="Refreshing"
        >
          Refresh run
        </Button>
        {capabilities.permissions.execute && (
          <>
            {!terminal && run.status !== "PAUSED" && (
              <Button
                className={styles.button}
                variant="custom"
                size="sm"
                loading={busy}
                loadingLabel="Pausing"
                onClick={() => setControl("pause")}
                icon={<Pause />}
              >
                Pause run
              </Button>
            )}
            {run.status === "PAUSED" && (
              <Button
                className={styles.button}
                variant="custom"
                size="sm"
                loading={busy}
                loadingLabel="Resuming"
                onClick={() => setControl("resume")}
                icon={<Play />}
              >
                Resume run
              </Button>
            )}
            {!terminal && (
              <Button
                className={styles.button}
                variant="custom"
                size="sm"
                loading={busy}
                loadingLabel="Cancelling"
                onClick={() => setControl("cancel")}
                icon={<Ban />}
              >
                Cancel run
              </Button>
            )}
            {["FAILED", "DEAD_LETTER"].includes(run.status) && (
              <Button
                className={styles.button}
                variant="custom"
                size="sm"
                loading={busy}
                loadingLabel="Retrying"
                disabled={
                  uncertainOutcome ||
                  run.retry_count >= capabilities.limits.max_attempts
                }
                onClick={() => setControl("retry")}
                icon={<RotateCcw />}
              >
                Retry run
              </Button>
            )}
          </>
        )}
      </div>
      <DataTable
        columns={columns}
        rows={steps}
        rowKey={(step) => step.node_id}
        emptyTitle="No steps have started"
        emptyDescription="Step statuses will appear as the worker processes this run."
        testId="automation-run-steps"
      />
      {uncertainOutcome && (
        <p role="status" className={styles.muted}>
          This run needs an administrator to review its last action before
          recovery. Retrying it automatically is unavailable.
        </p>
      )}
      <p className={styles.muted}>
        {terminal
          ? `Finished ${formatAutomationTime(run.completed_at)}.`
          : run.status === "PAUSED"
            ? "This run is paused. Resume it to continue."
            : "Run status refreshes while this page is visible."}{" "}
        Step output is kept out of this view to protect customer data.
      </p>
      <ConfirmDialog
        open={Boolean(control)}
        title={`${control ? control.charAt(0).toUpperCase() + control.slice(1) : "Update"} this run?`}
        description="The server will check the current run state and your execution permissions before applying this change."
        confirmLabel="Confirm run change"
        busy={busy}
        destructive={control === "cancel"}
        onCancel={() => setControl(null)}
        onConfirm={() => void applyControl()}
      />
    </section>
  );
}
