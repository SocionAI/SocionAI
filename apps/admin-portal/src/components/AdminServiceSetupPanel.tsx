"use client";

import type {
  PlatformServiceConnectionDTO,
  PlatformServiceTestResultDTO,
} from "@socion/ts-types";
import { ApiClientError, PulseCard, StatusBadge, apiRequest } from "@socion/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { RefreshCw } from "lucide-react";
import React, { useState } from "react";
import { useAdminSessionStore } from "@/store/session";

const CATEGORIES: Array<{ id: string; label: string }> = [
  { id: "ALL", label: "All Services" },
  { id: "OAUTH_APP", label: "Social, Ads & Analytics OAuth" },
  { id: "CALENDAR", label: "Calendar" },
  { id: "EMAIL", label: "Email / SMTP" },
  { id: "SMS", label: "SMS & Mobile OTP" },
  { id: "AI", label: "AI Providers" },
  { id: "SSO", label: "SSO / Auth" },
  { id: "STORAGE", label: "Object Storage" },
  { id: "TELEPHONY", label: "Cloud Telephony" },
  { id: "BILLING", label: "Billing & Payments" },
  { id: "WEBHOOK", label: "Webhooks" },
  { id: "SECURITY", label: "Security & Antivirus" },
  { id: "INFRASTRUCTURE", label: "CI/CD & Deployment" },
  { id: "MOBILE", label: "Mobile & Expo EAS" },
];

