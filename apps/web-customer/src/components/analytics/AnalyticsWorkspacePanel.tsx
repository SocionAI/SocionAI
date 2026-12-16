"use client";

import type {
  AgencyMultiLocationResponse,
  AiInsightDTO,
  AnalyticsSettingsDTO,
  CampaignAnalyticsResponse,
  ContentPerformanceResponse,
  PlatformReportResponse,
  ReportDefinitionDTO,
  ReportExecutionDTO,
  ReportTemplateDTO,
  ScheduledReportDTO,
  UnifiedDashboardResponse,
} from "@damco/ts-types";
import {
  AnalyticsMetricCard,
  BreakdownBarChart,
  DataTable,
  FormErrorBanner,
  ProviderBrandIcon,
  PulseCard,
  ResponsiveTrendChart,
  StatusBadge,
  apiRequest,
  resolveApiBaseUrl,
} from "@damco/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useMemo, useState } from "react";
import { useCustomerSessionStore } from "@/store/session";

type SubView =
  | "unified"
  | "platforms"
  | "campaigns"
  | "content"
  | "agency"
  | "reports";

const PLATFORMS: Array<{ key: string; label: string }> = [
  { key: "gbp", label: "Google Business" },
  { key: "facebook", label: "Facebook" },
  { key: "instagram", label: "Instagram" },
  { key: "linkedin", label: "LinkedIn" },
  { key: "x", label: "X (Twitter)" },
  { key: "youtube", label: "YouTube" },
  { key: "pinterest", label: "Pinterest" },
  { key: "whatsapp", label: "WhatsApp" },
  { key: "google_ads", label: "Google Ads" },
  { key: "google_analytics", label: "Google Analytics 4" },
];

const TIMEZONES = [
  "UTC",
  "America/New_York",
  "America/Chicago",
  "America/Los_Angeles",
  "Europe/London",
  "Asia/Kolkata",
];

const REPORT_METRICS = [
  "impressions",
  "reach",
  "engagement",
  "engagement_rate",
  "followers",
  "followers_gained",
  "profile_views",
  "website_clicks",
  "clicks",
  "calls",
  "direction_requests",
  "reviews_count",
  "average_review_rating",
  "sessions",
  "users",
  "leads",
  "conversions",
  "spend",
  "cpc",
  "cpl",
  "roas",
];

