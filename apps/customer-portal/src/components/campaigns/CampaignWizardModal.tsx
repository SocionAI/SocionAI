"use client";

import type {
  CampaignDetail,
  CampaignObjective,
  CampaignObjectiveDescriptor,
  CampaignPriority,
  ChannelCapabilityDescriptor,
} from "@socion/ts-types";
import {
  ApiClientError,
  apiRequest,
  FormErrorBanner,
  FormField,
  FormSubmitButton,
  useUnsavedChangesWarning,
} from "@socion/ui";
import React, { useEffect, useState } from "react";
import { useCustomerSessionStore } from "@/store/session";

interface BusinessOption {
  id: string;
  name: string;
}

interface IntegrationConnOption {
  id: string;
  provider_id?: string;
  provider_key?: string;
  display_label?: string;
  display_name?: string;
  status: string;
}

interface IntegrationProviderOption {
  id: string;
  provider_key: string;
  display_name?: string;
}

export interface CampaignWizardModalProps {
  open: boolean;
  accessToken: string | null;
  organizationId: string;
  objectives: CampaignObjectiveDescriptor[];
  channelCapabilities: ChannelCapabilityDescriptor[];
  onClose: () => void;
  onCreated: (campaign: CampaignDetail) => void;
}

const WIZARD_STEPS = [
  "1. Objective & Business",
  "2. Channels",
  "3. Budget",
  "4. Timeline & Governance",
  "5. KPIs & Tags",
  "6. Review & Save Draft",
] as const;

