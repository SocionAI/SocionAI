"use client";

import type { PublishingQueueResponseDTO, PublishingTargetDTO } from "@socion/ts-types";
import { ApiClientError, Button, ConfirmDialog, DataTable, PulseCard, StatusBadge, apiRequest } from "@socion/ui";
import { Ban, Pause, Play, RotateCcw, Search } from "lucide-react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
import { useCustomerSessionStore } from "@/store/session";

interface Props {
  businessId?: string;
  providerFilter?: string;
  onInspectSchedule: (scheduleId: string) => void;
}

const QUEUE_STATUS_TABS = [
  "",
  "SCHEDULED",
  "QUEUED",
  "PUBLISHING",
  "PAUSED",
  "FAILED",
  "REQUIRES_ATTENTION",
  "PUBLISHED",
  "CANCELLED",
] as const;

export function PublishingQueueView({
  businessId,
  providerFilter,
  onInspectSchedule,
}: Props) {
  const { user, accessToken, activeOrgId } = useCustomerSessionStore();
  const queryClient = useQueryClient();
  const [statusTab, setStatusTab] = useState<string>("");
  const [bannerError, setBannerError] = useState<string | null>(null);
  const [pendingCancelTarget, setPendingCancelTarget] = useState<PublishingTargetDTO | null>(null);

  const authOpts = { accessToken, organizationId: activeOrgId };

  const queueQuery = useQuery({
    queryKey: ["publishing-queue", activeOrgId, businessId ?? "", providerFilter ?? "", statusTab],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () => {
      const qs = new URLSearchParams();
      if (businessId) qs.set("business_id", businessId);
      if (providerFilter) qs.set("provider_key", providerFilter);
      if (statusTab) qs.set("status", statusTab);
      const res = await apiRequest<PublishingQueueResponseDTO>(
        `/api/v1/publishing/queue?${qs.toString()}`,
        authOpts
      );
      const raw = res.data;
      if (raw && typeof raw === "object" && !Array.isArray(raw) && Array.isArray(raw.targets)) {
        return raw;
      }
      return { total: 0, counts_by_status: {}, targets: [] };
    },
  });

  const invalidateAll = async () => {
    await queryClient.invalidateQueries({ queryKey: ["publishing-queue"] });
    await queryClient.invalidateQueries({ queryKey: ["publishing-calendar"] });
    await queryClient.invalidateQueries({ queryKey: ["publishing-history"] });
    await queryClient.invalidateQueries({ queryKey: ["publishing-notifications"] });
  };

  const targetActionMutation = useMutation({
    mutationFn: async ({
      targetId,
      action,
    }: {
      targetId: string;
      action: "pause" | "resume" | "retry" | "cancel";
    }) => {
      return apiRequest<PublishingTargetDTO>(`/api/v1/publishing/targets/${targetId}/${action}`, {
        ...authOpts,
        method: "POST",
        includeIdempotencyKey: true,
      });
    },
    onSuccess: async () => {
      setBannerError(null);
      setPendingCancelTarget(null);
      await invalidateAll();
    },
    onError: (err) => {
      setBannerError(err instanceof ApiClientError ? err.message : "Queue action failed.");
      setPendingCancelTarget(null);
    },
  });

  const data = queueQuery.data ?? { total: 0, counts_by_status: {}, targets: [] };

  return (
    <div className="space-y-4" data-testid="publishing-queue-view">
      <div className="flex flex-wrap gap-2">
        {QUEUE_STATUS_TABS.map((st) => {
          const count =
            st === ""
              ? Object.values(data.counts_by_status || {}).reduce((acc, v) => acc + v, 0)
              : (data.counts_by_status?.[st] ?? 0);
          return (
            <button
              key={st || "ALL"}
              type="button"
              onClick={() => setStatusTab(st)}
              className={`rounded-[6px] px-3 py-1.5 text-xs font-bold uppercase tracking-wider transition-colors ${
                statusTab === st
                  ? "bg-[var(--brand-primary)] text-white"
                  : "border border-[#CBD5E1] bg-white text-[var(--brand-ink)] hover:bg-[#F0FDFA] dark:border-[#334155] dark:bg-[#111827] dark:text-white"
              }`}
            >
              {st || "All Queue"} ({count})
            </button>
          );
        })}
      </div>

      {bannerError && (
        <div className="rounded-lg border border-[var(--brand-primary)]/40 bg-[#FEE2E2] p-3 text-xs font-semibold text-[#991B1B]">
          {bannerError}
        </div>
      )}

      {queueQuery.isLoading ? (
        <p className="text-sm text-[#6B6257]">Loading publishing queue...</p>
      ) : data.targets.length === 0 ? (
        <PulseCard title="Queue Empty"
        hint={{
          what: "Displays and manages queue empty controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes queue empty governance and day-to-day workflow execution.",
        }}
      >
          <p className="text-sm text-[#475569] dark:text-[#CBD5E1]">
            No publishing targets match this queue status filter.
          </p>
        </PulseCard>
      ) : (
        <DataTable
          testId="publishing-queue-table"
          exportFilename="publishing-queue"
          rows={data.targets}
          rowKey={(tgt) => tgt.id}
          rowTestId={(tgt) => `queue-row-${tgt.id}`}
          columns={[
            {
              key: "destination_label",
              header: "Platform / Account",
              exportValue: (tgt) => `${tgt.destination_label} (${tgt.provider_key})`,
              render: (tgt) => (
                <div>
                  <div className="font-bold text-[var(--brand-ink)] dark:text-white">
                    {tgt.destination_label}
                  </div>
                  <div className="text-[11px] uppercase text-[#6B6257] dark:text-[#A89E90]">
                    {tgt.provider_key}
                  </div>
                </div>
              ),
            },
            {
              key: "status",
              header: "Status",
              exportValue: (tgt) => tgt.status,
              render: (tgt) => <StatusBadge status={tgt.status} />,
            },
            {
              key: "scheduled_local_iso",
              header: "Scheduled Time",
              exportValue: (tgt) =>
                tgt.scheduled_local_iso
                  ? `${new Date(tgt.scheduled_local_iso).toLocaleString()} (${tgt.timezone})`
                  : "Immediate",
              render: (tgt) =>
                tgt.scheduled_local_iso ? (
                  <>
                    <div>{new Date(tgt.scheduled_local_iso).toLocaleString()}</div>
                    <div className="text-[10px] text-[#6B6257]">{tgt.timezone}</div>
                  </>
                ) : (
                  <span>Immediate</span>
                ),
            },
            {
              key: "attempts",
              header: "Attempts",
              exportValue: (tgt) => `${tgt.attempt_count} / ${tgt.max_attempts}`,
              render: (tgt) => `${tgt.attempt_count} / ${tgt.max_attempts}`,
            },
            {
              key: "result",
              header: "Result / Error",
              exportValue: (tgt) =>
                tgt.external_post_url || tgt.last_error_message || "Waiting dispatch window",
              render: (tgt) =>
                tgt.external_post_url ? (
                  <a
                    href={tgt.external_post_url}
                    target="_blank"
                    rel="noreferrer"
                    className="font-semibold text-[var(--brand-primary)] underline"
                  >
                    View Published Link
                  </a>
                ) : tgt.last_error_message ? (
                  <span className="text-[#991B1B] dark:text-[#FCA5A5]">
                    {tgt.last_error_message}
                  </span>
                ) : (
                  <span className="text-[#6B6257]">Waiting dispatch window</span>
                ),
            },
            {
              key: "controls",
              header: "Controls",
              align: "right",
              exportValue: () => "",
              render: (tgt) => (
                <div className="flex flex-wrap justify-end gap-1.5">
                  <Button
                    onClick={() => onInspectSchedule(tgt.schedule_id)}
                    icon={<Search />}
                    variant="outline"
                    size="sm"
                    className="text-[11px]"
                  >
                    Inspect
                  </Button>
                  {(tgt.status === "SCHEDULED" || tgt.status === "QUEUED") && (
                    <Button
                      loading={targetActionMutation.isPending}
                      loadingLabel="Pausing"
                      onClick={() =>
                        targetActionMutation.mutate({ targetId: tgt.id, action: "pause" })
                      }
                      icon={<Pause />}
                      variant="outline"
                      size="sm"
                      className="text-[11px]"
                    >
                      Pause
                    </Button>
                  )}
                  {tgt.status === "PAUSED" && (
                    <Button
                      loading={targetActionMutation.isPending}
                      loadingLabel="Resuming"
                      onClick={() =>
                        targetActionMutation.mutate({ targetId: tgt.id, action: "resume" })
                      }
                      icon={<Play />}
                      size="sm"
                      className="bg-[var(--brand-ink)] text-white text-[11px]"
                      variant="custom"
                    >
                      Resume
                    </Button>
                  )}
                  {(tgt.status === "FAILED" || tgt.status === "REQUIRES_ATTENTION") && (
                    <Button
                      loading={targetActionMutation.isPending}
                      loadingLabel="Retrying"
                      onClick={() =>
                        targetActionMutation.mutate({ targetId: tgt.id, action: "retry" })
                      }
                      icon={<RotateCcw />}
                      size="sm"
                      className="text-[11px]"
                    >
                      Retry
                    </Button>
                  )}
                  {tgt.status !== "PUBLISHED" && tgt.status !== "CANCELLED" && (
                    <Button
                      onClick={() => setPendingCancelTarget(tgt)}
                      icon={<Ban />}
                      variant="outline"
                      size="sm"
                      className="border-[var(--brand-primary)]/50 text-[var(--brand-primary)] hover:bg-[#FEE2E2] text-[11px]"
                    >
                      Cancel
                    </Button>
                  )}
                </div>
              ),
            },
          ]}
        />
      )}

      <ConfirmDialog
        open={Boolean(pendingCancelTarget)}
        title="Cancel Queued Target"
        description={
          pendingCancelTarget
            ? `Cancel publishing to ${pendingCancelTarget.destination_label} (${pendingCancelTarget.provider_key})? Pending quota slots will be released if all remaining targets are cancelled.`
            : ""
        }
        confirmLabel="Cancel Target"
        destructive
        busy={targetActionMutation.isPending}
        onCancel={() => setPendingCancelTarget(null)}
        onConfirm={() => {
          if (pendingCancelTarget) {
            targetActionMutation.mutate({
              targetId: pendingCancelTarget.id,
              action: "cancel",
            });
          }
        }}
      />
    </div>
  );
}
