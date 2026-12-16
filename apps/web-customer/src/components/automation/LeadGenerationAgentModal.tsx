"use client";

import type { AutomationWorkflowDTO } from "@damco/ts-types";
import { ApiClientError, StatusBadge, apiRequest } from "@damco/ui";
import { useQuery } from "@tanstack/react-query";
import React, { useEffect, useState } from "react";
import { useCustomerSessionStore } from "@/store/session";
import { automationStyles as styles } from "./automationStyles";

interface BusinessOption {
  id: string;
  name: string;
  industry?: string | null;
}

interface LeadGenLeadItem {
  lead_id: string;
  company_id: string;
  company_name: string;
  contact_name: string;
  email: string | null;
  phone: string | null;
  website: string | null;
  address: string | null;
  subject: string | null;
  body: string | null;
  outreach_status: string;
  communication_log_id: string | null;
}

interface LeadGenRunResult {
  industry: string;
  location: string;
  email_tone: string;
  auto_send: boolean;
  source_mode: string;
  discovered_count: number;
  emails_extracted_count: number;
  crm_leads_upserted_count: number;
  drafted_count: number;
  sent_count: number;
  pending_approval_count: number;
  leads: LeadGenLeadItem[];
}

interface ApifyStatus {
  apify_configured: boolean;
  source: string;
  sandbox_mode: boolean;
  updated_at: string | null;
}