export function AnalyticsWorkspacePanel(): React.ReactElement {
  const accessToken = useCustomerSessionStore((s) => s.accessToken);
  const activeOrgId = useCustomerSessionStore((s) => s.activeOrgId);
  const user = useCustomerSessionStore((s) => s.user);
  const queryClient = useQueryClient();

  const [subView, setSubView] = useState<SubView>("unified");
  const [preset, setPreset] = useState<string>("last_30d");
  const [customStart, setCustomStart] = useState<string>("");
  const [customEnd, setCustomEnd] = useState<string>("");
  const [timezoneName, setTimezoneName] = useState<string>("UTC");
  const [comparePrevious, setComparePrevious] = useState<boolean>(true);
  const [selectedPlatforms, setSelectedPlatforms] = useState<string[]>([]);
  const [trendMetric, setTrendMetric] = useState<string>("impressions");
  const [activePlatform, setActivePlatform] = useState<string>("gbp");

  // Builder state
  const [reportName, setReportName] = useState<string>("Custom Omnichannel BI Report");
  const [selectedTemplate, setSelectedTemplate] = useState<string>("monthly_marketing_performance");
  const [builderPlatforms, setBuilderPlatforms] = useState<string[]>(["gbp", "facebook", "google_ads"]);
  const [builderMetrics, setBuilderMetrics] = useState<string[]>([
    "impressions",
    "engagement",
    "clicks",
    "conversions",
    "spend",
  ]);
  const [builderViz, setBuilderViz] = useState<string>("line_chart");
  const [previewData, setPreviewData] = useState<{
    title: string;
    start_date: string;
    end_date: string;
    rows: Array<Record<string, unknown>>;
  } | null>(null);

  // Schedule state
  const [schedReportId, setSchedReportId] = useState<string>("");
  const [schedName, setSchedName] = useState<string>("Weekly Executive Digest");
  const [schedFreq, setSchedFreq] = useState<string>("WEEKLY");
  const [schedFormat, setSchedFormat] = useState<string>("PDF");
  const [schedEmail, setSchedEmail] = useState<string>(user?.email || "");

  const [actionBusy, setActionBusy] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionSuccess, setActionSuccess] = useState<string | null>(null);

  const dateQueryString = useMemo(() => {
    const params = new URLSearchParams();
    params.set("preset", preset);
    params.set("timezone_name", timezoneName);
    params.set("compare_previous", String(comparePrevious));
    if (preset === "custom" && customStart && customEnd) {
      params.set("start_date", customStart);
      params.set("end_date", customEnd);
    }
    for (const p of selectedPlatforms) {
      params.append("platforms", p);
    }
    return params.toString();
  }, [preset, customStart, customEnd, timezoneName, comparePrevious, selectedPlatforms]);

  const unifiedQuery = useQuery({
    queryKey: ["analytics-unified", activeOrgId, dateQueryString],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<UnifiedDashboardResponse>(
          `/api/v1/analytics/dashboard?${dateQueryString}`,
          { accessToken, organizationId: activeOrgId },
        )
      ).data,
  });

  const platformQuery = useQuery({
    queryKey: ["analytics-platform", activeOrgId, activePlatform, preset, timezoneName, customStart, customEnd],
    enabled: Boolean(user && activeOrgId && subView === "platforms"),
    queryFn: async () => {
      const p = new URLSearchParams({ preset, timezone_name: timezoneName });
      if (preset === "custom" && customStart && customEnd) {
        p.set("start_date", customStart);
        p.set("end_date", customEnd);
      }
      return (
        await apiRequest<PlatformReportResponse>(
          `/api/v1/analytics/platforms/${activePlatform}?${p.toString()}`,
          { accessToken, organizationId: activeOrgId },
        )
      ).data;
    },
  });

  const campaignsQuery = useQuery({
    queryKey: ["analytics-campaigns", activeOrgId, preset, timezoneName],
    enabled: Boolean(user && activeOrgId && subView === "campaigns"),
    queryFn: async () =>
      (
        await apiRequest<CampaignAnalyticsResponse>(
          `/api/v1/analytics/campaigns?preset=${preset}&timezone_name=${encodeURIComponent(timezoneName)}&page=1&page_size=20`,
          { accessToken, organizationId: activeOrgId },
        )
      ).data,
  });

  const contentQuery = useQuery({
    queryKey: ["analytics-content", activeOrgId, preset, timezoneName],
    enabled: Boolean(user && activeOrgId && subView === "content"),
    queryFn: async () =>
      (
        await apiRequest<ContentPerformanceResponse>(
          `/api/v1/analytics/content?preset=${preset}&timezone_name=${encodeURIComponent(timezoneName)}`,
          { accessToken, organizationId: activeOrgId },
        )
      ).data,
  });

  const agencyLocQuery = useQuery({
    queryKey: ["analytics-agency-loc", activeOrgId, preset, timezoneName],
    enabled: Boolean(user && activeOrgId && subView === "agency"),
    queryFn: async () =>
      (
        await apiRequest<AgencyMultiLocationResponse>(
          `/api/v1/analytics/agency-locations?preset=${preset}&timezone_name=${encodeURIComponent(timezoneName)}`,
          { accessToken, organizationId: activeOrgId },
        )
      ).data,
  });

  const insightsQuery = useQuery({
    queryKey: ["analytics-ai-insights", activeOrgId],
    enabled: Boolean(user && activeOrgId && subView === "unified"),
    queryFn: async () =>
      (
        await apiRequest<AiInsightDTO[]>(`/api/v1/analytics/insights?limit=5`, {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const settingsQuery = useQuery({
    queryKey: ["analytics-settings", activeOrgId],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<AnalyticsSettingsDTO>(`/api/v1/analytics/settings`, {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const templatesQuery = useQuery({
    queryKey: ["bi-report-templates", activeOrgId],
    enabled: Boolean(user && activeOrgId && subView === "reports"),
    queryFn: async () =>
      (
        await apiRequest<ReportTemplateDTO[]>(`/api/v1/reports/templates`, {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const savedReportsQuery = useQuery({
    queryKey: ["bi-saved-reports", activeOrgId],
    enabled: Boolean(user && activeOrgId && subView === "reports"),
    queryFn: async () =>
      (
        await apiRequest<ReportDefinitionDTO[]>(`/api/v1/reports?page=1&page_size=20`, {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const executionsQuery = useQuery({
    queryKey: ["bi-report-executions", activeOrgId],
    enabled: Boolean(user && activeOrgId && subView === "reports"),
    queryFn: async () =>
      (
        await apiRequest<ReportExecutionDTO[]>(`/api/v1/reports/executions?page=1&page_size=20`, {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const schedulesQuery = useQuery({
    queryKey: ["bi-report-schedules", activeOrgId],
    enabled: Boolean(user && activeOrgId && subView === "reports"),
    queryFn: async () =>
      (
        await apiRequest<ScheduledReportDTO[]>(`/api/v1/reports/schedules?page=1&page_size=20`, {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const runAction = async (key: string, fn: () => Promise<void>) => {
    setActionBusy(key);
    setActionError(null);
    setActionSuccess(null);
    try {
      await fn();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Operation failed.");
    } finally {
      setActionBusy(null);
    }
  };

  const handleSyncNow = () =>
    runAction("sync", async () => {
      await apiRequest(`/api/v1/analytics/sync`, {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          preset,
          timezone_name: timezoneName,
          start_date: preset === "custom" && customStart ? customStart : null,
          end_date: preset === "custom" && customEnd ? customEnd : null,
        },
      });
      await queryClient.invalidateQueries({ queryKey: ["analytics-unified", activeOrgId] });
      await queryClient.invalidateQueries({ queryKey: ["analytics-platform", activeOrgId] });
      setActionSuccess("Analytics rollup synchronization completed.");
    });

  const handleToggleAiInsights = (enabled: boolean) =>
    runAction("ai-toggle", async () => {
      await apiRequest(`/api/v1/analytics/settings`, {
        method: "PATCH",
        accessToken,
        organizationId: activeOrgId,
        body: { ai_insights_enabled: enabled },
      });
      await queryClient.invalidateQueries({ queryKey: ["analytics-settings", activeOrgId] });
      setActionSuccess(`AI Insights ${enabled ? "enabled" : "disabled"}.`);
    });

  const handleGenerateInsight = () =>
    runAction("ai-gen", async () => {
      await apiRequest(`/api/v1/analytics/insights/generate`, {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          preset,
          timezone_name: timezoneName,
          start_date: preset === "custom" && customStart ? customStart : null,
          end_date: preset === "custom" && customEnd ? customEnd : null,
        },
      });
      await queryClient.invalidateQueries({ queryKey: ["analytics-ai-insights", activeOrgId] });
      setActionSuccess("AI summary generated from verified analytics data.");
    });

  const handleApplyTemplate = (templateKey: string) => {
    setSelectedTemplate(templateKey);
    const tmpl = (templatesQuery.data || []).find((t) => t.template_key === templateKey);
    if (!tmpl) return;
    setReportName(tmpl.name);
    const cfg = tmpl.default_config_json || {};
    if (Array.isArray(cfg.platforms)) setBuilderPlatforms(cfg.platforms as string[]);
    if (Array.isArray(cfg.metrics)) setBuilderMetrics(cfg.metrics as string[]);
  };

  const handlePreviewReport = () =>
    runAction("preview", async () => {
      const res = await apiRequest<{
        title: string;
        start_date: string;
        end_date: string;
        rows: Array<Record<string, unknown>>;
      }>(`/api/v1/reports/preview?title=${encodeURIComponent(reportName)}`, {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          date_preset: preset,
          timezone_name: timezoneName,
          compare_previous_period: comparePrevious,
          platforms: builderPlatforms,
          metrics: builderMetrics,
          dimensions: ["date", "platform"],
          sections: [
            {
              id: "main_section",
              title: reportName,
              visualization: builderViz,
              order: 1,
              metrics: builderMetrics,
            },
          ],
        },
      });
      setPreviewData(res.data);
    });

  const handleSaveReport = () =>
    runAction("save-report", async () => {
      const res = await apiRequest<ReportDefinitionDTO>(`/api/v1/reports`, {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          name: reportName,
          template_key: selectedTemplate || null,
          config: {
            date_preset: preset,
            timezone_name: timezoneName,
            compare_previous_period: comparePrevious,
            platforms: builderPlatforms,
            metrics: builderMetrics,
            dimensions: ["date", "platform"],
            sections: [
              {
                id: "main_section",
                title: reportName,
                visualization: builderViz,
                order: 1,
                metrics: builderMetrics,
              },
            ],
          },
        },
      });
      setSchedReportId(res.data.id);
      await queryClient.invalidateQueries({ queryKey: ["bi-saved-reports", activeOrgId] });
      setActionSuccess(`Saved custom report '${res.data.name}'.`);
    });

  const handleExportReport = (reportId: string, format: "PDF" | "XLSX" | "CSV") =>
    runAction(`export-${format}`, async () => {
      await apiRequest<ReportExecutionDTO>(`/api/v1/reports/${reportId}/export`, {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: { export_format: format },
      });
      await queryClient.invalidateQueries({ queryKey: ["bi-report-executions", activeOrgId] });
      setActionSuccess(`${format} report export queued and generated.`);
    });

  const handleDownloadExecution = (exec: ReportExecutionDTO) =>
    runAction(`dl-${exec.id}`, async () => {
      const headers: Record<string, string> = {};
      if (accessToken) headers.Authorization = `Bearer ${accessToken}`;
      if (activeOrgId) headers["X-Organization-ID"] = activeOrgId;
      const resp = await fetch(
        `${resolveApiBaseUrl()}/api/v1/reports/executions/${exec.id}/download`,
        { credentials: "include", headers },
      );
      if (!resp.ok) {
        throw new Error(`Download failed (${resp.status})`);
      }
      const blob = await resp.blob();
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = exec.filename;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
    });

  const handleCreateSchedule = () =>
    runAction("create-sched", async () => {
      const targetReport = schedReportId || savedReportsQuery.data?.[0]?.id;
      if (!targetReport) {
        throw new Error("Save or select a custom report first.");
      }
      await apiRequest(`/api/v1/reports/schedules`, {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          report_definition_id: targetReport,
          name: schedName,
          frequency: schedFreq,
          timezone_name: timezoneName,
          export_format: schedFormat,
          recipients: [
            {
              recipient_type: "USER",
              user_id: user?.id ?? null,
              email: schedEmail || user?.email,
            },
          ],
        },
      });
      await queryClient.invalidateQueries({ queryKey: ["bi-report-schedules", activeOrgId] });
      setActionSuccess("Recurring BI report delivery schedule created.");
    });

  const unified = unifiedQuery.data;

  return (
    <div className="space-y-6" data-testid="analytics-bi-workspace">
      <PulseCard
        variant="hero"
        eyebrow="ENTERPRISE INTELLIGENCE"
        title="Consolidated Analytics, BI & Custom Reporting"
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="Date Range Preset"
              data-testid="analytics-preset-select"
              value={preset}
              onChange={(e) => setPreset(e.target.value)}
              className="rounded-[6px] border border-[#E5DDD2] bg-[#FAF8F5] px-2.5 py-1.5 text-xs font-bold dark:border-[#3A2E25] dark:bg-[#26201A]"
            >
              <option value="last_7d">Last 7 Days</option>
              <option value="last_14d">Last 14 Days</option>
              <option value="last_30d">Last 30 Days</option>
              <option value="last_90d">Last 90 Days</option>
              <option value="month_to_date">Month to Date</option>
              <option value="quarter_to_date">Quarter to Date</option>
              <option value="year_to_date">Year to Date</option>
              <option value="custom">Custom Range</option>
            </select>
            <select
              aria-label="Reporting Timezone"
              data-testid="analytics-tz-select"
              value={timezoneName}
              onChange={(e) => setTimezoneName(e.target.value)}
              className="rounded-[6px] border border-[#E5DDD2] bg-[#FAF8F5] px-2.5 py-1.5 text-xs font-bold dark:border-[#3A2E25] dark:bg-[#26201A]"
            >
              {TIMEZONES.map((tz) => (
                <option key={tz} value={tz}>
                  {tz}
                </option>
              ))}
            </select>
            <label className="inline-flex items-center gap-1.5 text-xs font-semibold">
              <input
                type="checkbox"
                checked={comparePrevious}
                onChange={(e) => setComparePrevious(e.target.checked)}
              />
              Compare Prior Period
            </label>
            <button
              type="button"
              data-testid="analytics-sync-btn"
              disabled={actionBusy === "sync"}
              onClick={() => void handleSyncNow()}
              className="rounded-[6px] bg-[#E32200] px-3 py-1.5 text-xs font-bold uppercase tracking-wider text-white hover:bg-[#94122C]"
            >
              {actionBusy === "sync" ? "Syncing..." : "Sync Metrics"}
            </button>
          </div>
        }
      
        hint={{
          what: "Displays and manages consolidated analytics, bi & custom reporting controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes consolidated analytics, bi & custom reporting governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
        {preset === "custom" && (
          <div className="mb-4 flex flex-wrap items-center gap-3 rounded-[8px] border border-[#E5DDD2] bg-[#FAF8F5] p-3 text-xs dark:border-[#3A2E25] dark:bg-[#1E1813]">
            <label className="font-bold">
              Start:
              <input
                type="date"
                value={customStart}
                onChange={(e) => setCustomStart(e.target.value)}
                className="ml-2 rounded border px-2 py-1 dark:bg-[#26201A]"
              />
            </label>
            <label className="font-bold">
              End:
              <input
                type="date"
                value={customEnd}
                onChange={(e) => setCustomEnd(e.target.value)}
                className="ml-2 rounded border px-2 py-1 dark:bg-[#26201A]"
              />
            </label>
          </div>
        )}

        <div className="flex flex-wrap gap-2 border-b border-[#E5DDD2] pb-3 dark:border-[#2E2720]">
          {(
            [
              ["unified", "Unified Overview"],
              ["platforms", "Platform Reports"],
              ["campaigns", "Campaign BI"],
              ["content", "Content Performance"],
              ["agency", "Agency & Locations"],
              ["reports", "Report Builder & Schedules"],
            ] as Array<[SubView, string]>
          ).map(([id, label]) => (
            <button
              key={id}
              type="button"
              data-testid={`analytics-subtab-${id}`}
              onClick={() => setSubView(id)}
              className={`rounded-[6px] px-3 py-1.5 text-xs font-bold uppercase tracking-wider ${
                subView === id
                  ? "bg-[#100D08] text-white dark:bg-white dark:text-[#100D08]"
                  : "bg-[#FBEEDB] text-[#100D08] hover:border-[#E32200] dark:bg-[#26201A] dark:text-white"
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        <div className="mt-3 space-y-2">
          <FormErrorBanner message={actionError} />
          {actionSuccess && (
            <p className="rounded-[6px] bg-emerald-100 px-3 py-2 text-xs font-bold text-emerald-900 dark:bg-emerald-950/60 dark:text-emerald-200">
              {actionSuccess}
            </p>
          )}
        </div>
      </PulseCard>

      {subView === "unified" && (
        <div className="space-y-6">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-bold uppercase opacity-75">Platform Filters:</span>
            {PLATFORMS.map((p) => {
              const active = selectedPlatforms.includes(p.key);
              return (
                <button
                  key={p.key}
                  type="button"
                  onClick={() =>
                    setSelectedPlatforms((prev) =>
                      prev.includes(p.key) ? prev.filter((k) => k !== p.key) : [...prev, p.key],
                    )
                  }
                  className={`rounded-full border px-3 py-1 text-xs font-semibold ${
                    active
                      ? "border-[#E32200] bg-[#E32200] text-white"
                      : "border-[#E5DDD2] bg-[#FFFFFF] dark:border-[#3A2E25] dark:bg-[#1E1813]"
                  }`}
                >
                  {p.label}
                </button>
              );
            })}
            {selectedPlatforms.length > 0 && (
              <button
                type="button"
                onClick={() => setSelectedPlatforms([])}
                className="text-xs font-bold text-[#E32200] underline"
              >
                Reset
              </button>
            )}
          </div>

          {unified?.mixed_currencies_detected && (
            <div className="rounded-[8px] border border-amber-400 bg-amber-50 p-3 text-xs font-semibold text-amber-950 dark:bg-amber-950/40 dark:text-amber-200">
              Multiple account currencies were detected across connected channels. Financial spend
              and ROAS remain unaggregated until you filter to a single currency/account.
            </div>
          )}

          {unifiedQuery.isLoading ? (
            <p className="text-sm opacity-75">Loading consolidated analytics...</p>
          ) : unified ? (
            <>
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                {unified.cards.map((card) => (
                  <AnalyticsMetricCard key={card.metric_key} card={card} />
                ))}
              </div>

              <div className="grid gap-6 lg:grid-cols-2">
                <div className="space-y-2">
                  <div className="flex items-center justify-end gap-2">
                    <span className="text-xs font-bold opacity-75">Chart Metric:</span>
                    <select
                      aria-label="Trend Metric"
                      value={trendMetric}
                      onChange={(e) => setTrendMetric(e.target.value)}
                      className="rounded border border-[#E5DDD2] px-2 py-1 text-xs font-bold dark:border-[#3A2E25] dark:bg-[#26201A]"
                    >
                      <option value="impressions">Impressions</option>
                      <option value="engagement">Engagements</option>
                      <option value="clicks">Clicks</option>
                      <option value="sessions">Sessions</option>
                      <option value="conversions">Conversions</option>
                    </select>
                  </div>
                  <ResponsiveTrendChart
                    title={`Daily Trend (${unified.start_date} to ${unified.end_date})`}
                    points={unified.time_series}
                    metricKey={trendMetric}
                    showPrevious={comparePrevious}
                  />
                </div>

                <BreakdownBarChart
                  title="Channel Impressions Comparison"
                  items={unified.platform_breakdown.map((pb) => ({
                    label: pb.display_name,
                    value: pb.impressions,
                    secondaryLabel: pb.availability_status,
                  }))}
                />
              </div>

              <PulseCard
                variant="cream"
                eyebrow="AI ANALYST"
                title="Grounded AI Performance Insights"
                actions={
                  <div className="flex items-center gap-2">
                    <label className="inline-flex items-center gap-1.5 text-xs font-bold">
                      <input
                        type="checkbox"
                        checked={Boolean(settingsQuery.data?.ai_insights_enabled ?? true)}
                        disabled={actionBusy === "ai-toggle"}
                        onChange={(e) => void handleToggleAiInsights(e.target.checked)}
                      />
                      AI Insights Enabled
                    </label>
                    <button
                      type="button"
                      data-testid="generate-ai-insight-btn"
                      disabled={
                        actionBusy === "ai-gen" || settingsQuery.data?.ai_insights_enabled === false
                      }
                      onClick={() => void handleGenerateInsight()}
                      className="rounded-[6px] bg-[#100D08] px-3 py-1.5 text-xs font-bold uppercase text-white hover:bg-[#E32200] disabled:opacity-50 dark:bg-white dark:text-[#100D08]"
                    >
                      {actionBusy === "ai-gen" ? "Analyzing..." : "Generate AI Insight"}
                    </button>
                  </div>
                }
              
        hint={{
          what: "Displays and manages grounded ai performance insights controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes grounded ai performance insights governance and day-to-day workflow execution.",
        }}
      >
                {(insightsQuery.data || []).length === 0 ? (
                  <p className="text-xs opacity-75">
                    No AI insights generated yet. Select Generate AI Insight to analyze verified
                    metrics with explicit reporting-period citations and zero auto-spend/auto-publish.
                  </p>
                ) : (
                  <div className="space-y-4">
                    {(insightsQuery.data || []).slice(0, 2).map((ins) => (
                      <div
                        key={ins.id}
                        className="rounded-[8px] border border-[#E5DDD2] bg-[#FFFFFF] p-4 dark:border-[#3A2E25] dark:bg-[#181410]"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="text-xs font-bold text-[#94122C] dark:text-[#FF9408]">
                            Period: {ins.period_start} to {ins.period_end}
                          </span>
                          <span className="text-[11px] opacity-70">
                            {ins.ai_provider_key} ({ins.model_key}) ·{" "}
                            {ins.prompt_tokens + ins.completion_tokens} tokens
                          </span>
                        </div>
                        <p className="mt-2 text-sm font-semibold">{ins.summary_text}</p>
                        <div className="mt-3 grid gap-3 sm:grid-cols-2">
                          <div>
                            <p className="text-[11px] font-bold uppercase opacity-70">
                              Verified Metric Facts
                            </p>
                            <ul className="mt-1 list-disc space-y-1 pl-4 text-xs">
                              {ins.observations_json.slice(0, 4).map((obs, idx) => (
                                <li key={idx}>{String(obs.fact || "")}</li>
                              ))}
                            </ul>
                          </div>
                          <div>
                            <p className="text-[11px] font-bold uppercase opacity-70">
                              Recommendations (Human Review Required)
                            </p>
                            <ul className="mt-1 list-disc space-y-1 pl-4 text-xs">
                              {ins.recommendations_json.slice(0, 3).map((rec, idx) => (
                                <li key={idx}>{String(rec.action || "")}</li>
                              ))}
                            </ul>
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </PulseCard>

              <PulseCard eyebrow="TELEMETRY FRESHNESS" title="Provider Connectivity & Sync Health"
        hint={{
          what: "Displays and manages provider connectivity & sync health controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes provider connectivity & sync health governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
                <DataTable
                  testId="analytics-provider-freshness-table"
                  exportFilename="analytics-provider-freshness"
                  rows={unified.freshness}
                  rowKey={(f) => f.provider_key}
                  columns={[
                    {
                      key: "display_name",
                      header: "Platform",
                      exportValue: (f) => f.display_name,
                      render: (f) => (
                        <div className="flex items-center gap-2 font-bold">
                          <ProviderBrandIcon providerKey={f.provider_key} size="sm" />
                          <span>{f.display_name}</span>
                        </div>
                      ),
                    },
                    {
                      key: "availability_status",
                      header: "Availability Status",
                      exportValue: (f) => f.availability_status,
                      render: (f) => <StatusBadge status={f.availability_status} />,
                    },
                    {
                      key: "last_synced_at",
                      header: "Last Synced",
                      exportValue: (f) =>
                        f.last_synced_at
                          ? new Date(f.last_synced_at).toLocaleString()
                          : "Never synced",
                      render: (f) => (
                        <span className="opacity-80">
                          {f.last_synced_at
                            ? new Date(f.last_synced_at).toLocaleString()
                            : "Never synced"}
                        </span>
                      ),
                    },
                    {
                      key: "notes",
                      header: "Notes / API Limits",
                      exportValue: (f) => f.last_error || f.unsupported_notes || "OK",
                      render: (f) => (
                        <span className="opacity-75">
                          {f.last_error || f.unsupported_notes || "OK"}
                        </span>
                      ),
                    },
                  ]}
                />
              </PulseCard>
            </>
          ) : null}
        </div>
      )}

      {subView === "platforms" && (
        <div className="space-y-6">
          <div className="flex flex-wrap gap-2">
            {PLATFORMS.map((p) => (
              <button
                key={p.key}
                type="button"
                data-testid={`platform-report-btn-${p.key}`}
                onClick={() => setActivePlatform(p.key)}
                className={`rounded-[6px] border px-3 py-1.5 text-xs font-bold ${
                  activePlatform === p.key
                    ? "border-[#E32200] bg-[#E32200] text-white"
                    : "border-[#E5DDD2] bg-[#FFFFFF] dark:border-[#3A2E25] dark:bg-[#1E1813]"
                }`}
              >
                {p.label}
              </button>
            ))}
          </div>

          {platformQuery.isLoading ? (
            <p className="text-sm opacity-75">Loading {activePlatform} report...</p>
          ) : platformQuery.data ? (
            <>
              <PulseCard
                eyebrow="PLATFORM REPORT"
                title={platformQuery.data.display_name}
                actions={<StatusBadge status={platformQuery.data.availability_status} />}
              
        hint={{
          what: "Displays and manages platform report controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes platform report governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
                <p className="text-xs opacity-80">
                  {platformQuery.data.unsupported_notes || "Verified provider capability metrics."}
                </p>
                {platformQuery.data.status_reason && (
                  <p className="mt-2 rounded bg-amber-50 p-2 text-xs font-semibold text-amber-900 dark:bg-amber-950/40 dark:text-amber-200">
                    {platformQuery.data.status_reason}
                  </p>
                )}
              </PulseCard>

              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                {platformQuery.data.cards.map((card) => (
                  <AnalyticsMetricCard key={card.metric_key} card={card} />
                ))}
              </div>

              {platformQuery.data.cards[0] && (
                <ResponsiveTrendChart
                  title={`${platformQuery.data.display_name} Daily Trend`}
                  points={platformQuery.data.time_series}
                  metricKey={platformQuery.data.cards[0].metric_key}
                />
              )}

              {platformQuery.data.breakdown_rows.length > 0 && (() => {
                const cols = Object.keys(platformQuery.data.breakdown_rows[0] ?? {});
                return (
                  <PulseCard eyebrow="BREAKDOWN" title="Granular Platform Dimensions"
        hint={{
          what: "Displays and manages granular platform dimensions controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes granular platform dimensions governance and day-to-day workflow execution.",
        }}
      >
                    <div className="overflow-x-auto">
                      <table className="w-full text-left text-xs">
                        <thead>
                          <tr className="border-b border-[#E5DDD2] dark:border-[#2E2720]">
                            {cols.map((col) => (
                              <th key={col} className="py-2 pr-3 uppercase">
                                {col.replace(/_/g, " ")}
                              </th>
                            ))}
                          </tr>
                        </thead>
                        <tbody>
                          {platformQuery.data.breakdown_rows.map((row, idx) => (
                            <tr
                              key={idx}
                              className="border-b border-[#E5DDD2]/50 dark:border-[#2E2720]/50"
                            >
                              {cols.map((col) => (
                                <td key={col} className="py-2 pr-3">
                                  {row[col] !== null && row[col] !== undefined
                                    ? String(row[col])
                                    : "N/A"}
                                </td>
                              ))}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </PulseCard>
                );
              })()}

              {platformQuery.data.top_items.length > 0 && (() => {
                const cols = Object.keys(platformQuery.data.top_items[0] ?? {});
                return (
                  <PulseCard eyebrow="TOP ITEMS" title="Top Queries, Videos & Content Items"
        hint={{
          what: "Displays and manages top queries, videos & content items controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes top queries, videos & content items governance and day-to-day workflow execution.",
        }}
      >
                    <div className="overflow-x-auto">
                      <table className="w-full text-left text-xs">
                        <thead>
                          <tr className="border-b border-[#E5DDD2] dark:border-[#2E2720]">
                            {cols.map((col) => (
                              <th key={col} className="py-2 pr-3 uppercase">
                                {col.replace(/_/g, " ")}
                              </th>
                            ))}
                          </tr>
                        </thead>
                        <tbody>
                          {platformQuery.data.top_items.map((row, idx) => (
                            <tr
                              key={idx}
                              className="border-b border-[#E5DDD2]/50 dark:border-[#2E2720]/50"
                            >
                              {cols.map((col) => (
                                <td key={col} className="py-2 pr-3">
                                  {row[col] !== null && row[col] !== undefined
                                    ? String(row[col])
                                    : "N/A"}
                                </td>
                              ))}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </PulseCard>
                );
              })()}
            </>
          ) : null}
        </div>
      )}

      {subView === "campaigns" && (
        <div className="space-y-6">
          {campaignsQuery.isLoading ? (
            <p className="text-sm opacity-75">Loading campaign attribution BI...</p>
          ) : campaignsQuery.data ? (
            <>
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                {campaignsQuery.data.summary_cards.map((card) => (
                  <AnalyticsMetricCard key={card.metric_key} card={card} />
                ))}
              </div>
              <PulseCard
                eyebrow="CAMPAIGN PERFORMANCE"
                title="Budget vs Actual Spend, Leads & ROI (Read-Only)"
              
        hint={{
          what: "Displays and manages budget vs actual spend, leads & roi (read-only) controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes budget vs actual spend, leads & roi (read-only) governance and day-to-day workflow execution.",
          formula: "Net Total = SUM(Settled Line Items) - SUM(Applied Credits / Discounts)",
        }}
      >
                {campaignsQuery.data.items.length === 0 ? (
                  <p className="text-xs opacity-75">No campaigns matched this reporting period.</p>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="border-b border-[#E5DDD2] dark:border-[#2E2720]">
                          <th className="py-2 pr-3">Campaign</th>
                          <th className="py-2 pr-3">Status</th>
                          <th className="py-2 pr-3">Budget</th>
                          <th className="py-2 pr-3">Spend</th>
                          <th className="py-2 pr-3">Leads</th>
                          <th className="py-2 pr-3">Conversions</th>
                          <th className="py-2 pr-3">ROI</th>
                          <th className="py-2 pr-3">UTM Tags</th>
                        </tr>
                      </thead>
                      <tbody>
                        {campaignsQuery.data.items.map((item) => (
                          <tr
                            key={item.campaign_id}
                            className="border-b border-[#E5DDD2]/50 dark:border-[#2E2720]/50"
                          >
                            <td className="py-2 pr-3 font-bold">{item.name}</td>
                            <td className="py-2 pr-3">
                              <StatusBadge status={item.status} />
                            </td>
                            <td className="py-2 pr-3">
                              {item.budget_amount !== null && item.budget_amount !== undefined
                                ? `${item.budget_amount} ${item.currency_code || ""}`
                                : "N/A"}
                            </td>
                            <td className="py-2 pr-3">
                              {item.actual_spend !== null && item.actual_spend !== undefined
                                ? `${item.actual_spend} ${item.currency_code || ""}`
                                : "N/A"}
                            </td>
                            <td className="py-2 pr-3">{item.leads ?? "N/A"}</td>
                            <td className="py-2 pr-3">{item.conversions ?? "N/A"}</td>
                            <td className="py-2 pr-3">
                              {item.roi_percent !== null && item.roi_percent !== undefined
                                ? `${item.roi_percent}%`
                                : "Insufficient Data"}
                            </td>
                            <td className="py-2 pr-3">
                              {item.utm_breakdown.length} links
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </PulseCard>
            </>
          ) : null}
        </div>
      )}

      {subView === "content" && (
        <div className="space-y-6">
          {contentQuery.isLoading ? (
            <p className="text-sm opacity-75">Loading content performance...</p>
          ) : contentQuery.data ? (
            <>
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <div className="rounded-[10px] border border-[#E5DDD2] bg-[#FFFFFF] p-4 dark:border-[#2E2720] dark:bg-[#181410]">
                  <p className="text-xs font-bold uppercase opacity-70">Total Scheduled Items</p>
                  <p className="mt-1 text-2xl font-extrabold">{contentQuery.data.total_posts}</p>
                </div>
                <div className="rounded-[10px] border border-[#E5DDD2] bg-[#FFFFFF] p-4 dark:border-[#2E2720] dark:bg-[#181410]">
                  <p className="text-xs font-bold uppercase opacity-70">Published Posts</p>
                  <p className="mt-1 text-2xl font-extrabold">{contentQuery.data.published_posts}</p>
                </div>
                <div className="rounded-[10px] border border-[#E5DDD2] bg-[#FFFFFF] p-4 dark:border-[#2E2720] dark:bg-[#181410]">
                  <p className="text-xs font-bold uppercase opacity-70">Approved Items</p>
                  <p className="mt-1 text-2xl font-extrabold">{contentQuery.data.approved_posts}</p>
                </div>
                <div className="rounded-[10px] border border-[#E5DDD2] bg-[#FFFFFF] p-4 dark:border-[#2E2720] dark:bg-[#181410]">
                  <p className="text-xs font-bold uppercase opacity-70">Reuse Candidates</p>
                  <p className="mt-1 text-2xl font-extrabold">
                    {contentQuery.data.reuse_candidates.length}
                  </p>
                </div>
              </div>

              <div className="grid gap-6 lg:grid-cols-2">
                <BreakdownBarChart
                  title="Engagement by Content Type"
                  items={contentQuery.data.by_content_type.map((row) => ({
                    label: String(row.content_type || "POST"),
                    value: Number(row.engagement ?? row.posts ?? 0),
                    secondaryLabel: `${row.posts ?? 0} posts`,
                  }))}
                />
                <BreakdownBarChart
                  title="Publishing Activity by Hour (UTC)"
                  items={contentQuery.data.by_publish_hour.map((row) => ({
                    label: `${String(row.hour).padStart(2, "0")}:00`,
                    value: Number(row.posts ?? 0),
                  }))}
                />
              </div>

              <PulseCard
                eyebrow="TOP CONTENT & REUSE"
                title="Top Performing Content & Reuse Candidates (Manual Republish Only)"
              
        hint={{
          what: "Displays and manages top performing content & reuse candidates (manual republish only) controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes top performing content & reuse candidates (manual republish only) governance and day-to-day workflow execution.",
        }}
      >
                {contentQuery.data.top_performing.length === 0 ? (
                  <p className="text-xs opacity-75">
                    No post-level metrics recorded yet in this window.
                  </p>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="border-b border-[#E5DDD2] dark:border-[#2E2720]">
                          <th className="py-2 pr-3">Title</th>
                          <th className="py-2 pr-3">Format</th>
                          <th className="py-2 pr-3">Impressions</th>
                          <th className="py-2 pr-3">Engagements</th>
                          <th className="py-2 pr-3">Reuse Status</th>
                        </tr>
                      </thead>
                      <tbody>
                        {contentQuery.data.top_performing.map((item) => (
                          <tr
                            key={item.post_id}
                            className="border-b border-[#E5DDD2]/50 dark:border-[#2E2720]/50"
                          >
                            <td className="py-2 pr-3 font-bold">{item.title}</td>
                            <td className="py-2 pr-3">{item.content_type}</td>
                            <td className="py-2 pr-3">{item.impressions ?? "N/A"}</td>
                            <td className="py-2 pr-3">{item.engagement ?? "N/A"}</td>
                            <td className="py-2 pr-3">
                              <button
                                type="button"
                                onClick={() =>
                                  void runAction(`reuse-${item.post_id}`, async () => {
                                    await apiRequest(
                                      `/api/v1/analytics/content/${item.post_id}/reuse-candidate?is_reuse_candidate=${String(!item.is_reuse_candidate)}`,
                                      {
                                        method: "POST",
                                        accessToken,
                                        organizationId: activeOrgId,
                                      },
                                    );
                                    await queryClient.invalidateQueries({
                                      queryKey: ["analytics-content", activeOrgId],
                                    });
                                  })
                                }
                                className="rounded border border-[#E5DDD2] px-2 py-1 font-bold hover:border-[#E32200]"
                              >
                                {item.is_reuse_candidate ? "Marked for Reuse" : "Mark Reuse"}
                              </button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </PulseCard>
            </>
          ) : null}
        </div>
      )}

      {subView === "agency" && (
        <div className="space-y-6">
          {agencyLocQuery.isLoading ? (
            <p className="text-sm opacity-75">Loading agency & multi-location rollups...</p>
          ) : agencyLocQuery.data ? (
            <>
              <PulseCard eyebrow="CLIENT PORTFOLIO" title="Organization & Delegated Client Comparison"
        hint={{
          what: "Displays and manages organization & delegated client comparison controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes organization & delegated client comparison governance and day-to-day workflow execution.",
        }}
      >
                {agencyLocQuery.data.clients.length === 0 ? (
                  <p className="text-xs opacity-75">No authorized businesses or client organizations found.</p>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="border-b border-[#E5DDD2] dark:border-[#2E2720]">
                          <th className="py-2 pr-3">Business / Client</th>
                          <th className="py-2 pr-3">Scope</th>
                          <th className="py-2 pr-3">Impressions</th>
                          <th className="py-2 pr-3">Engagements</th>
                          <th className="py-2 pr-3">Conversions</th>
                          <th className="py-2 pr-3">Spend</th>
                        </tr>
                      </thead>
                      <tbody>
                        {agencyLocQuery.data.clients.map((c) => (
                          <tr
                            key={c.business_id}
                            className="border-b border-[#E5DDD2]/50 dark:border-[#2E2720]/50"
                          >
                            <td className="py-2 pr-3 font-bold">{c.business_name}</td>
                            <td className="py-2 pr-3">{c.relationship_type}</td>
                            <td className="py-2 pr-3">{c.impressions ?? "N/A"}</td>
                            <td className="py-2 pr-3">{c.engagement ?? "N/A"}</td>
                            <td className="py-2 pr-3">{c.conversions ?? "N/A"}</td>
                            <td className="py-2 pr-3">
                              {c.spend !== null && c.spend !== undefined
                                ? `${c.spend} ${c.currency_code || ""}`
                                : "N/A"}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </PulseCard>

              <PulseCard eyebrow="MULTI-LOCATION" title="Branch & Storefront Comparisons"
        hint={{
          what: "Displays and manages branch & storefront comparisons controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes branch & storefront comparisons governance and day-to-day workflow execution.",
        }}
      >
                {agencyLocQuery.data.locations.length === 0 ? (
                  <p className="text-xs opacity-75">No branch locations configured.</p>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="border-b border-[#E5DDD2] dark:border-[#2E2720]">
                          <th className="py-2 pr-3">Branch</th>
                          <th className="py-2 pr-3">City</th>
                          <th className="py-2 pr-3">Impressions</th>
                          <th className="py-2 pr-3">Calls</th>
                          <th className="py-2 pr-3">Directions</th>
                          <th className="py-2 pr-3">Reviews</th>
                        </tr>
                      </thead>
                      <tbody>
                        {agencyLocQuery.data.locations.map((loc) => (
                          <tr
                            key={loc.location_id}
                            className="border-b border-[#E5DDD2]/50 dark:border-[#2E2720]/50"
                          >
                            <td className="py-2 pr-3 font-bold">{loc.location_name}</td>
                            <td className="py-2 pr-3">{loc.city || "-"}</td>
                            <td className="py-2 pr-3">{loc.impressions ?? "N/A"}</td>
                            <td className="py-2 pr-3">{loc.calls ?? "N/A"}</td>
                            <td className="py-2 pr-3">{loc.direction_requests ?? "N/A"}</td>
                            <td className="py-2 pr-3">
                              {loc.reviews_count}{" "}
                              {loc.average_rating !== null && loc.average_rating !== undefined
                                ? `(${loc.average_rating}★)`
                                : ""}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </PulseCard>
            </>
          ) : null}
        </div>
      )}

      {subView === "reports" && (
        <div className="space-y-6">
          <PulseCard eyebrow="CUSTOM REPORT BUILDER" title="Configure, Preview & Save BI Reports"
        hint={{
          what: "Displays and manages configure, preview & save bi reports controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes configure, preview & save bi reports governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
            <div className="grid gap-4 md:grid-cols-3">
              <div>
                <label className="block text-xs font-bold uppercase opacity-75">Template</label>
                <select
                  aria-label="Report Template"
                  data-testid="bi-template-select"
                  value={selectedTemplate}
                  onChange={(e) => handleApplyTemplate(e.target.value)}
                  className="mt-1 w-full rounded-[6px] border border-[#E5DDD2] px-3 py-2 text-xs font-bold dark:border-[#3A2E25] dark:bg-[#26201A]"
                >
                  {(templatesQuery.data || []).map((t) => (
                    <option key={t.template_key} value={t.template_key}>
                      {t.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-bold uppercase opacity-75">Report Title</label>
                <input
                  type="text"
                  data-testid="bi-report-name-input"
                  value={reportName}
                  onChange={(e) => setReportName(e.target.value)}
                  className="mt-1 w-full rounded-[6px] border border-[#E5DDD2] px-3 py-2 text-xs dark:border-[#3A2E25] dark:bg-[#26201A]"
                />
              </div>
              <div>
                <label className="block text-xs font-bold uppercase opacity-75">
                  Primary Visualization
                </label>
                <select
                  aria-label="Primary Visualization"
                  value={builderViz}
                  onChange={(e) => setBuilderViz(e.target.value)}
                  className="mt-1 w-full rounded-[6px] border border-[#E5DDD2] px-3 py-2 text-xs font-bold dark:border-[#3A2E25] dark:bg-[#26201A]"
                >
                  <option value="metric_cards">Metric Cards</option>
                  <option value="line_chart">Line Trend Chart</option>
                  <option value="bar_chart">Comparison Bar Chart</option>
                  <option value="table">Detailed Table</option>
                </select>
              </div>
            </div>

            <div className="mt-4">
              <p className="text-xs font-bold uppercase opacity-75">Data Sources</p>
              <div className="mt-1.5 flex flex-wrap gap-2">
                {PLATFORMS.map((p) => {
                  const checked = builderPlatforms.includes(p.key);
                  return (
                    <label
                      key={p.key}
                      className="inline-flex items-center gap-1.5 rounded border border-[#E5DDD2] px-2 py-1 text-xs dark:border-[#3A2E25]"
                    >
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={(e) =>
                          setBuilderPlatforms((prev) =>
                            e.target.checked ? [...prev, p.key] : prev.filter((k) => k !== p.key),
                          )
                        }
                      />
                      {p.label}
                    </label>
                  );
                })}
              </div>
            </div>

            <div className="mt-4">
              <p className="text-xs font-bold uppercase opacity-75">Normalized Metrics</p>
              <div className="mt-1.5 flex flex-wrap gap-2">
                {REPORT_METRICS.map((mk) => {
                  const checked = builderMetrics.includes(mk);
                  return (
                    <label
                      key={mk}
                      className="inline-flex items-center gap-1.5 rounded border border-[#E5DDD2] px-2 py-1 text-xs dark:border-[#3A2E25]"
                    >
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={(e) =>
                          setBuilderMetrics((prev) =>
                            e.target.checked ? [...prev, mk] : prev.filter((k) => k !== mk),
                          )
                        }
                      />
                      {mk}
                    </label>
                  );
                })}
              </div>
            </div>

            <div className="mt-4 flex flex-wrap gap-2">
              <button
                type="button"
                data-testid="bi-preview-btn"
                onClick={() => void handlePreviewReport()}
                className="rounded-[6px] border border-[#100D08] px-3 py-1.5 text-xs font-bold uppercase dark:border-white"
              >
                Preview Report
              </button>
              <button
                type="button"
                data-testid="bi-save-report-btn"
                onClick={() => void handleSaveReport()}
                className="rounded-[6px] bg-[#E32200] px-3 py-1.5 text-xs font-bold uppercase text-white hover:bg-[#94122C]"
              >
                Save Report Definition
              </button>
            </div>

            {previewData && (
              <div
                data-testid="bi-report-preview-box"
                className="mt-4 rounded-[8px] border border-[#E5DDD2] bg-[#FAF8F5] p-3 text-xs dark:border-[#3A2E25] dark:bg-[#1E1813]"
              >
                <p className="font-bold">
                  Preview: {previewData.title} ({previewData.start_date} to {previewData.end_date})
                </p>
                <p className="mt-1 opacity-75">{previewData.rows.length} platform rows rendered.</p>
              </div>
            )}
          </PulseCard>

          <PulseCard eyebrow="SAVED REPORTS & EXPORTS" title="Export (PDF, XLSX, CSV) & Download"
        hint={{
          what: "Displays and manages export (pdf, xlsx, csv) & download controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes export (pdf, xlsx, csv) & download governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
            {(savedReportsQuery.data || []).length === 0 ? (
              <p className="text-xs opacity-75">No saved BI reports yet.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-[#E5DDD2] dark:border-[#2E2720]">
                      <th className="py-2 pr-3">Name</th>
                      <th className="py-2 pr-3">Template</th>
                      <th className="py-2 pr-3">Export Formats</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(savedReportsQuery.data || []).map((rep) => (
                      <tr
                        key={rep.id}
                        className="border-b border-[#E5DDD2]/50 dark:border-[#2E2720]/50"
                      >
                        <td className="py-2 pr-3 font-bold">{rep.name}</td>
                        <td className="py-2 pr-3">{rep.template_key || "Custom"}</td>
                        <td className="py-2 pr-3">
                          <div className="flex gap-2">
                            {(["PDF", "XLSX", "CSV"] as const).map((fmt) => (
                              <button
                                key={fmt}
                                type="button"
                                data-testid={`bi-export-${fmt.toLowerCase()}-${rep.id}`}
                                onClick={() => void handleExportReport(rep.id, fmt)}
                                className="rounded border border-[#E5DDD2] px-2 py-1 font-bold hover:border-[#E32200]"
                              >
                                {fmt}
                              </button>
                            ))}
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {(executionsQuery.data || []).length > 0 && (
              <div className="mt-5">
                <p className="mb-2 text-xs font-bold uppercase opacity-75">
                  Recent Report Exports (Authenticated Download Only)
                </p>
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-[#E5DDD2] dark:border-[#2E2720]">
                        <th className="py-1.5 pr-3">Filename</th>
                        <th className="py-1.5 pr-3">Format</th>
                        <th className="py-1.5 pr-3">Size</th>
                        <th className="py-1.5 pr-3">Download</th>
                      </tr>
                    </thead>
                    <tbody>
                      {(executionsQuery.data || []).map((ex) => (
                        <tr
                          key={ex.id}
                          className="border-b border-[#E5DDD2]/50 dark:border-[#2E2720]/50"
                        >
                          <td className="py-1.5 pr-3 font-semibold">{ex.filename}</td>
                          <td className="py-1.5 pr-3">{ex.export_format}</td>
                          <td className="py-1.5 pr-3">{ex.file_size_bytes} B</td>
                          <td className="py-1.5 pr-3">
                            <button
                              type="button"
                              onClick={() => void handleDownloadExecution(ex)}
                              className="font-bold text-[#E32200] underline"
                            >
                              Download
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </PulseCard>

          <PulseCard eyebrow="AUTOMATED DELIVERY" title="Scheduled Recurring BI Reports"
        hint={{
          what: "Displays and manages scheduled recurring bi reports controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes scheduled recurring bi reports governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
            <div className="grid gap-3 md:grid-cols-5">
              <select
                aria-label="Report for Schedule"
                value={schedReportId || savedReportsQuery.data?.[0]?.id || ""}
                onChange={(e) => setSchedReportId(e.target.value)}
                className="rounded border border-[#E5DDD2] px-2.5 py-1.5 text-xs font-bold dark:border-[#3A2E25] dark:bg-[#26201A]"
              >
                {(savedReportsQuery.data || []).map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.name}
                  </option>
                ))}
              </select>
              <input
                type="text"
                placeholder="Schedule Name"
                value={schedName}
                onChange={(e) => setSchedName(e.target.value)}
                className="rounded border border-[#E5DDD2] px-2.5 py-1.5 text-xs dark:border-[#3A2E25] dark:bg-[#26201A]"
              />
              <select
                aria-label="Schedule Frequency"
                value={schedFreq}
                onChange={(e) => setSchedFreq(e.target.value)}
                className="rounded border border-[#E5DDD2] px-2.5 py-1.5 text-xs font-bold dark:border-[#3A2E25] dark:bg-[#26201A]"
              >
                <option value="DAILY">Daily</option>
                <option value="WEEKLY">Weekly</option>
                <option value="MONTHLY">Monthly</option>
              </select>
              <select
                aria-label="Schedule Format"
                value={schedFormat}
                onChange={(e) => setSchedFormat(e.target.value)}
                className="rounded border border-[#E5DDD2] px-2.5 py-1.5 text-xs font-bold dark:border-[#3A2E25] dark:bg-[#26201A]"
              >
                <option value="PDF">PDF</option>
                <option value="XLSX">XLSX</option>
                <option value="CSV">CSV</option>
              </select>
              <input
                type="email"
                placeholder="Authorized member email"
                value={schedEmail}
                onChange={(e) => setSchedEmail(e.target.value)}
                className="rounded border border-[#E5DDD2] px-2.5 py-1.5 text-xs dark:border-[#3A2E25] dark:bg-[#26201A]"
              />
            </div>
            <div className="mt-3">
              <button
                type="button"
                data-testid="bi-create-schedule-btn"
                onClick={() => void handleCreateSchedule()}
                className="rounded-[6px] bg-[#100D08] px-3 py-1.5 text-xs font-bold uppercase text-white hover:bg-[#E32200] dark:bg-white dark:text-[#100D08]"
              >
                Create Delivery Schedule
              </button>
            </div>

            {(schedulesQuery.data || []).length > 0 && (
              <div className="mt-4 overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-[#E5DDD2] dark:border-[#2E2720]">
                      <th className="py-1.5 pr-3">Schedule</th>
                      <th className="py-1.5 pr-3">Frequency</th>
                      <th className="py-1.5 pr-3">Format</th>
                      <th className="py-1.5 pr-3">Next Run</th>
                      <th className="py-1.5 pr-3">Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(schedulesQuery.data || []).map((sc) => (
                      <tr
                        key={sc.id}
                        className="border-b border-[#E5DDD2]/50 dark:border-[#2E2720]/50"
                      >
                        <td className="py-1.5 pr-3 font-bold">{sc.name}</td>
                        <td className="py-1.5 pr-3">{sc.frequency}</td>
                        <td className="py-1.5 pr-3">{sc.export_format}</td>
                        <td className="py-1.5 pr-3">
                          {sc.next_run_at ? new Date(sc.next_run_at).toLocaleString() : "-"}
                        </td>
                        <td className="py-1.5 pr-3">
                          <button
                            type="button"
                            onClick={() =>
                              void runAction(`exec-${sc.id}`, async () => {
                                await apiRequest(`/api/v1/reports/schedules/${sc.id}/execute`, {
                                  method: "POST",
                                  accessToken,
                                  organizationId: activeOrgId,
                                });
                                setActionSuccess(`Executed schedule '${sc.name}'.`);
                              })
                            }
                            className="font-bold text-[#E32200] underline"
                          >
                            Send Now
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </PulseCard>
        </div>
      )}
    </div>
  );
}
