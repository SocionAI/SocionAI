"use client";

import type {
  WhatsAppCampaign,
  WhatsAppCampaignFunnel,
  WhatsAppCampaignParseRecipientsResponse,
  WhatsAppCampaignRecipient,
  WhatsAppCampaignRecipientInput,
  WhatsAppPhoneNumber,
  WhatsAppTemplate,
} from "@socion/ts-types";
import { ApiClientError, PulseCard, StatusBadge, apiRequest, resolveApiBaseUrl } from "@socion/ui";
import React, { useMemo, useState } from "react";

interface WhatsAppBulkCampaignStudioProps {
  accessToken: string | null;
  activeOrgId: string | null;
  selectedBusinessId?: string;
  phones: WhatsAppPhoneNumber[];
  templates: WhatsAppTemplate[];
  campaigns: WhatsAppCampaign[];
  onRefresh: () => Promise<void>;
  onFeedback: (msg: string | null) => void;
  onError: (msg: string | null) => void;
}

function renderTemplatePreview(body: string, vars: Record<string, string>): string {
  return body.replace(/\{\{(\w+)\}\}/g, (_, key: string) => vars[key] ?? `{{${key}}}`);
}

export function WhatsAppBulkCampaignStudio({
  accessToken,
  activeOrgId,
  selectedBusinessId,
  phones,
  templates,
  campaigns,
  onRefresh,
  onFeedback,
  onError,
}: WhatsAppBulkCampaignStudioProps): React.ReactElement {
  const approvedTemplates = useMemo(
    () => templates.filter((t) => t.status === "APPROVED"),
    [templates]
  );

  const [campaignName, setCampaignName] = useState("Personalized Broadcast Campaign");
  const [primaryPhoneId, setPrimaryPhoneId] = useState("");
  const [rotationPhoneIds, setRotationPhoneIds] = useState<string[]>([]);
  const [templateId, setTemplateId] = useState("");

  // Import state
  const [importFormat, setImportFormat] = useState<"PASTE" | "CSV" | "XLSX">("PASTE");
  const [pasteText, setPasteText] = useState("phone,name,order_id\n+15550104422,Elena,ORD-2026");
  const [parsedResult, setParsedResult] =
    useState<WhatsAppCampaignParseRecipientsResponse | null>(null);
  const [parsedRows, setParsedRows] = useState<WhatsAppCampaignRecipientInput[]>([]);

  // Scheduling & Compliant Pacing Guard
  const [scheduledFor, setScheduledFor] = useState("");
  const [timezoneName, setTimezoneName] = useState("UTC");
  const [minDelaySeconds, setMinDelaySeconds] = useState(2);
  const [maxDelaySeconds, setMaxDelaySeconds] = useState(8);
  const [batchSize, setBatchSize] = useState(50);
  const [batchBreakSeconds, setBatchBreakSeconds] = useState(60);
  const [dailySendCap, setDailySendCap] = useState<string>("250");
  const [warmupEnabled, setWarmupEnabled] = useState(true);
  const [autoPauseQuality, setAutoPauseQuality] = useState(true);
  const [dispatchNow, setDispatchNow] = useState(false);

  // Drill-down funnel & recipients
  const [activeFunnel, setActiveFunnel] = useState<WhatsAppCampaignFunnel | null>(null);
  const [activeRecipients, setActiveRecipients] = useState<WhatsAppCampaignRecipient[]>([]);
  const [activeCampaignId, setActiveCampaignId] = useState<string | null>(null);
  const [isBusy, setIsBusy] = useState(false);

  const effectiveTemplate =
    approvedTemplates.find((t) => t.id === templateId) ?? approvedTemplates[0];
  const effectivePhoneId = primaryPhoneId || phones[0]?.id || "";
  const previewVars = parsedRows[0]?.variables ?? { "1": "Elena", "2": "ORD-2026", name: "Elena" };

  const handleToggleRotation = (phoneId: string): void => {
    setRotationPhoneIds((prev) =>
      prev.includes(phoneId) ? prev.filter((id) => id !== phoneId) : [...prev, phoneId]
    );
  };

  const handleParsePasteOrCsv = async (
    fmt: "PASTE" | "CSV" | "XLSX",
    payload: { content_text?: string; content_base64?: string }
  ): Promise<void> => {
    setIsBusy(true);
    onError(null);
    onFeedback(null);
    try {
      const res = await apiRequest<WhatsAppCampaignParseRecipientsResponse>(
        "/api/v1/integrations/whatsapp/campaigns/parse-recipients",
        {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          body: { source_format: fmt, ...payload },
        }
      );
      setParsedResult(res.data);
      setParsedRows(res.data.rows);
      onFeedback(
        `Parsed ${res.data.valid_count} valid recipients (${res.data.duplicate_count} duplicates, ${res.data.invalid_count} invalid).`
      );
    } catch (err) {
      onError(err instanceof ApiClientError ? err.message : "Failed to parse recipients.");
    } finally {
      setIsBusy(false);
    }
  };

  const handleFileUpload = async (file: File | null): Promise<void> => {
    if (!file) return;
    const isXlsx = file.name.toLowerCase().endsWith(".xlsx");
    if (isXlsx) {
      const buf = await file.arrayBuffer();
      const bytes = new Uint8Array(buf);
      let binary = "";
      for (let i = 0; i < bytes.length; i += 1) {
        binary += String.fromCharCode(bytes[i] ?? 0);
      }
      setImportFormat("XLSX");
      await handleParsePasteOrCsv("XLSX", { content_base64: btoa(binary) });
    } else {
      const text = await file.text();
      setImportFormat("CSV");
      setPasteText(text);
      await handleParsePasteOrCsv("CSV", { content_text: text });
    }
  };

  const handleCreateCampaign = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    if (!effectivePhoneId || !effectiveTemplate) {
      onError("Select a registered WhatsApp phone number and an APPROVED template.");
      return;
    }
    if (parsedRows.length === 0) {
      onError("Parse at least one valid recipient from Paste, CSV, or XLSX first.");
      return;
    }
    setIsBusy(true);
    onError(null);
    onFeedback(null);
    try {
      const parsedCap = dailySendCap.trim() ? Number(dailySendCap) : null;
      await apiRequest<WhatsAppCampaign>("/api/v1/integrations/whatsapp/campaigns", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          whatsapp_phone_db_id: effectivePhoneId,
          template_db_id: effectiveTemplate.id,
          name: campaignName.trim(),
          recipient_rows: parsedRows,
          business_id: selectedBusinessId || null,
          scheduled_for: scheduledFor ? new Date(scheduledFor).toISOString() : null,
          timezone_name: timezoneName,
          min_delay_seconds: minDelaySeconds,
          max_delay_seconds: Math.max(maxDelaySeconds, minDelaySeconds),
          batch_size: batchSize,
          batch_break_seconds: batchBreakSeconds,
          daily_send_cap: parsedCap && Number.isFinite(parsedCap) ? parsedCap : null,
          warmup_enabled: warmupEnabled,
          auto_pause_on_quality_drop: autoPauseQuality,
          rotation_phone_ids: rotationPhoneIds,
          dispatch_immediately: dispatchNow,
        },
      });
      onFeedback(`Created campaign "${campaignName}" with ${parsedRows.length} recipients.`);
      await onRefresh();
    } catch (err) {
      onError(err instanceof ApiClientError ? err.message : "Failed to create campaign.");
    } finally {
      setIsBusy(false);
    }
  };

  const handleCampaignAction = async (
    campId: string,
    action: "pause" | "resume" | "cancel" | "dispatch"
  ): Promise<void> => {
    setIsBusy(true);
    onError(null);
    try {
      await apiRequest<WhatsAppCampaign>(
        `/api/v1/integrations/whatsapp/campaigns/${campId}/${action}`,
        {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          body: action === "pause" ? { reason: "Manual operator pause" } : undefined,
        }
      );
      onFeedback(`Campaign action '${action}' completed.`);
      await onRefresh();
      if (activeCampaignId === campId) {
        await handleLoadFunnel(campId);
      }
    } catch (err) {
      onError(err instanceof ApiClientError ? err.message : `Failed to ${action} campaign.`);
    } finally {
      setIsBusy(false);
    }
  };

  const handleLoadFunnel = async (campId: string): Promise<void> => {
    setActiveCampaignId(campId);
    onError(null);
    try {
      const [funnelRes, recRes] = await Promise.all([
        apiRequest<WhatsAppCampaignFunnel>(
          `/api/v1/integrations/whatsapp/campaigns/${campId}/funnel`,
          { accessToken, organizationId: activeOrgId }
        ),
        apiRequest<WhatsAppCampaignRecipient[]>(
          `/api/v1/integrations/whatsapp/campaigns/${campId}/recipients`,
          { accessToken, organizationId: activeOrgId }
        ),
      ]);
      setActiveFunnel(funnelRes.data);
      setActiveRecipients(recRes.data);
    } catch (err) {
      onError(err instanceof ApiClientError ? err.message : "Failed to load funnel metrics.");
    }
  };

  const handleExportCsv = async (campId: string): Promise<void> => {
    try {
      const resp = await fetch(
        `${resolveApiBaseUrl()}/api/v1/integrations/whatsapp/campaigns/${campId}/recipients/export`,
        {
          credentials: "include",
          headers: {
            ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
            ...(activeOrgId ? { "X-Organization-Id": activeOrgId } : {}),
          },
        }
      );
      if (!resp.ok) throw new Error("Export failed");
      const blob = await resp.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `whatsapp_campaign_${campId}.csv`;
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      onError("Failed to export campaign CSV.");
    }
  };

  return (
    <PulseCard
      eyebrow="Phase 1 Bulk Broadcaster"
      title="Bulk Sender Studio (CSV / XLSX / Paste, Pacing & Funnel)"
      hint={{
        what: "Creates consent-gated bulk WhatsApp template campaigns with per-recipient personalization, sender rotation, scheduling, and compliant Cloud API reputation pacing.",
        when: "Use before launching scheduled or immediate broadcasts to opted-in recipients.",
        why: "Prevents spam blocks, respects Meta tier limits, auto-pauses on RED quality ratings, and tracks exact delivery/read/reply funnels.",
      }}
    >
      <form onSubmit={(e) => void handleCreateCampaign(e)} className="space-y-4">
        <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
          <label className="space-y-1 text-xs">
            <span className="font-bold">Campaign Name</span>
            <input
              type="text"
              data-testid="wa-bulk-campaign-name"
              value={campaignName}
              onChange={(e) => setCampaignName(e.target.value)}
              className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs dark:border-white/20 dark:bg-[#1E293B]"
            />
          </label>
          <label className="space-y-1 text-xs">
            <span className="font-bold">Primary Sender Number</span>
            <select
              value={primaryPhoneId}
              onChange={(e) => setPrimaryPhoneId(e.target.value)}
              className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs dark:border-white/20 dark:bg-[#1E293B]"
            >
              {phones.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.display_phone_number} ({p.quality_rating})
                </option>
              ))}
            </select>
          </label>
          <label className="space-y-1 text-xs">
            <span className="font-bold">Approved Template</span>
            <select
              value={templateId}
              onChange={(e) => setTemplateId(e.target.value)}
              className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs dark:border-white/20 dark:bg-[#1E293B]"
            >
              {approvedTemplates.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name} ({t.category})
                </option>
              ))}
            </select>
          </label>
        </div>

        {/* Recipient Importer */}
        <div className="rounded-[8px] border border-[var(--brand-ink)]/15 bg-[#F8FAFC] p-3 dark:border-white/15 dark:bg-[#0F172A]">
          <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs font-bold">1. Import &amp; Map Recipients</span>
            <div className="flex flex-wrap items-center gap-2">
              {(["PASTE", "CSV", "XLSX"] as const).map((fmt) => (
                <button
                  key={fmt}
                  type="button"
                  onClick={() => setImportFormat(fmt)}
                  className={`rounded px-2 py-1 text-[11px] font-bold ${
                    importFormat === fmt
                      ? "bg-[var(--brand-primary)] text-white"
                      : "bg-white text-[var(--brand-ink)] dark:bg-[#1E293B] dark:text-white"
                  }`}
                >
                  {fmt}
                </button>
              ))}
              <label className="cursor-pointer rounded bg-[var(--brand-ink)] px-2.5 py-1 text-[11px] font-bold text-white hover:bg-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)]">
                Upload CSV / XLSX
                <input
                  type="file"
                  accept=".csv,.xlsx,text/csv"
                  className="hidden"
                  onChange={(e) => void handleFileUpload(e.target.files?.[0] ?? null)}
                />
              </label>
            </div>
          </div>

          <textarea
            rows={4}
            data-testid="wa-bulk-paste-input"
            value={pasteText}
            onChange={(e) => setPasteText(e.target.value)}
            placeholder="phone,name,order_id&#10;+15550104422,Elena,ORD-2026"
            className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 font-mono text-[11px] dark:border-white/20 dark:bg-[#1E293B]"
          />
          <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
            <button
              type="button"
              disabled={isBusy}
              data-testid="wa-bulk-parse-btn"
              onClick={() =>
                void handleParsePasteOrCsv(importFormat === "XLSX" ? "CSV" : importFormat, {
                  content_text: pasteText,
                })
              }
              className="rounded-[6px] bg-[var(--brand-ink)] px-3 py-1.5 text-xs font-bold text-white hover:bg-[var(--brand-primary)] disabled:opacity-50 dark:bg-white dark:text-[var(--brand-ink)]"
            >
              Parse &amp; Preview Columns
            </button>
            {parsedResult && (
              <span data-testid="wa-bulk-parse-summary" className="text-[11px] font-semibold">
                Valid: <strong>{parsedResult.valid_count}</strong> · Duplicates:{" "}
                {parsedResult.duplicate_count} · Invalid: {parsedResult.invalid_count} · Columns:{" "}
                {parsedResult.headers.join(", ")}
              </span>
            )}
          </div>

          {effectiveTemplate && (
            <div className="mt-3 rounded-[6px] border border-emerald-300/60 bg-emerald-50/70 p-2.5 text-xs dark:border-emerald-700/50 dark:bg-emerald-950/30">
              <p className="text-[10px] font-bold uppercase text-emerald-800 dark:text-emerald-300">
                Live Personalized Preview (Row 1)
              </p>
              <p className="mt-1 whitespace-pre-wrap text-[12px]">
                {renderTemplatePreview(effectiveTemplate.body_text, previewVars)}
              </p>
            </div>
          )}
        </div>

        {/* Pacing, Warm-Up, Scheduler & Rotation */}
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          <label className="space-y-1 text-[11px]">
            <span className="font-bold">Min Delay (s)</span>
            <input
              type="number"
              min={0}
              max={300}
              value={minDelaySeconds}
              onChange={(e) => setMinDelaySeconds(Number(e.target.value) || 0)}
              className="w-full rounded border border-[var(--brand-ink)]/20 bg-white px-2 py-1.5 text-xs dark:border-white/20 dark:bg-[#1E293B]"
            />
          </label>
          <label className="space-y-1 text-[11px]">
            <span className="font-bold">Max Delay (s)</span>
            <input
              type="number"
              min={0}
              max={600}
              value={maxDelaySeconds}
              onChange={(e) => setMaxDelaySeconds(Number(e.target.value) || 0)}
              className="w-full rounded border border-[var(--brand-ink)]/20 bg-white px-2 py-1.5 text-xs dark:border-white/20 dark:bg-[#1E293B]"
            />
          </label>
          <label className="space-y-1 text-[11px]">
            <span className="font-bold">Batch Size</span>
            <input
              type="number"
              min={1}
              max={500}
              value={batchSize}
              onChange={(e) => setBatchSize(Number(e.target.value) || 50)}
              className="w-full rounded border border-[var(--brand-ink)]/20 bg-white px-2 py-1.5 text-xs dark:border-white/20 dark:bg-[#1E293B]"
            />
          </label>
          <label className="space-y-1 text-[11px]">
            <span className="font-bold">Batch Break (s)</span>
            <input
              type="number"
              min={0}
              max={3600}
              value={batchBreakSeconds}
              onChange={(e) => setBatchBreakSeconds(Number(e.target.value) || 0)}
              className="w-full rounded border border-[var(--brand-ink)]/20 bg-white px-2 py-1.5 text-xs dark:border-white/20 dark:bg-[#1E293B]"
            />
          </label>
          <label className="space-y-1 text-[11px]">
            <span className="font-bold">Daily Cap</span>
            <input
              type="number"
              min={1}
              max={100000}
              value={dailySendCap}
              onChange={(e) => setDailySendCap(e.target.value)}
              className="w-full rounded border border-[var(--brand-ink)]/20 bg-white px-2 py-1.5 text-xs dark:border-white/20 dark:bg-[#1E293B]"
            />
          </label>
          <label className="space-y-1 text-[11px]">
            <span className="font-bold">Timezone</span>
            <input
              type="text"
              value={timezoneName}
              onChange={(e) => setTimezoneName(e.target.value)}
              className="w-full rounded border border-[var(--brand-ink)]/20 bg-white px-2 py-1.5 text-xs dark:border-white/20 dark:bg-[#1E293B]"
            />
          </label>
        </div>

        <div className="flex flex-wrap items-center gap-4 text-xs">
          <label className="flex items-center gap-1.5">
            <span className="font-bold">Schedule For:</span>
            <input
              type="datetime-local"
              value={scheduledFor}
              onChange={(e) => setScheduledFor(e.target.value)}
              className="rounded border border-[var(--brand-ink)]/20 bg-white px-2 py-1 text-xs dark:border-white/20 dark:bg-[#1E293B]"
            />
          </label>
          <label className="flex items-center gap-1.5">
            <input
              type="checkbox"
              checked={warmupEnabled}
              onChange={(e) => setWarmupEnabled(e.target.checked)}
            />
            Tier Warm-Up Ramp
          </label>
          <label className="flex items-center gap-1.5">
            <input
              type="checkbox"
              checked={autoPauseQuality}
              onChange={(e) => setAutoPauseQuality(e.target.checked)}
            />
            Auto-Pause on RED Quality
          </label>
          <label className="flex items-center gap-1.5">
            <input
              type="checkbox"
              checked={dispatchNow}
              onChange={(e) => setDispatchNow(e.target.checked)}
            />
            Dispatch Immediately
          </label>
        </div>

        {phones.length > 1 && (
          <div className="flex flex-wrap items-center gap-2 text-[11px]">
            <span className="font-bold">Sender Rotation Pool:</span>
            {phones.map((p) => (
              <label key={p.id} className="inline-flex items-center gap-1 rounded border px-2 py-1">
                <input
                  type="checkbox"
                  checked={rotationPhoneIds.includes(p.id)}
                  onChange={() => handleToggleRotation(p.id)}
                />
                {p.display_phone_number}
              </label>
            ))}
          </div>
        )}

        <button
          type="submit"
          disabled={isBusy}
          data-testid="wa-bulk-submit-btn"
          className="rounded-[6px] bg-[var(--brand-primary)] px-4 py-2 text-xs font-bold uppercase text-white hover:bg-[var(--brand-ink)] disabled:opacity-50"
        >
          {dispatchNow ? "Create & Dispatch Bulk Campaign" : "Save / Schedule Bulk Campaign"}
        </button>
      </form>

      {/* Campaign Controls & Funnel */}
      {campaigns.length > 0 && (
        <div className="mt-5 space-y-2 border-t border-[var(--brand-ink)]/10 pt-4 dark:border-white/10">
          <p className="text-xs font-bold uppercase opacity-75">Managed Bulk Campaigns</p>
          {campaigns.map((camp) => (
            <div
              key={camp.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-[6px] border border-[var(--brand-ink)]/10 px-3 py-2 text-xs dark:border-white/10"
            >
              <div>
                <p className="font-bold">{camp.name}</p>
                <p className="text-[11px] opacity-75">
                  {camp.sent_count}/{camp.total_recipients} sent · {camp.suppressed_131049_count}{" "}
                  131049-suppressed · {camp.opt_out_skipped_count} opt-out skipped
                  {camp.daily_send_cap ? ` · Cap ${camp.daily_send_cap}/day` : ""}
                  {camp.paused_reason ? ` · Paused: ${camp.paused_reason}` : ""}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-1.5">
                <StatusBadge status={camp.status} />
                {camp.status !== "COMPLETED" && camp.status !== "CANCELLED" && (
                  <>
                    {camp.status === "PAUSED" ? (
                      <button
                        type="button"
                        onClick={() => void handleCampaignAction(camp.id, "resume")}
                        className="rounded bg-emerald-600 px-2 py-1 text-[10px] font-bold text-white"
                      >
                        Resume
                      </button>
                    ) : (
                      <button
                        type="button"
                        onClick={() => void handleCampaignAction(camp.id, "pause")}
                        className="rounded bg-amber-600 px-2 py-1 text-[10px] font-bold text-white"
                      >
                        Pause
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => void handleCampaignAction(camp.id, "cancel")}
                      className="rounded bg-red-600 px-2 py-1 text-[10px] font-bold text-white"
                    >
                      Cancel
                    </button>
                  </>
                )}
                <button
                  type="button"
                  onClick={() => void handleLoadFunnel(camp.id)}
                  className="rounded border border-[var(--brand-ink)]/20 px-2 py-1 text-[10px] font-bold dark:border-white/20"
                >
                  Funnel
                </button>
                <button
                  type="button"
                  onClick={() => void handleExportCsv(camp.id)}
                  className="rounded border border-[var(--brand-ink)]/20 px-2 py-1 text-[10px] font-bold dark:border-white/20"
                >
                  CSV
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {activeFunnel && (
        <div
          data-testid="wa-campaign-funnel-panel"
          className="mt-4 rounded-[8px] border border-[var(--brand-primary)]/30 bg-[#F0FDFA]/50 p-3 dark:bg-[#0F172A]"
        >
          <p className="text-xs font-bold">
            Delivery Funnel — {activeFunnel.campaign_name} ({activeFunnel.status})
          </p>
          <div className="mt-2 grid grid-cols-2 gap-2 text-xs sm:grid-cols-4 lg:grid-cols-8">
            <div className="rounded bg-white p-2 dark:bg-[#1E293B]">
              <p className="text-[10px] opacity-70">Sent</p>
              <p className="font-extrabold">{activeFunnel.sent_count}</p>
            </div>
            <div className="rounded bg-white p-2 dark:bg-[#1E293B]">
              <p className="text-[10px] opacity-70">Delivered</p>
              <p className="font-extrabold">
                {activeFunnel.delivered_count} ({activeFunnel.delivery_rate_pct}%)
              </p>
            </div>
            <div className="rounded bg-white p-2 dark:bg-[#1E293B]">
              <p className="text-[10px] opacity-70">Read</p>
              <p className="font-extrabold">
                {activeFunnel.read_count} ({activeFunnel.read_rate_pct}%)
              </p>
            </div>
            <div className="rounded bg-white p-2 dark:bg-[#1E293B]">
              <p className="text-[10px] opacity-70">Replied</p>
              <p className="font-extrabold">
                {activeFunnel.replied_count} ({activeFunnel.reply_rate_pct}%)
              </p>
            </div>
            <div className="rounded bg-white p-2 dark:bg-[#1E293B]">
              <p className="text-[10px] opacity-70">Failed</p>
              <p className="font-extrabold text-red-600">{activeFunnel.failed_count}</p>
            </div>
            <div className="rounded bg-white p-2 dark:bg-[#1E293B]">
              <p className="text-[10px] opacity-70">131049 Cap</p>
              <p className="font-extrabold">{activeFunnel.suppressed_131049_count}</p>
            </div>
            <div className="rounded bg-white p-2 dark:bg-[#1E293B]">
              <p className="text-[10px] opacity-70">Opt-Out Skip</p>
              <p className="font-extrabold">{activeFunnel.opt_out_skipped_count}</p>
            </div>
            <div className="rounded bg-white p-2 dark:bg-[#1E293B]">
              <p className="text-[10px] opacity-70">Pending</p>
              <p className="font-extrabold">{activeFunnel.pending_count}</p>
            </div>
          </div>

          {activeRecipients.length > 0 && (
            <div className="mt-3 max-h-48 overflow-auto rounded border border-[var(--brand-ink)]/10 bg-white dark:border-white/10 dark:bg-[#1E293B]">
              <table className="w-full text-left text-[11px]">
                <thead className="bg-slate-100 text-[10px] uppercase dark:bg-slate-800">
                  <tr>
                    <th className="px-2 py-1.5">Phone</th>
                    <th className="px-2 py-1.5">Status</th>
                    <th className="px-2 py-1.5">Error</th>
                    <th className="px-2 py-1.5">Variables</th>
                  </tr>
                </thead>
                <tbody>
                  {activeRecipients.slice(0, 50).map((r) => (
                    <tr key={r.id} className="border-t border-[var(--brand-ink)]/10">
                      <td className="px-2 py-1 font-mono">{r.recipient_phone_e164}</td>
                      <td className="px-2 py-1">{r.status}</td>
                      <td className="px-2 py-1">{r.error_code ?? "—"}</td>
                      <td className="max-w-xs truncate px-2 py-1 font-mono">
                        {JSON.stringify(r.resolved_vars_json)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </PulseCard>
  );
}
