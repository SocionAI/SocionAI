"use client";

import type {
  DependencyHealth,
  HealthResponse,
  JobStatusResult,
  JobSubmissionResult,
} from "@damco/ts-types";
import { apiRequest, PulseCard, StatusBadge } from "@damco/ui";
import { useQuery } from "@tanstack/react-query";
import React, { useState } from "react";

export function HealthAndJobsPanel(): React.ReactElement {
  const [jobName, setJobName] = useState("e2e_health_verification");
  const [jobState, setJobState] = useState<JobStatusResult | null>(null);
  const [runningJob, setRunningJob] = useState(false);
  const [jobError, setJobError] = useState<string | null>(null);

  const readinessQuery = useQuery({
    queryKey: ["admin-health-ready"],
    queryFn: async () => (await apiRequest<HealthResponse>("/api/v1/health/ready")).data,
  });

  const storageQuery = useQuery({
    queryKey: ["admin-health-storage"],
    queryFn: async () => (await apiRequest<DependencyHealth>("/api/v1/health/storage")).data,
  });

  const triggerSampleJob = async (): Promise<void> => {
    setRunningJob(true);
    setJobError(null);
    setJobState(null);
    try {
      const submitRes = await apiRequest<JobSubmissionResult>("/api/v1/jobs/sample", {
        method: "POST",
        body: {
          job_name: jobName,
          payload_data: { source: "web-admin", triggered_at: new Date().toISOString() },
        },
      });
      const jobId = submitRes.data.job_id;
      setJobState({ job_id: jobId, status: submitRes.data.status, ready: false, result: null });

      for (let attempt = 0; attempt < 25; attempt += 1) {
        await new Promise((r) => setTimeout(r, 700));
        const statusRes = await apiRequest<JobStatusResult>(`/api/v1/jobs/sample/${jobId}`);
        setJobState(statusRes.data);
        if (statusRes.data.ready) {
          break;
        }
      }
    } catch (err) {
      setJobError(err instanceof Error ? err.message : "Failed to dispatch Celery sample job");
    } finally {
      setRunningJob(false);
    }
  };

  return (
    <div className="space-y-6">
      <PulseCard
        eyebrow="INFRASTRUCTURE TELEMETRY"
        title="Platform Service Readiness"
        actions={
          <button
            type="button"
            data-testid="admin-refresh-health-btn"
            onClick={() => {
              void readinessQuery.refetch();
              void storageQuery.refetch();
            }}
            className="rounded-[6px] bg-[#100D08] px-3.5 py-2 text-xs font-bold uppercase tracking-wider text-white hover:bg-[#E32200] dark:bg-white dark:text-[#100D08] dark:hover:bg-[#E32200] dark:hover:text-white"
          >
            Refresh Probes
          </button>
        }
      
        hint={{
          what: "Displays and manages platform service readiness controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes platform service readiness governance and day-to-day workflow execution.",
        }}
      >
        <div className="grid gap-4 md:grid-cols-3">
          <div className="rounded-[8px] border border-[#100D08]/15 bg-[#FBEEDB] p-4 dark:border-white/15 dark:bg-[#1E1812]">
            <p className="text-xs font-bold uppercase tracking-wider text-[#94122C] dark:text-[#FF9408]">
              PostgreSQL 16 + pgvector
            </p>
            <div className="mt-2 flex items-center justify-between">
              <span className="text-base font-bold">Database</span>
              <StatusBadge
                status={readinessQuery.data?.dependencies?.database?.status ?? "PENDING"}
              />
            </div>
            <p className="mt-2 text-sm opacity-80">
              {readinessQuery.data?.dependencies?.database?.details || "Checking pool..."}
            </p>
          </div>

          <div className="rounded-[8px] border border-[#100D08]/15 bg-[#FBEEDB] p-4 dark:border-white/15 dark:bg-[#1E1812]">
            <p className="text-xs font-bold uppercase tracking-wider text-[#94122C] dark:text-[#FF9408]">
              Redis 7.2 Broker
            </p>
            <div className="mt-2 flex items-center justify-between">
              <span className="text-base font-bold">Cache & Queue</span>
              <StatusBadge status={readinessQuery.data?.dependencies?.redis?.status ?? "PENDING"} />
            </div>
            <p className="mt-2 text-sm opacity-80">
              {readinessQuery.data?.dependencies?.redis?.details || "Checking ping..."}
            </p>
          </div>

          <div className="rounded-[8px] border border-[#100D08]/15 bg-[#FBEEDB] p-4 dark:border-white/15 dark:bg-[#1E1812]">
            <p className="text-xs font-bold uppercase tracking-wider text-[#94122C] dark:text-[#FF9408]">
              Silo / MinIO Object Storage
            </p>
            <div className="mt-2 flex items-center justify-between">
              <span className="text-base font-bold">S3 Media Vault</span>
              <StatusBadge status={storageQuery.data?.status ?? "PENDING"} />
            </div>
            <p className="mt-2 text-sm opacity-80">
              {storageQuery.data?.details || "Probing S3 endpoint..."}
            </p>
          </div>
        </div>
      </PulseCard>

      <PulseCard
        variant="cream"
        eyebrow="DISTRIBUTED WORKERS"
        title="Celery Async Worker Verification"
      
        hint={{
          what: "Displays and manages celery async worker verification controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes celery async worker verification governance and day-to-day workflow execution.",
        }}
      >
        <div className="flex flex-wrap items-end gap-4">
          <div className="min-w-[260px] flex-1">
            <label className="mb-1 block text-xs font-bold uppercase tracking-wider">
              Diagnostic Job Name
            </label>
            <input
              type="text"
              data-testid="sample-job-name-input"
              value={jobName}
              onChange={(e) => setJobName(e.target.value)}
              className="w-full rounded-[6px] border border-[#100D08]/25 bg-white px-3.5 py-2 text-base text-[#100D08] dark:border-white/25 dark:bg-[#100D08] dark:text-white"
            />
          </div>
          <button
            type="button"
            disabled={runningJob}
            data-testid="trigger-sample-job-btn"
            onClick={() => void triggerSampleJob()}
            className="rounded-[6px] bg-[#E32200] px-5 py-2.5 text-sm font-bold uppercase tracking-wider text-white transition-colors hover:bg-[#94122C] disabled:opacity-50"
          >
            {runningJob ? "Executing Task..." : "Dispatch Celery Job"}
          </button>
        </div>

        {jobError && (
          <p className="mt-4 rounded-[6px] bg-[#E32200] px-4 py-2 text-sm font-bold text-white">
            {jobError}
          </p>
        )}

        {jobState && (
          <div
            data-testid="sample-job-result"
            className="mt-4 rounded-[8px] border border-[#100D08]/15 bg-white p-4 dark:border-white/15 dark:bg-[#100D08]"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-mono text-sm">Job ID: {jobState.job_id}</span>
              <span data-testid="sample-job-status">
                <StatusBadge status={jobState.status} />
              </span>
            </div>
            {jobState.result && (
              <pre className="mt-3 overflow-x-auto rounded bg-[#FBEEDB] p-3 text-xs text-[#100D08] dark:bg-[#1E1812] dark:text-white">
                {JSON.stringify(jobState.result, null, 2)}
              </pre>
            )}
          </div>
        )}
      </PulseCard>
    </div>
  );
}
