"use client";

import type {
  ApprovalInstanceDetailDTO,
  ContentScheduleDTO,
  PublishingTargetDTO,
} from "@socion/ts-types";
import { ApiClientError, Button, ConfirmDialog, StatusBadge, apiRequest } from "@socion/ui";
import { Ban, CalendarClock, Copy, FileCheck, Pause, Play, Send } from "lucide-react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useEffect, useState } from "react";
import { ContentReviewDrawer } from "@/components/approvals/ContentReviewDrawer";
import { useCustomerSessionStore } from "@/store/session";

interface Props {
  scheduleId: string | null;
  onClose: () => void;
}

const TIMEZONES = [
  "Asia/Kolkata",
  "UTC",
  "America/New_York",
  "America/Los_Angeles",
  "Europe/London",
  "Asia/Dubai",
  "Australia/Sydney",
];

function formatDateTimeInputLocal(isoStr?: string | null): string {
  if (!isoStr) return "";
  const dt = new Date(isoStr);
  if (Number.isNaN(dt.getTime())) return "";
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${dt.getFullYear()}-${pad(dt.getMonth() + 1)}-${pad(dt.getDate())}T${pad(dt.getHours())}:${pad(dt.getMinutes())}`;
}

export function PublishingEventDrawer({ scheduleId, onClose }: Props) {
  const { user, accessToken, activeOrgId } = useCustomerSessionStore();
  const queryClient = useQueryClient();
  const [rescheduleLocal, setRescheduleLocal] = useState("");
  const [rescheduleTz, setRescheduleTz] = useState("Asia/Kolkata");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [confirmCancelSchedule, setConfirmCancelSchedule] = useState(false);
  const [reviewInstanceId, setReviewInstanceId] = useState<string | null>(null);

  const authOpts = { accessToken, organizationId: activeOrgId };

  const schedQuery = useQuery({
    queryKey: ["publishing-schedule-detail", activeOrgId, scheduleId ?? ""],
    enabled: Boolean(scheduleId && user && activeOrgId),
    queryFn: async () => {
      const res = await apiRequest<ContentScheduleDTO>(
        `/api/v1/publishing/schedules/${scheduleId}`,
        authOpts
      );
      return res.data;
    },
  });

  useEffect(() => {
    if (schedQuery.data) {
      setRescheduleTz(schedQuery.data.timezone || "Asia/Kolkata");
      setRescheduleLocal(
        formatDateTimeInputLocal(
          schedQuery.data.scheduled_local_iso || schedQuery.data.scheduled_at_utc
        )
      );
      setErrorMsg(null);
    }
  }, [schedQuery.data]);

  const invalidateAll = async () => {
    await queryClient.invalidateQueries({ queryKey: ["publishing-schedule-detail"] });
    await queryClient.invalidateQueries({ queryKey: ["publishing-calendar"] });
    await queryClient.invalidateQueries({ queryKey: ["publishing-queue"] });
    await queryClient.invalidateQueries({ queryKey: ["publishing-history"] });
    await queryClient.invalidateQueries({ queryKey: ["publishing-notifications"] });
  };

  const schedActionMutation = useMutation({
    mutationFn: async ({
      action,
      body,
    }: {
      action: "reschedule" | "duplicate" | "cancel" | "pause" | "resume";
      body?: Record<string, unknown>;
    }) => {
      return apiRequest<ContentScheduleDTO>(
        `/api/v1/publishing/schedules/${scheduleId}/${action}`,
        {
          ...authOpts,
          method: "POST",
          includeIdempotencyKey: true,
          body: body ?? {},
        }
      );
    },
    onSuccess: async () => {
      setErrorMsg(null);
      setConfirmCancelSchedule(false);
      await invalidateAll();
    },
    onError: (err) => {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Schedule update failed.");
      setConfirmCancelSchedule(false);
    },
  });

  const targetActionMutation = useMutation({
    mutationFn: async ({
      targetId,
      action,
    }: {
      targetId: string;
      action: "retry" | "pause" | "resume" | "cancel";
    }) => {
      return apiRequest<PublishingTargetDTO>(
        `/api/v1/publishing/targets/${targetId}/${action}`,
        {
          ...authOpts,
          method: "POST",
          includeIdempotencyKey: true,
        }
      );
    },
    onSuccess: async () => {
      setErrorMsg(null);
      await invalidateAll();
    },
    onError: (err) => {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Target action failed.");
    },
  });

  const submitApprovalMutation = useMutation({
    mutationFn: async () => {
      const res = await apiRequest<ApprovalInstanceDetailDTO>(
        "/api/v1/approvals/instances/submit",
        {
          ...authOpts,
          method: "POST",
          body: { target_type: "CONTENT_SCHEDULE", content_schedule_id: scheduleId },
        }
      );
      return res.data;
    },
    onSuccess: async (inst) => {
      setErrorMsg(null);
      await invalidateAll();
      setReviewInstanceId(inst.id);
    },
    onError: (err) => {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to submit for approval.");
    },
  });

  if (!scheduleId) return null;

  const sched = schedQuery.data;

  return (
    <div
      className="fixed inset-0 z-40 flex justify-end bg-[var(--brand-ink)]/60"
      role="dialog"
      aria-modal="true"
      data-testid="publishing-event-drawer"
    >
      <div className="flex h-full w-full max-w-xl flex-col overflow-y-auto border-l border-[#C8BFB0] bg-white p-6 shadow-2xl dark:border-[#3E352B] dark:bg-[#1C1712]">
        <div className="mb-4 flex items-start justify-between gap-3 border-b border-[#E5DEC9] pb-3 dark:border-[#3E352B]">
          <div>
            <p className="text-[11px] font-bold uppercase tracking-wider text-[var(--brand-primary)]">
              Scheduled Content Inspector
            </p>
            <h3 className="text-lg font-extrabold text-[var(--brand-ink)] dark:text-white">
              {sched?.title ?? "Loading schedule..."}
            </h3>
          </div>
          <button
            type="button"
            data-testid="close-event-drawer"
            onClick={onClose}
            className="rounded border border-[#C8BFB0] px-2.5 py-1 text-xs font-bold hover:bg-[#F0FDFA] dark:border-[#3E352B]"
          >
            Close
          </button>
        </div>

        {errorMsg && (
          <div className="mb-4 rounded border border-[var(--brand-primary)]/40 bg-[#FEE2E2] p-3 text-xs font-semibold text-[#991B1B]">
            {errorMsg}
          </div>
        )}

        {sched && (
          <div className="space-y-5 text-xs">
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge status={sched.aggregate_status} />
              {sched.approval_status && sched.approval_status !== "NONE" && (
                <StatusBadge status={sched.approval_status} />
              )}
              <span className="rounded bg-[#F0FDFA] px-2 py-0.5 font-bold uppercase text-[#4F473E] dark:bg-[#2A231B] dark:text-[#C8BFB0]">
                v{sched.current_version_number ?? 1}
              </span>
              <span className="rounded bg-[#F0FDFA] px-2 py-0.5 font-bold uppercase text-[#4F473E] dark:bg-[#2A231B] dark:text-[#C8BFB0]">
                {sched.content_type}
              </span>
              <span className="rounded bg-[#F0FDFA] px-2 py-0.5 font-bold uppercase text-[#4F473E] dark:bg-[#2A231B] dark:text-[#C8BFB0]">
                {sched.content_category}
              </span>
              {sched.campaign_label && (
                <span className="rounded border border-[#C8BFB0] px-2 py-0.5 font-semibold">
                  Campaign: {sched.campaign_label}
                </span>
              )}
              <span className="text-[#6B6257]">Source: {sched.source_mode}</span>
            </div>

            <div className="rounded-lg border border-[#E5DEC9] bg-[#FDF9F1] p-3 dark:border-[#3E352B] dark:bg-[#1E293B]">
              <p className="whitespace-pre-wrap text-sm text-[var(--brand-ink)] dark:text-white">
                {sched.base_body || "(No base body copy)"}
              </p>
              {sched.hashtags_json.length > 0 && (
                <p className="mt-2 font-semibold text-[var(--brand-primary)]">
                  {sched.hashtags_json.map((h) => `#${h.replace(/^#/, "")}`).join(" ")}
                </p>
              )}
            </div>

            <div className="rounded-lg border border-[#C8BFB0] p-3 dark:border-[#3E352B]">
              <div className="mb-2 font-bold uppercase tracking-wider text-[#4F473E] dark:text-[#C8BFB0]">
                Timezone & Rescheduling Controls
              </div>
              <div className="mb-2 text-[11px] text-[#6B6257]">
                Stored UTC: {sched.scheduled_at_utc ? new Date(sched.scheduled_at_utc).toISOString() : "Draft / Immediate"}
              </div>
              {sched.aggregate_status !== "PUBLISHED" && sched.aggregate_status !== "CANCELLED" && (
                <div className="flex flex-wrap items-end gap-2">
                  <label className="flex flex-col gap-1">
                    <span className="font-semibold">Local Date & Time</span>
                    <input
                      type="datetime-local"
                      value={rescheduleLocal}
                      onChange={(e) => setRescheduleLocal(e.target.value)}
                      className="rounded border border-[#C8BFB0] bg-white px-2.5 py-1.5 text-xs dark:border-[#3E352B] dark:bg-[#14110D]"
                    />
                  </label>
                  <label className="flex flex-col gap-1">
                    <span className="font-semibold">Timezone</span>
                    <select
                      value={rescheduleTz}
                      onChange={(e) => setRescheduleTz(e.target.value)}
                      className="rounded border border-[#C8BFB0] bg-white px-2.5 py-1.5 text-xs dark:border-[#3E352B] dark:bg-[#14110D]"
                    >
                      {TIMEZONES.map((tz) => (
                        <option key={tz} value={tz}>
                          {tz}
                        </option>
                      ))}
                    </select>
                  </label>
                  <Button
                    disabled={!rescheduleLocal}
                    loading={schedActionMutation.isPending}
                    loadingLabel="Saving"
                    data-testid="reschedule-submit-btn"
                    onClick={() =>
                      schedActionMutation.mutate({
                        action: "reschedule",
                        body: { scheduled_at: rescheduleLocal, timezone: rescheduleTz },
                      })
                    }
                    icon={<CalendarClock />}
                    size="sm"
                  >
                    Save New Time
                  </Button>
                </div>
              )}
            </div>

            <div className="flex flex-wrap gap-2">
              {sched.active_approval_instance_id && (
                <Button
                  data-testid="drawer-open-approval-review"
                  onClick={() => setReviewInstanceId(sched.active_approval_instance_id ?? null)}
                  icon={<FileCheck />}
                  variant="custom"
                  className="bg-[#330033] text-white"
                  size="sm"
                >
                  Open Full Review
                </Button>
              )}
              {sched.aggregate_status !== "PUBLISHED" &&
                sched.aggregate_status !== "CANCELLED" &&
                (!sched.active_approval_instance_id || sched.approval_status === "INVALIDATED") && (
                  <Button
                    loading={submitApprovalMutation.isPending}
                    loadingLabel="Submitting"
                    data-testid="drawer-submit-approval-btn"
                    onClick={() => submitApprovalMutation.mutate()}
                    icon={<Send />}
                    variant="custom"
                    className="bg-[#330033] text-white"
                    size="sm"
                  >
                    Submit for Approval
                  </Button>
                )}
              <Button
                loading={schedActionMutation.isPending}
                loadingLabel="Duplicating"
                onClick={() =>
                  schedActionMutation.mutate({
                    action: "duplicate",
                    body: { save_as_draft: true, timezone: sched.timezone },
                  })
                }
                icon={<Copy />}
                variant="outline"
                size="sm"
              >
                Duplicate to Draft
              </Button>
              {(sched.aggregate_status === "SCHEDULED" || sched.aggregate_status === "QUEUED") && (
                <Button
                  loading={schedActionMutation.isPending}
                  loadingLabel="Pausing"
                  onClick={() => schedActionMutation.mutate({ action: "pause" })}
                  icon={<Pause />}
                  variant="outline"
                  size="sm"
                >
                  Pause Schedule
                </Button>
              )}
              {sched.aggregate_status === "PAUSED" && (
                <Button
                  loading={schedActionMutation.isPending}
                  loadingLabel="Resuming"
                  onClick={() => schedActionMutation.mutate({ action: "resume" })}
                  icon={<Play />}
                  size="sm"
                >
                  Resume Schedule
                </Button>
              )}
              {sched.aggregate_status !== "PUBLISHED" && sched.aggregate_status !== "CANCELLED" && (
                <Button
                  data-testid="cancel-schedule-btn"
                  onClick={() => setConfirmCancelSchedule(true)}
                  icon={<Ban />}
                  variant="outline"
                  size="sm"
                  className="border-[var(--brand-primary)] text-[var(--brand-primary)] hover:bg-[#FEE2E2]"
                >
                  Cancel All Pending Targets
                </Button>
              )}
            </div>

            <div className="space-y-2">
              <h4 className="font-extrabold uppercase tracking-wider text-[var(--brand-ink)] dark:text-white">
                Independent Channel Targets ({sched.targets.length})
              </h4>
              {sched.targets.map((tgt) => (
                <div
                  key={tgt.id}
                  data-testid={`drawer-target-${tgt.provider_key}`}
                  className="rounded-lg border border-[#C8BFB0] p-3 dark:border-[#3E352B]"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <span className="font-bold text-[var(--brand-ink)] dark:text-white">
                        {tgt.destination_label}
                      </span>
                      <span className="ml-2 text-[10px] uppercase text-[#6B6257]">
                        {tgt.provider_key}
                      </span>
                    </div>
                    <StatusBadge status={tgt.status} />
                  </div>
                  <div className="mt-1 text-[11px] text-[#6B6257]">
                    Attempts: {tgt.attempt_count}/{tgt.max_attempts}
                    {tgt.external_post_id && ` · External ID: ${tgt.external_post_id}`}
                  </div>
                  {tgt.external_post_url && (
                    <a
                      href={tgt.external_post_url}
                      target="_blank"
                      rel="noreferrer"
                      className="mt-1 inline-block font-semibold text-[var(--brand-primary)] underline"
                    >
                      Open Published Destination
                    </a>
                  )}
                  {tgt.last_error_message && (
                    <p className="mt-1.5 rounded bg-[#FEE2E2] p-2 text-[11px] font-semibold text-[#991B1B]">
                      {tgt.last_error_code ? `[${tgt.last_error_code}] ` : ""}
                      {tgt.last_error_message}
                    </p>
                  )}
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {(tgt.status === "FAILED" || tgt.status === "REQUIRES_ATTENTION") && (
                      <button
                        type="button"
                        disabled={targetActionMutation.isPending}
                        onClick={() =>
                          targetActionMutation.mutate({ targetId: tgt.id, action: "retry" })
                        }
                        className="rounded bg-[var(--brand-primary)] px-2.5 py-1 text-[11px] font-bold text-white"
                      >
                        Retry Target
                      </button>
                    )}
                    {(tgt.status === "SCHEDULED" || tgt.status === "QUEUED") && (
                      <button
                        type="button"
                        disabled={targetActionMutation.isPending}
                        onClick={() =>
                          targetActionMutation.mutate({ targetId: tgt.id, action: "pause" })
                        }
                        className="rounded border border-[#C8BFB0] px-2.5 py-1 text-[11px] font-bold"
                      >
                        Pause
                      </button>
                    )}
                    {tgt.status === "PAUSED" && (
                      <button
                        type="button"
                        disabled={targetActionMutation.isPending}
                        onClick={() =>
                          targetActionMutation.mutate({ targetId: tgt.id, action: "resume" })
                        }
                        className="rounded bg-[var(--brand-ink)] px-2.5 py-1 text-[11px] font-bold text-white"
                      >
                        Resume
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      <ConfirmDialog
        open={confirmCancelSchedule}
        title="Cancel Scheduled Post"
        description="Cancel all un-published targets in this schedule? Any already-published target remains live on its external channel."
        confirmLabel="Confirm Cancellation"
        destructive
        busy={schedActionMutation.isPending}
        onCancel={() => setConfirmCancelSchedule(false)}
        onConfirm={() => schedActionMutation.mutate({ action: "cancel" })}
      />
      <ContentReviewDrawer
        instanceId={reviewInstanceId}
        onClose={() => setReviewInstanceId(null)}
      />
    </div>
  );
}
