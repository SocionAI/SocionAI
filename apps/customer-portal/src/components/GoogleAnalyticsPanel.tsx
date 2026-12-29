"use client";

import type {
  Business,
  CrossPlatformAnalyticsSummary,
  GA4GoogleAdsAttributionComparison,
  GA4ReportDefinition,
  GA4ReportExecutionResult,
  GoogleAnalyticsAccount,
  GoogleAnalyticsBusinessMapping,
  GoogleAnalyticsDataStream,
  GoogleAnalyticsProperty,
  GoogleAnalyticsStatusSummary,
} from "@socion/ts-types";
import { ApiClientError, DataTable, PulseCard, StatusBadge, apiRequest, resolveApiBaseUrl, ProviderBrandIcon } from "@socion/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
import { useCustomerSessionStore } from "@/store/session";

type GA4SubView =
  | "overview"
  | "acquisition"
  | "engagement"
  | "conversions"
  | "realtime"
  | "custom"
  | "cross_platform";

const AVAILABLE_CUSTOM_DIMENSIONS = [
  "date",
  "sessionDefaultChannelGroup",
  "sessionSource",
  "sessionMedium",
  "sessionCampaignName",
  "landingPage",
  "pagePath",
  "deviceCategory",
  "country",
  "city",
  "eventName",
  "itemName",
] as const;

const AVAILABLE_CUSTOM_METRICS = [
  "activeUsers",
  "newUsers",
  "sessions",
  "engagedSessions",
  "engagementRate",
  "screenPageViews",
  "eventCount",
  "keyEvents",
  "ecommercePurchases",
  "purchaseRevenue",
  "itemsPurchased",
  "itemRevenue",
] as const;

