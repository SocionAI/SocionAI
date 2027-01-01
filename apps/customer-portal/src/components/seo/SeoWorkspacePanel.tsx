"use client";

import type { Business, SeoDashboardDTO, SeoDomainDTO, SeoWebsiteDTO } from "@socion/ts-types";
import {
  EmptyState,
  ErrorState,
  FormErrorBanner,
  PulseCard,
  SkeletonLoader,
  StatusBadge,
  apiRequest,
} from "@socion/ui";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useEffect, useState } from "react";
import { SeoAuditAndKeywordsViews } from "@/components/seo/SeoAuditAndKeywordsViews";
import { SeoGrowthAndReportsViews } from "@/components/seo/SeoGrowthAndReportsViews";
import { LandingPageCroView } from "@/components/seo/LandingPageCroView";
import { useCustomerSessionStore } from "@/store/session";

type SeoSubTab =
  | "dashboard"
  | "websites"
  | "audits"
  | "keywords"
  | "local"
  | "competitors"
  | "backlinks"
  | "smo"
  | "content_ai"
  | "landing_page_cro"
  | "recommendations"
  | "reports_settings";

export function SeoWorkspacePanel(): React.ReactElement {
  const accessToken = useCustomerSessionStore((s) => s.accessToken);
  const activeOrgId = useCustomerSessionStore((s) => s.activeOrgId);
  const qc = useQueryClient();

  const [subTab, setSubTab] = useState<SeoSubTab>("dashboard");
  const [preset, setPreset] = useState("last_30d");
  const [selectedBusinessId, setSelectedBusinessId] = useState("");
  const [selectedWebsiteId, setSelectedWebsiteId] = useState("");
  const [siteName, setSiteName] = useState("");
  const [siteUrl, setSiteUrl] = useState("");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [challengeToken, setChallengeToken] = useState<string | null>(null);

  const businessesQuery = useQuery({
    queryKey: ["seo-businesses", activeOrgId],
    enabled: Boolean(activeOrgId),
    queryFn: async ({ signal }) =>
      (await apiRequest<Business[]>("/api/v1/businesses", { accessToken, signal })).data,
  });

  const websitesQuery = useQuery({
    queryKey: ["seo-websites", activeOrgId, selectedBusinessId],
    enabled: Boolean(activeOrgId),
    queryFn: async ({ signal }) =>
      (
        await apiRequest<SeoWebsiteDTO[]>(
          `/api/v1/seo/websites?page=1&page_size=50${selectedBusinessId ? `&business_id=${selectedBusinessId}` : ""}`,
          { accessToken, signal },
        )
      ).data,
  });

  const domainsQuery = useQuery({
    queryKey: ["seo-domains", activeOrgId, selectedWebsiteId],
    enabled: subTab === "websites",
    queryFn: async ({ signal }) =>
      (
        await apiRequest<SeoDomainDTO[]>(
          `/api/v1/seo/domains${selectedWebsiteId ? `?website_id=${selectedWebsiteId}` : ""}`,
          { accessToken, signal },
        )
      ).data,
  });

  const dashboardQuery = useQuery({
    queryKey: ["seo-dashboard", activeOrgId, preset, selectedWebsiteId],
    enabled: Boolean(activeOrgId) && subTab === "dashboard",
    queryFn: async ({ signal }) =>
      (
        await apiRequest<SeoDashboardDTO>(
          `/api/v1/seo/dashboard?preset=${preset}${selectedWebsiteId ? `&website_id=${selectedWebsiteId}` : ""}`,
          { accessToken, signal },
        )
      ).data,
  });

  const businesses = businessesQuery.data ?? [];
  const websites = websitesQuery.data ?? [];

  useEffect(() => {
    const firstBiz = businesses[0];
    if (!selectedBusinessId && firstBiz) {
      setSelectedBusinessId(firstBiz.id);
    }
  }, [businesses, selectedBusinessId]);

  useEffect(() => {
    const firstSite = websites[0];
    if (!selectedWebsiteId && firstSite) {
      setSelectedWebsiteId(firstSite.id);
    }
  }, [websites, selectedWebsiteId]);

  const addWebsiteMutation = useMutation({
    mutationFn: async () => {
      setErrorMsg(null);
      return apiRequest<SeoWebsiteDTO>("/api/v1/seo/websites", {
        method: "POST",
        accessToken,
        body: {
          business_id: selectedBusinessId,
          name: siteName.trim(),
          website_url: siteUrl.trim(),
        },
      });
    },
    onSuccess: (res) => {
      setSiteName("");
      setSiteUrl("");
      setSelectedWebsiteId(res.data.id);
      void qc.invalidateQueries({ queryKey: ["seo-websites"] });
      void qc.invalidateQueries({ queryKey: ["seo-domains"] });
      void qc.invalidateQueries({ queryKey: ["seo-dashboard"] });
    },
    onError: (err: Error) => setErrorMsg(err.message),
  });

  const challengeDomainMutation = useMutation({
    mutationFn: async (domainId: string) =>
      apiRequest<{ expected_record_value: string; expected_record_target: string }>(
        `/api/v1/seo/domains/${domainId}/challenge`,
        {
          method: "POST",
          accessToken,
          body: { method: "DNS_TXT" },
        },
      ),
    onSuccess: (res) => {
      setChallengeToken(`${res.data.expected_record_target} => ${res.data.expected_record_value}`);
    },
  });

  const verifyDomainMutation = useMutation({
    mutationFn: async (domainId: string) =>
      apiRequest<Record<string, unknown>>(`/api/v1/seo/domains/${domainId}/verify`, {
        method: "POST",
        accessToken,
        body: {},
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["seo-domains"] });
      void qc.invalidateQueries({ queryKey: ["seo-websites"] });
    },
  });

  const navItems: Array<{ id: SeoSubTab; label: string }> = [
    { id: "dashboard", label: "Overview" },
    { id: "websites", label: "Websites & Domains" },
    { id: "audits", label: "Website Audits" },
    { id: "keywords", label: "Keywords & GSC" },
    { id: "local", label: "Local SEO" },
    { id: "competitors", label: "Competitors" },
    { id: "backlinks", label: "Backlinks" },
    { id: "smo", label: "Social (SMO)" },
    { id: "content_ai", label: "AI Content SEO" },
    { id: "landing_page_cro", label: "Landing Page CRO" },
    { id: "recommendations", label: "Recommendations" },
    { id: "reports_settings", label: "Reports & Settings" },
  ];

  const kpis = dashboardQuery.data?.kpis;

  return (
    <div className="space-y-6" data-testid="seo-workspace-panel">
      <PulseCard
        variant="hero"
        eyebrow="ENTERPRISE SEO & SMO COMMAND CENTER"
        title="Search Visibility, Technical Audits & Social Optimization"
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="SEO Business Filter"
              value={selectedBusinessId}
              onChange={(e) => setSelectedBusinessId(e.target.value)}
              className="rounded-[6px] border border-[#CBD5E1] bg-[#F8FAFC] px-2.5 py-1.5 text-xs font-bold dark:border-[#334155] dark:bg-[#1E293B]"
            >
              {businesses.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name}
                </option>
              ))}
            </select>
            <select
              aria-label="SEO Date Window"
              value={preset}
              onChange={(e) => setPreset(e.target.value)}
              className="rounded-[6px] border border-[#CBD5E1] bg-[#F8FAFC] px-2.5 py-1.5 text-xs font-bold dark:border-[#334155] dark:bg-[#1E293B]"
            >
              <option value="last_7d">Last 7 Days</option>
              <option value="last_30d">Last 30 Days</option>
              <option value="last_90d">Last 90 Days</option>
            </select>
          </div>
        }
      
        hint={{
          what: "Displays and manages search visibility, technical audits & social optimization controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes search visibility, technical audits & social optimization governance and day-to-day workflow execution.",
          formula: "Heuristic Site Health = weighted score across crawlability, metadata, performance, and critical/resolved technical issues (full disclaimers shown below KPIs).",
        }}
      >
        <div className="flex flex-wrap gap-1.5" role="tablist" aria-label="SEO and SMO Sections">
          {navItems.map((tab) => (
            <button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={subTab === tab.id}
              data-testid={`seo-tab-${tab.id}`}
              onClick={() => setSubTab(tab.id)}
              className={`rounded-[6px] px-3 py-1.5 text-xs font-bold transition ${
                subTab === tab.id
                  ? "bg-[var(--brand-primary)] text-white"
                  : "border border-[#CBD5E1] bg-white text-[var(--brand-ink)] hover:bg-[#F0FDFA] dark:border-[#334155] dark:bg-[#111827] dark:text-white"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </PulseCard>

      <FormErrorBanner message={errorMsg} />

      {subTab === "dashboard" && (
        <div className="space-y-4" data-testid="seo-dashboard-view">
          {dashboardQuery.isLoading ? (
            <SkeletonLoader lines={4} />
          ) : dashboardQuery.isError ? (
            <ErrorState
              title="Unable to load SEO dashboard"
              message="Check connectivity and permissions."
              onRetry={() => void dashboardQuery.refetch()}
            />
          ) : kpis ? (
            <>
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <div className="rounded-[8px] border bg-white p-4 dark:bg-[#111827]">
                  <div className="text-xs font-bold uppercase opacity-70">Websites Monitored</div>
                  <div className="mt-1 text-2xl font-bold">{kpis.websites_monitored}</div>
                </div>
                <div className="rounded-[8px] border bg-white p-4 dark:bg-[#111827]">
                  <div className="text-xs font-bold uppercase opacity-70">
                    Heuristic Site Health
                  </div>
                  <div className="mt-1 text-2xl font-bold">
                    {kpis.avg_site_health_score !== null ? `${kpis.avg_site_health_score}/100` : "Not Audited"}
                  </div>
                </div>
                <div className="rounded-[8px] border bg-white p-4 dark:bg-[#111827]">
                  <div className="text-xs font-bold uppercase opacity-70">
                    Critical / Resolved
                  </div>
                  <div className="mt-1 text-2xl font-bold">
                    {kpis.critical_issues} / {kpis.resolved_issues}
                  </div>
                </div>
                <div className="rounded-[8px] border bg-white p-4 dark:bg-[#111827]">
                  <div className="text-xs font-bold uppercase opacity-70">
                    Search Clicks ({kpis.search_availability_status})
                  </div>
                  <div className="mt-1 text-2xl font-bold">
                    {kpis.search_clicks !== null ? kpis.search_clicks.toLocaleString() : "Unavailable"}
                  </div>
                </div>
                <div className="rounded-[8px] border bg-white p-4 dark:bg-[#111827]">
                  <div className="text-xs font-bold uppercase opacity-70">
                    Search Impressions ({kpis.search_availability_status})
                  </div>
                  <div className="mt-1 text-2xl font-bold">
                    {kpis.search_impressions !== null
                      ? kpis.search_impressions.toLocaleString()
                      : "Unavailable"}
                  </div>
                </div>
                <div className="rounded-[8px] border bg-white p-4 dark:bg-[#111827]">
                  <div className="text-xs font-bold uppercase opacity-70">
                    Organic Sessions ({kpis.ga4_availability_status})
                  </div>
                  <div className="mt-1 text-2xl font-bold">
                    {kpis.organic_sessions !== null
                      ? kpis.organic_sessions.toLocaleString()
                      : "Unavailable"}
                  </div>
                </div>
                <div className="rounded-[8px] border bg-white p-4 dark:bg-[#111827]">
                  <div className="text-xs font-bold uppercase opacity-70">Tracked Keywords</div>
                  <div className="mt-1 text-2xl font-bold">{kpis.keywords_tracked}</div>
                </div>
                <div className="rounded-[8px] border bg-white p-4 dark:bg-[#111827]">
                  <div className="text-xs font-bold uppercase opacity-70">
                    SMO Health ({kpis.social_availability_status})
                  </div>
                  <div className="mt-1 text-2xl font-bold">
                    {kpis.social_profile_health_score !== null
                      ? `${kpis.social_profile_health_score}/100`
                      : "Unavailable"}
                  </div>
                </div>
              </div>
              <p className="text-xs opacity-75">{dashboardQuery.data?.score_disclaimer}</p>
            </>
          ) : null}
        </div>
      )}

      {subTab === "websites" && (
        <div className="space-y-6" data-testid="seo-websites-view">
          <PulseCard eyebrow="WEBSITE & DOMAIN REGISTRATION" title="Websites & Ownership Verification"
        hint={{
          what: "Displays and manages websites & ownership verification controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes websites & ownership verification governance and day-to-day workflow execution.",
        }}
      >
            <div className="mb-4 flex flex-wrap gap-2">
              <input
                aria-label="Website Name"
                value={siteName}
                onChange={(e) => setSiteName(e.target.value)}
                placeholder="Website Name"
                className="rounded-[6px] border px-2.5 py-1.5 text-xs"
              />
              <input
                aria-label="Website URL"
                value={siteUrl}
                onChange={(e) => setSiteUrl(e.target.value)}
                placeholder="https://example.com"
                className="w-64 rounded-[6px] border px-2.5 py-1.5 text-xs"
              />
              <button
                type="button"
                data-testid="seo-add-website-btn"
                disabled={!selectedBusinessId || !siteName.trim() || !siteUrl.trim()}
                onClick={() => addWebsiteMutation.mutate()}
                className="rounded-[6px] bg-[var(--brand-primary)] px-3 py-1.5 text-xs font-bold text-white disabled:opacity-50"
              >
                Register Website
              </button>
            </div>
            {websites.length === 0 ? (
              <EmptyState
                title="No websites registered"
                description="Register a website URL to verify domain ownership and run technical SEO audits."
              />
            ) : (
              <div className="space-y-2">
                {websites.map((w) => (
                  <div
                    key={w.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-[6px] border p-3 text-xs"
                  >
                    <div>
                      <div className="font-bold">
                        {w.name} — {w.normalized_url}
                      </div>
                      <div className="opacity-75">
                        Domain: {w.primary_domain} | Health:{" "}
                        {w.latest_health_score !== null && w.latest_health_score !== undefined
                          ? `${w.latest_health_score}/100`
                          : "Not Audited"}
                      </div>
                    </div>
                    <StatusBadge status={w.verification_status} />
                  </div>
                ))}
              </div>
            )}
          </PulseCard>

          <PulseCard eyebrow="DNS TXT / HTML FILE / META TAG" title="Domain Verification"
        hint={{
          what: "Displays and manages domain verification controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes domain verification governance and day-to-day workflow execution.",
        }}
      >
            {challengeToken && (
              <div className="mb-3 rounded-[6px] border border-amber-400 bg-amber-50 p-2.5 text-xs dark:bg-amber-950/30">
                DNS TXT Target & Value: <code>{challengeToken}</code>
              </div>
            )}
            {(domainsQuery.data ?? []).map((dom) => (
              <div
                key={dom.id}
                className="mb-2 flex flex-wrap items-center justify-between gap-2 rounded-[6px] border p-2.5 text-xs"
              >
                <div>
                  <span className="font-bold">{dom.domain_name}</span>{" "}
                  <StatusBadge status={dom.verification_status} />
                </div>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => challengeDomainMutation.mutate(dom.id)}
                    className="rounded-[6px] border px-2.5 py-1 font-bold"
                  >
                    Generate Challenge
                  </button>
                  <button
                    type="button"
                    onClick={() => verifyDomainMutation.mutate(dom.id)}
                    className="rounded-[6px] bg-[var(--brand-ink)] px-2.5 py-1 font-bold text-white dark:bg-white dark:text-[var(--brand-ink)]"
                  >
                    Verify Ownership
                  </button>
                </div>
              </div>
            ))}
          </PulseCard>
        </div>
      )}

      {(subTab === "audits" || subTab === "keywords") && (
        <SeoAuditAndKeywordsViews
          accessToken={accessToken}
          websites={websites}
          selectedWebsiteId={selectedWebsiteId}
          onSelectWebsite={setSelectedWebsiteId}
          subView={subTab}
        />
      )}

      {subTab === "landing_page_cro" && (
        <LandingPageCroView
          accessToken={accessToken}
          businesses={businesses.map((b) => ({ id: b.id, name: b.name }))}
          selectedBusinessId={selectedBusinessId}
          selectedWebsiteId={selectedWebsiteId}
          websites={websites}
        />
      )}

      {(subTab === "local" ||
        subTab === "competitors" ||
        subTab === "backlinks" ||
        subTab === "smo" ||
        subTab === "content_ai" ||
        subTab === "recommendations" ||
        subTab === "reports_settings") && (
        <SeoGrowthAndReportsViews
          accessToken={accessToken}
          businesses={businesses.map((b) => ({ id: b.id, name: b.name }))}
          selectedBusinessId={selectedBusinessId}
          selectedWebsiteId={selectedWebsiteId}
          websites={websites}
          subView={subTab}
        />
      )}
    </div>
  );
}
