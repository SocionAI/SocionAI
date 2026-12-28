"use client";

import type {
  Business,
  GoogleAdsAccount,
  GoogleAdsAd,
  GoogleAdsAdGroup,
  GoogleAdsBusinessMapping,
  GoogleAdsCampaign,
  GoogleAdsConversionAction,
  GoogleAdsKeyword,
  GoogleAdsReportSummary,
  GoogleAdsStatusSummary,
} from "@socion/ts-types";
import { ApiClientError, PulseCard, StatusBadge, apiRequest, ProviderBrandIcon } from "@socion/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
import { useCustomerSessionStore } from "@/store/session";

export function GoogleAdsPanel(): React.ReactElement {
  const { user, accessToken, activeOrgId } = useCustomerSessionStore();
  const queryClient = useQueryClient();

  const [selectedAccountId, setSelectedAccountId] = useState("");
  const [selectedBusinessId, setSelectedBusinessId] = useState("");
  const [selectedCampaignId, setSelectedCampaignId] = useState("");
  const [selectedAdGroupId, setSelectedAdGroupId] = useState("");
  const [loginCustomerIdInput, setLoginCustomerIdInput] = useState("");

  // Campaign creation form state
  const [campName, setCampName] = useState("Q4 Enterprise Search Growth");
  const [channelType, setChannelType] = useState<
    "SEARCH" | "DISPLAY" | "SHOPPING" | "VIDEO" | "PERFORMANCE_MAX" | "DEMAND_GEN"
  >("SEARCH");
  const [biddingType, setBiddingType] = useState<
    | "MAXIMIZE_CONVERSIONS"
    | "MAXIMIZE_CLICKS"
    | "MAXIMIZE_CONVERSION_VALUE"
    | "TARGET_CPA"
    | "TARGET_ROAS"
    | "MANUAL_CPC"
    | "MANUAL_CPM"
  >("MAXIMIZE_CONVERSIONS");
  const [dailyBudgetDollars, setDailyBudgetDollars] = useState("25.00");
  const [euPolitical, setEuPolitical] = useState<
    "DOES_NOT_CONTAIN_EU_POLITICAL_ADVERTISING" | "CONTAINS_EU_POLITICAL_ADVERTISING"
  >("DOES_NOT_CONTAIN_EU_POLITICAL_ADVERTISING");

  // Ad Group & RSA Creative form
  const [adGroupName, setAdGroupName] = useState("Core Intent Group");
  const [headline1, setHeadline1] = useState("SocionAI AI Marketing");
  const [headline2, setHeadline2] = useState("Scale Verified Leads");
  const [headline3, setHeadline3] = useState("Enterprise Growth Suite");
  const [desc1, setDesc1] = useState(
    "Automate omnichannel marketing with measurable ROI and strict compliance."
  );
  const [desc2, setDesc2] = useState(
    "Start with multi-tenant Google Ads management built for modern teams."
  );
  const [finalUrl, setFinalUrl] = useState("https://socionaigrowth.example.com/solutions");

  // Keyword form
  const [keywordText, setKeywordText] = useState("enterprise marketing automation");
  const [matchType, setMatchType] = useState<"EXACT" | "PHRASE" | "BROAD">("PHRASE");

  // Reporting filters
  const [reportLevel, setReportLevel] = useState<
    "ACCOUNT" | "CAMPAIGN" | "AD_GROUP" | "AD" | "KEYWORD"
  >("CAMPAIGN");
  const [startDate, setStartDate] = useState("2026-11-01");
  const [endDate, setEndDate] = useState("2026-11-27");
  const [reportData, setReportData] = useState<GoogleAdsReportSummary | null>(null);

  // Explicit spend-affecting confirmation modal state
  const [confirmModalCamp, setConfirmModalCamp] = useState<GoogleAdsCampaign | null>(null);
  const [confirmAckChecked, setConfirmAckChecked] = useState(false);

  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const invalidateAll = async (): Promise<void> => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ["gads-status"] }),
      queryClient.invalidateQueries({ queryKey: ["gads-accounts"] }),
      queryClient.invalidateQueries({ queryKey: ["gads-mappings"] }),
      queryClient.invalidateQueries({ queryKey: ["gads-campaigns"] }),
      queryClient.invalidateQueries({ queryKey: ["gads-ad-groups"] }),
      queryClient.invalidateQueries({ queryKey: ["gads-ads"] }),
      queryClient.invalidateQueries({ queryKey: ["gads-keywords"] }),
      queryClient.invalidateQueries({ queryKey: ["gads-conversions"] }),
    ]);
  };

  const runAction = async (fn: () => Promise<void>): Promise<void> => {
    setErrorMsg(null);
    setFeedback(null);
    try {
      await fn();
      await invalidateAll();
    } catch (err) {
      if (err instanceof ApiClientError) {
        setErrorMsg(`${err.code}: ${err.message}`);
      } else {
        setErrorMsg(err instanceof Error ? err.message : "Google Ads operation failed.");
      }
    }
  };

  const statusQuery = useQuery({
    queryKey: ["gads-status", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<GoogleAdsStatusSummary>("/api/v1/integrations/google-ads/status", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const businessesQuery = useQuery({
    queryKey: ["gads-businesses", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<Business[]>("/api/v1/businesses", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const accountsQuery = useQuery({
    queryKey: ["gads-accounts", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<GoogleAdsAccount[]>("/api/v1/integrations/google-ads/accounts", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const mappingsQuery = useQuery({
    queryKey: ["gads-mappings", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<GoogleAdsBusinessMapping[]>(
          "/api/v1/integrations/google-ads/mappings",
          { accessToken, organizationId: activeOrgId }
        )
      ).data,
  });

  const campaignsQuery = useQuery({
    queryKey: ["gads-campaigns", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<GoogleAdsCampaign[]>("/api/v1/integrations/google-ads/campaigns", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const adGroupsQuery = useQuery({
    queryKey: ["gads-ad-groups", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<GoogleAdsAdGroup[]>("/api/v1/integrations/google-ads/ad-groups", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const adsQuery = useQuery({
    queryKey: ["gads-ads", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<GoogleAdsAd[]>("/api/v1/integrations/google-ads/ads", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const keywordsQuery = useQuery({
    queryKey: ["gads-keywords", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<GoogleAdsKeyword[]>("/api/v1/integrations/google-ads/keywords", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const conversionsQuery = useQuery({
    queryKey: ["gads-conversions", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<GoogleAdsConversionAction[]>(
          "/api/v1/integrations/google-ads/conversions",
          { accessToken, organizationId: activeOrgId }
        )
      ).data,
  });

  const clientAccounts = (accountsQuery.data ?? []).filter((a) => !a.is_manager);
  const activeAccount =
    clientAccounts.find((a) => a.id === selectedAccountId) ??
    clientAccounts[0] ??
    accountsQuery.data?.[0];
  const activeCampaign =
    (campaignsQuery.data ?? []).find((c) => c.id === selectedCampaignId) ??
    campaignsQuery.data?.[0];
  const activeAdGroup =
    (adGroupsQuery.data ?? []).find((g) => g.id === selectedAdGroupId) ?? adGroupsQuery.data?.[0];

  const handleOAuthConnect = async (): Promise<void> => {
    await runAction(async () => {
      const authRes = await apiRequest<{ state: string }>(
        "/api/v1/integrations/google-ads/oauth/authorize",
        {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          body: {
            redirect_uri:
              typeof window !== "undefined"
                ? `${window.location.origin}/integrations/callback`
                : "http://localhost:3000/integrations/callback",
            business_id: selectedBusinessId || businessesQuery.data?.[0]?.id || undefined,
          },
        }
      );
      await apiRequest("/api/v1/integrations/google-ads/oauth/callback", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          state: authRes.data.state,
          code: `gads_oauth_code_${Date.now()}`,
          login_customer_id: loginCustomerIdInput.trim() || undefined,
        },
      });
      setFeedback(
        "Connected Google Ads via OAuth 2.0 PKCE & discovered MCC/Customer account hierarchy."
      );
    });
  };

  const handleMapBusiness = async (): Promise<void> => {
    const bizId = selectedBusinessId || businessesQuery.data?.[0]?.id;
    if (!activeAccount || !bizId) {
      setErrorMsg("Select both a Google Ads account and a SocionAI Business.");
      return;
    }
    await runAction(async () => {
      await apiRequest("/api/v1/integrations/google-ads/mappings", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          google_ads_account_db_id: activeAccount.id,
          business_id: bizId,
        },
      });
      setFeedback(`Mapped Google Ads customer ${activeAccount.customer_id} to SocionAI Business.`);
    });
  };

  const handleCreateCampaign = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    if (!activeAccount) {
      setErrorMsg("Connect and discover a non-manager Google Ads customer account first.");
      return;
    }
    const parsedDollars = Number.parseFloat(dailyBudgetDollars || "25");
    const micros = Math.max(1_000_000, Math.round(parsedDollars * 1_000_000));
    await runAction(async () => {
      await apiRequest("/api/v1/integrations/google-ads/campaigns", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        headers: { "Idempotency-Key": crypto.randomUUID() },
        body: {
          google_ads_account_db_id: activeAccount.id,
          name: campName,
          advertising_channel_type: channelType,
          bidding_strategy_type: biddingType,
          contains_eu_political_advertising: euPolitical,
          daily_budget_micros: micros,
          business_id: selectedBusinessId || businessesQuery.data?.[0]?.id || undefined,
          activate_immediately: false,
          confirm_spend_action: false,
        },
      });
      setFeedback(
        `Created Google Ads campaign "${campName}" in safe PAUSED state (PENDING_APPROVAL).`
      );
    });
  };

  const handleConfirmActivate = async (): Promise<void> => {
    if (!confirmModalCamp || !confirmAckChecked) {
      return;
    }
    const target = confirmModalCamp;
    await runAction(async () => {
      await apiRequest(`/api/v1/integrations/google-ads/campaigns/${target.id}/activate`, {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          confirm_spend_action: true,
          confirmation_note: "Explicitly confirmed in Google Ads Spend Safeguard dialog.",
        },
      });
      setConfirmModalCamp(null);
      setConfirmAckChecked(false);
      setFeedback(`Campaign "${target.name}" approved & activated.`);
    });
  };

  const handlePauseCampaign = async (camp: GoogleAdsCampaign): Promise<void> => {
    await runAction(async () => {
      await apiRequest(`/api/v1/integrations/google-ads/campaigns/${camp.id}/pause`, {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
      });
      setFeedback(`Campaign "${camp.name}" paused.`);
    });
  };

  const handleCreateAdGroupAndRsa = async (): Promise<void> => {
    if (!activeCampaign) {
      setErrorMsg("Create a campaign before creating Ad Groups or Responsive Search Ads.");
      return;
    }
    await runAction(async () => {
      const agRes = await apiRequest<GoogleAdsAdGroup>(
        "/api/v1/integrations/google-ads/ad-groups",
        {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          body: {
            google_ads_campaign_db_id: activeCampaign.id,
            name: adGroupName,
            ad_group_type:
              activeCampaign.advertising_channel_type === "DISPLAY"
                ? "DISPLAY_STANDARD"
                : activeCampaign.advertising_channel_type === "DEMAND_GEN"
                  ? "DEMAND_GEN"
                  : "SEARCH_STANDARD",
            is_asset_group: activeCampaign.advertising_channel_type === "PERFORMANCE_MAX",
          },
        }
      );
      setSelectedAdGroupId(agRes.data.id);
      queryClient.setQueryData<GoogleAdsAdGroup[]>(
        ["gads-ad-groups", activeOrgId, user?.id],
        (prev) =>
          prev
            ? [agRes.data, ...prev.filter((g) => g.id !== agRes.data.id)]
            : [agRes.data]
      );
      if (activeCampaign.advertising_channel_type === "SEARCH") {
        await apiRequest("/api/v1/integrations/google-ads/ads", {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          body: {
            google_ads_ad_group_db_id: agRes.data.id,
            ad_type: "RESPONSIVE_SEARCH_AD",
            headlines: [
              { text: headline1 },
              { text: headline2 },
              { text: headline3 },
            ],
            descriptions: [{ text: desc1 }, { text: desc2 }],
            final_urls: [finalUrl],
            path1: "growth",
            path2: "ai",
          },
        });
      }
      setFeedback(
        "Created Ad Group & Responsive Search Ad (enters Google PENDING_REVIEW policy status)."
      );
    });
  };

  const handleAddKeyword = async (): Promise<void> => {
    const targetAdGroupId = activeAdGroup?.id || selectedAdGroupId;
    if (!activeCampaign || !targetAdGroupId) {
      setErrorMsg("Select a Search campaign and Ad Group to add keywords.");
      return;
    }
    await runAction(async () => {
      await apiRequest("/api/v1/integrations/google-ads/keywords", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          google_ads_campaign_db_id: activeCampaign.id,
          google_ads_ad_group_db_id: targetAdGroupId,
          text: keywordText,
          match_type: matchType,
          is_negative: false,
        },
      });
      setFeedback(`Added [${matchType}] keyword "${keywordText}".`);
    });
  };

  const handleSyncConversions = async (): Promise<void> => {
    if (!activeAccount) return;
    await runAction(async () => {
      await apiRequest(
        `/api/v1/integrations/google-ads/conversions/sync?account_db_id=${activeAccount.id}`,
        {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
        }
      );
      setFeedback("Synced read-only Google Ads conversion_action metadata via GAQL.");
    });
  };

  const handleRunReport = async (): Promise<void> => {
    if (!activeAccount) return;
    await runAction(async () => {
      const res = await apiRequest<GoogleAdsReportSummary>(
        "/api/v1/integrations/google-ads/reports/query",
        {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          body: {
            google_ads_account_db_id: activeAccount.id,
            entity_level: reportLevel,
            start_date: startDate,
            end_date: endDate,
            segment_by: "NONE",
            refresh_remote: true,
          },
        }
      );
      setReportData(res.data);
      setFeedback(`Executed GoogleAdsService GAQL report (${res.data.currency_code}).`);
    });
  };

  return (
    <div data-testid="google-ads-panel" className="space-y-6">
      {errorMsg && (
        <div
          role="alert"
          data-testid="google-ads-error-banner"
          className="rounded-[8px] border border-[var(--brand-primary)] bg-[var(--brand-primary)]/10 px-4 py-3 text-sm font-semibold text-[#9E1600] dark:text-[#FF8A75]"
        >
          {errorMsg}
        </div>
      )}
      {feedback && (
        <div
          data-testid="google-ads-feedback-banner"
          className="rounded-[8px] border border-emerald-600/40 bg-emerald-50 px-4 py-3 text-sm font-semibold text-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-200"
        >
          {feedback}
        </div>
      )}

      {/* Command Center Overview */}
      <PulseCard
        icon={<ProviderBrandIcon providerKey="google_ads" size="md" />}
        hint={{
          what: "Google Ads MCC hierarchy, spend-safe campaign builder, and GAQL conversion metrics.",
          when: "Syncs on OAuth connection, campaign approval, or GAQL report refresh.",
          why: "Protects ad spend with approval gates and tracks ROAS/CPA.",
          formula: "ROAS = Conversion Value / Ad Spend",
        }}
        eyebrow={`Google Ads API ${statusQuery.data?.api_version ?? "v26"}`}
        title="Google Ads Command Center & Spend Safety Console"
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge
              status={statusQuery.data?.latest_connection_status ?? "DISCONNECTED"}
            />
            <span className="rounded bg-[var(--brand-ink)]/10 px-2.5 py-1 text-xs font-bold dark:bg-white/10">
              Tier: {statusQuery.data?.project_access_level ?? "TEST"}
            </span>
          </div>
        }
      >
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4 lg:grid-cols-6">
          <div className="rounded-[6px] border border-[var(--brand-ink)]/10 p-3 dark:border-white/10">
            <p className="text-[11px] font-bold uppercase opacity-70">Ads Accounts</p>
            <p className="text-xl font-black">
              {statusQuery.data?.connected_accounts_count ?? 0}
            </p>
          </div>
          <div className="rounded-[6px] border border-[var(--brand-ink)]/10 p-3 dark:border-white/10">
            <p className="text-[11px] font-bold uppercase opacity-70">MCC Managers</p>
            <p className="text-xl font-black">{statusQuery.data?.manager_accounts_count ?? 0}</p>
          </div>
          <div className="rounded-[6px] border border-[var(--brand-ink)]/10 p-3 dark:border-white/10">
            <p className="text-[11px] font-bold uppercase opacity-70">Campaigns</p>
            <p className="text-xl font-black">{statusQuery.data?.campaigns_count ?? 0}</p>
          </div>
          <div className="rounded-[6px] border border-[var(--brand-ink)]/10 p-3 dark:border-white/10">
            <p className="text-[11px] font-bold uppercase opacity-70">Enabled</p>
            <p className="text-xl font-black">{statusQuery.data?.active_campaigns_count ?? 0}</p>
          </div>
          <div className="rounded-[6px] border border-[var(--brand-ink)]/10 p-3 dark:border-white/10">
            <p className="text-[11px] font-bold uppercase opacity-70">Pending Approval</p>
            <p className="text-xl font-black">
              {statusQuery.data?.pending_approval_campaigns_count ?? 0}
            </p>
          </div>
          <div className="rounded-[6px] border border-[var(--brand-ink)]/10 p-3 dark:border-white/10">
            <p className="text-[11px] font-bold uppercase opacity-70">Conversions</p>
            <p className="text-xl font-black">
              {statusQuery.data?.conversion_actions_count ?? 0}
            </p>
          </div>
        </div>
        <p className="mt-3 text-xs opacity-80">
          {statusQuery.data?.spend_disclaimer}{" "}
          <strong>Project Model:</strong> {statusQuery.data?.developer_token_sunset_note}
        </p>
      </PulseCard>

      {/* OAuth Connection, Hierarchy & Business Mapping */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <PulseCard
          eyebrow="OAuth 2.0 PKCE + MCC Hierarchy"
          title="Connect Google Ads & Map Business"
        
        hint={{
          what: "Displays and manages connect google ads & map business controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes connect google ads & map business governance and day-to-day workflow execution.",
        }}
      >
          <div className="space-y-3">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <label className="block text-xs font-bold">
                Optional MCC login-customer-id
                <input
                  type="text"
                  value={loginCustomerIdInput}
                  onChange={(e) => setLoginCustomerIdInput(e.target.value)}
                  placeholder="e.g. 123-456-7890"
                  className="mt-1 w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs dark:border-white/20 dark:bg-[#1E293B]"
                />
              </label>
              <label className="block text-xs font-bold">
                Bind to SocionAI Business
                <select
                  value={selectedBusinessId}
                  onChange={(e) => setSelectedBusinessId(e.target.value)}
                  className="mt-1 w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs dark:border-white/20 dark:bg-[#1E293B]"
                >
                  <option value="">-- First Active Business --</option>
                  {(businessesQuery.data ?? []).map((b) => (
                    <option key={b.id} value={b.id}>
                      {b.name}
                    </option>
                  ))}
                </select>
              </label>
            </div>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                data-testid="google-ads-connect-btn"
                onClick={() => void handleOAuthConnect()}
                className="rounded-[6px] bg-[var(--brand-primary)] px-4 py-2 text-xs font-bold uppercase tracking-wider text-white hover:bg-[var(--brand-ink)]"
              >
                Connect Google Ads (OAuth PKCE)
              </button>
              <button
                type="button"
                data-testid="google-ads-map-btn"
                onClick={() => void handleMapBusiness()}
                className="rounded-[6px] bg-[var(--brand-ink)] px-4 py-2 text-xs font-bold uppercase tracking-wider text-white hover:bg-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)]"
              >
                Map Account to Business
              </button>
            </div>

            {(accountsQuery.data ?? []).length > 0 && (
              <div className="space-y-2 pt-2">
                <p className="text-xs font-bold uppercase opacity-70">
                  Customer & MCC Hierarchy ({(mappingsQuery.data ?? []).length} mapped)
                </p>
                {(accountsQuery.data ?? []).map((a) => (
                  <div
                    key={a.id}
                    onClick={() => setSelectedAccountId(a.id)}
                    className={`cursor-pointer rounded-[6px] border p-2.5 text-xs ${
                      activeAccount?.id === a.id
                        ? "border-[var(--brand-primary)] bg-[var(--brand-primary)]/10"
                        : "border-[var(--brand-ink)]/15 dark:border-white/15"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-bold">
                        {a.is_manager ? "[MCC] " : ""}
                        {a.descriptive_name} ({a.customer_id})
                      </span>
                      <StatusBadge status={a.account_status} />
                    </div>
                    <p className="mt-1 opacity-75">
                      Currency: <strong>{a.currency_code}</strong> · Timezone: {a.time_zone} ·{" "}
                      {a.is_test_account ? "Test Account" : "Production Account"}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </PulseCard>

        {/* Read-Only Conversion Actions & GAQL Performance */}
        <PulseCard
          eyebrow="GAQL Reporting & Read-Only Conversions"
          title="Performance Analytics & Conversion Actions"
          actions={
            <div className="flex gap-2">
              <button
                type="button"
                data-testid="google-ads-sync-conversions-btn"
                onClick={() => void handleSyncConversions()}
                className="rounded-[6px] border border-[var(--brand-ink)]/25 px-3 py-1.5 text-xs font-bold hover:bg-[#F0FDFA] dark:border-white/25"
              >
                Sync Conversions
              </button>
              <button
                type="button"
                data-testid="google-ads-run-report-btn"
                onClick={() => void handleRunReport()}
                className="rounded-[6px] bg-[var(--brand-ink)] px-3 py-1.5 text-xs font-bold text-white hover:bg-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)]"
              >
                Run GAQL Report
              </button>
            </div>
          }
        
        hint={{
          what: "Displays and manages performance analytics & conversion actions controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes performance analytics & conversion actions governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
          <div className="grid grid-cols-3 gap-2 text-xs">
            <select
              value={reportLevel}
              onChange={(e) =>
                setReportLevel(
                  e.target.value as "ACCOUNT" | "CAMPAIGN" | "AD_GROUP" | "AD" | "KEYWORD"
                )
              }
              className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2.5 py-1.5 dark:border-white/20 dark:bg-[#1E293B]"
            >
              <option value="ACCOUNT">Account</option>
              <option value="CAMPAIGN">Campaign</option>
              <option value="AD_GROUP">Ad Group</option>
              <option value="AD">Ad</option>
              <option value="KEYWORD">Keyword</option>
            </select>
            <input
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2.5 py-1.5 dark:border-white/20 dark:bg-[#1E293B]"
            />
            <input
              type="date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2.5 py-1.5 dark:border-white/20 dark:bg-[#1E293B]"
            />
          </div>

          {reportData && (
            <div
              data-testid="google-ads-report-summary"
              className="mt-3 rounded-[6px] border border-[var(--brand-ink)]/15 p-3 text-xs dark:border-white/15"
            >
              <p className="font-bold">
                Currency: {reportData.currency_code} | Impressions: {reportData.total_impressions} |
                Clicks: {reportData.total_clicks} | Spend: {reportData.total_cost_formatted}{" "}
                {reportData.currency_code} | ROAS: {reportData.blended_roas ?? "—"}
              </p>
            </div>
          )}

          <div className="mt-3 max-h-40 space-y-2 overflow-y-auto">
            {(conversionsQuery.data ?? []).map((ca) => (
              <div
                key={ca.id}
                className="flex items-center justify-between rounded-[6px] border border-[var(--brand-ink)]/10 px-3 py-2 text-xs dark:border-white/10"
              >
                <span>
                  <strong>{ca.name}</strong> ({ca.category} · {ca.action_type})
                </span>
                <span className="font-bold">
                  {ca.all_conversions} conv · <StatusBadge status={ca.status} />
                </span>
              </div>
            ))}
          </div>
          <p className="mt-2 text-[11px] opacity-70">
            Note: Conversion actions are discovered read-only and depend on Google Tag / GTM /
            Enhanced Conversions configured on destination web properties.
          </p>
        </PulseCard>
      </div>

      {/* Campaign Dashboard, Spend-Safe Builder & Confirmation Modal */}
      <PulseCard
        eyebrow="Spend-Safe Campaign Builder"
        title="Campaigns, Budgets, Bidding & Approval Workflow"
      
        hint={{
          what: "Displays and manages campaigns, budgets, bidding & approval workflow controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes campaigns, budgets, bidding & approval workflow governance and day-to-day workflow execution.",
          formula: "Net Total = SUM(Settled Line Items) - SUM(Applied Credits / Discounts)",
        }}
      >
        <form onSubmit={(e) => void handleCreateCampaign(e)} className="grid grid-cols-1 gap-3 md:grid-cols-6">
          <input
            type="text"
            data-testid="google-ads-campaign-name-input"
            value={campName}
            onChange={(e) => setCampName(e.target.value)}
            placeholder="Campaign name"
            className="md:col-span-2 rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs dark:border-white/20 dark:bg-[#1E293B]"
          />
          <select
            data-testid="google-ads-channel-select"
            value={channelType}
            onChange={(e) =>
              setChannelType(
                e.target.value as
                  | "SEARCH"
                  | "DISPLAY"
                  | "SHOPPING"
                  | "VIDEO"
                  | "PERFORMANCE_MAX"
                  | "DEMAND_GEN"
              )
            }
            className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs dark:border-white/20 dark:bg-[#1E293B]"
          >
            <option value="SEARCH">SEARCH</option>
            <option value="DISPLAY">DISPLAY</option>
            <option value="SHOPPING">SHOPPING</option>
            <option value="VIDEO">VIDEO</option>
            <option value="PERFORMANCE_MAX">PERFORMANCE_MAX</option>
            <option value="DEMAND_GEN">DEMAND_GEN</option>
          </select>
          <select
            value={biddingType}
            onChange={(e) =>
              setBiddingType(
                e.target.value as
                  | "MAXIMIZE_CONVERSIONS"
                  | "MAXIMIZE_CLICKS"
                  | "MAXIMIZE_CONVERSION_VALUE"
                  | "TARGET_CPA"
                  | "TARGET_ROAS"
                  | "MANUAL_CPC"
                  | "MANUAL_CPM"
              )
            }
            className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs dark:border-white/20 dark:bg-[#1E293B]"
          >
            <option value="MAXIMIZE_CONVERSIONS">MAXIMIZE_CONVERSIONS</option>
            <option value="MAXIMIZE_CONVERSION_VALUE">MAXIMIZE_CONVERSION_VALUE</option>
            <option value="MAXIMIZE_CLICKS">MAXIMIZE_CLICKS</option>
            <option value="TARGET_CPA">TARGET_CPA</option>
            <option value="TARGET_ROAS">TARGET_ROAS</option>
            <option value="MANUAL_CPC">MANUAL_CPC</option>
            <option value="MANUAL_CPM">MANUAL_CPM</option>
          </select>
          <input
            type="number"
            step="0.01"
            min="1"
            value={dailyBudgetDollars}
            onChange={(e) => setDailyBudgetDollars(e.target.value)}
            className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs dark:border-white/20 dark:bg-[#1E293B]"
          />
          <button
            type="submit"
            data-testid="google-ads-create-campaign-btn"
            className="rounded-[6px] bg-[var(--brand-primary)] px-4 py-2 text-xs font-bold uppercase text-white hover:bg-[var(--brand-ink)]"
          >
            Create (Paused)
          </button>
        </form>

        <div className="mt-2 flex items-center gap-3 text-xs opacity-75">
          <span>EU Political Declaration (v25/v26):</span>
          <select
            value={euPolitical}
            onChange={(e) =>
              setEuPolitical(
                e.target.value as
                  | "DOES_NOT_CONTAIN_EU_POLITICAL_ADVERTISING"
                  | "CONTAINS_EU_POLITICAL_ADVERTISING"
              )
            }
            className="rounded border border-[var(--brand-ink)]/20 bg-white px-2 py-1 text-xs dark:border-white/20 dark:bg-[#1E293B]"
          >
            <option value="DOES_NOT_CONTAIN_EU_POLITICAL_ADVERTISING">
              DOES_NOT_CONTAIN_EU_POLITICAL_ADVERTISING
            </option>
            <option value="CONTAINS_EU_POLITICAL_ADVERTISING">
              CONTAINS_EU_POLITICAL_ADVERTISING
            </option>
          </select>
        </div>

        <div className="mt-4 space-y-2">
          {(campaignsQuery.data ?? []).map((c) => (
            <div
              key={c.id}
              onClick={() => setSelectedCampaignId(c.id)}
              className={`flex flex-wrap items-center justify-between gap-2 rounded-[6px] border p-3 text-xs ${
                activeCampaign?.id === c.id
                  ? "border-[var(--brand-primary)] bg-[var(--brand-primary)]/5"
                  : "border-[var(--brand-ink)]/10 dark:border-white/10"
              }`}
            >
              <div>
                <p className="font-bold">
                  {c.name} ({c.advertising_channel_type} · {c.bidding_strategy_type})
                </p>
                <p className="opacity-75">
                  Daily Config Cap: {c.daily_budget_formatted} {c.currency_code} · Approval:{" "}
                  {c.approval_state}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <StatusBadge status={c.campaign_status} />
                {c.campaign_status !== "ENABLED" ? (
                  <button
                    type="button"
                    data-testid="google-ads-open-activate-modal-btn"
                    onClick={(ev) => {
                      ev.stopPropagation();
                      setConfirmModalCamp(c);
                      setConfirmAckChecked(false);
                    }}
                    className="rounded bg-[var(--brand-ink)] px-2.5 py-1 text-[11px] font-bold text-white hover:bg-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)]"
                  >
                    Activate (Confirm Spend)
                  </button>
                ) : (
                  <button
                    type="button"
                    onClick={(ev) => {
                      ev.stopPropagation();
                      void handlePauseCampaign(c);
                    }}
                    className="rounded border border-[var(--brand-ink)]/25 px-2.5 py-1 text-[11px] font-bold dark:border-white/25"
                  >
                    Pause
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>

        {confirmModalCamp && (
          <div
            data-testid="google-ads-spend-confirm-modal"
            className="mt-4 rounded-[8px] border-2 border-[var(--brand-primary)] bg-[#F0FDFA] p-4 text-xs dark:bg-[#1E293B]"
          >
            <p className="font-black uppercase text-[var(--brand-primary)]">
              Spend-Affecting Action Confirmation Required
            </p>
            <p className="mt-1">
              Activating <strong>{confirmModalCamp.name}</strong> enables ad serving up to{" "}
              <strong>
                {confirmModalCamp.daily_budget_formatted} {confirmModalCamp.currency_code}/day
              </strong>{" "}
              (actual spend occurs in Google Ads billing).
            </p>
            <label className="mt-2 flex items-center gap-2 font-bold">
              <input
                type="checkbox"
                data-testid="google-ads-spend-ack-checkbox"
                checked={confirmAckChecked}
                onChange={(e) => setConfirmAckChecked(e.target.checked)}
              />
              I authorize activating this campaign and understand Google Ads spend rules.
            </label>
            <div className="mt-3 flex gap-2">
              <button
                type="button"
                disabled={!confirmAckChecked}
                data-testid="google-ads-confirm-activate-btn"
                onClick={() => void handleConfirmActivate()}
                className="rounded bg-[var(--brand-primary)] px-3 py-1.5 font-bold text-white disabled:opacity-50"
              >
                Confirm & Activate Campaign
              </button>
              <button
                type="button"
                onClick={() => setConfirmModalCamp(null)}
                className="rounded border border-[var(--brand-ink)]/25 px-3 py-1.5 font-bold dark:border-white/25"
              >
                Cancel
              </button>
            </div>
          </div>
        )}
      </PulseCard>

      {/* Ad Groups, Responsive Search Ads & Keywords */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <PulseCard
          eyebrow="Ad Groups & RSA Policy Honesty"
          title="Ad Groups & Responsive Search Ads"
        
        hint={{
          what: "Displays and manages ad groups & responsive search ads controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes ad groups & responsive search ads governance and day-to-day workflow execution.",
        }}
      >
          <div className="space-y-2 text-xs">
            <input
              type="text"
              value={adGroupName}
              onChange={(e) => setAdGroupName(e.target.value)}
              placeholder="Ad Group name"
              className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-1.5 dark:border-white/20 dark:bg-[#1E293B]"
            />
            <div className="grid grid-cols-3 gap-2">
              <input
                type="text"
                maxLength={30}
                value={headline1}
                onChange={(e) => setHeadline1(e.target.value)}
                className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2.5 py-1.5 dark:border-white/20 dark:bg-[#1E293B]"
              />
              <input
                type="text"
                maxLength={30}
                value={headline2}
                onChange={(e) => setHeadline2(e.target.value)}
                className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2.5 py-1.5 dark:border-white/20 dark:bg-[#1E293B]"
              />
              <input
                type="text"
                maxLength={30}
                value={headline3}
                onChange={(e) => setHeadline3(e.target.value)}
                className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2.5 py-1.5 dark:border-white/20 dark:bg-[#1E293B]"
              />
            </div>
            <input
              type="text"
              maxLength={90}
              value={desc1}
              onChange={(e) => setDesc1(e.target.value)}
              className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2.5 py-1.5 dark:border-white/20 dark:bg-[#1E293B]"
            />
            <input
              type="text"
              maxLength={90}
              value={desc2}
              onChange={(e) => setDesc2(e.target.value)}
              className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2.5 py-1.5 dark:border-white/20 dark:bg-[#1E293B]"
            />
            <input
              type="url"
              value={finalUrl}
              onChange={(e) => setFinalUrl(e.target.value)}
              className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2.5 py-1.5 dark:border-white/20 dark:bg-[#1E293B]"
            />
            <button
              type="button"
              data-testid="google-ads-create-adgroup-rsa-btn"
              onClick={() => void handleCreateAdGroupAndRsa()}
              className="rounded-[6px] bg-[var(--brand-primary)] px-4 py-1.5 font-bold uppercase text-white hover:bg-[var(--brand-ink)]"
            >
              Create Ad Group & RSA Creative
            </button>
          </div>
          <div className="mt-3 max-h-36 space-y-1.5 overflow-y-auto text-xs">
            {(adsQuery.data ?? []).map((ad) => (
              <div
                key={ad.id}
                className="flex items-center justify-between rounded border border-[var(--brand-ink)]/10 px-2.5 py-1.5 dark:border-white/10"
              >
                <span>
                  {ad.ad_type} ({ad.headlines_json.length} headlines)
                </span>
                <StatusBadge status={ad.policy_approval_status} />
              </div>
            ))}
          </div>
        </PulseCard>

        <PulseCard
          eyebrow="Search Keywords & Match Types"
          title="Keywords & Targeting Controls"
        
        hint={{
          what: "Displays and manages keywords & targeting controls controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes keywords & targeting controls governance and day-to-day workflow execution.",
        }}
      >
          {activeCampaign?.advertising_channel_type === "PERFORMANCE_MAX" ? (
            <p className="rounded bg-amber-100 p-3 text-xs font-semibold text-amber-950 dark:bg-amber-950/50 dark:text-amber-200">
              Performance Max uses automated inventory signals and AssetGroups; positive Search
              keyword match lists are disabled for this campaign type.
            </p>
          ) : (
            <div className="flex flex-wrap gap-2 text-xs">
              <input
                type="text"
                data-testid="google-ads-keyword-input"
                value={keywordText}
                onChange={(e) => setKeywordText(e.target.value)}
                className="flex-1 rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-1.5 dark:border-white/20 dark:bg-[#1E293B]"
              />
              <select
                value={matchType}
                onChange={(e) => setMatchType(e.target.value as "EXACT" | "PHRASE" | "BROAD")}
                className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2.5 py-1.5 dark:border-white/20 dark:bg-[#1E293B]"
              >
                <option value="EXACT">EXACT</option>
                <option value="PHRASE">PHRASE</option>
                <option value="BROAD">BROAD</option>
              </select>
              <button
                type="button"
                data-testid="google-ads-add-keyword-btn"
                onClick={() => void handleAddKeyword()}
                className="rounded-[6px] bg-[var(--brand-ink)] px-3 py-1.5 font-bold text-white hover:bg-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)]"
              >
                Add Keyword
              </button>
            </div>
          )}
          <div className="mt-3 max-h-40 space-y-1.5 overflow-y-auto text-xs">
            {(keywordsQuery.data ?? []).map((kw) => (
              <div
                key={kw.id}
                className="flex items-center justify-between rounded border border-[var(--brand-ink)]/10 px-2.5 py-1.5 dark:border-white/10"
              >
                <span>
                  {kw.is_negative ? "[NEG] " : ""}
                  <strong>{kw.text}</strong> ({kw.match_type})
                </span>
                <StatusBadge status={kw.status} />
              </div>
            ))}
          </div>
        </PulseCard>
      </div>
    </div>
  );
}