export function AdminServiceSetupPanel({
  onNavigateAiGovernance,
}: {
  onNavigateAiGovernance?: () => void;
}): React.ReactElement {
  const accessToken = useAdminSessionStore((s) => s.accessToken);
  const user = useAdminSessionStore((s) => s.user);
  const queryClient = useQueryClient();

  const [categoryFilter, setCategoryFilter] = useState<string>("ALL");
  const [editingKey, setEditingKey] = useState<string | null>(null);
  const [modeInput, setModeInput] = useState<"SANDBOX" | "LIVE">("SANDBOX");
  const [enabledInput, setEnabledInput] = useState(true);
  const [cfgDraft, setCfgDraft] = useState<Record<string, unknown>>({});
  const [primarySecret, setPrimarySecret] = useState("");
  const [secondarySecret, setSecondarySecret] = useState("");
  const [busyKey, setBusyKey] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const servicesQuery = useQuery({
    queryKey: ["admin-service-connections", user?.id],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () =>
      (
        await apiRequest<PlatformServiceConnectionDTO[]>(
          "/api/v1/integrations/admin/service-connections",
          { accessToken },
        )
      ).data,
  });

  const openEditor = (svc: PlatformServiceConnectionDTO): void => {
    setEditingKey(svc.service_key);
    setModeInput(svc.mode === "LIVE" ? "LIVE" : "SANDBOX");
    setEnabledInput(svc.is_enabled);
    setCfgDraft({ ...svc.config_json });
    setPrimarySecret("");
    setSecondarySecret("");
    setFeedback(null);
    setErrorMsg(null);
  };

  const handleSave = async (e: React.FormEvent<HTMLFormElement>): Promise<void> => {
    e.preventDefault();
    if (!editingKey) return;
    setBusyKey(editingKey);
    setFeedback(null);
    setErrorMsg(null);
    try {
      await apiRequest(`/api/v1/integrations/admin/service-connections/${editingKey}`, {
        method: "PUT",
        accessToken,
        includeIdempotencyKey: true,
        body: {
          mode: modeInput,
          is_enabled: enabledInput,
          config_json: cfgDraft,
          primary_secret: primarySecret.trim() || null,
          secondary_secret: secondarySecret.trim() || null,
        },
      });
      setFeedback(`Saved AES-256-GCM configuration for '${editingKey}'.`);
      setEditingKey(null);
      setPrimarySecret("");
      setSecondarySecret("");
      await queryClient.invalidateQueries({ queryKey: ["admin-service-connections"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Could not save service configuration.");
    } finally {
      setBusyKey(null);
    }
  };

  const handleClearSecret = async (
    serviceKey: string,
    slot: "primary" | "secondary",
  ): Promise<void> => {
    setBusyKey(serviceKey);
    setFeedback(null);
    setErrorMsg(null);
    try {
      await apiRequest(`/api/v1/integrations/admin/service-connections/${serviceKey}`, {
        method: "PUT",
        accessToken,
        includeIdempotencyKey: true,
        body:
          slot === "primary"
            ? { clear_primary_secret: true }
            : { clear_secondary_secret: true },
      });
      setFeedback(`Cleared encrypted ${slot} secret for '${serviceKey}'.`);
      await queryClient.invalidateQueries({ queryKey: ["admin-service-connections"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Could not clear secret.");
    } finally {
      setBusyKey(null);
    }
  };

  const handleTest = async (serviceKey: string): Promise<void> => {
    setBusyKey(serviceKey);
    setFeedback(null);
    setErrorMsg(null);
    try {
      const res = await apiRequest<PlatformServiceTestResultDTO>(
        `/api/v1/integrations/admin/service-connections/${serviceKey}/test`,
        {
          method: "POST",
          accessToken,
          includeIdempotencyKey: true,
        },
      );
      setFeedback(`${serviceKey}: [${res.data.status}] ${res.data.message}`);
      await queryClient.invalidateQueries({ queryKey: ["admin-service-connections"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Service test failed.");
    } finally {
      setBusyKey(null);
    }
  };

  const items = (servicesQuery.data ?? []).filter(
    (s) => categoryFilter === "ALL" || s.category === categoryFilter,
  );
  const editingSpec = (servicesQuery.data ?? []).find((s) => s.service_key === editingKey) ?? null;

  return (
    <div className="space-y-6" data-testid="admin-service-setup-panel">
      <PulseCard
        variant="hero"
        eyebrow="PLATFORM SETUP & CREDENTIAL VAULT"
        title="Platform Service Connections (OAuth Apps, SMTP, Billing, Calendar & Webhooks)"
        actions={
          <div className="flex items-center gap-2">
            <button
              type="button"
              data-testid="admin-setup-refresh-btn"
              onClick={() => void servicesQuery.refetch()}
              disabled={servicesQuery.isFetching}
              aria-label="Refresh service connections"
              title="Refresh service connections"
              className="inline-flex h-9 w-9 items-center justify-center rounded-[6px] border border-[#CBD5E1] bg-white text-[var(--brand-ink)] transition-colors hover:border-[var(--brand-primary)] hover:text-[var(--brand-primary)] disabled:opacity-50 dark:border-[#334155] dark:bg-[#1E293B] dark:text-white"
            >
              <RefreshCw
                className={`h-4 w-4 ${servicesQuery.isFetching ? "animate-spin" : ""}`}
                aria-hidden="true"
              />
            </button>
            {onNavigateAiGovernance ? (
              <button
                type="button"
                onClick={onNavigateAiGovernance}
                className="rounded-[6px] bg-[var(--brand-primary)] px-3 py-1.5 text-xs font-bold text-white hover:bg-[#134E4A]"
              >
                AI Model Policies
              </button>
            ) : null}
          </div>
        }
      
        hint={{
          what: "Displays and manages platform service connections (oauth apps, smtp, billing, calendar & webhooks) controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes platform service connections (oauth apps, smtp, billing, calendar & webhooks) governance and day-to-day workflow execution.",
          formula: "Net Total = SUM(Settled Line Items) - SUM(Applied Credits / Discounts)",
        }}
      >
        <p className="mb-3 text-xs opacity-75">
          Configure platform-wide OAuth Client IDs/Secrets, SMTP gateway settings, Twilio/MSG91 SMS OTP,
          AI provider API keys, Sign in with Apple SSO, S3/R2 object storage, cloud telephony,
          Stripe/Razorpay keys, webhooks, security scanners, CI/CD, and Expo EAS directly in the
          AES-256-GCM vault (unique IV + AAD). Secrets are write-only and never returned in plaintext;
          environment variables take precedence when explicitly set.
        </p>

        <div className="flex flex-wrap gap-1.5">
          {CATEGORIES.map((cat) => (
            <button
              key={cat.id}
              type="button"
              data-testid={`admin-setup-cat-${cat.id}`}
              onClick={() => setCategoryFilter(cat.id)}
              className={`min-h-8 rounded-[6px] px-2.5 text-xs font-bold ${
                categoryFilter === cat.id
                  ? "bg-[var(--brand-ink)] text-white dark:bg-white dark:text-[var(--brand-ink)]"
                  : "border border-[#CBD5E1] bg-[#F8FAFC] dark:border-[#334155] dark:bg-[#111827]"
              }`}
            >
              {cat.label}
            </button>
          ))}
        </div>

        {feedback && (
          <div className="mt-3 rounded-[6px] border border-emerald-500/30 bg-emerald-50 px-3 py-2 text-xs font-semibold text-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-200">
            {feedback}
          </div>
        )}
        {errorMsg && (
          <div className="mt-3 rounded-[6px] border border-[var(--brand-primary)]/40 bg-red-50 px-3 py-2 text-xs font-semibold text-[#134E4A] dark:bg-red-950/40 dark:text-red-200">
            {errorMsg}
          </div>
        )}
      </PulseCard>

      {editingSpec && (
        <PulseCard
          eyebrow="EDIT ENCRYPTED SERVICE CONFIG"
          title={`Configure: ${editingSpec.display_name}`}
        
        hint={{
          what: "Displays and manages edit encrypted service config controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes edit encrypted service config governance and day-to-day workflow execution.",
        }}
      >
          <form onSubmit={(e) => void handleSave(e)} className="space-y-3 text-xs">
            <div className="grid gap-3 md:grid-cols-2">
              <label className="block">
                <span className="font-bold">Mode</span>
                <select
                  value={modeInput}
                  onChange={(e) => setModeInput(e.target.value === "LIVE" ? "LIVE" : "SANDBOX")}
                  className="mt-1 w-full rounded border border-[#CBD5E1] bg-white px-2.5 py-1.5 dark:border-[#334155] dark:bg-[#111827]"
                >
                  <option value="SANDBOX">SANDBOX</option>
                  <option value="LIVE">LIVE</option>
                </select>
              </label>
              <label className="flex items-center gap-2 pt-5 font-bold">
                <input
                  type="checkbox"
                  checked={enabledInput}
                  onChange={(e) => setEnabledInput(e.target.checked)}
                />
                <span>Service Enabled Platform-Wide</span>
              </label>
              {editingSpec.fields.map((field) => (
                <label key={field.key} className="block">
                  <span className="font-bold">{field.label}</span>
                  {field.kind === "boolean" ? (
                    <div className="mt-1 flex items-center gap-2">
                      <input
                        type="checkbox"
                        checked={Boolean(cfgDraft[field.key])}
                        onChange={(e) =>
                          setCfgDraft((prev) => ({ ...prev, [field.key]: e.target.checked }))
                        }
                      />
                      <span>Enabled</span>
                    </div>
                  ) : (
                    <input
                      type={field.kind === "number" ? "number" : "text"}
                      placeholder={field.placeholder ?? ""}
                      value={String(cfgDraft[field.key] ?? "")}
                      onChange={(e) =>
                        setCfgDraft((prev) => ({
                          ...prev,
                          [field.key]:
                            field.kind === "number" ? Number(e.target.value || 0) : e.target.value,
                        }))
                      }
                      className="mt-1 w-full rounded border border-[#CBD5E1] bg-white px-2.5 py-1.5 dark:border-[#334155] dark:bg-[#111827]"
                    />
                  )}
                </label>
              ))}
              {editingSpec.primary_secret_label && (
                <label className="block">
                  <span className="font-bold">
                    {editingSpec.primary_secret_label}{" "}
                    {editingSpec.primary_secret_hint ? `(${editingSpec.primary_secret_hint})` : ""}
                  </span>
                  <input
                    type="password"
                    autoComplete="new-password"
                    placeholder="Leave blank to keep existing encrypted secret"
                    value={primarySecret}
                    onChange={(e) => setPrimarySecret(e.target.value)}
                    className="mt-1 w-full rounded border border-[#CBD5E1] bg-white px-2.5 py-1.5 dark:border-[#334155] dark:bg-[#111827]"
                  />
                </label>
              )}
              {editingSpec.secondary_secret_label && (
                <label className="block">
                  <span className="font-bold">
                    {editingSpec.secondary_secret_label}{" "}
                    {editingSpec.secondary_secret_hint
                      ? `(${editingSpec.secondary_secret_hint})`
                      : ""}
                  </span>
                  <input
                    type="password"
                    autoComplete="new-password"
                    placeholder="Leave blank to keep existing secondary secret"
                    value={secondarySecret}
                    onChange={(e) => setSecondarySecret(e.target.value)}
                    className="mt-1 w-full rounded border border-[#CBD5E1] bg-white px-2.5 py-1.5 dark:border-[#334155] dark:bg-[#111827]"
                  />
                </label>
              )}
            </div>

            <div className="flex flex-wrap gap-2 pt-2">
              <button
                type="submit"
                disabled={busyKey === editingSpec.service_key}
                data-testid="admin-setup-save-btn"
                className="rounded-[6px] bg-[var(--brand-primary)] px-4 py-1.5 font-bold text-white hover:bg-[#134E4A] disabled:opacity-50"
              >
                Save Encrypted Config
              </button>
              <button
                type="button"
                onClick={() => setEditingKey(null)}
                className="rounded-[6px] border border-[#CBD5E1] px-4 py-1.5 font-bold dark:border-[#334155]"
              >
                Cancel
              </button>
            </div>
          </form>
        </PulseCard>
      )}

      <div className="grid gap-4 md:grid-cols-2">
        {items.map((svc) => (
          <PulseCard
            key={svc.service_key}
            eyebrow={`${svc.category} · ${svc.effective_source}`}
            title={svc.display_name}
            actions={<StatusBadge status={svc.is_enabled ? svc.mode : "DISABLED"} />}
          >
            <div className="space-y-2 text-xs">
              <p className="opacity-80">{svc.description}</p>
              <div className="rounded bg-[#F8FAFC] p-2 dark:bg-[#111827]">
                <p>
                  <strong>Primary Secret:</strong>{" "}
                  {svc.has_primary_secret ? svc.primary_secret_hint ?? "Configured" : "Not configured"}
                </p>
                {svc.secondary_secret_label && (
                  <p>
                    <strong>{svc.secondary_secret_label}:</strong>{" "}
                    {svc.has_secondary_secret
                      ? svc.secondary_secret_hint ?? "Configured"
                      : "Not configured"}
                  </p>
                )}
                {svc.callback_url_hint && (
                  <p className="truncate opacity-75">
                    <strong>Callback / Endpoint:</strong> {svc.callback_url_hint}
                  </p>
                )}
                {svc.last_test_status && (
                  <p className="mt-1">
                    <strong>Last Test:</strong> {svc.last_test_status} — {svc.last_test_message}
                  </p>
                )}
              </div>
              <div className="flex flex-wrap gap-2 pt-1">
                <button
                  type="button"
                  data-testid={`admin-setup-edit-${svc.service_key}`}
                  onClick={() => openEditor(svc)}
                  className="rounded bg-[var(--brand-ink)] px-3 py-1 font-bold text-white dark:bg-white dark:text-[var(--brand-ink)]"
                >
                  Configure
                </button>
                <button
                  type="button"
                  data-testid={`admin-setup-test-${svc.service_key}`}
                  disabled={busyKey === svc.service_key}
                  onClick={() => void handleTest(svc.service_key)}
                  className="rounded border border-[#CBD5E1] px-3 py-1 font-bold hover:border-[var(--brand-primary)] dark:border-[#334155]"
                >
                  Test Connection
                </button>
                {svc.vault_configured && svc.has_primary_secret && (
                  <button
                    type="button"
                    onClick={() => void handleClearSecret(svc.service_key, "primary")}
                    className="rounded border border-[var(--brand-primary)]/40 px-2.5 py-1 font-bold text-[var(--brand-primary)]"
                  >
                    Clear Vault Secret
                  </button>
                )}
              </div>
            </div>
          </PulseCard>
        ))}
      </div>
    </div>
  );
}
