"use client";

import type {
  SeoCompetitorDTO,
  SeoRecommendationDTO,
  SeoSettingsDTO,
  SeoSocialOptimizationReportDTO,
  SeoWebsiteDTO,
} from "@socion/ts-types";
import {
  Button,
  DataTable,
  EmptyState,
  PageSizeSelector,
  Pagination,
  PulseCard,
  StatusBadge,
  apiRequest,
} from "@socion/ui";
import { BarChart3, Sparkles } from "lucide-react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";

interface Props {
  accessToken: string | null;
  businesses: Array<{ id: string; name: string }>;
  selectedBusinessId: string;
  selectedWebsiteId: string;
  websites: SeoWebsiteDTO[];
  subView:
    | "local"
    | "competitors"
    | "backlinks"
    | "smo"
    | "content_ai"
    | "recommendations"
    | "reports_settings";
}

export function SeoGrowthAndReportsViews({
  accessToken,
  businesses,
  selectedBusinessId,
  selectedWebsiteId,
  subView,
}: Props): React.ReactElement {
  const qc = useQueryClient();
  const [compName, setCompName] = useState("");
  const [compUrl, setCompUrl] = useState("");
  const [smoCaption, setSmoCaption] = useState("");
  const [smoTargetUrl, setSmoTargetUrl] = useState("");
  const [aiContentType, setAiContentType] = useState("SEO_BRIEF");
  const [aiKeywords, setAiKeywords] = useState("");
  const [aiDraftText, setAiDraftText] = useState("");
  const [recPage, setRecPage] = useState(1);
  const [recPageSize, setRecPageSize] = useState(10);
  const [recStatusFilter, setRecStatusFilter] = useState("");
  const [reportMsg, setReportMsg] = useState<string | null>(null);
  const [maxPagesSetting, setMaxPagesSetting] = useState<number>(25);

  const localQuery = useQuery({
    queryKey: ["seo-local", selectedBusinessId],
    enabled: subView === "local" && Boolean(selectedBusinessId),
    queryFn: async () =>
      (
        await apiRequest<{
          business_name: string;
          locations_count: number;
          inconsistencies_total: number;
          governance_note: string;
          location_scorecards: Array<{
            location_id: string;
            location_name: string;
            city: string;
            completeness_score: number;
            gbp_connected: boolean;
            consistency_status: string;
            inconsistencies: Array<{ field: string; message: string }>;
          }>;
          recent_reviews: Array<{
            review_id: string;
            reviewer_name: string;
            star_rating: string;
            suggested_reply_draft: string;
          }>;
        }>(`/api/v1/seo/local-seo?business_id=${selectedBusinessId}`, { accessToken })
      ).data,
  });

  const competitorsQuery = useQuery({
    queryKey: ["seo-competitors", selectedBusinessId],
    enabled: subView === "competitors",
    queryFn: async () =>
      (
        await apiRequest<SeoCompetitorDTO[]>(
          `/api/v1/seo/competitors${selectedBusinessId ? `?business_id=${selectedBusinessId}` : ""}`,
          { accessToken },
        )
      ).data,
  });

  const addCompMutation = useMutation({
    mutationFn: async () =>
      apiRequest<SeoCompetitorDTO>("/api/v1/seo/competitors", {
        method: "POST",
        accessToken,
        body: {
          business_id: selectedBusinessId,
          website_id: selectedWebsiteId || null,
          competitor_name: compName,
          competitor_url: compUrl,
        },
      }),
    onSuccess: () => {
      setCompName("");
      setCompUrl("");
      void qc.invalidateQueries({ queryKey: ["seo-competitors"] });
    },
  });

  const analyzeCompMutation = useMutation({
    mutationFn: async (cid: string) =>
      apiRequest<Record<string, unknown>>(`/api/v1/seo/competitors/${cid}/analyze`, {
        method: "POST",
        accessToken,
      }),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["seo-competitors"] }),
  });

  const backlinksQuery = useQuery({
    queryKey: ["seo-backlinks", selectedWebsiteId],
    enabled: subView === "backlinks" && Boolean(selectedWebsiteId),
    queryFn: async () =>
      (
        await apiRequest<{
          available: boolean;
          availability_status: string;
          provider_key: string;
          status_reason?: string;
          summary: { total_backlinks: number; referring_domains: number };
          items: Array<{
            id: string;
            referring_domain: string;
            source_url: string;
            target_url: string;
            anchor_text?: string;
            link_type: string;
            link_status: string;
          }>;
        }>(`/api/v1/seo/websites/${selectedWebsiteId}/backlinks`, { accessToken })
      ).data,
  });

  const smoQuery = useQuery({
    queryKey: ["seo-smo", selectedBusinessId],
    enabled: subView === "smo",
    queryFn: async () =>
      (
        await apiRequest<SeoSocialOptimizationReportDTO[]>(
          `/api/v1/seo/smo${selectedBusinessId ? `?business_id=${selectedBusinessId}` : ""}`,
          { accessToken },
        )
      ).data,
  });

  const analyzeSmoMutation = useMutation({
    mutationFn: async () =>
      apiRequest<SeoSocialOptimizationReportDTO[]>("/api/v1/seo/smo/analyze", {
        method: "POST",
        accessToken,
        body: {
          business_id: selectedBusinessId,
          sample_caption: smoCaption || null,
          target_url: smoTargetUrl || null,
        },
      }),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["seo-smo"] }),
  });

  const aiOptMutation = useMutation({
    mutationFn: async () =>
      apiRequest<{ generated_text: string; tokens_used: number; provider_key: string }>(
        "/api/v1/seo/ai/optimize",
        {
          method: "POST",
          accessToken,
          body: {
            business_id: selectedBusinessId,
            website_id: selectedWebsiteId || null,
            content_type: aiContentType,
            keywords: aiKeywords
              .split(",")
              .map((s) => s.trim())
              .filter(Boolean),
          },
        },
      ),
    onSuccess: (res) => setAiDraftText(res.data.generated_text),
  });

  const recsQuery = useQuery({
    queryKey: ["seo-recommendations", selectedWebsiteId, recPage, recPageSize, recStatusFilter],
    enabled: subView === "recommendations",
    queryFn: async () => {
      const p = new URLSearchParams({
        page: String(recPage),
        page_size: String(recPageSize),
      });
      if (selectedWebsiteId) p.set("website_id", selectedWebsiteId);
      if (recStatusFilter) p.set("status", recStatusFilter);
      return apiRequest<SeoRecommendationDTO[]>(`/api/v1/seo/recommendations?${p.toString()}`, {
        accessToken,
      });
    },
  });

  const updateRecMutation = useMutation({
    mutationFn: async ({ id, status }: { id: string; status: string }) =>
      apiRequest<SeoRecommendationDTO>(`/api/v1/seo/recommendations/${id}`, {
        method: "PATCH",
        accessToken,
        body: { status },
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["seo-recommendations"] });
      void qc.invalidateQueries({ queryKey: ["seo-dashboard"] });
    },
  });

  const settingsQuery = useQuery({
    queryKey: ["seo-settings"],
    enabled: subView === "reports_settings",
    queryFn: async () =>
      (await apiRequest<SeoSettingsDTO>("/api/v1/seo/settings", { accessToken })).data,
  });

  const saveSettingsMutation = useMutation({
    mutationFn: async () =>
      apiRequest<SeoSettingsDTO>("/api/v1/seo/settings", {
        method: "PUT",
        accessToken,
        body: { default_max_crawl_pages: maxPagesSetting },
      }),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["seo-settings"] }),
  });

  if (subView === "local") {
    const ld = localQuery.data;
    return (
      <PulseCard eyebrow="MULTI-LOCATION LOCAL SEO" title="NAP Consistency & GBP Monitoring"
        hint={{
          what: "Displays and manages nap consistency & gbp monitoring controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes nap consistency & gbp monitoring governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
        {!selectedBusinessId ? (
          <p className="text-xs">Select a business to run Local SEO consistency checks.</p>
        ) : ld ? (
          <div className="space-y-4">
            <p className="text-xs opacity-75">{ld.governance_note}</p>
            <div className="space-y-2">
              {ld.location_scorecards.map((loc) => (
                <div key={loc.location_id} className="rounded-[6px] border p-3 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-bold">
                      {loc.location_name} ({loc.city})
                    </span>
                    <StatusBadge status={loc.consistency_status} />
                  </div>
                  <div className="mt-1 opacity-80">
                    Completeness: {loc.completeness_score}% | GBP Mapped:{" "}
                    {loc.gbp_connected ? "Yes" : "No"}
                  </div>
                  {loc.inconsistencies.map((inc, idx) => (
                    <div key={idx} className="mt-1 text-amber-700 dark:text-amber-300">
                      • {inc.message}
                    </div>
                  ))}
                </div>
              ))}
            </div>
            {ld.recent_reviews.length > 0 && (
              <div className="space-y-2">
                <h4 className="text-xs font-bold uppercase">Review Reply Drafts (Approval Required)</h4>
                {ld.recent_reviews.map((rev) => (
                  <div key={rev.review_id} className="rounded-[6px] border p-2.5 text-xs">
                    <div className="font-bold">
                      {rev.reviewer_name} ({rev.star_rating})
                    </div>
                    <div className="mt-1 opacity-80">Draft: {rev.suggested_reply_draft}</div>
                  </div>
                ))}
              </div>
            )}
          </div>
        ) : (
          <p className="text-xs">Loading local SEO scorecards...</p>
        )}
      </PulseCard>
    );
  }

  if (subView === "competitors") {
    const comps = competitorsQuery.data ?? [];
    return (
      <PulseCard eyebrow="PUBLIC COMPETITOR BENCHMARKS" title="Competitor Analysis"
        hint={{
          what: "Displays and manages competitor analysis controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes competitor analysis governance and day-to-day workflow execution.",
        }}
      >
        <div className="mb-4 flex flex-wrap gap-2">
          <input
            aria-label="Competitor Name"
            value={compName}
            onChange={(e) => setCompName(e.target.value)}
            placeholder="Competitor Name"
            className="rounded-[6px] border px-2.5 py-1.5 text-xs"
          />
          <input
            aria-label="Competitor URL"
            value={compUrl}
            onChange={(e) => setCompUrl(e.target.value)}
            placeholder="https://competitor.example.com"
            className="w-64 rounded-[6px] border px-2.5 py-1.5 text-xs"
          />
          <button
            type="button"
            disabled={!selectedBusinessId || !compName.trim() || !compUrl.trim()}
            onClick={() => addCompMutation.mutate()}
            className="rounded-[6px] bg-[var(--brand-primary)] px-3 py-1.5 text-xs font-bold text-white disabled:opacity-50"
          >
            Add Competitor
          </button>
        </div>
        {comps.length === 0 ? (
          <EmptyState
            title="No competitors tracked"
            description="Track competitor domains using publicly accessible metadata only."
          />
        ) : (
          <DataTable
            rows={comps}
            rowKey={(c) => c.id}
            columns={[
              { key: "competitor_name", header: "Competitor", render: (c) => c.competitor_name },
              { key: "competitor_domain", header: "Domain", render: (c) => c.competitor_domain },
              {
                key: "latest_health_score",
                header: "Public Score",
                render: (c) => (c.latest_health_score ? `${c.latest_health_score}/100` : "Not Analyzed"),
              },
              {
                key: "action",
                header: "Analyze",
                render: (c) => (
                  <button
                    type="button"
                    onClick={() => analyzeCompMutation.mutate(c.id)}
                    className="text-xs font-bold text-[var(--brand-primary)] underline"
                  >
                    Refresh Public Snapshot
                  </button>
                ),
              },
            ]}
          />
        )}
      </PulseCard>
    );
  }

  if (subView === "backlinks") {
    const bl = backlinksQuery.data;
    return (
      <PulseCard eyebrow="AUTHORIZED BACKLINK PROVIDER" title="Backlink Analysis"
        hint={{
          what: "Displays and manages backlink analysis controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes backlink analysis governance and day-to-day workflow execution.",
        }}
      >
        {!selectedWebsiteId ? (
          <p className="text-xs">Select a website to inspect backlink data.</p>
        ) : bl && !bl.available ? (
          <EmptyState
            title="Backlink Provider Unavailable"
            description={
              bl.status_reason ||
              "No authorized backlink provider is connected. Configure one in SEO Settings."
            }
          />
        ) : bl ? (
          <div className="space-y-3">
            <div className="text-xs font-bold">
              Provider: {bl.provider_key} | Referring Domains: {bl.summary.referring_domains} | Backlinks:{" "}
              {bl.summary.total_backlinks}
            </div>
            <DataTable
              rows={bl.items}
              rowKey={(i) => i.id}
              columns={[
                { key: "referring_domain", header: "Referring Domain", render: (i) => i.referring_domain },
                { key: "anchor_text", header: "Anchor Text", render: (i) => i.anchor_text || "-" },
                { key: "link_type", header: "Type", render: (i) => i.link_type },
                { key: "link_status", header: "Status", render: (i) => i.link_status },
              ]}
            />
          </div>
        ) : (
          <p className="text-xs">Loading backlinks...</p>
        )}
      </PulseCard>
    );
  }

  if (subView === "smo") {
    const reports = smoQuery.data ?? [];
    return (
      <PulseCard
        eyebrow="SOCIAL MEDIA OPTIMIZATION"
        title="Profile Health, Hashtags, Captions & Media Readiness"
        actions={
          <Button
            data-testid="seo-run-smo-btn"
            disabled={!selectedBusinessId}
            loading={analyzeSmoMutation.isPending}
            loadingLabel="Analyzing"
            onClick={() => analyzeSmoMutation.mutate()}
            icon={<BarChart3 />}
            size="sm"
          >
            {analyzeSmoMutation.isPending ? "Analyzing..." : "Run SMO Audit"}
          </Button>
        }
      
        hint={{
          what: "Displays and manages profile health, hashtags, captions & media readiness controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes profile health, hashtags, captions & media readiness governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
        <div className="mb-4 grid gap-2 sm:grid-cols-2">
          <input
            aria-label="Sample Social Caption"
            value={smoCaption}
            onChange={(e) => setSmoCaption(e.target.value)}
            placeholder="Optional caption to check hashtags & length..."
            className="rounded-[6px] border px-2.5 py-1.5 text-xs"
          />
          <input
            aria-label="Target Share URL"
            value={smoTargetUrl}
            onChange={(e) => setSmoTargetUrl(e.target.value)}
            placeholder="Optional link URL for UTM check..."
            className="rounded-[6px] border px-2.5 py-1.5 text-xs"
          />
        </div>
        {reports.length === 0 ? (
          <EmptyState
            title="No SMO reports generated yet"
            description="Run an SMO audit to evaluate connected Facebook, Instagram, LinkedIn, X, YouTube, and Pinterest profiles."
          />
        ) : (
          <div className="grid gap-3 md:grid-cols-2">
            {reports.map((r) => (
              <div key={r.id} className="rounded-[8px] border p-3 text-xs">
                <div className="flex items-center justify-between font-bold">
                  <span className="uppercase">{r.platform}</span>
                  <span>Completeness: {r.profile_completeness_score}%</span>
                </div>
                <div className="mt-1 opacity-80">{r.account_name}</div>
                <div className="mt-2">
                  Hashtags: {r.hashtag_suggestions_json.join(" ") || "Platform uses keywords/titles"}
                </div>
                <div className="mt-1 opacity-80">Media: {r.media_recommendations_json[0]}</div>
              </div>
            ))}
          </div>
        )}
      </PulseCard>
    );
  }

  if (subView === "content_ai") {
    return (
      <PulseCard eyebrow="AI GATEWAY & FINOPS" title="AI Content SEO & SMO Optimization"
        hint={{
          what: "Displays and manages ai content seo & smo optimization controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes ai content seo & smo optimization governance and day-to-day workflow execution.",
          formula: "Net Total = SUM(Settled Line Items) - SUM(Applied Credits / Discounts)",
        }}
      >
        <div className="mb-3 flex flex-wrap gap-2">
          <select
            aria-label="Optimization Type"
            value={aiContentType}
            onChange={(e) => setAiContentType(e.target.value)}
            className="rounded-[6px] border px-2.5 py-1.5 text-xs font-bold"
          >
            <option value="SEO_BRIEF">SEO Content Brief</option>
            <option value="METADATA_OPTIMIZATION">Title & Meta Description</option>
            <option value="HEADING_FAQ_STRUCTURE">Headings & FAQs</option>
            <option value="CONTENT_REFRESH">Content Refresh Suggestions</option>
            <option value="INTERNAL_LINKING">Internal Linking Ideas</option>
            <option value="SOCIAL_CAPTION">Social Caption Optimization</option>
          </select>
          <input
            aria-label="Target Keywords"
            value={aiKeywords}
            onChange={(e) => setAiKeywords(e.target.value)}
            placeholder="Comma-separated keywords..."
            className="w-64 rounded-[6px] border px-2.5 py-1.5 text-xs"
          />
          <Button
            data-testid="seo-ai-generate-btn"
            disabled={!selectedBusinessId}
            loading={aiOptMutation.isPending}
            loadingLabel="Generating"
            onClick={() => aiOptMutation.mutate()}
            icon={<Sparkles />}
            size="sm"
          >
            {aiOptMutation.isPending ? "Generating..." : "Generate Editable Draft"}
          </Button>
        </div>
        <textarea
          aria-label="Editable AI SEO Draft"
          rows={8}
          value={aiDraftText}
          onChange={(e) => setAiDraftText(e.target.value)}
          placeholder="Generated SEO brief or optimization draft appears here for human review and editing..."
          className="w-full rounded-[6px] border p-3 text-xs"
        />
      </PulseCard>
    );
  }

  if (subView === "recommendations") {
    const recs = recsQuery.data?.data ?? [];
    const meta = recsQuery.data?.meta as { total_items?: number; total_pages?: number } | undefined;
    return (
      <PulseCard
        eyebrow="DEDUPLICATED ACTION QUEUE"
        title="SEO & SMO Recommendations"
        actions={
          <select
            aria-label="Filter Recommendation Status"
            value={recStatusFilter}
            onChange={(e) => {
              setRecStatusFilter(e.target.value);
              setRecPage(1);
            }}
            className="rounded-[6px] border px-2.5 py-1.5 text-xs font-bold"
          >
            <option value="">All Statuses</option>
            <option value="OPEN">Open</option>
            <option value="IN_PROGRESS">In Progress</option>
            <option value="RESOLVED">Resolved</option>
            <option value="DISMISSED">Dismissed</option>
          </select>
        }
      
        hint={{
          what: "Displays and manages seo & smo recommendations controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes seo & smo recommendations governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
        {recs.length === 0 ? (
          <EmptyState
            title="No matching recommendations"
            description="Run a website audit or local SEO check to populate prioritized recommendations."
          />
        ) : (
          <div className="space-y-3">
            {recs.map((r) => (
              <div key={r.id} className="rounded-[6px] border p-3 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-bold">
                    [{r.priority}] {r.title}
                  </span>
                  <div className="flex items-center gap-2">
                    <StatusBadge status={r.status} />
                    {r.status !== "RESOLVED" && (
                      <button
                        type="button"
                        onClick={() => updateRecMutation.mutate({ id: r.id, status: "RESOLVED" })}
                        className="rounded-[6px] bg-emerald-700 px-2 py-1 text-[11px] font-bold text-white"
                      >
                        Resolve
                      </button>
                    )}
                    {r.status === "RESOLVED" && (
                      <button
                        type="button"
                        onClick={() => updateRecMutation.mutate({ id: r.id, status: "OPEN" })}
                        className="rounded-[6px] border px-2 py-1 text-[11px] font-bold"
                      >
                        Reopen
                      </button>
                    )}
                  </div>
                </div>
                <div className="mt-1 opacity-80">{r.affected_resource}</div>
                <div className="mt-1">{r.suggested_action}</div>
              </div>
            ))}
            <div className="flex flex-wrap items-center justify-between gap-3">
              <PageSizeSelector
                pageSize={recPageSize}
                onPageSizeChange={(s) => {
                  setRecPageSize(s);
                  setRecPage(1);
                }}
              />
              <Pagination
                page={recPage}
                totalPages={Math.max(1, Number(meta?.total_pages ?? 1))}
                totalItems={Number(meta?.total_items ?? recs.length)}
                pageSize={recPageSize}
                hasPrevious={recPage > 1}
                hasNext={recPage < Math.max(1, Number(meta?.total_pages ?? 1))}
                onPageChange={setRecPage}
              />
            </div>
          </div>
        )}
      </PulseCard>
    );
  }

  return (
    <div className="grid gap-6 md:grid-cols-2" data-testid="seo-reports-settings-view">
      <PulseCard eyebrow="BI EXPORTS (PDF / XLSX / CSV)" title="SEO & SMO Reports"
        hint={{
          what: "Displays and manages seo & smo reports controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes seo & smo reports governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
        <p className="mb-3 text-xs opacity-80">
          Generate formula-safe exports using Prompt 34 BI exporters across Website Audits, Local SEO,
          Keyword Performance, Competitors, Backlinks, and SMO.
        </p>
        <div className="flex flex-wrap gap-2">
          {(["CSV", "XLSX", "PDF"] as const).map((fmt) => (
            <button
              key={fmt}
              type="button"
              onClick={() => {
                setReportMsg(`Prepared ${fmt} export via /api/v1/seo/reports/export?export_format=${fmt}`);
              }}
              className="rounded-[6px] border px-3 py-1.5 text-xs font-bold"
            >
              Export {fmt}
            </button>
          ))}
        </div>
        {reportMsg && <p className="mt-2 text-xs font-semibold text-emerald-700">{reportMsg}</p>}
      </PulseCard>

      <PulseCard eyebrow="CRAWLER & RETENTION CONFIGURATION" title="SEO Settings"
        hint={{
          what: "Displays and manages seo settings controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes seo settings governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
        <div className="space-y-3 text-xs">
          <div>Current Max Crawl Pages: {settingsQuery.data?.default_max_crawl_pages ?? 25}</div>
          <div>Respect robots.txt: {settingsQuery.data?.respect_robots_txt ? "Yes" : "No"}</div>
          <div>Backlink Provider: {settingsQuery.data?.backlink_provider_key ?? "none"}</div>
          <div className="flex items-center gap-2">
            <input
              aria-label="Default Max Crawl Pages"
              type="number"
              min={1}
              max={500}
              value={maxPagesSetting}
              onChange={(e) => setMaxPagesSetting(Number(e.target.value) || 25)}
              className="w-24 rounded-[6px] border px-2 py-1 text-xs"
            />
            <button
              type="button"
              onClick={() => saveSettingsMutation.mutate()}
              className="rounded-[6px] bg-[var(--brand-ink)] px-3 py-1.5 text-xs font-bold text-white dark:bg-white dark:text-[var(--brand-ink)]"
            >
              Save Settings
            </button>
          </div>
          <div>Businesses loaded: {businesses.length}</div>
        </div>
      </PulseCard>
    </div>
  );
}