export function GoogleAnalyticsPanel(): React.ReactElement {
  const { user, accessToken, activeOrgId } = useCustomerSessionStore();
  const queryClient = useQueryClient();

  const [subView, setSubView] = useState<GA4SubView>("overview");
  const [selectedPropertyId, setSelectedPropertyId] = useState("");
  const [selectedBusinessId, setSelectedBusinessId] = useState("");
  const [websiteUrlInput, setWebsiteUrlInput] = useState("https://socionaigrowth.example.com");
  const [startDate, setStartDate] = useState("2026-11-01");
  const [endDate, setEndDate] = useState("2026-11-27");

  // Custom report builder state
  const [customName, setCustomName] = useState("Channel Conversion Efficiency");
  const [customDims, setCustomDims] = useState<string[]>(["sessionDefaultChannelGroup", "deviceCategory"]);
  const [customMetrics, setCustomMetrics] = useState<string[]>([
    "activeUsers",
    "sessions",
    "keyEvents",
  ]);
  const [compatMessage, setCompatMessage] = useState<string | null>(null);

  // Report execution state
  const [activeReport, setActiveReport] = useState<GA4ReportExecutionResult | null>(null);
  const [realtimeReport, setRealtimeReport] = useState<GA4ReportExecutionResult | null>(null);
  const [adsAttribution, setAdsAttribution] = useState<GA4GoogleAdsAttributionComparison | null>(
    null
  );
  const [crossPlatform, setCrossPlatform] = useState<CrossPlatformAnalyticsSummary | null>(null);
  const [csvPreview, setCsvPreview] = useState<string | null>(null);

  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const invalidateAll = async (): Promise<void> => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ["ga4-status"] }),
      queryClient.invalidateQueries({ queryKey: ["ga4-accounts"] }),
      queryClient.invalidateQueries({ queryKey: ["ga4-properties"] }),
      queryClient.invalidateQueries({ queryKey: ["ga4-streams"] }),
      queryClient.invalidateQueries({ queryKey: ["ga4-mappings"] }),
      queryClient.invalidateQueries({ queryKey: ["ga4-definitions"] }),
    ]);
  };

  const statusQuery = useQuery({
    queryKey: ["ga4-status", activeOrgId],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () => {
      const res = await apiRequest<GoogleAnalyticsStatusSummary>(
        "/api/v1/integrations/google-analytics/status",
        { accessToken, organizationId: activeOrgId }
      );
      return res.data;
    },
  });

  const accountsQuery = useQuery({
    queryKey: ["ga4-accounts", activeOrgId],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () => {
      const res = await apiRequest<GoogleAnalyticsAccount[]>(
        "/api/v1/integrations/google-analytics/accounts",
        { accessToken, organizationId: activeOrgId }
      );
      return res.data;
    },
  });

  const propertiesQuery = useQuery({
    queryKey: ["ga4-properties", activeOrgId],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () => {
      const res = await apiRequest<GoogleAnalyticsProperty[]>(
        "/api/v1/integrations/google-analytics/properties",
        { accessToken, organizationId: activeOrgId }
      );
      return res.data;
    },
  });

  const businessesQuery = useQuery({
    queryKey: ["customer-businesses-for-ga4", activeOrgId],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () => {
      const res = await apiRequest<Business[]>("/api/v1/businesses", {
        accessToken,
        organizationId: activeOrgId,
      });
      return res.data;
    },
  });

  const mappingsQuery = useQuery({
    queryKey: ["ga4-mappings", activeOrgId],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () => {
      const res = await apiRequest<GoogleAnalyticsBusinessMapping[]>(
        "/api/v1/integrations/google-analytics/mappings",
        { accessToken, organizationId: activeOrgId }
      );
      return res.data;
    },
  });

  const definitionsQuery = useQuery({
    queryKey: ["ga4-definitions", activeOrgId],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () => {
      const res = await apiRequest<GA4ReportDefinition[]>(
        "/api/v1/integrations/google-analytics/reports/definitions",
        { accessToken, organizationId: activeOrgId }
      );
      return res.data;
    },
  });

  const properties = propertiesQuery.data ?? [];
  const activeProperty =
    properties.find((p) => p.id === selectedPropertyId) ?? properties[0] ?? null;
  const activePropertyDbId = activeProperty?.id ?? "";
  const activeBizId = selectedBusinessId || businessesQuery.data?.[0]?.id || "";

  const streamsQuery = useQuery({
    queryKey: ["ga4-streams", activeOrgId, activePropertyDbId],
    enabled: Boolean(user && activeOrgId && activePropertyDbId),
    queryFn: async () => {
      const res = await apiRequest<GoogleAnalyticsDataStream[]>(
        `/api/v1/integrations/google-analytics/properties/${activePropertyDbId}/streams`,
        { accessToken, organizationId: activeOrgId }
      );
      return res.data;
    },
  });

  const handleAction = async (fn: () => Promise<void>): Promise<void> => {
    setErrorMsg(null);
    setFeedback(null);
    try {
      await fn();
      await invalidateAll();
    } catch (err) {
      if (err instanceof ApiClientError) {
        setErrorMsg(err.message);
      } else {
        setErrorMsg("Google Analytics request failed.");
      }
    }
  };

  const handleConnectGA4 = (): void => {
    void handleAction(async () => {
      const authRes = await apiRequest<{ authorization_url: string; state: string }>(
        "/api/v1/integrations/google-analytics/oauth/authorize",
        {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          body: {
            redirect_uri:
              typeof window !== "undefined"
                ? `${window.location.origin}/integrations/callback`
                : "http://localhost:3000/integrations/callback",
            business_id: activeBizId || null,
          },
        }
      );
      const cbRes = await apiRequest<{
        status: string;
        properties: GoogleAnalyticsProperty[];
      }>("/api/v1/integrations/google-analytics/oauth/callback", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          state: authRes.data.state,
          code: `sandbox_ga4_${Date.now()}`,
        },
      });
      if (cbRes.data.properties[0]) {
        setSelectedPropertyId(cbRes.data.properties[0].id);
      }
      setFeedback(
        `Connected Google Analytics 4 OAuth (analytics.readonly). Discovered ${cbRes.data.properties.length} GA4 properties.`
      );
    });
  };

  const handleMapProperty = (): void => {
    if (!activePropertyDbId || !activeBizId) {
      setErrorMsg("Select an active Business and GA4 Property before mapping.");
      return;
    }
    void handleAction(async () => {
      await apiRequest("/api/v1/integrations/google-analytics/mappings", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          google_analytics_property_db_id: activePropertyDbId,
          business_id: activeBizId,
          website_url: websiteUrlInput.trim() || null,
          is_primary: true,
        },
      });
      setFeedback("Mapped GA4 Property to selected SocionAI Business & Website URL.");
    });
  };

  const runHistoricalPreset = (
    endpoint: "standard" | "acquisition" | "engagement" | "conversions" | "ecommerce",
    targetView?: GA4SubView
  ): void => {
    if (!activePropertyDbId) {
      setErrorMsg("Connect and select a GA4 property first.");
      return;
    }
    if (targetView) setSubView(targetView);
    void handleAction(async () => {
      const res = await apiRequest<GA4ReportExecutionResult>(
        `/api/v1/integrations/google-analytics/reports/${endpoint}`,
        {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          body: {
            google_analytics_property_db_id: activePropertyDbId,
            start_date: startDate,
            end_date: endDate,
            row_limit: 25,
            persist_records: true,
          },
        }
      );
      setActiveReport(res.data);
      setFeedback(
        `Executed GA4 Data API v1beta '${endpoint}' report (${res.data.row_count} rows, ${res.data.currency_code}).`
      );
    });
  };

  const handleRunRealtime = (): void => {
    if (!activePropertyDbId) return;
    setSubView("realtime");
    void handleAction(async () => {
      const res = await apiRequest<GA4ReportExecutionResult>(
        "/api/v1/integrations/google-analytics/reports/realtime",
        {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          body: {
            google_analytics_property_db_id: activePropertyDbId,
            row_limit: 25,
          },
        }
      );
      setRealtimeReport(res.data);
      setFeedback(
        `Executed Realtime GA4 report (trailing ${res.data.window_minutes ?? 30}m live activity).`
      );
    });
  };

  const handleValidateCustom = (): void => {
    if (!activePropertyDbId) return;
    void handleAction(async () => {
      const res = await apiRequest<{ compatible: boolean; warnings: string[] }>(
        "/api/v1/integrations/google-analytics/reports/custom/validate",
        {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          body: {
            google_analytics_property_db_id: activePropertyDbId,
            dimensions: customDims,
            metrics: customMetrics,
            row_limit: 100,
          },
        }
      );
      setCompatMessage(
        res.data.compatible
          ? `Compatible query (${res.data.warnings.length} warnings). Ready to execute or save.`
          : "Incompatible dimension/metric pair detected."
      );
      setFeedback("Validated GA4 custom report compatibility via Data API checkCompatibility.");
    });
  };

  const handleExecuteCustom = (): void => {
    if (!activePropertyDbId) return;
    void handleAction(async () => {
      const res = await apiRequest<GA4ReportExecutionResult>(
        "/api/v1/integrations/google-analytics/reports/custom/execute",
        {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          body: {
            google_analytics_property_db_id: activePropertyDbId,
            start_date: startDate,
            end_date: endDate,
            dimensions: customDims,
            metrics: customMetrics,
            row_limit: 50,
            persist_records: true,
          },
        }
      );
      setActiveReport(res.data);
      setFeedback(`Executed custom GA4 report (${res.data.row_count} rows).`);
    });
  };

  const handleSaveDefinition = (): void => {
    if (!activePropertyDbId) return;
    void handleAction(async () => {
      await apiRequest("/api/v1/integrations/google-analytics/reports/definitions", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          google_analytics_property_db_id: activePropertyDbId,
          name: customName,
          report_category: "CUSTOM",
          dimensions: customDims,
          metrics: customMetrics,
          date_range_start: startDate,
          date_range_end: endDate,
          row_limit: 100,
          is_scheduled: true,
          schedule_frequency: "DAILY",
        },
      });
      setFeedback(`Saved GA4 report definition "${customName}".`);
    });
  };

  const handleLoadGoogleAdsAttribution = (): void => {
    if (!activePropertyDbId) return;
    setSubView("acquisition");
    void handleAction(async () => {
      const res = await apiRequest<GA4GoogleAdsAttributionComparison>(
        `/api/v1/integrations/google-analytics/reports/google-ads-attribution?property_db_id=${activePropertyDbId}&start_date=${startDate}&end_date=${endDate}`,
        { accessToken, organizationId: activeOrgId }
      );
      const attribution = res.data as GA4GoogleAdsAttributionComparison & {
        socionai_google_ads_campaigns?: Array<Record<string, unknown>>;
      };
      setAdsAttribution({
        ...attribution,
        socionai_google_ads_campaigns:
          attribution.socionai_google_ads_campaigns ??
          attribution.socionai_google_ads_campaigns ??
          [],
      });
      setFeedback("Loaded linked Google Ads + GA4 provenance comparison (double-count safe).");
    });
  };

  const handleLoadCrossPlatform = (): void => {
    setSubView("cross_platform");
    void handleAction(async () => {
      const res = await apiRequest<CrossPlatformAnalyticsSummary>(
        "/api/v1/integrations/google-analytics/cross-platform-summary",
        { accessToken, organizationId: activeOrgId }
      );
      setCrossPlatform(res.data);
      setFeedback(
        `Loaded cross-platform summary (${res.data.providers_covered.length} providers, ${res.data.records.length} normalized records).`
      );
    });
  };

  const handleSyncProperty = (): void => {
    if (!activePropertyDbId) return;
    void handleAction(async () => {
      await apiRequest(`/api/v1/integrations/google-analytics/properties/${activePropertyDbId}/sync`, {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
      });
      setFeedback("Synchronized GA4 historical checkpoint & metric records.");
    });
  };

  const handleExportCsv = (): void => {
    void handleAction(async () => {
      const res = await fetch(
        `${resolveApiBaseUrl()}/api/v1/integrations/google-analytics/exports/csv${
          activePropertyDbId ? `?property_db_id=${activePropertyDbId}` : ""
        }`,
        {
          credentials: "include",
          headers: {
            ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
            "X-Organization-Id": activeOrgId ?? "",
          },
        }
      );
      if (!res.ok) {
        throw new Error("CSV export failed");
      }
      const txt = await res.text();
      setCsvPreview(txt.slice(0, 600));
      setFeedback("Generated CSV export with formula-injection neutralization.");
    });
  };

  const toggleCustomDim = (d: string): void => {
    setCustomDims((prev) => (prev.includes(d) ? prev.filter((x) => x !== d) : [...prev, d]));
  };

  const toggleCustomMet = (m: string): void => {
    setCustomMetrics((prev) => (prev.includes(m) ? prev.filter((x) => x !== m) : [...prev, m]));
  };

  const statusData = statusQuery.data;

  return (
    <div data-testid="google-analytics-panel" className="space-y-6">
      {feedback && (
        <div
          data-testid="ga4-feedback"
          className="rounded-[6px] border border-emerald-600/30 bg-emerald-50 px-4 py-3 text-sm font-semibold text-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-200"
        >
          {feedback}
        </div>
      )}
      {errorMsg && (
        <div
          data-testid="ga4-error"
          className="rounded-[6px] border border-[var(--brand-primary)]/40 bg-[var(--brand-primary)]/10 px-4 py-3 text-sm font-semibold text-[var(--brand-primary)]"
        >
          {errorMsg}
        </div>
      )}

      {/* Command Center Overview Header */}
      <PulseCard
        icon={<ProviderBrandIcon providerKey="google_analytics" size="md" />}
        hint={{
          what: "GA4 property streams, realtime monitor, custom reports, and cross-provider attribution.",
          when: "Updated on GA4 Data API query execution and property sync.",
          why: "Connects social/ad spend to downstream web and app conversions.",
          formula: "Engagement Rate % = (Engaged Sessions / Total Sessions) * 100",
        }}
        eyebrow="Google Analytics 4 · Data & Admin API v1beta"
        title="GA4 Web/App Analytics & Cross-Platform Attribution Command Center"
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge
              status={
                (statusData?.connected_properties_count ?? 0) > 0 ? "CONNECTED" : "DISCONNECTED"
              }
            />
            <span className="rounded-[4px] bg-[var(--brand-ink)]/10 px-2.5 py-1 text-xs font-bold dark:bg-white/10">
              Scope: {statusData?.required_scope ?? "analytics.readonly"}
            </span>
          </div>
        }
      >
        <div className="grid gap-3 md:grid-cols-5">
          <div className="rounded-[6px] border border-[var(--brand-ink)]/10 p-3 dark:border-white/15">
            <p className="text-xs font-bold uppercase opacity-70">GA4 Accounts</p>
            <p className="mt-1 text-2xl font-extrabold">{accountsQuery.data?.length ?? 0}</p>
          </div>
          <div className="rounded-[6px] border border-[var(--brand-ink)]/10 p-3 dark:border-white/15">
            <p className="text-xs font-bold uppercase opacity-70">GA4 Properties</p>
            <p className="mt-1 text-2xl font-extrabold">{properties.length}</p>
          </div>
          <div className="rounded-[6px] border border-[var(--brand-ink)]/10 p-3 dark:border-white/15">
            <p className="text-xs font-bold uppercase opacity-70">Mapped Sites</p>
            <p className="mt-1 text-2xl font-extrabold">{mappingsQuery.data?.length ?? 0}</p>
          </div>
          <div className="rounded-[6px] border border-[var(--brand-ink)]/10 p-3 dark:border-white/15">
            <p className="text-xs font-bold uppercase opacity-70">Saved Reports</p>
            <p className="mt-1 text-2xl font-extrabold">{definitionsQuery.data?.length ?? 0}</p>
          </div>
          <div className="rounded-[6px] border border-[var(--brand-ink)]/10 p-3 dark:border-white/15">
            <p className="text-xs font-bold uppercase opacity-70">Daily Core Quota</p>
            <p className="mt-1 text-lg font-extrabold">
              {statusData?.quota_policy?.core_tokens_per_property_per_day ?? 200000} tok
            </p>
          </div>
        </div>
        <p className="mt-3 text-xs opacity-75">
          {statusData?.freshness_notice ??
            "Standard GA4 historical reports experience up to 24-48h processing latency; Realtime Data API reflects trailing 30 minutes only and uses distinct quotas."}
        </p>
      </PulseCard>

      {/* Integration Settings, Account/Property Discovery & Business Mapping */}
      <div className="grid gap-6 lg:grid-cols-2">
        <PulseCard
          eyebrow="OAuth 2.0 PKCE + Admin API v1beta"
          title="Connect GA4 & Map Business / Branch"
        
        hint={{
          what: "Displays and manages connect ga4 & map business / branch controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes connect ga4 & map business / branch governance and day-to-day workflow execution.",
        }}
      >
          <div className="space-y-3">
            <div className="grid gap-2 sm:grid-cols-2">
              <div>
                <label className="text-xs font-bold opacity-70">Target GA4 Property</label>
                <select
                  data-testid="ga4-property-select"
                  value={activePropertyDbId}
                  onChange={(e) => setSelectedPropertyId(e.target.value)}
                  className="mt-1 w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-sm dark:border-white/20 dark:bg-[#1E1914]"
                >
                  <option value="">-- Select GA4 Property --</option>
                  {properties.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.display_name} ({p.property_id} · {p.currency_code} · {p.time_zone})
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="text-xs font-bold opacity-70">Bind to SocionAI Business</label>
                <select
                  data-testid="ga4-business-select"
                  value={activeBizId}
                  onChange={(e) => setSelectedBusinessId(e.target.value)}
                  className="mt-1 w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-sm dark:border-white/20 dark:bg-[#1E1914]"
                >
                  <option value="">-- Select Business --</option>
                  {(businessesQuery.data ?? []).map((b) => (
                    <option key={b.id} value={b.id}>
                      {b.name}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div>
              <label className="text-xs font-bold opacity-70">Mapped Website URL</label>
              <input
                type="url"
                value={websiteUrlInput}
                onChange={(e) => setWebsiteUrlInput(e.target.value)}
                className="mt-1 w-full rounded-[6px] border border-[var(--brand-ink)]/20 px-3 py-2 text-sm dark:border-white/20 dark:bg-[#1E1914]"
              />
            </div>

            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                data-testid="ga4-connect-btn"
                onClick={handleConnectGA4}
                className="rounded-[6px] bg-[var(--brand-primary)] px-4 py-2 text-xs font-bold uppercase text-white hover:bg-[var(--brand-ink)]"
              >
                Connect Google Analytics (PKCE)
              </button>
              <button
                type="button"
                data-testid="ga4-map-btn"
                onClick={handleMapProperty}
                className="rounded-[6px] bg-[var(--brand-ink)] px-4 py-2 text-xs font-bold uppercase text-white hover:bg-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)]"
              >
                Map Property to Business
              </button>
              <button
                type="button"
                data-testid="ga4-sync-btn"
                onClick={handleSyncProperty}
                className="rounded-[6px] border border-[var(--brand-ink)]/25 px-3 py-2 text-xs font-bold uppercase dark:border-white/25"
              >
                Sync Now
              </button>
            </div>

            {activeProperty && (
              <div className="rounded-[6px] border border-[var(--brand-ink)]/10 bg-[#F0FDFA]/30 p-3 text-xs dark:border-white/15 dark:bg-[#1E1914]">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-bold">
                    {activeProperty.display_name} ({activeProperty.resource_name})
                  </span>
                  <StatusBadge status={activeProperty.access_status} />
                </div>
                <p className="mt-1 opacity-80">
                  Currency: <strong>{activeProperty.currency_code}</strong> · Timezone:{" "}
                  <strong>{activeProperty.time_zone}</strong> · Industry:{" "}
                  <strong>{activeProperty.industry_category ?? "N/A"}</strong> · E-commerce:{" "}
                  <strong>{activeProperty.ecommerce_enabled ? "Configured" : "Not Detected"}</strong>
                </p>
                {activeProperty.google_signals_active && (
                  <p className="mt-1 font-semibold text-amber-700 dark:text-amber-300">
                    Google Signals active: low-volume rows may experience GA4 data thresholding.
                  </p>
                )}
              </div>
            )}
          </div>
        </PulseCard>

        {/* Data Streams & Read-Only Admin Metadata */}
        <PulseCard
          eyebrow="Admin API v1beta (Read-Only)"
          title="Data Streams, Custom Definitions & Ads Links"
        
        hint={{
          what: "Displays and manages data streams, custom definitions & ads links controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes data streams, custom definitions & ads links governance and day-to-day workflow execution.",
        }}
      >
          <div className="space-y-3 text-xs">
            <div>
              <p className="font-bold uppercase opacity-70">Discovered Data Streams</p>
              {(streamsQuery.data ?? []).length === 0 ? (
                <p className="mt-1 opacity-60">Connect a property to view G-... web/app streams.</p>
              ) : (
                <ul className="mt-1 space-y-1.5">
                  {(streamsQuery.data ?? []).map((ds) => (
                    <li
                      key={ds.id}
                      className="flex items-center justify-between rounded border border-[var(--brand-ink)]/10 px-2.5 py-1.5 dark:border-white/15"
                    >
                      <span>
                        <strong>{ds.display_name}</strong> ({ds.stream_type}) ·{" "}
                        {ds.measurement_id ?? ds.firebase_app_id ?? ds.stream_id}
                      </span>
                      <span className="opacity-70">{ds.default_uri ?? "App Stream"}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            {activeProperty && (
              <div className="grid gap-2 sm:grid-cols-3">
                <div className="rounded border border-[var(--brand-ink)]/10 p-2 dark:border-white/15">
                  <p className="font-bold opacity-70">Custom Dimensions</p>
                  <p className="mt-0.5 text-base font-extrabold">
                    {activeProperty.custom_dimensions_json.length}
                  </p>
                </div>
                <div className="rounded border border-[var(--brand-ink)]/10 p-2 dark:border-white/15">
                  <p className="font-bold opacity-70">Key Events</p>
                  <p className="mt-0.5 text-base font-extrabold">
                    {activeProperty.key_events_json.length}
                  </p>
                </div>
                <div className="rounded border border-[var(--brand-ink)]/10 p-2 dark:border-white/15">
                  <p className="font-bold opacity-70">Linked Google Ads</p>
                  <p className="mt-0.5 text-base font-extrabold">
                    {activeProperty.google_ads_links_json.length}
                  </p>
                </div>
              </div>
            )}

            <p className="opacity-70">
              Admin mutation policy: configuration changes are disabled automatically and require{" "}
              <code>analytics.edit</code> authorization plus explicit user confirmation.
            </p>
          </div>
        </PulseCard>
      </div>

      {/* Report Navigation & Date Controls */}
      <PulseCard
        eyebrow="GA4 Data API v1beta · Reporting Suite"
        title="Dashboards, Realtime Monitor, Custom Builder & Cross-Provider Attribution"
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <input
              type="date"
              aria-label="GA4 Start Date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              className="rounded border border-[var(--brand-ink)]/20 px-2 py-1 text-xs dark:border-white/20 dark:bg-[#1E1914]"
            />
            <input
              type="date"
              aria-label="GA4 End Date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              className="rounded border border-[var(--brand-ink)]/20 px-2 py-1 text-xs dark:border-white/20 dark:bg-[#1E1914]"
            />
            <button
              type="button"
              data-testid="ga4-export-csv-btn"
              onClick={handleExportCsv}
              className="rounded border border-[var(--brand-ink)]/25 px-3 py-1 text-xs font-bold uppercase dark:border-white/25"
            >
              Export CSV
            </button>
          </div>
        }
      
        hint={{
          what: "Displays and manages dashboards, realtime monitor, custom builder & cross-provider attribution controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes dashboards, realtime monitor, custom builder & cross-provider attribution governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
        <div className="mb-4 flex flex-wrap gap-2">
          <button
            type="button"
            data-testid="ga4-run-standard-btn"
            onClick={() => runHistoricalPreset("standard", "overview")}
            className="rounded-[6px] bg-[var(--brand-primary)] px-3 py-1.5 text-xs font-bold uppercase text-white"
          >
            Analytics Overview
          </button>
          <button
            type="button"
            data-testid="ga4-run-acquisition-btn"
            onClick={() => runHistoricalPreset("acquisition", "acquisition")}
            className="rounded-[6px] bg-[var(--brand-ink)] px-3 py-1.5 text-xs font-bold uppercase text-white dark:bg-white dark:text-[var(--brand-ink)]"
          >
            Acquisition
          </button>
          <button
            type="button"
            data-testid="ga4-run-engagement-btn"
            onClick={() => runHistoricalPreset("engagement", "engagement")}
            className="rounded-[6px] bg-[var(--brand-ink)] px-3 py-1.5 text-xs font-bold uppercase text-white dark:bg-white dark:text-[var(--brand-ink)]"
          >
            Engagement & Geo
          </button>
          <button
            type="button"
            data-testid="ga4-run-conversions-btn"
            onClick={() => runHistoricalPreset("conversions", "conversions")}
            className="rounded-[6px] bg-[var(--brand-ink)] px-3 py-1.5 text-xs font-bold uppercase text-white dark:bg-white dark:text-[var(--brand-ink)]"
          >
            Key Events & Conversions
          </button>
          <button
            type="button"
            data-testid="ga4-run-ecommerce-btn"
            onClick={() => runHistoricalPreset("ecommerce", "conversions")}
            className="rounded-[6px] bg-[var(--brand-ink)] px-3 py-1.5 text-xs font-bold uppercase text-white dark:bg-white dark:text-[var(--brand-ink)]"
          >
            E-Commerce Funnel
          </button>
          <button
            type="button"
            data-testid="ga4-run-realtime-btn"
            onClick={handleRunRealtime}
            className="rounded-[6px] border-2 border-[var(--brand-primary)] px-3 py-1.5 text-xs font-bold uppercase text-[var(--brand-primary)]"
          >
            Realtime (30m Live)
          </button>
          <button
            type="button"
            data-testid="ga4-open-custom-btn"
            onClick={() => setSubView("custom")}
            className="rounded-[6px] border border-[var(--brand-ink)]/25 px-3 py-1.5 text-xs font-bold uppercase dark:border-white/25"
          >
            Custom Builder
          </button>
          <button
            type="button"
            data-testid="ga4-ads-attribution-btn"
            onClick={handleLoadGoogleAdsAttribution}
            className="rounded-[6px] border border-[var(--brand-ink)]/25 px-3 py-1.5 text-xs font-bold uppercase dark:border-white/25"
          >
            Google Ads Attribution
          </button>
          <button
            type="button"
            data-testid="ga4-cross-platform-btn"
            onClick={handleLoadCrossPlatform}
            className="rounded-[6px] border border-[var(--brand-ink)]/25 px-3 py-1.5 text-xs font-bold uppercase dark:border-white/25"
          >
            10-Platform SocionAI View
          </button>
        </div>

        {/* Custom Report Builder */}
        {subView === "custom" && (
          <div
            data-testid="ga4-custom-builder"
            className="mb-6 space-y-3 rounded-[6px] border border-[var(--brand-ink)]/15 p-4 dark:border-white/20"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h4 className="text-sm font-bold">Custom Report Builder (Compatibility Verified)</h4>
              <input
                type="text"
                value={customName}
                onChange={(e) => setCustomName(e.target.value)}
                className="rounded border border-[var(--brand-ink)]/20 px-2.5 py-1 text-xs dark:border-white/20 dark:bg-[#1E1914]"
              />
            </div>

            <div className="grid gap-4 md:grid-cols-2">
              <div>
                <p className="mb-1 text-xs font-bold uppercase opacity-70">Dimensions</p>
                <div className="flex flex-wrap gap-1.5">
                  {AVAILABLE_CUSTOM_DIMENSIONS.map((d) => (
                    <button
                      key={d}
                      type="button"
                      onClick={() => toggleCustomDim(d)}
                      className={`rounded px-2 py-1 text-xs font-semibold ${
                        customDims.includes(d)
                          ? "bg-[var(--brand-primary)] text-white"
                          : "bg-[var(--brand-ink)]/10 dark:bg-white/10"
                      }`}
                    >
                      {d}
                    </button>
                  ))}
                </div>
              </div>
              <div>
                <p className="mb-1 text-xs font-bold uppercase opacity-70">Metrics (GA4 v1beta)</p>
                <div className="flex flex-wrap gap-1.5">
                  {AVAILABLE_CUSTOM_METRICS.map((m) => (
                    <button
                      key={m}
                      type="button"
                      onClick={() => toggleCustomMet(m)}
                      className={`rounded px-2 py-1 text-xs font-semibold ${
                        customMetrics.includes(m)
                          ? "bg-[var(--brand-ink)] text-white dark:bg-white dark:text-[var(--brand-ink)]"
                          : "bg-[var(--brand-ink)]/10 dark:bg-white/10"
                      }`}
                    >
                      {m}
                    </button>
                  ))}
                </div>
              </div>
            </div>

            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                data-testid="ga4-validate-custom-btn"
                onClick={handleValidateCustom}
                className="rounded border border-[var(--brand-ink)]/30 px-3 py-1.5 text-xs font-bold uppercase dark:border-white/30"
              >
                Check Compatibility
              </button>
              <button
                type="button"
                data-testid="ga4-execute-custom-btn"
                onClick={handleExecuteCustom}
                className="rounded bg-[var(--brand-primary)] px-3 py-1.5 text-xs font-bold uppercase text-white"
              >
                Execute Custom Report
              </button>
              <button
                type="button"
                data-testid="ga4-save-definition-btn"
                onClick={handleSaveDefinition}
                className="rounded bg-[var(--brand-ink)] px-3 py-1.5 text-xs font-bold uppercase text-white dark:bg-white dark:text-[var(--brand-ink)]"
              >
                Save Report Definition
              </button>
            </div>
            {compatMessage && <p className="text-xs font-semibold opacity-80">{compatMessage}</p>}
          </div>
        )}

        {/* Active Historical Report Results */}
        {activeReport && subView !== "realtime" && subView !== "cross_platform" && (
          <div data-testid="ga4-report-results" className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
              <span className="font-bold">
                Report: {activeReport.category} · Property {activeReport.property_name} (
                {activeReport.currency_code} · {activeReport.time_zone})
              </span>
              <span className="opacity-75">
                Core Tokens Consumed: {activeReport.quota.core_tokens_consumed ?? 1} · Remaining:{" "}
                {activeReport.quota.core_tokens_remaining ?? "N/A"}
              </span>
            </div>
            {activeReport.metadata?.subjectToThresholding && (
              <p className="rounded bg-amber-100 px-3 py-2 text-xs font-semibold text-amber-900 dark:bg-amber-950/50 dark:text-amber-200">
                Thresholding Notice: Google Signals thresholding applied; some low-volume rows may be
                suppressed.
              </p>
            )}
            <DataTable
              testId="ga4-active-report-table"
              exportFilename="ga4-report"
              rows={activeReport.rows.map((row, idx) => ({ ...row, _idx: idx }))}
              rowKey={(row) => String(row._idx)}
              columns={[
                ...activeReport.dimensions.map((d) => ({
                  key: `dim-${d}`,
                  header: d,
                  exportValue: (row: { dimensions: Record<string, string> }) =>
                    row.dimensions[d] ?? "",
                  render: (row: { dimensions: Record<string, string> }) => (
                    <span className="font-medium">{row.dimensions[d] ?? ""}</span>
                  ),
                })),
                ...activeReport.metrics.map((m) => ({
                  key: `met-${m}`,
                  header: m,
                  exportValue: (row: { metrics: Record<string, string | number> }) =>
                    row.metrics[m] ?? "0",
                  render: (row: { metrics: Record<string, string | number> }) => (
                    <span className="font-mono">{row.metrics[m] ?? "0"}</span>
                  ),
                })),
              ]}
            />
          </div>
        )}

        {/* Realtime Isolated View */}
        {subView === "realtime" && realtimeReport && (
          <div
            data-testid="ga4-realtime-panel"
            className="space-y-3 rounded-[6px] border-2 border-[var(--brand-primary)]/40 p-4"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h4 className="text-sm font-bold text-[var(--brand-primary)]">
                REALTIME ANALYTICS (TRAILING {realtimeReport.window_minutes ?? 30} MINUTES ONLY)
              </h4>
              <span className="text-xs font-semibold opacity-75">
                {realtimeReport.freshness_notice}
              </span>
            </div>
            <DataTable
              testId="ga4-realtime-table"
              exportFilename="ga4-realtime"
              rows={realtimeReport.rows.map((row, idx) => ({ ...row, _idx: idx }))}
              rowKey={(row) => String(row._idx)}
              columns={[
                ...realtimeReport.dimensions.map((d) => ({
                  key: `realtime-dim-${d}`,
                  header: d,
                  exportValue: (row: { dimensions: Record<string, string> }) =>
                    row.dimensions[d] ?? "",
                  render: (row: { dimensions: Record<string, string> }) =>
                    row.dimensions[d] ?? "",
                })),
                ...realtimeReport.metrics.map((m) => ({
                  key: `realtime-metric-${m}`,
                  header: m,
                  exportValue: (row: { metrics: Record<string, string | number> }) =>
                    row.metrics[m] ?? "0",
                  render: (row: { metrics: Record<string, string | number> }) => (
                    <span className="font-mono font-bold">{row.metrics[m] ?? "0"}</span>
                  ),
                })),
              ]}
            />
          </div>
        )}

        {/* Google Ads Attribution Relationship Comparison */}
        {adsAttribution && subView === "acquisition" && (
          <div
            data-testid="ga4-google-ads-attribution"
            className="mt-6 rounded-[6px] border border-[var(--brand-ink)]/15 p-4 text-xs dark:border-white/20"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h4 className="text-sm font-bold">
                Linked Google Ads & GA4 Attribution Comparison
              </h4>
              <StatusBadge
                status={adsAttribution.is_google_ads_linked ? "LINKED" : "UNLINKED"}
              />
            </div>
            <p className="mt-1 opacity-80">{adsAttribution.attribution_disclaimer}</p>
            <p className="mt-1 font-semibold">
              Linked Customer IDs:{" "}
              {adsAttribution.linked_google_ads_customer_ids.join(", ") || "None discovered"} ·
              Matched SocionAI Campaigns: {adsAttribution.socionai_google_ads_campaigns.length}
            </p>
          </div>
        )}

        {/* 10-Platform SocionAI Normalized Analytics Summary */}
        {subView === "cross_platform" && crossPlatform && (
          <div
            data-testid="ga4-cross-platform-panel"
            className="space-y-3 rounded-[6px] border border-[var(--brand-ink)]/15 p-4 text-xs dark:border-white/20"
          >
            <h4 className="text-sm font-bold">
              Cross-Platform SocionAI Normalized Analytics Contract (10 Providers)
            </h4>
            <p className="opacity-75">{crossPlatform.aggregation_policy}</p>
            <p className="font-semibold">
              Providers: {crossPlatform.providers_covered.join(", ")}
            </p>
            <p className="opacity-70">Normalized Records Returned: {crossPlatform.records.length}</p>
          </div>
        )}

        {csvPreview && (
          <pre className="mt-4 overflow-x-auto rounded bg-[var(--brand-ink)] p-3 text-xs text-white">
            {csvPreview}
          </pre>
        )}
      </PulseCard>
    </div>
  );
}
