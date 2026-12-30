"use client";

import type {
  DrReadinessDTO,
  PlatformOperationalConfigDTO,
  PlatformSlaPolicyDTO,
  SlaAnalyticsDTO,
  SupportCommentDTO,
  SupportTicketDTO,
  TopBannerConfigDTO,
  TopBannerMode,
  TopBannerTone,
} from "@socion/ts-types";
import { ApiClientError, EmptyState, PulseCard, StatusBadge, apiRequest } from "@socion/ui";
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
  const [cfgEnv, setCfgEnv] = useState<"DEV" | "QA" | "PROD">("DEV");
  const [cfgSeconds, setCfgSeconds] = useState(30);
  const [bannerEnv, setBannerEnv] = useState("ALL");
  const [bannerEnabled, setBannerEnabled] = useState(true);
  const [bannerMode, setBannerMode] = useState<TopBannerMode>("environment");
  const [bannerTone, setBannerTone] = useState<TopBannerTone>("brand");
  const [bannerBadge, setBannerBadge] = useState("");
  const [bannerMessage, setBannerMessage] = useState("");
  const [bannerCoupon, setBannerCoupon] = useState("");
  const [bannerCtaLabel, setBannerCtaLabel] = useState("");
  const [bannerCtaHref, setBannerCtaHref] = useState("");
  const [bannerAnimated, setBannerAnimated] = useState(true);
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
          environment_key: cfgEnv,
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
        <p className="rounded bg-[var(--brand-primary)] px-4 py-2 text-xs font-bold text-white">{errorMsg}</p>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <PulseCard eyebrow="CUSTOMER SUPPORT & TRIAGE" title="Support Queue & Internal Notes"
        hint={{
          what: "Displays and manages support queue & internal notes controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes support queue & internal notes governance and day-to-day workflow execution.",
        }}
      >
          {(ticketsQuery.data ?? []).length === 0 ? (
            <EmptyState title="No support tickets" description="Customer tickets appear here." />
          ) : (
            <div className="space-y-2 text-xs">
              {(ticketsQuery.data ?? []).map((t) => (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => setSelectedTicket(t)}
                  className="flex w-full items-center justify-between rounded border p-2.5 text-left hover:bg-[#F8FAFC] dark:hover:bg-[#111827]"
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
                        ? "bg-[#FFF4E5] text-[var(--brand-ink)] dark:bg-[#2B2114] dark:text-white"
                        : "bg-[#F8FAFC] dark:bg-[#111827]"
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
                  className="w-full rounded border px-2.5 py-1.5 dark:bg-[var(--brand-ink)]"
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
                    className="rounded bg-[var(--brand-primary)] px-3 py-1 font-bold text-white"
                  >
                    Post
                  </button>
                </div>
              </form>
            </div>
          )}
        </PulseCard>

        <PulseCard eyebrow="SLA ANALYTICS" title="Response, Resolution & Workload"
        hint={{
          what: "Displays and manages response, resolution & workload controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes response, resolution & workload governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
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
        <PulseCard eyebrow="BACKUP & DISASTER RECOVERY" title="RPO / RTO Readiness & Safeguards"
        hint={{
          what: "Displays and manages rpo / rto readiness & safeguards controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes rpo / rto readiness & safeguards governance and day-to-day workflow execution.",
        }}
      >
          {drQuery.data && (
            <div className="space-y-2 text-xs">
              <p>
                <strong>RPO Target:</strong> {drQuery.data.rpo_target}
              </p>
              <p>
                <strong>RTO Target:</strong> {drQuery.data.rto_target}
              </p>
              <p className="rounded bg-[#FFF4E5] p-2 text-[var(--brand-ink)] dark:bg-[#2B2114] dark:text-white">
                {drQuery.data.verification_note}
              </p>
              <p>
                Verified Backups: {drQuery.data.verified_backups_count} / {drQuery.data.total_backups}
              </p>
            </div>
          )}
        </PulseCard>

        <PulseCard eyebrow="OPERATIONAL SETTINGS" title="Runtime Monitoring & Threshold Configs"
        hint={{
          what: "Displays and manages runtime monitoring & threshold configs controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes runtime monitoring & threshold configs governance and day-to-day workflow execution.",
        }}
      >
          <form onSubmit={(e) => void handleSaveConfig(e)} className="mb-4 flex flex-wrap gap-2 text-xs">
            <select
              aria-label="Config environment"
              data-testid="admin-config-env-select"
              value={cfgEnv}
              onChange={(e) => setCfgEnv(e.target.value as "DEV" | "QA" | "PROD")}
              className="rounded border px-2.5 py-1.5 font-bold dark:bg-[var(--brand-ink)]"
            >
              <option value="DEV">DEV</option>
              <option value="QA">QA</option>
              <option value="PROD">PROD</option>
            </select>
            <input
              type="text"
              aria-label="Config key"
              value={cfgKey}
              onChange={(e) => setCfgKey(e.target.value)}
              className="flex-1 rounded border px-2.5 py-1.5 font-mono dark:bg-[var(--brand-ink)]"
            />
            <input
              type="number"
              min={5}
              max={3600}
              value={cfgSeconds}
              onChange={(e) => setCfgSeconds(Number(e.target.value))}
              className="w-24 rounded border px-2.5 py-1.5 dark:bg-[var(--brand-ink)]"
            />
            <button
              type="submit"
              className="rounded bg-[var(--brand-ink)] px-3 py-1.5 font-bold uppercase text-white dark:bg-white dark:text-[var(--brand-ink)]"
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

      <PulseCard
        eyebrow="DYNAMIC TOP BANNER"
        title="Environment, Notification & Coupon Banner Configuration"
      
        hint={{
          what: "Displays and manages environment, notification & coupon banner configuration controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes environment, notification & coupon banner configuration governance and day-to-day workflow execution.",
        }}
      >
        <form
          data-testid="admin-banner-config-form"
          onSubmit={(e) => {
            e.preventDefault();
            setErrorMsg(null);
            setFeedback(null);
            void apiRequest<TopBannerConfigDTO>(
              `/api/v1/platform/banner?environment_key=${encodeURIComponent(bannerEnv)}`,
              {
                method: "PUT",
                accessToken,
                body: {
                  banner_enabled: bannerEnabled,
                  banner_mode: bannerMode,
                  banner_tone: bannerTone,
                  banner_badge: bannerBadge.trim() || null,
                  banner_message: bannerMessage.trim() || null,
                  banner_coupon_code: bannerCoupon.trim() || null,
                  banner_cta_label: bannerCtaLabel.trim() || null,
                  banner_cta_href: bannerCtaHref.trim() || null,
                  banner_animated: bannerAnimated,
                },
              },
            )
              .then(() => {
                setFeedback(`Saved top banner configuration for ${bannerEnv}.`);
                void queryClient.invalidateQueries({ queryKey: ["admin-op-configs"] });
              })
              .catch((err: unknown) => {
                setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to save banner.");
              });
          }}
          className="grid gap-3 text-xs sm:grid-cols-2 lg:grid-cols-3"
        >
          <label className="flex flex-col gap-1 font-semibold">
            <span>Target Environment</span>
            <select
              data-testid="admin-banner-env"
              value={bannerEnv}
              onChange={(e) => setBannerEnv(e.target.value)}
              className="min-h-10 rounded border px-2.5 py-1.5 dark:bg-[var(--brand-ink)]"
            >
              <option value="ALL">ALL Tiers</option>
              <option value="DEV">DEV</option>
              <option value="QA">QA</option>
              <option value="PROD">PROD</option>
              <option value="SANDBOX">SANDBOX</option>
            </select>
          </label>
          <label className="flex flex-col gap-1 font-semibold">
            <span>Banner Mode</span>
            <select
              data-testid="admin-banner-mode"
              value={bannerMode}
              onChange={(e) => setBannerMode(e.target.value as TopBannerMode)}
              className="min-h-10 rounded border px-2.5 py-1.5 dark:bg-[var(--brand-ink)]"
            >
              <option value="environment">Environment Status</option>
              <option value="notification">Customer Notification</option>
              <option value="coupon">Coupon / Promo</option>
            </select>
          </label>
          <label className="flex flex-col gap-1 font-semibold">
            <span>Tone (Solid SocionAI Palette)</span>
            <select
              data-testid="admin-banner-tone"
              value={bannerTone}
              onChange={(e) => setBannerTone(e.target.value as TopBannerTone)}
              className="min-h-10 rounded border px-2.5 py-1.5 dark:bg-[var(--brand-ink)]"
            >
              <option value="brand">SocionAI Teal (#0F766E)</option>
              <option value="warning">Amber Warning (#F59E0B)</option>
              <option value="info">Deep Teal Info (#134E4A)</option>
              <option value="dark">Charcoal (#0F172A)</option>
            </select>
          </label>
          <label className="flex flex-col gap-1 font-semibold">
            <span>Badge Label</span>
            <input
              type="text"
              data-testid="admin-banner-badge"
              value={bannerBadge}
              onChange={(e) => setBannerBadge(e.target.value)}
              placeholder="PROMO / NOTICE / DEV"
              className="min-h-10 rounded border px-2.5 py-1.5 dark:bg-[var(--brand-ink)]"
            />
          </label>
          <label className="flex flex-col gap-1 font-semibold sm:col-span-2">
            <span>Announcement / Coupon Message</span>
            <input
              type="text"
              data-testid="admin-banner-message"
              value={bannerMessage}
              onChange={(e) => setBannerMessage(e.target.value)}
              placeholder="e.g., Save 20% on Annual Growth Plans with code SOCION20"
              className="min-h-10 rounded border px-2.5 py-1.5 dark:bg-[var(--brand-ink)]"
            />
          </label>
          <label className="flex flex-col gap-1 font-semibold">
            <span>Coupon Code (optional)</span>
            <input
              type="text"
              data-testid="admin-banner-coupon"
              value={bannerCoupon}
              onChange={(e) => setBannerCoupon(e.target.value)}
              placeholder="SOCION20"
              className="min-h-10 rounded border px-2.5 py-1.5 font-mono uppercase dark:bg-[var(--brand-ink)]"
            />
          </label>
          <label className="flex flex-col gap-1 font-semibold">
            <span>CTA Label (optional)</span>
            <input
              type="text"
              value={bannerCtaLabel}
              onChange={(e) => setBannerCtaLabel(e.target.value)}
              placeholder="Upgrade Now"
              className="min-h-10 rounded border px-2.5 py-1.5 dark:bg-[var(--brand-ink)]"
            />
          </label>
          <label className="flex flex-col gap-1 font-semibold">
            <span>CTA URL (optional)</span>
            <input
              type="text"
              value={bannerCtaHref}
              onChange={(e) => setBannerCtaHref(e.target.value)}
              placeholder="/?tab=billing"
              className="min-h-10 rounded border px-2.5 py-1.5 dark:bg-[var(--brand-ink)]"
            />
          </label>
          <div className="flex flex-wrap items-center gap-4 sm:col-span-2 lg:col-span-3">
            <label className="inline-flex items-center gap-2 font-bold">
              <input
                type="checkbox"
                data-testid="admin-banner-enabled"
                checked={bannerEnabled}
                onChange={(e) => setBannerEnabled(e.target.checked)}
              />
              Enable Top Banner
            </label>
            <label className="inline-flex items-center gap-2 font-bold">
              <input
                type="checkbox"
                data-testid="admin-banner-animated"
                checked={bannerAnimated}
                onChange={(e) => setBannerAnimated(e.target.checked)}
              />
              Animate Banner Notice
            </label>
            <button
              type="submit"
              data-testid="admin-banner-save-btn"
              className="ml-auto min-h-10 rounded-[8px] bg-[var(--brand-primary)] px-4 text-xs font-bold tracking-wider text-white uppercase hover:bg-[#134E4A]"
            >
              Save Top Banner
            </button>
          </div>
        </form>
      </PulseCard>
    </div>
  );
}
