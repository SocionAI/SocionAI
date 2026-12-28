"use client";

import type {
  SeoAuditDetailDTO,
  SeoAuditJobDTO,
  SeoKeywordDTO,
  SeoKeywordGroupDTO,
  SeoWebsiteDTO,
} from "@socion/ts-types";
import {
  Button,
  DataTable,
  EmptyState,
  PageSizeSelector,
  Pagination,
  PulseCard,
  SearchInput,
  StatusBadge,
  apiRequest,
} from "@socion/ui";
import { RefreshCw, Search } from "lucide-react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";

interface Props {
  accessToken: string | null;
  websites: SeoWebsiteDTO[];
  selectedWebsiteId: string;
  onSelectWebsite: (id: string) => void;
  subView: "audits" | "keywords";
}

export function SeoAuditAndKeywordsViews({
  accessToken,
  websites,
  selectedWebsiteId,
  onSelectWebsite,
  subView,
}: Props): React.ReactElement {
  const qc = useQueryClient();
  const [selectedAuditId, setSelectedAuditId] = useState<string>("");
  const [auditPage, setAuditPage] = useState(1);
  const [auditPageSize, setAuditPageSize] = useState(10);
  const [kwPage, setKwPage] = useState(1);
  const [kwPageSize, setKwPageSize] = useState(20);
  const [kwSearch, setKwSearch] = useState("");
  const [kwIntent, setKwIntent] = useState("");
  const [newKwText, setNewKwText] = useState("");
  const [newKwIntent, setNewKwIntent] = useState("NON_BRANDED");
  const [newGroupName, setNewGroupName] = useState("");
  const [gscDimension, setGscDimension] = useState("query");
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const auditsQuery = useQuery({
    queryKey: ["seo-audits", selectedWebsiteId, auditPage, auditPageSize],
    enabled: subView === "audits",
    queryFn: async () =>
      apiRequest<SeoAuditJobDTO[]>(
        `/api/v1/seo/audits?page=${auditPage}&page_size=${auditPageSize}${selectedWebsiteId ? `&website_id=${selectedWebsiteId}` : ""}`,
        { accessToken },
      ),
  });

  const auditDetailQuery = useQuery({
    queryKey: ["seo-audit-detail", selectedAuditId],
    enabled: subView === "audits" && Boolean(selectedAuditId),
    queryFn: async () =>
      (await apiRequest<SeoAuditDetailDTO>(`/api/v1/seo/audits/${selectedAuditId}`, { accessToken }))
        .data,
  });

  const runAuditMutation = useMutation({
    mutationFn: async () =>
      apiRequest<SeoAuditJobDTO>("/api/v1/seo/audits/run", {
        method: "POST",
        accessToken,
        body: { website_id: selectedWebsiteId, run_async: false },
      }),
    onSuccess: (res) => {
      setSelectedAuditId(res.data.id);
      void qc.invalidateQueries({ queryKey: ["seo-audits"] });
      void qc.invalidateQueries({ queryKey: ["seo-dashboard"] });
      void qc.invalidateQueries({ queryKey: ["seo-recommendations"] });
    },
  });

  const kwGroupsQuery = useQuery({
    queryKey: ["seo-kw-groups", selectedWebsiteId],
    enabled: subView === "keywords",
    queryFn: async () =>
      (
        await apiRequest<SeoKeywordGroupDTO[]>(
          `/api/v1/seo/keyword-groups${selectedWebsiteId ? `?website_id=${selectedWebsiteId}` : ""}`,
          { accessToken },
        )
      ).data,
  });

  const keywordsQuery = useQuery({
    queryKey: ["seo-keywords", selectedWebsiteId, kwPage, kwPageSize, kwSearch, kwIntent],
    enabled: subView === "keywords",
    queryFn: async () => {
      const p = new URLSearchParams({
        page: String(kwPage),
        page_size: String(kwPageSize),
      });
      if (selectedWebsiteId) p.set("website_id", selectedWebsiteId);
      if (kwSearch) p.set("search", kwSearch);
      if (kwIntent) p.set("intent_category", kwIntent);
      return apiRequest<SeoKeywordDTO[]>(`/api/v1/seo/keywords?${p.toString()}`, { accessToken });
    },
  });

  const gscQuery = useQuery({
    queryKey: ["seo-gsc", selectedWebsiteId, gscDimension],
    enabled: subView === "keywords" && Boolean(selectedWebsiteId),
    queryFn: async () =>
      (
        await apiRequest<{
          available: boolean;
          availability_status: string;
          status_reason?: string;
          rows: Array<{ keys: string[]; clicks: number; impressions: number; ctr: number; position: number }>;
        }>(`/api/v1/seo/websites/${selectedWebsiteId}/search-console?dimension=${gscDimension}`, {
          accessToken,
        })
      ).data,
  });

  const createGroupMutation = useMutation({
    mutationFn: async () =>
      apiRequest<SeoKeywordGroupDTO>("/api/v1/seo/keyword-groups", {
        method: "POST",
        accessToken,
        body: { website_id: selectedWebsiteId, name: newGroupName },
      }),
    onSuccess: () => {
      setNewGroupName("");
      void qc.invalidateQueries({ queryKey: ["seo-kw-groups"] });
    },
  });

  const createKeywordMutation = useMutation({
    mutationFn: async () =>
      apiRequest<SeoKeywordDTO>("/api/v1/seo/keywords", {
        method: "POST",
        accessToken,
        body: {
          website_id: selectedWebsiteId,
          keyword_text: newKwText,
          intent_category: newKwIntent,
        },
      }),
    onSuccess: () => {
      setNewKwText("");
      void qc.invalidateQueries({ queryKey: ["seo-keywords"] });
    },
  });

  const syncKeywordsMutation = useMutation({
    mutationFn: async () =>
      apiRequest<Record<string, unknown>>(
        `/api/v1/seo/websites/${selectedWebsiteId}/keywords/sync`,
        { method: "POST", accessToken },
      ),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["seo-keywords"] });
      void qc.invalidateQueries({ queryKey: ["seo-dashboard"] });
    },
  });

  if (subView === "audits") {
    const audits = auditsQuery.data?.data ?? [];
    const meta = auditsQuery.data?.meta as { total_items?: number; total_pages?: number } | undefined;
    const detail = auditDetailQuery.data;

    return (
      <div className="space-y-6" data-testid="seo-audits-view">
        <PulseCard
          eyebrow="TECHNICAL, ON-PAGE, SCHEMA & ACCESSIBILITY"
          title="Website SEO Audits"
          actions={
            <div className="flex flex-wrap items-center gap-2">
              <select
                aria-label="Audit Target Website"
                value={selectedWebsiteId}
                onChange={(e) => onSelectWebsite(e.target.value)}
                className="rounded-[6px] border border-[#CBD5E1] bg-white px-2.5 py-1.5 text-xs font-bold dark:border-[#334155] dark:bg-[#1E293B]"
              >
                <option value="">All Websites</option>
                {websites.map((w) => (
                  <option key={w.id} value={w.id}>
                    {w.name}
                  </option>
                ))}
              </select>
              <Button
                data-testid="seo-run-audit-btn"
                disabled={!selectedWebsiteId}
                loading={runAuditMutation.isPending}
                loadingLabel="Auditing"
                onClick={() => runAuditMutation.mutate()}
                icon={<Search />}
                size="sm"
              >
                {runAuditMutation.isPending ? "Auditing..." : "Run Website Audit"}
              </Button>
            </div>
          }
        
        hint={{
          what: "Displays and manages website seo audits controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes website seo audits governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
          {audits.length === 0 ? (
            <EmptyState
              title="No website audits yet"
              description="Select a registered website and run an SSRF-safe technical and on-page audit."
            />
          ) : (
            <div className="space-y-3">
              <DataTable
                rows={audits}
                rowKey={(r) => r.id}
                columns={[
                  { key: "seed_url", header: "Website URL", render: (r) => r.seed_url },
                  { key: "status", header: "Status", render: (r) => <StatusBadge status={r.status} /> },
                  {
                    key: "overall_health_score",
                    header: "Heuristic Health",
                    render: (r) =>
                      r.overall_health_score !== null && r.overall_health_score !== undefined
                        ? `${r.overall_health_score}/100`
                        : "N/A",
                  },
                  { key: "pages_crawled", header: "Pages", render: (r) => String(r.pages_crawled) },
                  {
                    key: "issues_detected",
                    header: "Issues (Critical)",
                    render: (r) => `${r.issues_detected} (${r.critical_issues})`,
                  },
                  {
                    key: "actions",
                    header: "Details",
                    render: (r) => (
                      <button
                        type="button"
                        onClick={() => setSelectedAuditId(r.id)}
                        className="text-xs font-bold text-[var(--brand-primary)] underline"
                      >
                        Inspect
                      </button>
                    ),
                  },
                ]}
              />
              <div className="flex flex-wrap items-center justify-between gap-3">
                <PageSizeSelector
                  pageSize={auditPageSize}
                  onPageSizeChange={(s) => {
                    setAuditPageSize(s);
                    setAuditPage(1);
                  }}
                />
                <Pagination
                  page={auditPage}
                  totalPages={Math.max(1, Number(meta?.total_pages ?? 1))}
                  totalItems={Number(meta?.total_items ?? audits.length)}
                  pageSize={auditPageSize}
                  hasPrevious={auditPage > 1}
                  hasNext={auditPage < Math.max(1, Number(meta?.total_pages ?? 1))}
                  onPageChange={setAuditPage}
                />
              </div>
            </div>
          )}
        </PulseCard>

        {detail && (
          <PulseCard
            eyebrow="AUDIT DETAILS & ON-PAGE INSPECTOR"
            title={`Audit Score: ${detail.result?.overall_score ?? "N/A"}/100`}
          
        hint={{
          what: "Displays and manages audit details & on-page inspector controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes audit details & on-page inspector governance and day-to-day workflow execution.",
        }}
      >
            <p className="mb-3 text-xs font-semibold opacity-75">
              {detail.result?.score_disclaimer ??
                "SocionAI Heuristic Site Health Score — not an official Google ranking score."}
            </p>
            {detail.result && (
              <div className="mb-4 grid gap-3 sm:grid-cols-4">
                <div className="rounded-[6px] border p-3 text-xs">
                  <div className="opacity-70">Technical SEO</div>
                  <div className="text-lg font-bold">{detail.result.technical_score}/100</div>
                </div>
                <div className="rounded-[6px] border p-3 text-xs">
                  <div className="opacity-70">On-Page SEO</div>
                  <div className="text-lg font-bold">{detail.result.on_page_score}/100</div>
                </div>
                <div className="rounded-[6px] border p-3 text-xs">
                  <div className="opacity-70">Structured Data</div>
                  <div className="text-lg font-bold">{detail.result.structured_data_score}/100</div>
                </div>
                <div className="rounded-[6px] border p-3 text-xs">
                  <div className="opacity-70">Accessibility & UX</div>
                  <div className="text-lg font-bold">{detail.result.accessibility_ux_score}/100</div>
                </div>
              </div>
            )}

            <h4 className="mb-2 text-xs font-bold uppercase">On-Page Snapshots ({detail.pages.length})</h4>
            <div className="mb-4 space-y-2">
              {detail.pages.map((pg) => (
                <div
                  key={pg.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-[6px] border p-2.5 text-xs"
                >
                  <div>
                    <div className="font-bold">{pg.page_url}</div>
                    <div className="opacity-80">
                      Title: {pg.title || "(missing)"} | H1: {pg.h1_count} | Words: {pg.word_count} | Schema:{" "}
                      {pg.structured_data_types_json.join(", ") || "None"}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      const snippet = `<title>${pg.title || ""}</title>\n<meta name="description" content="${pg.meta_description || ""}" />`;
                      void navigator.clipboard?.writeText(snippet);
                      setCopiedId(pg.id);
                    }}
                    className="rounded-[6px] border px-2 py-1 text-[11px] font-bold"
                  >
                    {copiedId === pg.id ? "Copied Metadata" : "Copy Metadata"}
                  </button>
                </div>
              ))}
            </div>

            <h4 className="mb-2 text-xs font-bold uppercase">Issues ({detail.issues.length})</h4>
            <div className="space-y-2">
              {detail.issues.map((iss) => (
                <div key={iss.id} className="rounded-[6px] border p-2.5 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold">
                      [{iss.severity}] {iss.title}
                    </span>
                    <span className="opacity-70">{iss.category}</span>
                  </div>
                  <div className="mt-1 opacity-80">{iss.description}</div>
                  <div className="mt-1 font-semibold text-emerald-700 dark:text-emerald-300">
                    Fix: {iss.recommended_fix}
                  </div>
                </div>
              ))}
            </div>
          </PulseCard>
        )}
      </div>
    );
  }

  // Keywords & Search Console View
  const keywords = keywordsQuery.data?.data ?? [];
  const kwMeta = keywordsQuery.data?.meta as { total_items?: number; total_pages?: number } | undefined;

  return (
    <div className="space-y-6" data-testid="seo-keywords-view">
      <PulseCard
        eyebrow="KEYWORD RESEARCH & PROVENANCE TRACKING"
        title="Keyword Management"
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Button
              data-testid="seo-sync-keywords-btn"
              disabled={!selectedWebsiteId}
              loading={syncKeywordsMutation.isPending}
              loadingLabel="Syncing"
              onClick={() => syncKeywordsMutation.mutate()}
              icon={<RefreshCw />}
              variant="dark"
              size="sm"
            >
              {syncKeywordsMutation.isPending ? "Syncing..." : "Sync GSC / GBP Metrics"}
            </Button>
          </div>
        }
      
        hint={{
          what: "Displays and manages keyword management controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes keyword management governance and day-to-day workflow execution.",
        }}
      >
        <div className="mb-4 grid gap-3 md:grid-cols-3">
          <div className="flex gap-2">
            <input
              aria-label="New Keyword"
              value={newKwText}
              onChange={(e) => setNewKwText(e.target.value)}
              placeholder="Add keyword..."
              className="w-full rounded-[6px] border px-2.5 py-1.5 text-xs"
            />
            <select
              aria-label="Keyword Intent"
              value={newKwIntent}
              onChange={(e) => setNewKwIntent(e.target.value)}
              className="rounded-[6px] border px-2 py-1.5 text-xs"
            >
              <option value="BRANDED">Branded</option>
              <option value="NON_BRANDED">Non-Branded</option>
              <option value="INFORMATIONAL">Informational</option>
              <option value="COMMERCIAL">Commercial</option>
              <option value="TRANSACTIONAL">Transactional</option>
              <option value="LOCAL">Local</option>
              <option value="COMPETITOR">Competitor</option>
            </select>
            <button
              type="button"
              data-testid="seo-add-keyword-btn"
              disabled={!selectedWebsiteId || !newKwText.trim()}
              onClick={() => createKeywordMutation.mutate()}
              className="rounded-[6px] bg-[var(--brand-primary)] px-3 py-1.5 text-xs font-bold text-white disabled:opacity-50"
            >
              Add
            </button>
          </div>

          <div className="flex gap-2">
            <input
              aria-label="New Keyword Group"
              value={newGroupName}
              onChange={(e) => setNewGroupName(e.target.value)}
              placeholder="New keyword group..."
              className="w-full rounded-[6px] border px-2.5 py-1.5 text-xs"
            />
            <button
              type="button"
              disabled={!selectedWebsiteId || !newGroupName.trim()}
              onClick={() => createGroupMutation.mutate()}
              className="rounded-[6px] border px-3 py-1.5 text-xs font-bold"
            >
              Group ({kwGroupsQuery.data?.length ?? 0})
            </button>
          </div>

          <div className="flex gap-2">
            <SearchInput
              value={kwSearch}
              onChange={(val) => {
                setKwSearch(val);
                setKwPage(1);
              }}
              placeholder="Search keywords..."
            />
            <select
              aria-label="Filter Keyword Intent"
              value={kwIntent}
              onChange={(e) => {
                setKwIntent(e.target.value);
                setKwPage(1);
              }}
              className="rounded-[6px] border px-2 py-1.5 text-xs"
            >
              <option value="">All Intents</option>
              <option value="BRANDED">Branded</option>
              <option value="NON_BRANDED">Non-Branded</option>
              <option value="LOCAL">Local</option>
              <option value="COMMERCIAL">Commercial</option>
            </select>
          </div>
        </div>

        {keywords.length === 0 ? (
          <EmptyState
            title="No tracked keywords yet"
            description="Add keywords to track measured Search Console / GBP performance. Unavailable search volume or difficulty is never fabricated."
          />
        ) : (
          <div className="space-y-3">
            <DataTable
              rows={keywords}
              rowKey={(k) => k.id}
              columns={[
                { key: "keyword_text", header: "Keyword", render: (k) => k.keyword_text },
                { key: "intent_category", header: "Intent", render: (k) => k.intent_category },
                {
                  key: "latest_impressions",
                  header: "Impressions",
                  render: (k) =>
                    k.latest_impressions !== null && k.latest_impressions !== undefined
                      ? String(k.latest_impressions)
                      : "Unavailable",
                },
                {
                  key: "latest_clicks",
                  header: "Clicks",
                  render: (k) =>
                    k.latest_clicks !== null && k.latest_clicks !== undefined
                      ? String(k.latest_clicks)
                      : "Unavailable",
                },
                {
                  key: "latest_avg_position",
                  header: "Avg Position",
                  render: (k) =>
                    k.latest_avg_position !== null && k.latest_avg_position !== undefined
                      ? `${k.latest_avg_position} (${k.position_provenance})`
                      : "Unavailable",
                },
                {
                  key: "volume_provenance",
                  header: "Volume / Diff",
                  render: (k) =>
                    k.latest_search_volume !== null && k.latest_search_volume !== undefined
                      ? `${k.latest_search_volume} (${k.volume_provenance})`
                      : "Unavailable",
                },
              ]}
            />
            <div className="flex flex-wrap items-center justify-between gap-3">
              <PageSizeSelector
                pageSize={kwPageSize}
                onPageSizeChange={(s) => {
                  setKwPageSize(s);
                  setKwPage(1);
                }}
              />
              <Pagination
                page={kwPage}
                totalPages={Math.max(1, Number(kwMeta?.total_pages ?? 1))}
                totalItems={Number(kwMeta?.total_items ?? keywords.length)}
                pageSize={kwPageSize}
                hasPrevious={kwPage > 1}
                hasNext={kwPage < Math.max(1, Number(kwMeta?.total_pages ?? 1))}
                onPageChange={setKwPage}
              />
            </div>
          </div>
        )}
      </PulseCard>

      <PulseCard
        eyebrow="GOOGLE SEARCH CONSOLE"
        title="Search Performance Breakdown"
        actions={
          <select
            aria-label="GSC Dimension"
            value={gscDimension}
            onChange={(e) => setGscDimension(e.target.value)}
            className="rounded-[6px] border px-2.5 py-1.5 text-xs font-bold"
          >
            <option value="query">Queries</option>
            <option value="page">Pages</option>
            <option value="country">Countries</option>
            <option value="device">Devices</option>
            <option value="searchAppearance">Search Appearance</option>
          </select>
        }
      
        hint={{
          what: "Displays and manages search performance breakdown controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes search performance breakdown governance and day-to-day workflow execution.",
        }}
      >
        {!gscQuery.data?.available ? (
          <p className="text-xs opacity-75">
            {gscQuery.data?.status_reason ||
              "Connect Google Search Console in Connected Accounts to view query, page, country, and device performance."}
          </p>
        ) : (
          <DataTable
            rows={gscQuery.data.rows}
            rowKey={(r) => r.keys.join("|")}
            columns={[
              { key: "key", header: gscDimension.toUpperCase(), render: (r) => r.keys.join(" / ") },
              { key: "clicks", header: "Clicks", render: (r) => String(r.clicks) },
              { key: "impressions", header: "Impressions", render: (r) => String(r.impressions) },
              { key: "ctr", header: "CTR", render: (r) => `${(r.ctr * 100).toFixed(2)}%` },
              { key: "position", header: "Position", render: (r) => String(r.position) },
            ]}
          />
        )}
      </PulseCard>
    </div>
  );
}