export function LeadGenerationAgentModal({
  open,
  onClose,
  onWorkflowCreated,
}: {
  open: boolean;
  onClose: () => void;
  onWorkflowCreated?: (workflow: AutomationWorkflowDTO) => void;
}): React.ReactElement | null {
  const { accessToken, activeOrgId, user } = useCustomerSessionStore();

  const [businessId, setBusinessId] = useState("");
  const [industry, setIndustry] = useState("Digital Marketing Agencies");
  const [location, setLocation] = useState("Austin, TX");
  const [maxLeads, setMaxLeads] = useState(5);
  const [emailTone, setEmailTone] = useState<"professional" | "friendly" | "simple" | "direct">(
    "professional",
  );
  const [valueProposition, setValueProposition] = useState("");
  const [autoSend, setAutoSend] = useState(false);

  const [apifyTokenInput, setApifyTokenInput] = useState("");
  const [apifyMessage, setApifyMessage] = useState<string | null>(null);
  const [savingApify, setSavingApify] = useState(false);

  const [submitting, setSubmitting] = useState(false);
  const [savingPreset, setSavingPreset] = useState(false);
  const [approving, setApproving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<LeadGenRunResult | null>(null);

  const businessesQuery = useQuery({
    queryKey: ["lead-gen-businesses", activeOrgId, user?.id],
    enabled: Boolean(open && accessToken && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<{ items?: BusinessOption[] } | BusinessOption[]>("/api/v1/businesses", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const apifyStatusQuery = useQuery({
    queryKey: ["lead-gen-apify-status", activeOrgId, user?.id],
    enabled: Boolean(open && accessToken && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<ApifyStatus>("/api/v1/automations/lead-gen/apify-status", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const businesses: BusinessOption[] = Array.isArray(businessesQuery.data)
    ? businessesQuery.data
    : (businessesQuery.data?.items ?? []);

  useEffect(() => {
    const first = businesses[0];
    if (!businessId && first) {
      setBusinessId(first.id);
    }
  }, [businessId, businesses]);

  if (!open) return null;

  async function handleRunNow(e: React.FormEvent) {
    e.preventDefault();
    if (!businessId) {
      setError("Please select a business first.");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const res = await apiRequest<LeadGenRunResult>("/api/v1/automations/lead-gen/run", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: JSON.stringify({
          business_id: businessId,
          industry: industry.trim(),
          location: location.trim(),
          max_leads: Number(maxLeads) || 5,
          email_tone: emailTone,
          value_proposition: valueProposition.trim() || null,
          auto_send: autoSend,
        }),
      });
      setResult(res.data);
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Failed to run Lead Generation Agent.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  async function handleSavePreset() {
    if (!businessId) {
      setError("Please select a business first.");
      return;
    }
    setSavingPreset(true);
    setError(null);
    try {
      const res = await apiRequest<AutomationWorkflowDTO>(
        "/api/v1/automations/presets/lead-generation-agent",
        {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          headers: { "Idempotency-Key": crypto.randomUUID() },
          body: JSON.stringify({
            business_id: businessId,
            name: `Lead Gen: ${industry.trim()} (${location.trim()})`,
            industry: industry.trim(),
            location: location.trim(),
            max_leads: Number(maxLeads) || 5,
            email_tone: emailTone,
            value_proposition: valueProposition.trim() || null,
            auto_send: autoSend,
            cadence: "once",
            activate_immediately: true,
          }),
        },
      );
      onWorkflowCreated?.(res.data);
      onClose();
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Failed to save Lead Generation Agent workflow.",
      );
    } finally {
      setSavingPreset(false);
    }
  }

  async function handleApproveAndSendAll() {
    if (!result) return;
    const pendingIds = result.leads
      .filter((l) => l.outreach_status === "PENDING_APPROVAL" && l.communication_log_id)
      .map((l) => l.communication_log_id as string);
    if (pendingIds.length === 0) return;

    setApproving(true);
    setError(null);
    try {
      const res = await apiRequest<{ sent_count: number; failed_count: number }>(
        "/api/v1/automations/lead-gen/approve-send",
        {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          body: JSON.stringify({ communication_log_ids: pendingIds }),
        },
      );
      setResult((prev) =>
        prev
          ? {
              ...prev,
              sent_count: prev.sent_count + res.data.sent_count,
              pending_approval_count: Math.max(
                0,
                prev.pending_approval_count - res.data.sent_count,
              ),
              leads: prev.leads.map((l) =>
                pendingIds.includes(l.communication_log_id ?? "")
                  ? { ...l, outreach_status: "SENT" }
                  : l,
              ),
            }
          : prev,
      );
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Failed to approve and send outreach.",
      );
    } finally {
      setApproving(false);
    }
  }

  async function handleSaveApifyToken() {
    if (!apifyTokenInput.trim()) return;
    setSavingApify(true);
    setApifyMessage(null);
    try {
      await apiRequest("/api/v1/automations/lead-gen/apify-token", {
        method: "PUT",
        accessToken,
        organizationId: activeOrgId,
        body: JSON.stringify({ apify_api_token: apifyTokenInput.trim() }),
      });
      setApifyTokenInput("");
      setApifyMessage("Apify BYOK token encrypted and saved.");
      void apifyStatusQuery.refetch();
    } catch (err) {
      setApifyMessage(
        err instanceof ApiClientError ? err.message : "Could not save Apify token.",
      );
    } finally {
      setSavingApify(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="lead-gen-modal-title"
      data-testid="lead-generation-agent-modal"
    >
      <div className="max-h-[90vh] w-full max-w-3xl overflow-y-auto rounded-[12px] border border-[#E5DDD5] bg-white p-6 shadow-xl dark:border-[#3A322C] dark:bg-[#181410]">
        <div className="flex items-start justify-between gap-4 border-b border-[#E5DDD5] pb-4 dark:border-[#3A322C]">
          <div>
            <p className="text-[11px] font-bold tracking-widest text-[#E32200] uppercase">
              N8N #7423 PARITY WORKFLOW
            </p>
            <h2 id="lead-gen-modal-title" className="text-lg font-semibold">
              Lead Generation Agent
            </h2>
            <p className="mt-1 text-xs opacity-75">
              Discover businesses, extract contact emails via Gemini, upsert into CRM, and draft or
              send personalized cold outreach.
            </p>
          </div>
          <button type="button" className={styles.button} onClick={onClose}>
            Close
          </button>
        </div>

        <form onSubmit={(e) => void handleRunNow(e)} className="mt-4 space-y-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="block text-xs font-semibold">
              Business Profile
              <select
                value={businessId}
                onChange={(e) => setBusinessId(e.target.value)}
                className={`${styles.input} mt-1 w-full`}
                required
              >
                {businesses.length === 0 && <option value="">Loading businesses...</option>}
                {businesses.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name}
                  </option>
                ))}
              </select>
            </label>

            <label className="block text-xs font-semibold">
              Business Type / Industry
              <input
                type="text"
                value={industry}
                onChange={(e) => setIndustry(e.target.value)}
                placeholder="e.g. Dental Clinics, SaaS Agencies"
                className={`${styles.input} mt-1 w-full`}
                required
              />
            </label>

            <label className="block text-xs font-semibold">
              Target Location
              <input
                type="text"
                value={location}
                onChange={(e) => setLocation(e.target.value)}
                placeholder="e.g. Austin, TX"
                className={`${styles.input} mt-1 w-full`}
                required
              />
            </label>

            <div className="grid grid-cols-2 gap-2">
              <label className="block text-xs font-semibold">
                Number of Leads (1-50)
                <input
                  type="number"
                  min={1}
                  max={50}
                  value={maxLeads}
                  onChange={(e) => setMaxLeads(Number(e.target.value))}
                  className={`${styles.input} mt-1 w-full`}
                />
              </label>

              <label className="block text-xs font-semibold">
                Email Tone
                <select
                  value={emailTone}
                  onChange={(e) =>
                    setEmailTone(
                      e.target.value as "professional" | "friendly" | "simple" | "direct",
                    )
                  }
                  className={`${styles.input} mt-1 w-full`}
                >
                  <option value="professional">Professional</option>
                  <option value="friendly">Friendly</option>
                  <option value="simple">Simple</option>
                  <option value="direct">Direct</option>
                </select>
              </label>
            </div>
          </div>

          <label className="block text-xs font-semibold">
            Value Proposition / Pitch (optional — defaults to Brand Profile)
            <textarea
              rows={2}
              value={valueProposition}
              onChange={(e) => setValueProposition(e.target.value)}
              placeholder="How your product or agency helps these businesses..."
              className={`${styles.input} mt-1 w-full`}
            />
          </label>

          <label className="flex items-center gap-2 text-xs font-semibold">
            <input
              type="checkbox"
              checked={autoSend}
              onChange={(e) => setAutoSend(e.target.checked)}
            />
            Auto-send outreach emails immediately (uncheck to review &amp; approve drafts first)
          </label>

          <details className="rounded-[8px] border border-[#E5DDD5] p-3 text-xs dark:border-[#3A322C]">
            <summary className="cursor-pointer font-semibold">
              Apify Scraper Connector (
              {apifyStatusQuery.data?.apify_configured
                ? `Configured via ${apifyStatusQuery.data.source}`
                : "Sandbox Mock Mode"}
              )
            </summary>
            <div className="mt-2 flex flex-wrap items-center gap-2">
              <input
                type="password"
                value={apifyTokenInput}
                onChange={(e) => setApifyTokenInput(e.target.value)}
                placeholder="Paste BYOK Apify API token (encrypted with AES-256-GCM)"
                className={`${styles.input} min-w-[240px] flex-1`}
              />
              <button
                type="button"
                className={styles.button}
                disabled={savingApify || !apifyTokenInput.trim()}
                onClick={() => void handleSaveApifyToken()}
              >
                {savingApify ? "Saving..." : "Save Apify Token"}
              </button>
            </div>
            {apifyMessage && <p className="mt-1 opacity-80">{apifyMessage}</p>}
          </details>

          {error && (
            <p role="alert" className="text-xs font-semibold text-red-600">
              {error}
            </p>
          )}

          <div className="flex flex-wrap items-center justify-end gap-2 pt-2">
            <button
              type="button"
              className={styles.button}
              disabled={savingPreset || submitting}
              onClick={() => void handleSavePreset()}
            >
              {savingPreset ? "Saving workflow..." : "Save as Reusable Workflow"}
            </button>
            <button
              type="submit"
              className={styles.primary}
              disabled={submitting || savingPreset}
              data-testid="run-lead-gen-agent-btn"
            >
              {submitting ? "Running Lead Gen Agent..." : "Run Lead Gen Agent Now"}
            </button>
          </div>
        </form>

        {result && (
          <div className="mt-6 space-y-3 border-t border-[#E5DDD5] pt-4 dark:border-[#3A322C]">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2 text-xs">
                <StatusBadge status={result.source_mode} />
                <span>Discovered: {result.discovered_count}</span>
                <span>Emails: {result.emails_extracted_count}</span>
                <span>CRM Upserted: {result.crm_leads_upserted_count}</span>
                <span>Drafted: {result.drafted_count}</span>
                <span>Sent: {result.sent_count}</span>
              </div>
              {result.pending_approval_count > 0 && (
                <button
                  type="button"
                  className={styles.primary}
                  disabled={approving}
                  onClick={() => void handleApproveAndSendAll()}
                  data-testid="approve-send-lead-gen-btn"
                >
                  {approving
                    ? "Sending..."
                    : `Approve & Send (${result.pending_approval_count})`}
                </button>
              )}
            </div>

            <div className="max-h-64 overflow-y-auto rounded-[8px] border border-[#E5DDD5] dark:border-[#3A322C]">
              <table className="w-full text-left text-xs">
                <thead className="bg-[#FAF8F5] dark:bg-[#26201A]">
                  <tr>
                    <th className="p-2">Company</th>
                    <th className="p-2">Email</th>
                    <th className="p-2">Draft Subject</th>
                    <th className="p-2">Outreach Status</th>
                  </tr>
                </thead>
                <tbody>
                  {result.leads.map((lead) => (
                    <tr
                      key={lead.lead_id}
                      className="border-t border-[#E5DDD5] dark:border-[#3A322C]"
                    >
                      <td className="p-2 font-medium">{lead.company_name}</td>
                      <td className="p-2">{lead.email ?? "Not found"}</td>
                      <td className="p-2">{lead.subject ?? "—"}</td>
                      <td className="p-2">
                        <StatusBadge status={lead.outreach_status} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
