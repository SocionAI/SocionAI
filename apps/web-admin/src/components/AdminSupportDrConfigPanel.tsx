"use client";

import type {
  DrReadinessDTO,
  PlatformOperationalConfigDTO,
  PlatformSlaPolicyDTO,
  SlaAnalyticsDTO,
  SupportCommentDTO,
  SupportTicketDTO,
} from "@damco/ts-types";
import { ApiClientError, EmptyState, PulseCard, StatusBadge, apiRequest } from "@damco/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
import { useAdminSessionStore } from "@/store/session";

export function AdminSupportDrConfigPanel(): React.ReactElement {
  const accessToken = useAdminSessionStore((s) => s.accessToken);
  const user = useAdminSessionStore((s) => s.user);
  const queryClient = useQueryClient();

  const [selectedTicket, setSelectedTicket] = useState<SupportTicketDTO | null>(null);
  const [commentBody, setCommentBody] = useState("");
  const [commentInternal, setCommentInternal] = useState(true);

  const [cfgKey, setCfgKey] = useState("monitoring.health_check_interval_seconds");
  const [cfgSeconds, setCfgSeconds] = useState(30);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const ticketsQuery = useQuery({
    queryKey: ["admin-support-triage", user?.id],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () =>
      (
        await apiRequest<SupportTicketDTO[]>("/api/v1/platform/admin/support-tickets", {
          accessToken,
        })
      ).data,
  });

  const ticketDetailQuery = useQuery({
    queryKey: ["admin-support-detail", selectedTicket?.id],
    enabled: Boolean(selectedTicket),
    queryFn: async () =>
      (
        await apiRequest<{
          ticket: SupportTicketDTO;
          comments: SupportCommentDTO[];
        }>(
          `/api/v1/platform/admin/support-tickets/${selectedTicket!.organization_id}/${selectedTicket!.id}`,
          { accessToken },
        )
      ).data,
  });

  const slaQuery = useQuery({
    queryKey: ["admin-sla-analytics", user?.id],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () =>
      (await apiRequest<SlaAnalyticsDTO>("/api/v1/platform/support/sla-analytics", { accessToken }))
        .data,
  });

  const slaPoliciesQuery = useQuery({
    queryKey: ["admin-sla-policies", user?.id],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () =>
      (
        await apiRequest<PlatformSlaPolicyDTO[]>("/api/v1/platform/support/sla-policies", {
          accessToken,
        })
      ).data,
  });

  const drQuery = useQuery({
    queryKey: ["admin-dr-readiness", user?.id],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () =>
      (await apiRequest<DrReadinessDTO>("/api/v1/platform/dr/readiness", { accessToken })).data,
  });

  const configsQuery = useQuery({
    queryKey: ["admin-op-configs", user?.id],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () =>
      (
        await apiRequest<PlatformOperationalConfigDTO[]>("/api/v1/platform/configs", {
          accessToken,
        })
      ).data,
  });

  const handleAddComment = async (e: React.FormEvent<HTMLFormElement>): Promise<void> => {
    e.preventDefault();
    if (!selectedTicket || !commentBody.trim()) return;
    setFeedback(null);
    setErrorMsg(null);
    try {
      await apiRequest(
        `/api/v1/platform/admin/support-tickets/${selectedTicket.organization_id}/${selectedTicket.id}/comments`,
        {
          method: "POST",
          accessToken,
          includeIdempotencyKey: true,
          body: { body: commentBody, is_internal: commentInternal },
        },
      );
      setCommentBody("");
      setFeedback(commentInternal ? "Internal note added." : "Customer reply sent.");
      await queryClient.invalidateQueries({ queryKey: ["admin-support-detail"] });
      await queryClient.invalidateQueries({ queryKey: ["admin-support-triage"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to add comment.");
    }
  };

  const handleSaveConfig = async (e: React.FormEvent<HTMLFormElement>): Promise<void> => {
    e.preventDefault();
    setFeedback(null);
    setErrorMsg(null);
    try {
      await apiRequest("/api/v1/platform/configs", {
        method: "PUT",
        accessToken,
        includeIdempotencyKey: true,
        body: {
          config_key: cfgKey,
          environment_key: "DEV",
          category: "MONITORING",
          value_json: { seconds: cfgSeconds },
          description: "Runtime health check probe interval",
        },
      });
      setFeedback(`Saved runtime config ${cfgKey}.`);
      await queryClient.invalidateQueries({ queryKey: ["admin-op-configs"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Config update failed.");
    }
  };

  return (
    <div className="space-y-6" data-testid="admin-support-dr-config-panel">
      {feedback && (
        <p className="rounded bg-[#E6F4EA] px-4 py-2 text-xs font-bold text-[#137333]">
          {feedback}
        </p>
      )}
      {errorMsg && (
        <p className="rounded bg-[#E32200] px-4 py-2 text-xs font-bold text-white">{errorMsg}</p>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <PulseCard eyebrow="CUSTOMER SUPPORT & TRIAGE" title="Support Queue & Internal Notes">
          {(ticketsQuery.data ?? []).length === 0 ? (
            <EmptyState title="No support tickets" description="Customer tickets appear here." />
          ) : (
            <div className="space-y-2 text-xs">
              {(ticketsQuery.data ?? []).map((t) => (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => setSelectedTicket(t)}
                  className="flex w-full items-center justify-between rounded border p-2.5 text-left hover:bg-[#FAF8F5] dark:hover:bg-[#1E1813]"
                >
                  <div>
                    <p className="font-bold">
                      [{t.ticket_number}] {t.subject}
                    </p>
                    <p className="opacity-70">
                      {t.category} · {t.priority}
                    </p>
                  </div>
                  <StatusBadge status={t.status} />
                </button>
              ))}
            </div>
          )}

          {selectedTicket && ticketDetailQuery.data && (
            <div className="mt-4 rounded border p-3 text-xs">
              <p className="font-bold">
                Thread: [{selectedTicket.ticket_number}] {selectedTicket.subject}
              </p>
              <div className="mt-2 space-y-1.5">
                {ticketDetailQuery.data.comments.map((c) => (
                  <div
                    key={c.id}
                    className={`rounded p-2 ${
                      c.is_internal
                        ? "bg-[#FFF4E5] text-[#100D08] dark:bg-[#2B2114] dark:text-white"
                        : "bg-[#FAF8F5] dark:bg-[#1E1813]"
                    }`}
                  >
                    <span className="font-bold">
                      {c.is_internal ? "[INTERNAL NOTE]" : "[PUBLIC REPLY]"} ({c.author_role}):
                    </span>{" "}
                    {c.body}
                  </div>
                ))}
              </div>
              <form onSubmit={(e) => void handleAddComment(e)} className="mt-3 space-y-2">
                <textarea
                  required
                  rows={2}
                  value={commentBody}
                  onChange={(e) => setCommentBody(e.target.value)}
                  placeholder="Write reply or internal note..."
                  className="w-full rounded border px-2.5 py-1.5 dark:bg-[#100D08]"
                />
                <div className="flex items-center justify-between">
                  <label className="inline-flex items-center gap-2 font-bold">
                    <input
                      type="checkbox"
                      checked={commentInternal}
                      onChange={(e) => setCommentInternal(e.target.checked)}
                    />
                    Internal Only (Hidden from customer)
                  </label>
                  <button
                    type="submit"
                    className="rounded bg-[#E32200] px-3 py-1 font-bold text-white"
                  >
                    Post
                  </button>
                </div>
              </form>
            </div>
          )}
        </PulseCard>

        <PulseCard eyebrow="SLA ANALYTICS" title="Response, Resolution & Workload">
          {slaQuery.data && (
            <div className="grid gap-3 sm:grid-cols-2 text-xs">
              <div className="rounded border p-3">
                <p className="opacity-70">Total / Overdue</p>
                <p className="text-lg font-bold">
                  {slaQuery.data.total_tickets} / {slaQuery.data.overdue_tickets}
                </p>
              </div>
              <div className="rounded border p-3">
                <p className="opacity-70">Escalation Rate</p>
                <p className="text-lg font-bold">{slaQuery.data.escalation_rate_pct}%</p>
              </div>
              <div className="rounded border p-3">
                <p className="opacity-70">Avg First Response</p>
                <p className="font-bold">
                  {slaQuery.data.avg_first_response_minutes != null
                    ? `${slaQuery.data.avg_first_response_minutes} min`
                    : "Unmeasured"}
                </p>
              </div>
              <div className="rounded border p-3">
                <p className="opacity-70">SLA Unmeasured (Missing Policy/Timestamps)</p>
                <p className="font-bold">{slaQuery.data.sla_unknown_or_unmeasured}</p>
              </div>
            </div>
          )}
          <div className="mt-4 space-y-1.5 text-xs">
            <p className="font-bold uppercase opacity-75">
              Configured SLA Policies ({(slaPoliciesQuery.data ?? []).length})
            </p>
            {(slaPoliciesQuery.data ?? []).map((p) => (
              <div key={p.id} className="flex justify-between rounded border p-2">
                <span>
                  {p.name} ({p.priority})
                </span>
                <span>
                  1st: {p.first_response_minutes}m · Res: {p.resolution_minutes}m ({p.timezone})
                </span>
              </div>
            ))}
          </div>
        </PulseCard>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <PulseCard eyebrow="BACKUP & DISASTER RECOVERY" title="RPO / RTO Readiness & Safeguards">
          {drQuery.data && (
            <div className="space-y-2 text-xs">
              <p>
                <strong>RPO Target:</strong> {drQuery.data.rpo_target}
              </p>
              <p>
                <strong>RTO Target:</strong> {drQuery.data.rto_target}
              </p>
              <p className="rounded bg-[#FFF4E5] p-2 text-[#100D08] dark:bg-[#2B2114] dark:text-white">
                {drQuery.data.verification_note}
              </p>
              <p>
                Verified Backups: {drQuery.data.verified_backups_count} / {drQuery.data.total_backups}
              </p>
            </div>
          )}
        </PulseCard>

        <PulseCard eyebrow="OPERATIONAL SETTINGS" title="Runtime Monitoring & Threshold Configs">
          <form onSubmit={(e) => void handleSaveConfig(e)} className="mb-4 flex flex-wrap gap-2 text-xs">
            <input
              type="text"
              value={cfgKey}
              onChange={(e) => setCfgKey(e.target.value)}
              className="flex-1 rounded border px-2.5 py-1.5 font-mono dark:bg-[#100D08]"
            />
            <input
              type="number"
              min={5}
              max={3600}
              value={cfgSeconds}
              onChange={(e) => setCfgSeconds(Number(e.target.value))}
              className="w-24 rounded border px-2.5 py-1.5 dark:bg-[#100D08]"
            />
            <button
              type="submit"
              className="rounded bg-[#100D08] px-3 py-1.5 font-bold uppercase text-white dark:bg-white dark:text-[#100D08]"
            >
              Save Config
            </button>
          </form>
          <div className="space-y-1.5 text-xs">
            {(configsQuery.data ?? []).map((c) => (
              <div key={c.id} className="flex justify-between rounded border p-2 font-mono">
                <span>
                  {c.config_key} ({c.environment_key})
                </span>
                <span>{JSON.stringify(c.value_json)}</span>
              </div>
            ))}
          </div>
        </PulseCard>
      </div>
    </div>
  );
}