export function CampaignWizardModal({
  open,
  accessToken,
  organizationId,
  objectives,
  channelCapabilities,
  onClose,
  onCreated,
}: CampaignWizardModalProps): React.ReactElement | null {
  const user = useCustomerSessionStore((state) => state.user);
  const [step, setStep] = useState(1);
  const [businesses, setBusinesses] = useState<BusinessOption[]>([]);
  const [connections, setConnections] = useState<IntegrationConnOption[]>([]);
  const [providerKeyById, setProviderKeyById] = useState<Record<string, string>>({});

  const [businessId, setBusinessId] = useState("");
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [objective, setObjective] = useState<CampaignObjective>("LEAD_GENERATION");
  const [priority, setPriority] = useState<CampaignPriority>("MEDIUM");
  const [selectedProviders, setSelectedProviders] = useState<string[]>(["linkedin"]);
  const [plannedBudgetDollars, setPlannedBudgetDollars] = useState("1500");
  const [currency, setCurrency] = useState("USD");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [approvalRequired, setApprovalRequired] = useState(true);
  const [targetLeads, setTargetLeads] = useState("50");
  const [tagsRaw, setTagsRaw] = useState("omnichannel, q4");

  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const isDirty = open && (name.trim().length > 0 || description.trim().length > 0);
  useUnsavedChangesWarning(isDirty);

  useEffect(() => {
    if (!open || (!user && !accessToken) || !organizationId) return;
    let active = true;
    void (async () => {
      try {
        const bizRes = await apiRequest<BusinessOption[]>("/api/v1/businesses", {
          accessToken,
          organizationId,
        });
        if (!active) return;
        const bizList = Array.isArray(bizRes.data) ? bizRes.data : [];
        setBusinesses(bizList);
        const firstBiz = bizList[0];
        if (firstBiz) {
          setBusinessId((prev) => prev || firstBiz.id);
        }
      } catch {
        // Non-blocking preload failure surfaced when submitting
      }
    })();
    void (async () => {
      try {
        const [connRes, provRes] = await Promise.all([
          apiRequest<IntegrationConnOption[]>("/api/v1/integrations/connections", {
            accessToken,
            organizationId,
          }).catch(() => ({ data: [] as IntegrationConnOption[] })),
          apiRequest<IntegrationProviderOption[]>("/api/v1/integrations/providers?active_only=false", {
            accessToken,
            organizationId,
          }).catch(() => ({ data: [] as IntegrationProviderOption[] })),
        ]);
        if (!active) return;
        setConnections(Array.isArray(connRes.data) ? connRes.data : []);
        const keyMap: Record<string, string> = {};
        if (Array.isArray(provRes.data)) {
          for (const prov of provRes.data) {
            if (prov.id && prov.provider_key) {
              keyMap[prov.id] = prov.provider_key.toLowerCase();
            }
          }
        }
        setProviderKeyById(keyMap);
      } catch {
        // Non-blocking preload failure surfaced when submitting
      }
    })();
    return () => {
      active = false;
    };
  }, [open, accessToken, user, organizationId]);

  if (!open) return null;

  const toggleProvider = (providerKey: string): void => {
    setSelectedProviders((prev) =>
      prev.includes(providerKey)
        ? prev.filter((p) => p !== providerKey)
        : [...prev, providerKey]
    );
  };

  const handleSubmit = async (): Promise<void> => {
    setErrorMsg(null);
    let resolvedBusinessId = businessId || businesses[0]?.id || "";
    if (!resolvedBusinessId && (user || accessToken) && organizationId) {
      try {
        const bizRes = await apiRequest<BusinessOption[]>("/api/v1/businesses", {
          accessToken,
          organizationId,
        });
        const freshList = Array.isArray(bizRes.data) ? bizRes.data : [];
        const freshFirst = freshList[0];
        if (freshFirst) {
          setBusinesses(freshList);
          resolvedBusinessId = freshFirst.id;
          setBusinessId(resolvedBusinessId);
        }
      } catch {
        // Fall through to explicit business validation below
      }
    }
    if (!resolvedBusinessId) {
      setErrorMsg("Select a Business workspace before saving.");
      setStep(1);
      return;
    }
    if (name.trim().length < 2) {
      setErrorMsg("Campaign name must be at least 2 characters.");
      setStep(1);
      return;
    }
    setSubmitting(true);
    try {
      const budgetCents = Math.max(0, Math.round((Number.parseFloat(plannedBudgetDollars) || 0) * 100));
      const startIso = startDate ? new Date(`${startDate}T09:00:00Z`).toISOString() : null;
      const endIso = endDate ? new Date(`${endDate}T18:00:00Z`).toISOString() : null;

      const channelsPayload = selectedProviders.map((pk) => {
        const matchingConn = connections.find((c) => {
          const resolvedKey = (
            c.provider_key ??
            (c.provider_id ? providerKeyById[c.provider_id] : undefined) ??
            ""
          ).toLowerCase();
          return resolvedKey === pk.toLowerCase();
        });
        const channelType =
          pk === "google_ads"
            ? "PAID_ADS"
            : pk === "whatsapp_business"
              ? "MESSAGING"
              : pk === "google_analytics"
                ? "ANALYTICS"
                : pk === "google_business_profile"
                  ? "LOCAL_GBP"
                  : "SOCIAL_ORGANIC";
        const publishingMode =
          pk === "google_ads"
            ? "PAID_SEARCH"
            : pk === "whatsapp_business"
              ? "WHATSAPP_TEMPLATE"
              : pk === "google_analytics"
                ? "GA4_ATTRIBUTION"
                : "ORGANIC_POST";

        return {
          provider_key: pk,
          channel_type: channelType,
          publishing_mode: publishingMode,
          integration_connection_id: matchingConn?.id ?? null,
          external_account_name:
            matchingConn?.display_label ?? matchingConn?.display_name ?? pk,
        };
      });

      const idemp =
        typeof crypto !== "undefined" && typeof crypto.randomUUID === "function"
          ? crypto.randomUUID()
          : `camp-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;

      const res = await apiRequest<CampaignDetail>("/api/v1/campaigns", {
        method: "POST",
        accessToken,
        organizationId,
        headers: { "Idempotency-Key": idemp },
        body: {
          business_id: resolvedBusinessId,
          name: name.trim(),
          description: description.trim() || null,
          objective,
          priority,
          start_at: startIso,
          end_at: endIso,
          timezone: "UTC",
          approval_required: approvalRequired,
          planned_budget_cents: budgetCents,
          currency,
          wizard_step: 6,
          target_kpi_json: {
            target_leads: Number.parseInt(targetLeads || "0", 10) || 0,
          },
          tags_json: tagsRaw
            .split(",")
            .map((t) => t.trim())
            .filter(Boolean),
          channels: channelsPayload,
        },
      });
      onCreated(res.data);
      setStep(1);
      setName("");
      setDescription("");
      onClose();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to save campaign draft.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Campaign Creation Wizard"
      data-testid="campaign-wizard-modal"
      className="fixed inset-0 z-50 flex items-center justify-center bg-[var(--brand-ink)]/70 p-4 backdrop-blur-xs"
    >
      <div className="max-h-[90vh] w-full max-w-3xl overflow-y-auto rounded-[12px] border-2 border-[var(--brand-primary)] bg-white p-6 text-[var(--brand-ink)] shadow-2xl dark:bg-[#090D16] dark:text-white">
        <div className="mb-4 flex items-center justify-between border-b border-[var(--brand-ink)]/10 pb-3 dark:border-white/10">
          <div>
            <p className="text-[11px] font-bold uppercase tracking-wider text-[var(--brand-primary)]">
              6-Step Omnichannel Campaign Wizard
            </p>
            <h2 className="text-lg font-bold">Launch New Marketing Campaign (Draft)</h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            data-testid="wizard-close-btn"
            className="rounded-[6px] border border-[var(--brand-ink)]/20 px-3 py-1.5 text-xs font-bold hover:bg-[#F0FDFA] dark:border-white/20 dark:hover:bg-white/10"
          >
            Close
          </button>
        </div>

        <div className="mb-5 grid grid-cols-2 gap-1.5 sm:grid-cols-6">
          {WIZARD_STEPS.map((label, idx) => {
            const num = idx + 1;
            const active = step === num;
            return (
              <button
                key={label}
                type="button"
                onClick={() => setStep(num)}
                data-testid={`wizard-step-tab-${num}`}
                className={`rounded-[6px] px-2 py-1.5 text-left text-[11px] font-bold transition ${
                  active
                    ? "bg-[var(--brand-primary)] text-white"
                    : step > num
                      ? "bg-[#F0FDFA] text-[var(--brand-ink)] dark:bg-[#2A221A] dark:text-[#F59E0B]"
                      : "bg-[var(--brand-ink)]/5 text-[var(--brand-ink)]/60 dark:bg-white/5 dark:text-white/60"
                }`}
              >
                {label}
              </button>
            );
          })}
        </div>

        <FormErrorBanner message={errorMsg} />

        {step === 1 && (
          <div className="mt-4 space-y-4">
            <FormField id="wiz-biz" label="Business Workspace" required>
              <select
                id="wiz-biz"
                data-testid="wizard-business-select"
                value={businessId}
                onChange={(e) => setBusinessId(e.target.value)}
                className="min-h-[40px] rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm dark:border-white/25 dark:bg-[var(--brand-ink)]"
              >
                {businesses.length === 0 ? (
                  <option value="">No active businesses found — create one in Businesses tab</option>
                ) : (
                  businesses.map((b) => (
                    <option key={b.id} value={b.id}>
                      {b.name}
                    </option>
                  ))
                )}
              </select>
            </FormField>

            <FormField id="wiz-name" label="Campaign Name" required>
              <input
                id="wiz-name"
                data-testid="wizard-campaign-name"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g., Q4 Enterprise Cloud Launch"
                className="min-h-[40px] rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm dark:border-white/25 dark:bg-[var(--brand-ink)]"
              />
            </FormField>

            <div className="grid gap-4 sm:grid-cols-2">
              <FormField id="wiz-obj" label="Campaign Objective" required>
                <select
                  id="wiz-obj"
                  data-testid="wizard-objective-select"
                  value={objective}
                  onChange={(e) => setObjective(e.target.value as CampaignObjective)}
                  className="min-h-[40px] rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm dark:border-white/25 dark:bg-[var(--brand-ink)]"
                >
                  {objectives.map((o) => (
                    <option key={o.code} value={o.code}>
                      {o.label}
                    </option>
                  ))}
                </select>
              </FormField>

              <FormField id="wiz-prio" label="Priority">
                <select
                  id="wiz-prio"
                  data-testid="wizard-priority-select"
                  value={priority}
                  onChange={(e) => setPriority(e.target.value as CampaignPriority)}
                  className="min-h-[40px] rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm dark:border-white/25 dark:bg-[var(--brand-ink)]"
                >
                  <option value="LOW">LOW</option>
                  <option value="MEDIUM">MEDIUM</option>
                  <option value="HIGH">HIGH</option>
                  <option value="URGENT">URGENT</option>
                </select>
              </FormField>
            </div>

            <FormField id="wiz-desc" label="Brief & Messaging Notes">
              <textarea
                id="wiz-desc"
                rows={3}
                data-testid="wizard-description"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Target audience value proposition and creative direction..."
                className="rounded-[6px] border border-[var(--brand-ink)]/25 bg-white p-3 text-sm dark:border-white/25 dark:bg-[var(--brand-ink)]"
              />
            </FormField>
          </div>
        )}

        {step === 2 && (
          <div className="mt-4 space-y-3">
            <p className="text-xs font-semibold text-[var(--brand-ink)]/75 dark:text-white/75">
              Select channels to orchestrate. Honest capability restrictions from platform APIs are displayed automatically.
            </p>
            <div className="grid gap-2.5 sm:grid-cols-2">
              {channelCapabilities.map((ch) => {
                const checked = selectedProviders.includes(ch.provider_key);
                return (
                  <label
                    key={ch.provider_key}
                    data-testid={`wizard-channel-${ch.provider_key}`}
                    className={`flex cursor-pointer flex-col gap-1 rounded-[8px] border p-3 transition ${
                      checked
                        ? "border-[var(--brand-primary)] bg-[#F0FDFA]/60 dark:bg-[#2A2018]"
                        : "border-[var(--brand-ink)]/15 dark:border-white/15"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-sm font-bold">{ch.label}</span>
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() => toggleProvider(ch.provider_key)}
                      />
                    </div>
                    <span className="text-[11px] font-semibold text-[#134E4A] dark:text-[#F59E0B]">
                      {ch.supported_modes.join(" · ")}
                    </span>
                    <span className="text-[11px] opacity-75">{ch.notes}</span>
                  </label>
                );
              })}
            </div>
          </div>
        )}

        {step === 3 && (
          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            <FormField id="wiz-budget" label="Planned Budget Amount" helperText="Stored atomically in integer cents">
              <input
                id="wiz-budget"
                type="number"
                min="0"
                step="0.01"
                data-testid="wizard-budget-input"
                value={plannedBudgetDollars}
                onChange={(e) => setPlannedBudgetDollars(e.target.value)}
                className="min-h-[40px] rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm dark:border-white/25 dark:bg-[var(--brand-ink)]"
              />
            </FormField>
            <FormField id="wiz-currency" label="Budget Currency">
              <select
                id="wiz-currency"
                value={currency}
                onChange={(e) => setCurrency(e.target.value)}
                className="min-h-[40px] rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm dark:border-white/25 dark:bg-[var(--brand-ink)]"
              >
                <option value="USD">USD</option>
                <option value="EUR">EUR</option>
                <option value="GBP">GBP</option>
                <option value="INR">INR</option>
              </select>
            </FormField>
          </div>
        )}

        {step === 4 && (
          <div className="mt-4 space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <FormField id="wiz-start" label="Scheduled Start Date (UTC)">
                <input
                  id="wiz-start"
                  type="date"
                  data-testid="wizard-start-date"
                  value={startDate}
                  onChange={(e) => setStartDate(e.target.value)}
                  className="min-h-[40px] rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm dark:border-white/25 dark:bg-[var(--brand-ink)]"
                />
              </FormField>
              <FormField id="wiz-end" label="Scheduled End Date (UTC)">
                <input
                  id="wiz-end"
                  type="date"
                  data-testid="wizard-end-date"
                  value={endDate}
                  onChange={(e) => setEndDate(e.target.value)}
                  className="min-h-[40px] rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm dark:border-white/25 dark:bg-[var(--brand-ink)]"
                />
              </FormField>
            </div>
            <label className="flex items-center gap-2 rounded-[8px] border border-[var(--brand-ink)]/15 p-3 text-sm font-semibold dark:border-white/15">
              <input
                type="checkbox"
                checked={approvalRequired}
                data-testid="wizard-approval-required"
                onChange={(e) => setApprovalRequired(e.target.checked)}
              />
              <span>Require workflow approval before campaign can schedule or go live</span>
            </label>
          </div>
        )}

        {step === 5 && (
          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            <FormField id="wiz-leads" label="Target Leads KPI">
              <input
                id="wiz-leads"
                type="number"
                min="0"
                value={targetLeads}
                onChange={(e) => setTargetLeads(e.target.value)}
                className="min-h-[40px] rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm dark:border-white/25 dark:bg-[var(--brand-ink)]"
              />
            </FormField>
            <FormField id="wiz-tags" label="Campaign Tags (comma-separated)">
              <input
                id="wiz-tags"
                value={tagsRaw}
                onChange={(e) => setTagsRaw(e.target.value)}
                className="min-h-[40px] rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm dark:border-white/25 dark:bg-[var(--brand-ink)]"
              />
            </FormField>
          </div>
        )}

        {step === 6 && (
          <div className="mt-4 space-y-2 rounded-[8px] border border-[var(--brand-ink)]/15 bg-[#F0FDFA]/40 p-4 text-sm dark:border-white/15 dark:bg-[#1E293B]">
            <p className="font-bold">Summary Review (Saves strictly as DRAFT — zero auto-activation)</p>
            <p><strong>Name:</strong> {name || "—"}</p>
            <p><strong>Objective:</strong> {objective} · <strong>Priority:</strong> {priority}</p>
            <p><strong>Channels:</strong> {selectedProviders.join(", ") || "None"}</p>
            <p><strong>Planned Budget:</strong> {plannedBudgetDollars || "0"} {currency}</p>
            <p><strong>Approval Gate:</strong> {approvalRequired ? "Mandatory Approval Enabled" : "Optional"}</p>
          </div>
        )}

        <div className="mt-6 flex items-center justify-between border-t border-[var(--brand-ink)]/10 pt-4 dark:border-white/10">
          <button
            type="button"
            disabled={step <= 1}
            onClick={() => setStep((s) => Math.max(1, s - 1))}
            className="rounded-[6px] border border-[var(--brand-ink)]/20 px-4 py-2 text-xs font-bold uppercase disabled:opacity-40 dark:border-white/20"
          >
            Previous
          </button>

          <div className="flex items-center gap-2">
            {step < 6 ? (
              <button
                type="button"
                data-testid="wizard-next-btn"
                onClick={() => setStep((s) => Math.min(6, s + 1))}
                className="rounded-[6px] bg-[var(--brand-ink)] px-4 py-2 text-xs font-bold uppercase text-white hover:bg-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)]"
              >
                Next Step
              </button>
            ) : null}
            <FormSubmitButton
              type="button"
              label="Save Draft Campaign"
              isSubmitting={submitting}
              testId="wizard-submit-draft-btn"
              onClick={() => void handleSubmit()}
            />
          </div>
        </div>
      </div>
    </div>
  );
}
