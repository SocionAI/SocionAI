"use client";

import type {
  BackgroundJobsDashboardDTO,
  IntegrationHealthDashboardDTO,
} from "@socion/ts-types";
import {
  ApiClientError,
  ConfirmDialog,
  EmptyState,
  PulseCard,
  SearchableSelect,
  StatusBadge,
  apiRequest,
} from "@socion/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
import { useAdminSessionStore } from "@/store/session";

export function AdminJobsIntegrationsPanel(): React.ReactElement {
  const accessToken = useAdminSessionStore((s) => s.accessToken);
  const user = useAdminSessionStore((s) => s.user);
  const queryClient = useQueryClient();

  const [queueFilter, setQueueFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [pendingJobAction, setPendingJobAction] = useState<{
    taskId: string;
    action: "retry" | "cancel";
  } | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const jobsQuery = useQuery({
    queryKey: ["admin-jobs-ops", user?.id, queueFilter, statusFilter],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () => {
      const qs = new URLSearchParams();
      if (queueFilter) qs.set("queue_name", queueFilter);
      if (statusFilter) qs.set("status", statusFilter);
      return (
        await apiRequest<BackgroundJobsDashboardDTO>(`/api/v1/platform/jobs?${qs.toString()}`, {
          accessToken,
        })
      ).data;
    },
  });

  const integrationsQuery = useQuery({
    queryKey: ["admin-integrations-health", user?.id],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () =>
      (
        await apiRequest<IntegrationHealthDashboardDTO>(
          "/api/v1/platform/integrations/health",
          { accessToken },
        )
      ).data,
  });

  const usageQuery = useQuery({
    queryKey: ["admin-usage-governance", user?.id],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () =>
      (
        await apiRequest<{
          connected_accounts: number;
          ai_usage: { total_requests: number; total_tokens: number; total_images: number };
          storage_usage: { available: boolean; reason: string };
          note: string;
        }>("/api/v1/platform/usage-governance", { accessToken })
      ).data,
  });

  const executeJobAction = async (): Promise<void> => {
    if (!pendingJobAction) return;
    setFeedback(null);
    setErrorMsg(null);
    try {
      await apiRequest(
        `/api/v1/platform/jobs/${pendingJobAction.taskId}/${pendingJobAction.action}`,
        {
          method: "POST",
          accessToken,
          includeIdempotencyKey: true,
          body: { reason: `Admin ${pendingJobAction.action} via Control Center` },
        },
      );
      setFeedback(`Job ${pendingJobAction.taskId} ${pendingJobAction.action} submitted.`);
      await queryClient.invalidateQueries({ queryKey: ["admin-jobs-ops"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Job action failed.");
    } finally {
      setPendingJobAction(null);
    }
  };

  return (
    <div className="space-y-6" data-testid="admin-jobs-integrations-panel">
      {feedback && (
        <p className="rounded bg-[#E6F4EA] px-4 py-2 text-xs font-bold text-[#137333]">
          {feedback}
        </p>
      )}
      {errorMsg && (
        <p className="rounded bg-[var(--brand-primary)] px-4 py-2 text-xs font-bold text-white">{errorMsg}</p>
      )}

      <PulseCard eyebrow="BACKGROUND JOB OPERATIONS" title="Celery Queue Executions & Beat Schedules"
        hint={{
          what: "Displays and manages celery queue executions & beat schedules controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes celery queue executions & beat schedules governance and day-to-day workflow execution.",
        }}
      >
        <div className="mb-4 flex flex-wrap items-end gap-3 text-xs">
          <SearchableSelect
            label="Queue"
            value={queueFilter}
            onChange={setQueueFilter}
            placeholder="All Queues"
            testId="admin-job-queue-select"
            className="min-w-[160px]"
            options={[
              { value: "", label: "All Queues" },
              ...["default", "publishing", "ai_gen", "sync"].map((q) => ({
                value: q,
                label: q,
              })),
            ]}
          />
          <SearchableSelect
            label="Status"
            value={statusFilter}
            onChange={setStatusFilter}
            placeholder="All Statuses"
            testId="admin-job-status-select"
            className="min-w-[160px]"
            options={[
              { value: "", label: "All Statuses" },
              ...["QUEUED", "RUNNING", "COMPLETED", "FAILED", "RETRIED", "CANCELLED"].map((s) => ({
                value: s,
                label: s,
              })),
            ]}
          />
        </div>

        {jobsQuery.data?.jobs.length ? (
          <div className="space-y-2 text-xs">
            {jobsQuery.data.jobs.slice(0, 30).map((job) => (
              <div
                key={job.task_id}
                className="flex flex-wrap items-center justify-between gap-2 rounded border p-2.5"
              >
                <div>
                  <p className="font-mono font-bold">
                    {job.task_name} ({job.queue_name})
                  </p>
                  <p className="opacity-70">
                    ID: {job.task_id} · Module: {job.module_name} · Retries: {job.retry_count}
                    {job.duration_ms != null ? ` · ${job.duration_ms}ms` : ""}
                  </p>
                  {job.error_summary && (
                    <p className="mt-1 text-[var(--brand-primary)]">{job.error_summary}</p>
                  )}
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={job.status} />
                  <button
                    type="button"
                    onClick={() => setPendingJobAction({ taskId: job.task_id, action: "retry" })}
                    className="rounded border px-2 py-1 font-bold"
                  >
                    Retry
                  </button>
                  <button
                    type="button"
                    onClick={() => setPendingJobAction({ taskId: job.task_id, action: "cancel" })}
                    className="rounded border border-[var(--brand-primary)] px-2 py-1 font-bold text-[var(--brand-primary)]"
                  >
                    Cancel
                  </button>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <EmptyState title="No tracked jobs yet" description="Celery task executions appear here once dispatched." />
        )}

        {jobsQuery.data && (
          <div className="mt-4 border-t pt-3 text-xs">
            <p className="mb-2 font-bold uppercase opacity-75">
              Registered Beat Schedules ({jobsQuery.data.scheduled_jobs.length})
            </p>
            <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
              {jobsQuery.data.scheduled_jobs.map((s) => (
                <div key={s.schedule_key} className="rounded border p-2">
                  <p className="font-bold">{s.schedule_key}</p>
                  <p className="font-mono text-[11px] opacity-70">
                    Every {s.interval_seconds}s
                  </p>
                </div>
              ))}
            </div>
          </div>
        )}
      </PulseCard>

      <PulseCard eyebrow="INTEGRATION HEALTH" title="Social, Ads, Analytics, AI & Email Providers"
        hint={{
          what: "Displays and manages social, ads, analytics, ai & email providers controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes social, ads, analytics, ai & email providers governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
        {integrationsQuery.data && (
          <div className="space-y-4 text-xs">
            <p className="opacity-75">{integrationsQuery.data.quota_disclaimer}</p>
            <div className="grid gap-3 sm:grid-cols-3">
              <div className="rounded border p-3">
                <p className="font-bold uppercase">Email Transport</p>
                <p className="mt-1">
                  Provider: {integrationsQuery.data.email_provider.provider} ·{" "}
                  {integrationsQuery.data.email_provider.total_deliveries} sent (
                  {integrationsQuery.data.email_provider.failed_deliveries} failed)
                </p>
              </div>
              <div className="rounded border p-3">
                <p className="font-bold uppercase">Connected Accounts</p>
                <p className="mt-1">
                  {integrationsQuery.data.social_and_marketing_providers.connected_connections} /{" "}
                  {integrationsQuery.data.social_and_marketing_providers.total_connections}
                </p>
              </div>
              <div className="rounded border p-3">
                <p className="font-bold uppercase">Attention & Failed Webhooks</p>
                <p className="mt-1">
                  {integrationsQuery.data.social_and_marketing_providers.attention_connections}{" "}
                  attention ·{" "}
                  {integrationsQuery.data.social_and_marketing_providers.failed_webhook_events} failed
                  webhooks
                </p>
              </div>
            </div>
          </div>
        )}
      </PulseCard>

      {usageQuery.data && (
        <PulseCard eyebrow="USAGE & RESOURCE GOVERNANCE" title="Subscription, AI & Storage Consumption"
        hint={{
          what: "Displays and manages subscription, ai & storage consumption controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes subscription, ai & storage consumption governance and day-to-day workflow execution.",
          formula: "Net Total = SUM(Settled Line Items) - SUM(Applied Credits / Discounts)",
        }}
      >
          <div className="grid gap-3 sm:grid-cols-3 text-xs">
            <div className="rounded border p-3">
              <p className="font-bold uppercase">AI Consumption</p>
              <p className="mt-1">
                {usageQuery.data.ai_usage.total_tokens.toLocaleString()} tokens ·{" "}
                {usageQuery.data.ai_usage.total_requests} requests
              </p>
            </div>
            <div className="rounded border p-3">
              <p className="font-bold uppercase">Connected Social Accounts</p>
              <p className="mt-1">{usageQuery.data.connected_accounts}</p>
            </div>
            <div className="rounded border p-3">
              <p className="font-bold uppercase">Storage Consumption</p>
              <p className="mt-1 opacity-75">{usageQuery.data.storage_usage.reason}</p>
            </div>
          </div>
        </PulseCard>
      )}

      <ConfirmDialog
        open={Boolean(pendingJobAction)}
        title={`Confirm Job ${pendingJobAction?.action.toUpperCase() ?? ""}`}
        description={`Proceed to ${pendingJobAction?.action ?? ""} task ${pendingJobAction?.taskId ?? ""}? This action is audited.`}
        destructive={pendingJobAction?.action === "cancel"}
        onCancel={() => setPendingJobAction(null)}
        onConfirm={() => void executeJobAction()}
      />
    </div>
  );
}
