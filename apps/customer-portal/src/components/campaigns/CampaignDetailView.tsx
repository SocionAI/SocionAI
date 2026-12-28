"use client";

import type {
  CampaignAudienceSegmentItem,
  CampaignDetail,
  CampaignStatus,
  ChannelCapabilityDescriptor,
} from "@socion/ts-types";
import {
  ApiClientError,
  apiRequest,
  Button,
  DataTable,
  FormErrorBanner,
  FormSubmitButton,
  PulseCard,
  StatusBadge,
} from "@socion/ui";
import {
  ArrowUpRight,
  CheckCircle2,
  Copy,
  Pause,
  Rocket,
  Send,
} from "lucide-react";
import React, { useState } from "react";

export interface CampaignDetailViewProps {
  campaign: CampaignDetail;
  accessToken: string | null;
  organizationId: string;
  channelCapabilities: ChannelCapabilityDescriptor[];
  availableAudiences: CampaignAudienceSegmentItem[];
  onBack: () => void;
  onUpdated: (updated: CampaignDetail) => void;
}

type DetailSubTab = "overview" | "channels" | "audience_utm" | "budget" | "analytics" | "collaboration";

export function CampaignDetailView({
  campaign,
  accessToken,
  organizationId,
  channelCapabilities,
  availableAudiences,
  onBack,
  onUpdated,
}: CampaignDetailViewProps): React.ReactElement {
  const [subTab, setSubTab] = useState<DetailSubTab>("overview");
  const [busy, setBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [infoMsg, setInfoMsg] = useState<string | null>(null);

  // Forms inside detail tabs
  const [newProvider, setNewProvider] = useState("linkedin");
  const [assetTitle, setAssetTitle] = useState("");
  const [assetKind, setAssetKind] = useState("AI_COPY");
  const [utmLabel, setUtmLabel] = useState("");
  const [utmBaseUrl, setUtmBaseUrl] = useState("https://socionai.example.com/landing");
  const [utmSource, setUtmSource] = useState("linkedin");
  const [utmMedium, setUtmMedium] = useState("organic_social");
  const [selectedAudienceId, setSelectedAudienceId] = useState(availableAudiences[0]?.id ?? "");

  const [plannedDollars, setPlannedDollars] = useState(
    String(((campaign.budget?.planned_budget_cents ?? 0) / 100).toFixed(2))
  );
  const [actualDollars, setActualDollars] = useState(
    String(((campaign.budget?.actual_spend_cents ?? 0) / 100).toFixed(2))
  );
  const [taskTitle, setTaskTitle] = useState("");
  const [commentBody, setCommentBody] = useState("");

  const refreshDetail = async (): Promise<void> => {
    const res = await apiRequest<CampaignDetail>(`/api/v1/campaigns/${campaign.id}`, {
      accessToken,
      organizationId,
    });
    onUpdated(res.data);
  };

  const handleTransition = async (targetStatus: CampaignStatus): Promise<void> => {
    setBusy(true);
    setErrorMsg(null);
    setInfoMsg(null);
    try {
      const res = await apiRequest<CampaignDetail>(`/api/v1/campaigns/${campaign.id}/transition`, {
        method: "POST",
        accessToken,
        organizationId,
        body: { target_status: targetStatus, reason: `Portal action -> ${targetStatus}` },
      });
      onUpdated(res.data);
      setInfoMsg(`Campaign status updated to ${res.data.status}.`);
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Status transition blocked.");
    } finally {
      setBusy(false);
    }
  };

  const handleSubmitApproval = async (): Promise<void> => {
    setBusy(true);
    setErrorMsg(null);
    setInfoMsg(null);
    try {
      const res = await apiRequest<CampaignDetail>(
        `/api/v1/campaigns/${campaign.id}/submit-approval`,
        {
          method: "POST",
          accessToken,
          organizationId,
          body: { submission_notes: `Approval requested for campaign ${campaign.code}` },
        }
      );
      onUpdated(res.data);
      setInfoMsg("Campaign submitted to approval workflow.");
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to submit approval.");
    } finally {
      setBusy(false);
    }
  };

  const handleClone = async (): Promise<void> => {
    setBusy(true);
    setErrorMsg(null);
    try {
      const res = await apiRequest<CampaignDetail>(`/api/v1/campaigns/${campaign.id}/clone`, {
        method: "POST",
        accessToken,
        organizationId,
      });
      onUpdated(res.data);
      setInfoMsg(`Cloned campaign as draft ${res.data.code}.`);
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to clone campaign.");
    } finally {
      setBusy(false);
    }
  };

  const handleAttachChannel = async (): Promise<void> => {
    setBusy(true);
    setErrorMsg(null);
    try {
      await apiRequest(`/api/v1/campaigns/${campaign.id}/channels`, {
        method: "POST",
        accessToken,
        organizationId,
        body: { provider_key: newProvider },
      });
      await refreshDetail();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to attach channel.");
    } finally {
      setBusy(false);
    }
  };

  const handleAttachAsset = async (): Promise<void> => {
    if (!assetTitle.trim()) return;
    setBusy(true);
    setErrorMsg(null);
    try {
      await apiRequest(`/api/v1/campaigns/${campaign.id}/assets`, {
        method: "POST",
        accessToken,
        organizationId,
        body: { asset_kind: assetKind, title: assetTitle.trim() },
      });
      setAssetTitle("");
      await refreshDetail();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to link asset.");
    } finally {
      setBusy(false);
    }
  };

  const handleCreateUtm = async (): Promise<void> => {
    if (!utmLabel.trim() || !utmBaseUrl.trim()) return;
    setBusy(true);
    setErrorMsg(null);
    try {
      await apiRequest(`/api/v1/campaigns/${campaign.id}/utms`, {
        method: "POST",
        accessToken,
        organizationId,
        body: {
          label: utmLabel.trim(),
          base_url: utmBaseUrl.trim(),
          utm_source: utmSource.trim(),
          utm_medium: utmMedium.trim(),
          utm_campaign: campaign.code.toLowerCase(),
        },
      });
      setUtmLabel("");
      await refreshDetail();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Invalid UTM URL or parameters.");
    } finally {
      setBusy(false);
    }
  };

  const handleAttachAudience = async (): Promise<void> => {
    const segId = selectedAudienceId || availableAudiences[0]?.id;
    if (!segId) return;
    setBusy(true);
    setErrorMsg(null);
    try {
      const res = await apiRequest<CampaignDetail>(
        `/api/v1/campaigns/${campaign.id}/audiences/attach`,
        {
          method: "POST",
          accessToken,
          organizationId,
          body: { segment_id: segId, is_exclusion: false },
        }
      );
      onUpdated(res.data);
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to attach audience.");
    } finally {
      setBusy(false);
    }
  };

  const handleSaveBudget = async (): Promise<void> => {
    setBusy(true);
    setErrorMsg(null);
    setInfoMsg(null);
    try {
      const planned = Math.max(0, Math.round((Number.parseFloat(plannedDollars) || 0) * 100));
      const actual = Math.max(0, Math.round((Number.parseFloat(actualDollars) || 0) * 100));
      await apiRequest(`/api/v1/campaigns/${campaign.id}/budget`, {
        method: "PUT",
        accessToken,
        organizationId,
        body: {
          currency: campaign.currency || "USD",
          planned_budget_cents: planned,
          approved_budget_cents: planned,
          actual_spend_cents: actual,
          alert_threshold_pct: 80,
          allocations: [],
        },
      });
      await refreshDetail();
      setInfoMsg("Campaign budget ledger updated.");
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to update budget.");
    } finally {
      setBusy(false);
    }
  };

  const handleSyncMetrics = async (): Promise<void> => {
    setBusy(true);
    setErrorMsg(null);
    try {
      await apiRequest(`/api/v1/campaigns/${campaign.id}/metrics/sync`, {
        method: "POST",
        accessToken,
        organizationId,
      });
      await refreshDetail();
      setInfoMsg("Attribution & sandbox channel metrics synchronized.");
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to sync metrics.");
    } finally {
      setBusy(false);
    }
  };

  const handleCreateTask = async (): Promise<void> => {
    if (!taskTitle.trim()) return;
    setBusy(true);
    setErrorMsg(null);
    try {
      await apiRequest(`/api/v1/campaigns/${campaign.id}/tasks`, {
        method: "POST",
        accessToken,
        organizationId,
        body: { title: taskTitle.trim(), priority: "MEDIUM" },
      });
      setTaskTitle("");
      await refreshDetail();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to add task.");
    } finally {
      setBusy(false);
    }
  };

  const handleToggleTask = async (taskId: string, currentStatus: string): Promise<void> => {
    setBusy(true);
    try {
      await apiRequest(`/api/v1/campaigns/${campaign.id}/tasks/${taskId}`, {
        method: "PATCH",
        accessToken,
        organizationId,
        body: { status: currentStatus === "DONE" ? "TODO" : "DONE" },
      });
      await refreshDetail();
    } finally {
      setBusy(false);
    }
  };

  const handleAddComment = async (): Promise<void> => {
    if (!commentBody.trim()) return;
    setBusy(true);
    setErrorMsg(null);
    try {
      await apiRequest(`/api/v1/campaigns/${campaign.id}/comments`, {
        method: "POST",
        accessToken,
        organizationId,
        body: { body: commentBody.trim(), is_internal: true },
      });
      setCommentBody("");
      await refreshDetail();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to post comment.");
    } finally {
      setBusy(false);
    }
  };

  const bgt = campaign.budget;
  const utilization = bgt?.utilization_pct ?? 0;

  return (
    <div data-testid="campaign-detail-view" className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-[10px] border border-[var(--brand-ink)]/10 bg-white p-4 dark:border-white/10 dark:bg-[#090D16]">
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={onBack}
            data-testid="campaign-detail-back"
            className="rounded-[6px] border border-[var(--brand-ink)]/20 px-3 py-1.5 text-xs font-bold uppercase hover:bg-[#F0FDFA] dark:border-white/20 dark:hover:bg-white/10"
          >
            ← Back to Campaigns
          </button>
          <div>
            <div className="flex items-center gap-2">
              <span className="text-xs font-bold text-[#134E4A] dark:text-[#F59E0B]">{campaign.code}</span>
              <StatusBadge status={campaign.status} />
              <StatusBadge status={`APPR: ${campaign.approval_status}`} />
            </div>
            <h2 className="text-lg font-bold">{campaign.name}</h2>
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          {campaign.status === "DRAFT" && (
            <Button
              loading={busy}
              loadingLabel="Updating"
              data-testid="campaign-action-plan"
              onClick={() => void handleTransition("PLANNED")}
              icon={<ArrowUpRight />}
              variant="custom"
              className="bg-[var(--brand-ink)] text-white hover:bg-[var(--brand-primary)]"
            >
              Mark Planned
            </Button>
          )}
          {(campaign.status === "DRAFT" || campaign.status === "PLANNED") && (
            <Button
              loading={busy}
              loadingLabel="Submitting"
              data-testid="campaign-action-submit-approval"
              onClick={() => void handleSubmitApproval()}
              icon={<Send />}
              variant="custom"
              className="bg-[#CA3F16] text-white hover:bg-[var(--brand-primary)]"
            >
              Submit for Approval
            </Button>
          )}
          {(campaign.status === "PLANNED" || campaign.status === "PENDING_APPROVAL") && (
            <Button
              loading={busy}
              loadingLabel="Approving"
              data-testid="campaign-action-approve"
              onClick={() => void handleTransition("APPROVED")}
              icon={<CheckCircle2 />}
              variant="custom"
              className="bg-emerald-700 text-white hover:bg-emerald-800"
            >
              Approve Launch
            </Button>
          )}
          {(campaign.status === "APPROVED" || campaign.status === "PAUSED") && (
            <Button
              loading={busy}
              loadingLabel="Launching"
              data-testid="campaign-action-activate"
              onClick={() => void handleTransition("ACTIVE")}
              icon={<Rocket />}
              variant="custom"
              className="bg-[var(--brand-primary)] text-white hover:bg-[#134E4A]"
            >
              Launch Active
            </Button>
          )}
          {campaign.status === "ACTIVE" && (
            <>
              <Button
                loading={busy}
                loadingLabel="Pausing"
                data-testid="campaign-action-pause"
                onClick={() => void handleTransition("PAUSED")}
                icon={<Pause />}
                variant="custom"
                className="bg-[#F59E0B] text-[var(--brand-ink)]"
              >
                Pause
              </Button>
              <Button
                loading={busy}
                loadingLabel="Completing"
                data-testid="campaign-action-complete"
                onClick={() => void handleTransition("COMPLETED")}
                icon={<CheckCircle2 />}
                variant="custom"
                className="bg-[var(--brand-ink)] text-white"
              >
                Complete
              </Button>
            </>
          )}
          <Button
            loading={busy}
            loadingLabel="Cloning"
            data-testid="campaign-action-clone"
            onClick={() => void handleClone()}
            icon={<Copy />}
            variant="outline"
          >
            Clone
          </Button>
        </div>
      </div>

      <FormErrorBanner message={errorMsg} />
      {infoMsg && (
        <div role="status" className="rounded-[8px] border border-emerald-600 bg-emerald-50 px-4 py-2 text-xs font-bold text-emerald-900 dark:bg-emerald-950/60 dark:text-emerald-200">
          {infoMsg}
        </div>
      )}

      <div className="flex flex-wrap gap-1.5">
        {(
          [
            ["overview", "Overview & History"],
            ["channels", `Channels & Assets (${campaign.channels.length}/${campaign.assets.length})`],
            ["audience_utm", `Audiences & UTMs (${campaign.audiences.length}/${campaign.utms.length})`],
            ["budget", "Budget Ledger"],
            ["analytics", `Analytics (${campaign.metrics.length})`],
            ["collaboration", `Tasks & Team (${campaign.tasks.length})`],
          ] as Array<[DetailSubTab, string]>
        ).map(([id, label]) => (
          <button
            key={id}
            type="button"
            data-testid={`campaign-detail-tab-${id}`}
            onClick={() => setSubTab(id)}
            className={`rounded-[6px] px-3.5 py-1.5 text-xs font-bold uppercase tracking-wider ${
              subTab === id
                ? "bg-[var(--brand-primary)] text-white"
                : "bg-white text-[var(--brand-ink)] hover:bg-[#F0FDFA] dark:bg-[#1C1813] dark:text-white"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {subTab === "overview" && (
        <div className="grid gap-4 md:grid-cols-2">
          <PulseCard variant="default" eyebrow="SPECIFICATION" title="Campaign Brief & Schedule"
        hint={{
          what: "Displays and manages campaign brief & schedule controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes campaign brief & schedule governance and day-to-day workflow execution.",
        }}
      >
            <p className="text-sm">{campaign.description || "No campaign description provided."}</p>
            <dl className="mt-3 grid grid-cols-2 gap-2 text-xs">
              <div><dt className="font-bold opacity-70">Objective</dt><dd>{campaign.objective}</dd></div>
              <div><dt className="font-bold opacity-70">Priority</dt><dd>{campaign.priority}</dd></div>
              <div><dt className="font-bold opacity-70">Start</dt><dd>{campaign.start_at ? campaign.start_at.slice(0, 10) : "Unscheduled"}</dd></div>
              <div><dt className="font-bold opacity-70">End</dt><dd>{campaign.end_at ? campaign.end_at.slice(0, 10) : "Ongoing"}</dd></div>
            </dl>
          </PulseCard>
          <PulseCard variant="default" eyebrow="AUDIT TRAIL" title="Lifecycle Transitions"
        hint={{
          what: "Displays and manages lifecycle transitions controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes lifecycle transitions governance and day-to-day workflow execution.",
        }}
      >
            <ul className="space-y-2 text-xs">
              {campaign.history.map((h) => (
                <li key={h.id} className="rounded border border-[var(--brand-ink)]/10 p-2 dark:border-white/10">
                  <span className="font-bold">{h.from_status ?? "INIT"} → {h.to_status}</span>
                  {h.reason ? <p className="opacity-75">{h.reason}</p> : null}
                </li>
              ))}
            </ul>
          </PulseCard>
        </div>
      )}

      {subTab === "channels" && (
        <div className="grid gap-4 md:grid-cols-2">
          <PulseCard variant="default" eyebrow="CONNECTED CHANNELS" title="Active Channel Bindings"
        hint={{
          what: "Displays and manages active channel bindings controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes active channel bindings governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
            <div className="mb-3 flex gap-2">
              <select
                value={newProvider}
                onChange={(e) => setNewProvider(e.target.value)}
                className="flex-1 rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2.5 py-1.5 text-xs dark:border-white/20 dark:bg-[var(--brand-ink)]"
              >
                {channelCapabilities.map((c) => (
                  <option key={c.provider_key} value={c.provider_key}>
                    {c.label}
                  </option>
                ))}
              </select>
              <FormSubmitButton
                type="button"
                label="Attach Channel"
                isSubmitting={busy}
                onClick={() => void handleAttachChannel()}
              />
            </div>
            <ul className="space-y-2 text-xs">
              {campaign.channels.map((ch) => (
                <li key={ch.id} className="rounded border border-[var(--brand-ink)]/10 p-2.5 dark:border-white/10">
                  <div className="flex items-center justify-between font-bold">
                    <span>{ch.provider_key} ({ch.publishing_mode})</span>
                    <StatusBadge status={ch.capability_status} />
                  </div>
                  {ch.capability_notes ? <p className="mt-1 opacity-75">{ch.capability_notes}</p> : null}
                </li>
              ))}
            </ul>
          </PulseCard>

          <PulseCard variant="default" eyebrow="CREATIVES & SCHEDULES" title="Linked Campaign Assets"
        hint={{
          what: "Displays and manages linked campaign assets controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes linked campaign assets governance and day-to-day workflow execution.",
        }}
      >
            <div className="mb-3 flex gap-2">
              <select
                value={assetKind}
                onChange={(e) => setAssetKind(e.target.value)}
                className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2 py-1.5 text-xs dark:border-white/20 dark:bg-[var(--brand-ink)]"
              >
                <option value="AI_COPY">AI Copy</option>
                <option value="AI_IMAGE">AI Image</option>
                <option value="SCHEDULED_POST">Scheduled Post</option>
              </select>
              <input
                value={assetTitle}
                onChange={(e) => setAssetTitle(e.target.value)}
                placeholder="Creative asset title..."
                className="flex-1 rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2.5 py-1.5 text-xs dark:border-white/20 dark:bg-[var(--brand-ink)]"
              />
              <FormSubmitButton
                type="button"
                label="Link Asset"
                isSubmitting={busy}
                onClick={() => void handleAttachAsset()}
              />
            </div>
            <ul className="space-y-2 text-xs">
              {campaign.assets.map((a) => (
                <li key={a.id} className="flex justify-between rounded border border-[var(--brand-ink)]/10 p-2 dark:border-white/10">
                  <span className="font-semibold">{a.title}</span>
                  <span className="opacity-70">{a.asset_kind}</span>
                </li>
              ))}
            </ul>
          </PulseCard>
        </div>
      )}

      {subTab === "audience_utm" && (
        <div className="grid gap-4 md:grid-cols-2">
          <PulseCard variant="default" eyebrow="CONSENT AUDIENCES" title="Targeted Segments"
        hint={{
          what: "Displays and manages targeted segments controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes targeted segments governance and day-to-day workflow execution.",
        }}
      >
            <div className="mb-3 flex gap-2">
              <select
                value={selectedAudienceId}
                onChange={(e) => setSelectedAudienceId(e.target.value)}
                className="flex-1 rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2 py-1.5 text-xs dark:border-white/20 dark:bg-[var(--brand-ink)]"
              >
                {availableAudiences.map((seg) => (
                  <option key={seg.id} value={seg.id}>
                    {seg.name} (Est. {seg.estimated_reach})
                  </option>
                ))}
              </select>
              <FormSubmitButton
                type="button"
                label="Attach Segment"
                isSubmitting={busy}
                disabled={availableAudiences.length === 0}
                onClick={() => void handleAttachAudience()}
              />
            </div>
            <ul className="space-y-2 text-xs">
              {campaign.audiences.map((seg) => (
                <li key={seg.id} className="rounded border border-[var(--brand-ink)]/10 p-2 dark:border-white/10">
                  <p className="font-bold">{seg.name}</p>
                  <p className="opacity-75">
                    Reach: {seg.estimated_reach} · Opted-In: {seg.opted_in_count} · Suppressed: {seg.suppressed_count}
                  </p>
                </li>
              ))}
            </ul>
          </PulseCard>

          <PulseCard variant="default" eyebrow="ATTRIBUTION" title="UTM Tracking Builder"
        hint={{
          what: "Displays and manages utm tracking builder controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes utm tracking builder governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
            <div className="mb-3 grid gap-2 sm:grid-cols-2">
              <input
                value={utmLabel}
                onChange={(e) => setUtmLabel(e.target.value)}
                placeholder="Link label (e.g., LinkedIn CTA)"
                className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2.5 py-1.5 text-xs dark:border-white/20 dark:bg-[var(--brand-ink)]"
              />
              <input
                value={utmBaseUrl}
                onChange={(e) => setUtmBaseUrl(e.target.value)}
                placeholder="https://example.com"
                className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2.5 py-1.5 text-xs dark:border-white/20 dark:bg-[var(--brand-ink)]"
              />
              <input
                value={utmSource}
                onChange={(e) => setUtmSource(e.target.value)}
                placeholder="utm_source"
                className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2.5 py-1.5 text-xs dark:border-white/20 dark:bg-[var(--brand-ink)]"
              />
              <input
                value={utmMedium}
                onChange={(e) => setUtmMedium(e.target.value)}
                placeholder="utm_medium"
                className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2.5 py-1.5 text-xs dark:border-white/20 dark:bg-[var(--brand-ink)]"
              />
            </div>
            <FormSubmitButton
              type="button"
              label="Generate Tracked UTM Link"
              isSubmitting={busy}
              onClick={() => void handleCreateUtm()}
            />
            <ul className="mt-3 space-y-2 text-xs">
              {campaign.utms.map((u) => (
                <li key={u.id} className="rounded border border-[var(--brand-ink)]/10 p-2 dark:border-white/10">
                  <p className="font-bold">{u.label}</p>
                  <code className="block break-all text-[11px] text-[#134E4A] dark:text-[#F59E0B]">
                    {u.generated_url}
                  </code>
                </li>
              ))}
            </ul>
          </PulseCard>
        </div>
      )}

      {subTab === "budget" && (
        <PulseCard variant="default" eyebrow="FINANCIAL GOVERNANCE" title="Planned vs Actual Budget Ledger"
        hint={{
          what: "Displays and manages planned vs actual budget ledger controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes planned vs actual budget ledger governance and day-to-day workflow execution.",
          formula: "Net Total = SUM(Settled Line Items) - SUM(Applied Credits / Discounts)",
        }}
      >
          <div className="mb-4">
            <div className="mb-1 flex justify-between text-xs font-bold">
              <span>Utilization: {utilization.toFixed(1)}%</span>
              <span>
                {((bgt?.actual_spend_cents ?? 0) / 100).toFixed(2)} /{" "}
                {((bgt?.planned_budget_cents ?? 0) / 100).toFixed(2)} {campaign.currency}
              </span>
            </div>
            <div className="h-3 w-full overflow-hidden rounded-full bg-[var(--brand-ink)]/10 dark:bg-white/10">
              <div
                className={`h-full transition-all ${
                  utilization >= 100 ? "bg-[var(--brand-primary)]" : utilization >= 80 ? "bg-[#F59E0B]" : "bg-emerald-600"
                }`}
                style={{ width: `${Math.min(100, utilization)}%` }}
              />
            </div>
            {bgt?.alert_80_triggered_at ? (
              <p className="mt-2 text-xs font-bold text-[#CA3F16] dark:text-[#F59E0B]">
                ⚠ Threshold Alert Dispatched ({bgt.alert_threshold_pct}% reached)
              </p>
            ) : null}
          </div>

          <div className="grid gap-3 sm:grid-cols-3">
            <input
              type="number"
              step="0.01"
              value={plannedDollars}
              onChange={(e) => setPlannedDollars(e.target.value)}
              aria-label="Planned Budget Dollars"
              className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-sm dark:border-white/20 dark:bg-[var(--brand-ink)]"
            />
            <input
              type="number"
              step="0.01"
              value={actualDollars}
              onChange={(e) => setActualDollars(e.target.value)}
              aria-label="Actual Spend Dollars"
              className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-sm dark:border-white/20 dark:bg-[var(--brand-ink)]"
            />
            <FormSubmitButton
              type="button"
              label="Save Budget & Check Alerts"
              isSubmitting={busy}
              testId="save-campaign-budget-btn"
              onClick={() => void handleSaveBudget()}
            />
          </div>
        </PulseCard>
      )}

      {subTab === "analytics" && (
        <PulseCard variant="default" eyebrow="CHANNEL ATTRIBUTION" title="Campaign Performance Snapshots"
        hint={{
          what: "Displays and manages campaign performance snapshots controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes campaign performance snapshots governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
          <div className="mb-3 flex justify-end">
            <FormSubmitButton
              type="button"
              label="Sync Channel & GA4 Metrics"
              isSubmitting={busy}
              testId="sync-campaign-metrics-btn"
              onClick={() => void handleSyncMetrics()}
            />
          </div>
          <DataTable
            testId="campaign-metrics-table"
            exportFilename="campaign-metrics"
            rows={campaign.metrics}
            rowKey={(m) => m.id}
            emptyTitle="No metric snapshots recorded yet"
            emptyDescription="Click Sync to collect latest channel & sandbox telemetry."
            columns={[
              {
                key: "metric_date",
                header: "Date",
                exportValue: (m) => m.metric_date,
                render: (m) => m.metric_date,
              },
              {
                key: "provider_key",
                header: "Channel",
                exportValue: (m) => m.provider_key,
                render: (m) => <span className="font-bold">{m.provider_key}</span>,
              },
              {
                key: "impressions",
                header: "Impressions",
                exportValue: (m) => m.impressions,
                render: (m) => m.impressions,
              },
              {
                key: "clicks",
                header: "Clicks",
                exportValue: (m) => m.clicks,
                render: (m) => m.clicks,
              },
              {
                key: "leads",
                header: "Leads",
                exportValue: (m) => m.leads,
                render: (m) => m.leads,
              },
              {
                key: "conversions",
                header: "Conv.",
                exportValue: (m) => m.conversions,
                render: (m) => m.conversions,
              },
              {
                key: "source_type",
                header: "Source",
                exportValue: (m) => m.source_type,
                render: (m) => m.source_type,
              },
            ]}
          />
        </PulseCard>
      )}

      {subTab === "collaboration" && (
        <div className="grid gap-4 md:grid-cols-2">
          <PulseCard variant="default" eyebrow="EXECUTION CHECKLIST" title="Campaign Tasks"
        hint={{
          what: "Displays and manages campaign tasks controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes campaign tasks governance and day-to-day workflow execution.",
        }}
      >
            <div className="mb-3 flex gap-2">
              <input
                value={taskTitle}
                onChange={(e) => setTaskTitle(e.target.value)}
                placeholder="Add launch task..."
                className="flex-1 rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2.5 py-1.5 text-xs dark:border-white/20 dark:bg-[var(--brand-ink)]"
              />
              <FormSubmitButton
                type="button"
                label="Add Task"
                isSubmitting={busy}
                onClick={() => void handleCreateTask()}
              />
            </div>
            <ul className="space-y-2 text-xs">
              {campaign.tasks.map((t) => (
                <li key={t.id} className="flex items-center justify-between rounded border border-[var(--brand-ink)]/10 p-2 dark:border-white/10">
                  <span className={t.status === "DONE" ? "line-through opacity-60" : "font-semibold"}>
                    {t.title}
                  </span>
                  <button
                    type="button"
                    onClick={() => void handleToggleTask(t.id, t.status)}
                    className="rounded bg-[#F0FDFA] px-2 py-1 text-[11px] font-bold text-[var(--brand-ink)]"
                  >
                    {t.status}
                  </button>
                </li>
              ))}
            </ul>
          </PulseCard>

          <PulseCard variant="default" eyebrow="TEAM DISCUSSION" title="Internal Comments"
        hint={{
          what: "Displays and manages internal comments controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes internal comments governance and day-to-day workflow execution.",
        }}
      >
            <div className="mb-3 flex gap-2">
              <input
                value={commentBody}
                onChange={(e) => setCommentBody(e.target.value)}
                placeholder="Post internal review note..."
                className="flex-1 rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2.5 py-1.5 text-xs dark:border-white/20 dark:bg-[var(--brand-ink)]"
              />
              <FormSubmitButton
                type="button"
                label="Comment"
                isSubmitting={busy}
                onClick={() => void handleAddComment()}
              />
            </div>
            <ul className="space-y-2 text-xs">
              {campaign.comments.map((c) => (
                <li key={c.id} className="rounded border border-[var(--brand-ink)]/10 p-2 dark:border-white/10">
                  <p>{c.body}</p>
                  <p className="mt-1 text-[10px] opacity-60">{c.created_at.slice(0, 16)}</p>
                </li>
              ))}
            </ul>
          </PulseCard>
        </div>
      )}
    </div>
  );
}
