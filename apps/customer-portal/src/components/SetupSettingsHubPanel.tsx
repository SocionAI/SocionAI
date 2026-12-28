"use client";

import type {
  ConnectionsOverviewDTO,
  WorkspaceSetupReadinessDTO,
} from "@socion/ts-types";
import {
  ApiClientError,
  Button,
  ErrorState,
  FormErrorBanner,
  PulseCard,
  SkeletonLoader,
  StatusBadge,
  apiRequest,
} from "@socion/ui";
import { Link2, Save } from "lucide-react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
import { AccountSecuritySettingsSection } from "@/components/AccountSecuritySettingsSection";
import { ConnectedAccountsHubPanel } from "@/components/ConnectedAccountsHubPanel";
import { useCustomerSessionStore } from "@/store/session";

export function SetupSettingsHubPanel({
  onNavigateTab,
}: {
  onNavigateTab: (tabId: string) => void;
}): React.ReactElement {
  const { accessToken, activeOrgId, user } = useCustomerSessionStore();
  const queryClient = useQueryClient();

  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [isSavingXByok, setIsSavingXByok] = useState(false);
  const [isSavingBacklink, setIsSavingBacklink] = useState(false);

  // X BYOK state
  const [showXByokEditor, setShowXByokEditor] = useState(false);
  const [xClientId, setXClientId] = useState("");
  const [xClientSecret, setXClientSecret] = useState("");
  const [xTier, setXTier] = useState("BASIC");

  // SEO Backlink Provider state
  const [showBacklinkEditor, setShowBacklinkEditor] = useState(false);
  const [blProviderKey, setBlProviderKey] = useState("custom_http");
  const [blDisplayName, setBlDisplayName] = useState("Backlink Provider API");
  const [blBaseUrl, setBlBaseUrl] = useState("");
  const [blApiKey, setBlApiKey] = useState("");

  const readinessQuery = useQuery({
    queryKey: ["workspace-setup-readiness", activeOrgId, user?.id],
    enabled: Boolean(activeOrgId && user),
    queryFn: async () =>
      (
        await apiRequest<WorkspaceSetupReadinessDTO>("/api/v1/integrations/setup-readiness", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const overviewQuery = useQuery({
    queryKey: ["integrations-overview", activeOrgId, "", user?.id],
    enabled: Boolean(activeOrgId && user),
    queryFn: async () =>
      (
        await apiRequest<ConnectionsOverviewDTO>("/api/v1/integrations/overview", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const xConnection = overviewQuery.data?.providers
    .find((p) => p.provider_key === "x")
    ?.connections.find((c) => c.status === "CONNECTED");

  const handleSaveXByok = async (e: React.FormEvent<HTMLFormElement>): Promise<void> => {
    e.preventDefault();
    if (isSavingXByok) return;
    setErrorMsg(null);
    setFeedback(null);
    if (!xConnection) {
      setErrorMsg("Connect your X (Twitter) account in the Connected Services section below first, then attach BYOK app credentials.");
      return;
    }
    setIsSavingXByok(true);
    try {
      await apiRequest(`/api/v1/integrations/x/connections/${xConnection.id}/byok`, {
        method: "PUT",
        accessToken,
        organizationId: activeOrgId,
        includeIdempotencyKey: true,
        body: {
          use_byok: true,
          byok_client_id: xClientId.trim() || null,
          byok_client_secret: xClientSecret.trim() || null,
          api_tier: xTier,
        },
      });
      setXClientSecret("");
      setFeedback("Saved encrypted X BYOK credentials.");
      await queryClient.invalidateQueries({ queryKey: ["workspace-setup-readiness"] });
      await queryClient.invalidateQueries({ queryKey: ["integrations-overview"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed saving X BYOK configuration.");
    } finally {
      setIsSavingXByok(false);
    }
  };

  const handleSaveBacklinkProvider = async (e: React.FormEvent<HTMLFormElement>): Promise<void> => {
    e.preventDefault();
    if (isSavingBacklink) return;
    setIsSavingBacklink(true);
    setErrorMsg(null);
    setFeedback(null);
    try {
      await apiRequest("/api/v1/seo/backlinks/providers", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        includeIdempotencyKey: true,
        body: {
          provider_key: blProviderKey.trim(),
          display_name: blDisplayName.trim(),
          api_base_url: blBaseUrl.trim() || null,
          api_key: blApiKey.trim() || null,
          is_enabled: true,
        },
      });
      setBlApiKey("");
      setFeedback("Saved encrypted SEO backlink provider configuration.");
      await queryClient.invalidateQueries({ queryKey: ["workspace-setup-readiness"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed saving SEO backlink provider.");
    } finally {
      setIsSavingBacklink(false);
    }
  };

  const data = readinessQuery.data;

  return (
    <div className="space-y-6" data-testid="workspace-setup-hub">
      <PulseCard
        variant="hero"
        eyebrow="WORKSPACE SETUP & SERVICE CONNECTIONS"
        title="One-Stop Setup, Channel OAuth & Connector Readiness"
      
        hint={{
          what: "Displays and manages one-stop setup, channel oauth & connector readiness controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes one-stop setup, channel oauth & connector readiness governance and day-to-day workflow execution.",
        }}
      >
        <p className="mb-3 text-xs opacity-75">
          Connect social, advertising, analytics, WhatsApp, CRM, SEO, and AI services from one unified
          setup center. Environment tier: <strong>{data?.environment_tier ?? "DEV"}</strong>
          {data?.sandbox_mode ? " (Sandbox Mode active — external live APIs remain safely simulated)" : ""}.
        </p>

        <FormErrorBanner message={errorMsg} />
        {feedback && (
          <div
            role="status"
            className="mb-3 rounded-[6px] border border-emerald-500/30 bg-emerald-50 px-3 py-2 text-xs font-semibold text-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-200"
          >
            {feedback}
          </div>
        )}

        {readinessQuery.isLoading ? (
          <div data-testid="setup-loading-skeleton">
            <SkeletonLoader lines={4} />
          </div>
        ) : readinessQuery.isError ? (
          <ErrorState
            title="Unable to load setup readiness"
            message="Retry loading your workspace setup checklist and connector status."
            onRetry={() => void readinessQuery.refetch()}
          />
        ) : data ? (
          <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-4">
            {data.steps.map((step) => (
              <div
                key={step.step_key}
                data-testid={`setup-step-${step.step_key}`}
                className="flex flex-col justify-between rounded-[8px] border border-[#CBD5E1] bg-[#F8FAFC] p-3 text-xs dark:border-[#334155] dark:bg-[#111827]"
              >
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold uppercase tracking-wide opacity-65">
                      {step.category}
                    </span>
                    <StatusBadge status={step.status} />
                  </div>
                  <p className="mt-1.5 font-extrabold">{step.title}</p>
                  <p className="mt-1 opacity-80">{step.summary}</p>
                </div>
                <div className="mt-3">
                  <button
                    type="button"
                    onClick={() => onNavigateTab(step.target_tab)}
                    className="min-h-11 rounded bg-[var(--brand-ink)] px-3 py-2 text-[11px] font-bold text-white hover:bg-[var(--brand-primary)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)] dark:hover:bg-[var(--brand-primary)] dark:hover:text-white dark:focus-visible:ring-[#2DD4BF]"
                  >
                    Open {step.target_tab.replaceAll("_", " ")}
                  </button>
                </div>
              </div>
            ))}
          </div>
        ) : null}
      </PulseCard>

      <div className="grid gap-4 lg:grid-cols-2">
        <PulseCard
          eyebrow="CRM & MESSAGING CONNECTORS"
          title="CRM Channel Readiness & Lead Capture Endpoint"
        
        hint={{
          what: "Displays and manages crm channel readiness & lead capture endpoint controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes crm channel readiness & lead capture endpoint governance and day-to-day workflow execution.",
        }}
      >
          <div className="space-y-2 text-xs">
            <p>
              <strong>OAuth Redirect Callback URI:</strong>{" "}
              <code className="rounded bg-[#F0FDFA] px-1.5 py-0.5 dark:bg-[#1E293B]">
                {data?.callback_url ??
                  (typeof window !== "undefined"
                    ? `${window.location.origin}/integrations/callback`
                    : "http://localhost:3000/integrations/callback")}
              </code>
            </p>
            <p>
              <strong>Google Calendar CRM Sync:</strong>{" "}
              <StatusBadge status={data?.crm_google_calendar_status ?? "NOT_CONNECTED"} />
            </p>
            <p>
              <strong>Meta Lead Ads Access Ready:</strong>{" "}
              <StatusBadge status={data?.crm_meta_lead_ads_ready ? "READY" : "REQUIRES_TIER_OR_CONNECT"} />
            </p>
            <p>
              <strong>WhatsApp Cloud & Templates:</strong>{" "}
              {data?.whatsapp_connected
                ? `Connected (${data.whatsapp_approved_templates} approved template(s))`
                : "Not connected yet"}
            </p>
            <div className="flex flex-wrap gap-2 pt-2">
              <button
                type="button"
                onClick={() => onNavigateTab("crm")}
                className="min-h-11 rounded bg-[var(--brand-primary)] px-4 py-2 font-bold text-white hover:bg-[#134E4A] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--brand-primary)] dark:focus-visible:ring-[#2DD4BF]"
              >
                Open CRM Settings
              </button>
              <button
                type="button"
                onClick={() => onNavigateTab("whatsapp")}
                className="min-h-11 rounded border border-[#CBD5E1] px-4 py-2 font-bold hover:border-[var(--brand-primary)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--brand-primary)] dark:border-[#334155] dark:focus-visible:ring-[#2DD4BF]"
              >
                Manage WhatsApp Templates
              </button>
            </div>
          </div>
        </PulseCard>

        <PulseCard
          eyebrow="BYOK & THIRD-PARTY API KEYS"
          title="Tenant X (Twitter) BYOK & SEO Backlink Connector"
        
        hint={{
          what: "Displays and manages tenant x (twitter) byok & seo backlink connector controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes tenant x (twitter) byok & seo backlink connector governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
          <div className="space-y-4 text-xs">
            <div className="space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="font-bold">
                  X (Twitter) BYOK App Credentials ({data?.x_byok_configured ? "Configured" : xConnection ? "X Connected" : "Optional"})
                </p>
                <button
                  type="button"
                  data-testid="setup-toggle-x-byok"
                  onClick={() => setShowXByokEditor((prev) => !prev)}
                  className="min-h-11 rounded bg-[var(--brand-ink)] px-4 py-2 font-bold text-white hover:bg-[var(--brand-primary)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)] dark:hover:bg-[var(--brand-primary)] dark:hover:text-white dark:focus-visible:ring-[#2DD4BF]"
                >
                  {showXByokEditor ? "Close X BYOK" : "Configure X BYOK"}
                </button>
              </div>
              {showXByokEditor && (
                <form onSubmit={(e) => void handleSaveXByok(e)} className="space-y-2">
                  <div className="grid gap-2 sm:grid-cols-3">
                    <input
                      type="text"
                      aria-label="X BYOK Client ID"
                      placeholder="X BYOK Client ID"
                      value={xClientId}
                      onChange={(e) => setXClientId(e.target.value)}
                      className="min-h-11 rounded border border-[var(--brand-ink)]/20 bg-white px-3 py-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--brand-primary)] dark:border-white/20 dark:bg-[var(--brand-ink)] dark:focus-visible:ring-[#2DD4BF]"
                    />
                    <input
                      type="password"
                      aria-label="X BYOK Client Secret"
                      placeholder="X BYOK Client Secret"
                      value={xClientSecret}
                      onChange={(e) => setXClientSecret(e.target.value)}
                      className="min-h-11 rounded border border-[var(--brand-ink)]/20 bg-white px-3 py-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--brand-primary)] dark:border-white/20 dark:bg-[var(--brand-ink)] dark:focus-visible:ring-[#2DD4BF]"
                    />
                    <select
                      aria-label="X API Tier"
                      value={xTier}
                      onChange={(e) => setXTier(e.target.value)}
                      className="min-h-11 rounded border border-[var(--brand-ink)]/20 bg-white px-3 py-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--brand-primary)] dark:border-white/20 dark:bg-[var(--brand-ink)] dark:focus-visible:ring-[#2DD4BF]"
                    >
                      <option value="FREE">FREE</option>
                      <option value="BASIC">BASIC</option>
                      <option value="PRO">PRO</option>
                      <option value="ENTERPRISE">ENTERPRISE</option>
                    </select>
                  </div>
                  <Button
                    type="submit"
                    data-testid="setup-save-x-byok"
                    loading={isSavingXByok}
                    loadingLabel="Saving"
                    icon={<Save />}
                    variant="dark"
                  >
                    {isSavingXByok ? "Saving..." : "Save X BYOK"}
                  </Button>
                </form>
              )}
            </div>

            <div className="space-y-2 border-t border-[var(--brand-ink)]/10 pt-3 dark:border-white/10">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="font-bold">
                  SEO Backlink Provider ({data?.seo_backlinks_configured ? "Configured" : "Encrypted AES-256-GCM"})
                </p>
                <button
                  type="button"
                  data-testid="setup-toggle-backlinks"
                  onClick={() => setShowBacklinkEditor((prev) => !prev)}
                  className="min-h-11 rounded bg-[var(--brand-primary)] px-4 py-2 font-bold text-white hover:bg-[#134E4A] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--brand-primary)] dark:focus-visible:ring-[#2DD4BF]"
                >
                  {showBacklinkEditor ? "Close Backlink API" : "Configure Backlink API"}
                </button>
              </div>
              {showBacklinkEditor && (
                <form onSubmit={(e) => void handleSaveBacklinkProvider(e)} className="space-y-2">
                  <div className="grid gap-2 sm:grid-cols-2">
                    <input
                      type="text"
                      aria-label="Backlink Provider Key"
                      placeholder="Provider Key (e.g. custom_http / partner_api)"
                      value={blProviderKey}
                      onChange={(e) => setBlProviderKey(e.target.value)}
                      className="min-h-11 rounded border border-[var(--brand-ink)]/20 bg-white px-3 py-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--brand-primary)] dark:border-white/20 dark:bg-[var(--brand-ink)] dark:focus-visible:ring-[#2DD4BF]"
                    />
                    <input
                      type="text"
                      aria-label="Backlink Display Name"
                      placeholder="Display Name"
                      value={blDisplayName}
                      onChange={(e) => setBlDisplayName(e.target.value)}
                      className="min-h-11 rounded border border-[var(--brand-ink)]/20 bg-white px-3 py-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--brand-primary)] dark:border-white/20 dark:bg-[var(--brand-ink)] dark:focus-visible:ring-[#2DD4BF]"
                    />
                    <input
                      type="url"
                      aria-label="Backlink API Base URL"
                      placeholder="API Base URL (HTTPS)"
                      value={blBaseUrl}
                      onChange={(e) => setBlBaseUrl(e.target.value)}
                      className="min-h-11 rounded border border-[var(--brand-ink)]/20 bg-white px-3 py-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--brand-primary)] dark:border-white/20 dark:bg-[var(--brand-ink)] dark:focus-visible:ring-[#2DD4BF]"
                    />
                    <input
                      type="password"
                      aria-label="Backlink API Key"
                      placeholder="Backlink API Key"
                      value={blApiKey}
                      onChange={(e) => setBlApiKey(e.target.value)}
                      className="min-h-11 rounded border border-[var(--brand-ink)]/20 bg-white px-3 py-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--brand-primary)] dark:border-white/20 dark:bg-[var(--brand-ink)] dark:focus-visible:ring-[#2DD4BF]"
                    />
                  </div>
                  <Button
                    type="submit"
                    data-testid="setup-save-backlinks"
                    loading={isSavingBacklink}
                    loadingLabel="Saving"
                    icon={<Link2 />}
                  >
                    {isSavingBacklink ? "Saving..." : "Save Backlink Connector"}
                  </Button>
                </form>
              )}
            </div>
          </div>
        </PulseCard>
      </div>

      <AccountSecuritySettingsSection />

      <ConnectedAccountsHubPanel
        onOpenProviderWorkspace={(pk) => {
          const map: Record<string, string> = {
            google_business_profile: "gbp",
            facebook: "meta",
            instagram: "meta",
            linkedin: "linkedin",
            x: "x",
            youtube: "youtube",
            pinterest: "pinterest",
            whatsapp_business: "whatsapp",
            google_ads: "google_ads",
            google_analytics: "google_analytics",
            google_search_console: "seo",
          };
          onNavigateTab(map[pk] ?? "integrations");
        }}
      />
    </div>
  );
}
