"use client";

import type {
  ConnectionsOverviewDTO,
  WorkspaceSetupReadinessDTO,
} from "@damco/ts-types";
import {
  ApiClientError,
  FormErrorBanner,
  PulseCard,
  StatusBadge,
  apiRequest,
} from "@damco/ui";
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
    setErrorMsg(null);
    setFeedback(null);
    if (!xConnection) {
      setErrorMsg("Connect your X (Twitter) account in the Connected Services section below first, then attach BYOK app credentials.");
      return;
    }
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
    }
  };

  const handleSaveBacklinkProvider = async (e: React.FormEvent<HTMLFormElement>): Promise<void> => {
    e.preventDefault();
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
          <div className="mb-3 rounded-[6px] border border-emerald-500/30 bg-emerald-50 px-3 py-2 text-xs font-semibold text-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-200">
            {feedback}
          </div>
        )}

        {data ? (
          <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-4">
            {data.steps.map((step) => (
              <div
                key={step.step_key}
                data-testid={`setup-step-${step.step_key}`}
                className="flex flex-col justify-between rounded-[8px] border border-[#E5DDD5] bg-[#FAF8F5] p-3 text-xs dark:border-[#3A322C] dark:bg-[#1E1813]"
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
                    className="rounded bg-[#100D08] px-2.5 py-1 text-[11px] font-bold text-white hover:bg-[#E32200] dark:bg-white dark:text-[#100D08] dark:hover:bg-[#E32200] dark:hover:text-white"
                  >
                    Open {step.target_tab.replaceAll("_", " ")}
                  </button>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-xs opacity-75">Loading workspace setup checklist...</p>
        )}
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
              <code className="rounded bg-[#FBEEDB] px-1.5 py-0.5 dark:bg-[#26201A]">
                {data?.callback_url ?? "http://localhost:3001/integrations/callback"}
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
                className="rounded bg-[#E32200] px-3 py-1.5 font-bold text-white"
              >
                Open CRM Settings
              </button>
              <button
                type="button"
                onClick={() => onNavigateTab("whatsapp")}
                className="rounded border border-[#E5DDD2] px-3 py-1.5 font-bold dark:border-[#3A322C]"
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
                  className="rounded bg-[#100D08] px-3 py-1 font-bold text-white dark:bg-white dark:text-[#100D08]"
                >
                  {showXByokEditor ? "Close X BYOK" : "Configure X BYOK"}
                </button>
              </div>
              {showXByokEditor && (
                <form onSubmit={(e) => void handleSaveXByok(e)} className="space-y-2">
                  <div className="grid gap-2 sm:grid-cols-3">
                    <input
                      type="text"
                      placeholder="X BYOK Client ID"
                      value={xClientId}
                      onChange={(e) => setXClientId(e.target.value)}
                      className="rounded border border-[#100D08]/20 bg-white px-2 py-1 dark:border-white/20 dark:bg-[#1C1813]"
                    />
                    <input
                      type="password"
                      placeholder="X BYOK Client Secret"
                      value={xClientSecret}
                      onChange={(e) => setXClientSecret(e.target.value)}
                      className="rounded border border-[#100D08]/20 bg-white px-2 py-1 dark:border-white/20 dark:bg-[#1C1813]"
                    />
                    <select
                      value={xTier}
                      onChange={(e) => setXTier(e.target.value)}
                      className="rounded border border-[#100D08]/20 bg-white px-2 py-1 dark:border-white/20 dark:bg-[#1C1813]"
                    >
                      <option value="FREE">FREE</option>
                      <option value="BASIC">BASIC</option>
                      <option value="PRO">PRO</option>
                      <option value="ENTERPRISE">ENTERPRISE</option>
                    </select>
                  </div>
                  <button
                    type="submit"
                    data-testid="setup-save-x-byok"
                    className="rounded bg-[#100D08] px-3 py-1 font-bold text-white dark:bg-white dark:text-[#100D08]"
                  >
                    Save X BYOK
                  </button>
                </form>
              )}
            </div>

            <div className="space-y-2 border-t border-[#100D08]/10 pt-3 dark:border-white/10">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="font-bold">
                  SEO Backlink Provider ({data?.seo_backlinks_configured ? "Configured" : "Encrypted AES-256-GCM"})
                </p>
                <button
                  type="button"
                  data-testid="setup-toggle-backlinks"
                  onClick={() => setShowBacklinkEditor((prev) => !prev)}
                  className="rounded bg-[#E32200] px-3 py-1 font-bold text-white"
                >
                  {showBacklinkEditor ? "Close Backlink API" : "Configure Backlink API"}
                </button>
              </div>
              {showBacklinkEditor && (
                <form onSubmit={(e) => void handleSaveBacklinkProvider(e)} className="space-y-2">
                  <div className="grid gap-2 sm:grid-cols-2">
                    <input
                      type="text"
                      placeholder="Provider Key (e.g. custom_http / partner_api)"
                      value={blProviderKey}
                      onChange={(e) => setBlProviderKey(e.target.value)}
                      className="rounded border border-[#100D08]/20 bg-white px-2 py-1 dark:border-white/20 dark:bg-[#1C1813]"
                    />
                    <input
                      type="text"
                      placeholder="Display Name"
                      value={blDisplayName}
                      onChange={(e) => setBlDisplayName(e.target.value)}
                      className="rounded border border-[#100D08]/20 bg-white px-2 py-1 dark:border-white/20 dark:bg-[#1C1813]"
                    />
                    <input
                      type="url"
                      placeholder="API Base URL (HTTPS)"
                      value={blBaseUrl}
                      onChange={(e) => setBlBaseUrl(e.target.value)}
                      className="rounded border border-[#100D08]/20 bg-white px-2 py-1 dark:border-white/20 dark:bg-[#1C1813]"
                    />
                    <input
                      type="password"
                      placeholder="Backlink API Key"
                      value={blApiKey}
                      onChange={(e) => setBlApiKey(e.target.value)}
                      className="rounded border border-[#100D08]/20 bg-white px-2 py-1 dark:border-white/20 dark:bg-[#1C1813]"
                    />
                  </div>
                  <button
                    type="submit"
                    data-testid="setup-save-backlinks"
                    className="rounded bg-[#E32200] px-3 py-1 font-bold text-white"
                  >
                    Save Backlink Connector
                  </button>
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
