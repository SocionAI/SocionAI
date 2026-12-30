"use client";

import type {
  CampaignAnalyticsSummary,
  CampaignAudienceSegmentItem,
  CampaignCalendarEventItem,
  CampaignDashboardOverview,
  CampaignDetail,
  CampaignObjectiveDescriptor,
  CampaignSummary,
  ChannelCapabilityDescriptor,
} from "@socion/ts-types";
import {
  apiRequest,
  DataTable,
  type DataTableColumn,
  type FilterPrimitive,
  FilterBar,
  LoadingState,
  MultiSelectDropdown,
  Pagination,
  PulseCard,
  resolveApiBaseUrl,
  SearchInput,
  StatusBadge,
  usePaginatedQuery,
} from "@socion/ui";
import React, { useCallback, useEffect, useState } from "react";
import { useCustomerSessionStore } from "@/store/session";
import { CampaignDetailView } from "./CampaignDetailView";
import { CampaignWizardModal } from "./CampaignWizardModal";

type WorkspaceSection = "overview" | "campaigns" | "calendar" | "audiences" | "reports";

interface CampaignFilters extends Record<string, FilterPrimitive> {
  status?: string[];
  objective?: string[];
  provider_key?: string[];
}

export function CampaignsWorkspacePanel(): React.ReactElement {
  const accessToken = useCustomerSessionStore((s) => s.accessToken);
  const user = useCustomerSessionStore((s) => s.user);
  const activeOrgId = useCustomerSessionStore((s) => s.activeOrgId) ?? "";
  const organizations = useCustomerSessionStore((s) => s.organizations) ?? [];
  const activeOrg = organizations.find((o) => o.organization_id === activeOrgId) ?? organizations[0];
  const isViewer = activeOrg?.role === "VIEWER";

  const [section, setSection] = useState<WorkspaceSection>("campaigns");
  const [wizardOpen, setWizardOpen] = useState(false);
  const [selectedCampaign, setSelectedCampaign] = useState<CampaignDetail | null>(null);

  const [dashboard, setDashboard] = useState<CampaignDashboardOverview | null>(null);
  const [objectives, setObjectives] = useState<CampaignObjectiveDescriptor[]>([]);
  const [channelCaps, setChannelCaps] = useState<ChannelCapabilityDescriptor[]>([]);
  const [calendarEvents, setCalendarEvents] = useState<CampaignCalendarEventItem[]>([]);
  const [audiences, setAudiences] = useState<CampaignAudienceSegmentItem[]>([]);
  const [analytics, setAnalytics] = useState<CampaignAnalyticsSummary | null>(null);
  const [newSegName, setNewSegName] = useState("");
  const [auxBusy, setAuxBusy] = useState(false);

  const listQuery = usePaginatedQuery<CampaignSummary, CampaignFilters>({
    path: "/api/v1/campaigns",
    requestOptions: { accessToken, organizationId: activeOrgId },
    enabled: Boolean(user && activeOrgId),
    initialPageSize: 10,
    defaultSortBy: "created_at",
    defaultSortOrder: "desc",
    initialFilters: {},
  });

  const loadWorkspaceContext = useCallback(async () => {
    if (!user || !activeOrgId) return;
    try {
      const [catRes, dashRes, audRes] = await Promise.all([
        apiRequest<{
          objectives: CampaignObjectiveDescriptor[];
          channels: ChannelCapabilityDescriptor[];
        }>("/api/v1/campaigns/objectives", { accessToken, organizationId: activeOrgId }),
        apiRequest<CampaignDashboardOverview>("/api/v1/campaigns/dashboard", {
          accessToken,
          organizationId: activeOrgId,
        }),
        apiRequest<CampaignAudienceSegmentItem[]>("/api/v1/campaigns/audiences?page=1&page_size=50", {
          accessToken,
          organizationId: activeOrgId,
        }),
      ]);
      setObjectives(catRes.data.objectives);
      setChannelCaps(catRes.data.channels);
      setDashboard(dashRes.data);
      setAudiences(Array.isArray(audRes.data) ? audRes.data : []);
    } catch {
      // Handled smoothly inside individual views
    }
  }, [accessToken, user, activeOrgId]);

  useEffect(() => {
    void loadWorkspaceContext();
  }, [loadWorkspaceContext]);

  useEffect(() => {
    if (!user || !activeOrgId) return;
    if (section === "calendar") {
      void apiRequest<CampaignCalendarEventItem[]>("/api/v1/campaigns/calendar", {
        accessToken,
        organizationId: activeOrgId,
      })
        .then((res) => setCalendarEvents(Array.isArray(res.data) ? res.data : []))
        .catch(() => setCalendarEvents([]));
    } else if (section === "reports") {
      void apiRequest<CampaignAnalyticsSummary>("/api/v1/campaigns/analytics/summary", {
        accessToken,
        organizationId: activeOrgId,
      })
        .then((res) => setAnalytics(res.data))
        .catch(() => setAnalytics(null));
    }
  }, [section, accessToken, user, activeOrgId]);

  const openCampaignDetail = async (id: string): Promise<void> => {
    try {
      const res = await apiRequest<CampaignDetail>(`/api/v1/campaigns/${id}`, {
        accessToken,
        organizationId: activeOrgId,
      });
      setSelectedCampaign(res.data);
    } catch {
      // No-op
    }
  };

  const handleCreateAudienceSegment = async (): Promise<void> => {
    if (!newSegName.trim()) return;
    setAuxBusy(true);
    try {
      await apiRequest("/api/v1/campaigns/audiences", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: { name: newSegName.trim(), segment_type: "INBOX_LEADS", consent_required: true },
      });
      setNewSegName("");
      await loadWorkspaceContext();
    } finally {
      setAuxBusy(false);
    }
  };

  const handleExportReport = (fmt: "csv" | "json"): void => {
    if (typeof window === "undefined") return;
    const base = resolveApiBaseUrl().replace(/\/+$/, "");
    void fetch(`${base}/api/v1/campaigns/analytics/export?export_format=${fmt}`, {
      credentials: "include",
      headers: {
        ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
        "X-Organization-ID": activeOrgId,
      },
    })
      .then((r) => r.blob())
      .then((blob) => {
        const url = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = url;
        link.download = `socionai-campaigns-report.${fmt}`;
        link.click();
        URL.revokeObjectURL(url);
      });
  };

  const columns: DataTableColumn<CampaignSummary>[] = [
    {
      key: "name",
      header: "Campaign",
      sortable: true,
      render: (row) => (
        <div>
          <p className="text-[11px] font-bold text-[#134E4A] dark:text-[#F59E0B]">{row.code}</p>
          <p className="font-bold">{row.name}</p>
        </div>
      ),
    },
    {
      key: "status",
      header: "Status",
      sortable: true,
      render: (row) => <StatusBadge status={row.status} />,
    },
    {
      key: "objective",
      header: "Objective",
      render: (row) => <span className="text-xs font-medium">{row.objective.replace(/_/g, " ")}</span>,
    },
    {
      key: "channels",
      header: "Channels",
      render: (row) => (
        <span className="text-xs">
          {row.channel_keys.length > 0 ? row.channel_keys.join(", ") : `${row.channels_count} attached`}
        </span>
      ),
    },
    {
      key: "budget",
      header: "Spend / Budget",
      render: (row) => (
        <span className="text-xs font-semibold">
          {(row.actual_spend_cents / 100).toFixed(2)} / {(row.planned_budget_cents / 100).toFixed(2)}{" "}
          {row.currency}
        </span>
      ),
    },
    {
      key: "start_at",
      header: "Window",
      sortable: true,
      render: (row) => (
        <span className="text-xs opacity-80">
          {row.start_at ? row.start_at.slice(0, 10) : "Unscheduled"}
        </span>
      ),
    },
    {
      key: "actions",
      header: "Actions",
      align: "right",
      render: (row) => (
        <button
          type="button"
          data-testid={`open-campaign-${row.code}`}
          onClick={(e) => {
            e.stopPropagation();
            void openCampaignDetail(row.id);
          }}
          className="rounded-[6px] bg-[var(--brand-ink)] px-3 py-1.5 text-xs font-bold uppercase text-white hover:bg-[var(--brand-primary)]"
        >
          Manage
        </button>
      ),
    },
  ];

  if (selectedCampaign) {
    return (
      <CampaignDetailView
        campaign={selectedCampaign}
        accessToken={accessToken}
        organizationId={activeOrgId}
        channelCapabilities={channelCaps}
        availableAudiences={audiences}
        onBack={() => {
          setSelectedCampaign(null);
          listQuery.refetch();
          void loadWorkspaceContext();
        }}
        onUpdated={(updated) => setSelectedCampaign(updated)}
      />
    );
  }

  return (
    <section data-testid="campaigns-workspace-panel" className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-[12px] border-2 border-[var(--brand-primary)]/20 bg-white p-5 dark:border-white/10 dark:bg-[#090D16]">
        <div>
          <p className="text-xs font-bold uppercase tracking-wider text-[var(--brand-primary)]">
            SocionAI OMNICHANNEL ORCHESTRATION
          </p>
          <h1 className="text-2xl font-bold">Campaign Management Command Center</h1>
          <p className="text-sm opacity-75">
            Plan, approve, budget, schedule, and track campaigns across Organic Social, GBP, WhatsApp, Google Ads & GA4.
          </p>
        </div>

        <button
          type="button"
          data-testid="launch-campaign-wizard-btn"
          disabled={isViewer}
          title={isViewer ? "Read-only Viewer role cannot create campaigns." : undefined}
          onClick={() => {
            if (!isViewer) setWizardOpen(true);
          }}
          className="rounded-[8px] bg-[var(--brand-primary)] px-5 py-2.5 text-xs font-bold uppercase tracking-wider text-white shadow hover:bg-[#134E4A] disabled:cursor-not-allowed disabled:opacity-50"
        >
          + Create Campaign
        </button>
      </div>

      <div className="flex flex-wrap gap-2">
        {(
          [
            ["overview", "Dashboard KPIs"],
            ["campaigns", "All Campaigns"],
            ["calendar", "Campaign Calendar"],
            ["audiences", "Audience Segments"],
            ["reports", "Analytics & Exports"],
          ] as Array<[WorkspaceSection, string]>
        ).map(([id, label]) => (
          <button
            key={id}
            type="button"
            data-testid={`campaigns-subtab-${id}`}
            onClick={() => setSection(id)}
            className={`rounded-[6px] px-4 py-2 text-xs font-bold uppercase tracking-wider transition ${
              section === id
                ? "bg-[var(--brand-ink)] text-white dark:bg-[var(--brand-primary)]"
                : "bg-white text-[var(--brand-ink)] hover:bg-[#F0FDFA] dark:bg-[#1C1813] dark:text-white"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {section === "overview" && (
        dashboard ? (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <PulseCard variant="default" eyebrow="TOTAL PORTFOLIO" title={String(dashboard.total_campaigns)}
        hint={{
          what: "Displays and manages total portfolio controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes total portfolio governance and day-to-day workflow execution.",
        }}
      >
              <p className="text-xs opacity-75">Active: {dashboard.active_campaigns} · Scheduled: {dashboard.scheduled_campaigns}</p>
            </PulseCard>
            <PulseCard variant="default" eyebrow="APPROVAL QUEUE" title={String(dashboard.pending_approval_campaigns)}
        hint={{
          what: "Displays and manages approval queue controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes approval queue governance and day-to-day workflow execution.",
        }}
      >
              <p className="text-xs opacity-75">Completed: {dashboard.completed_campaigns}</p>
            </PulseCard>
            <PulseCard
              variant="default"
              eyebrow="BUDGET BURN"
              title={`${dashboard.budget_utilization_pct.toFixed(1)}%`}
            
        hint={{
          what: "Displays and manages budget burn controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes budget burn governance and day-to-day workflow execution.",
          formula: "Net Total = SUM(Settled Line Items) - SUM(Applied Credits / Discounts)",
        }}
      >
              <p className="text-xs opacity-75">
                Actual: ${(dashboard.total_actual_spend_cents / 100).toFixed(2)} / $
                {(dashboard.total_planned_budget_cents / 100).toFixed(2)}
              </p>
            </PulseCard>
            <PulseCard variant="default" eyebrow="ATTRIBUTED LEADS" title={String(dashboard.total_leads)}
        hint={{
          what: "Displays and manages attributed leads controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes attributed leads governance and day-to-day workflow execution.",
        }}
      >
              <p className="text-xs opacity-75">Conversions: {dashboard.total_conversions} · ROAS: {dashboard.roas}x</p>
            </PulseCard>
          </div>
        ) : (
          <LoadingState message="Loading campaign portfolio KPIs..." />
        )
      )}

      {section === "campaigns" && (
        <div className="space-y-4">
          <FilterBar
            activeFilters={listQuery.table.filters.activeFilters}
            onRemoveFilter={(k) => listQuery.table.filters.removeFilter(k as keyof CampaignFilters)}
            onClearAll={listQuery.table.resetAll}
          >
            <SearchInput
              value={listQuery.table.search.query}
              onChange={listQuery.table.search.setQuery}
              placeholder="Search name or code..."
              testId="campaigns-search-input"
              className="min-w-[220px] flex-1"
            />
            <MultiSelectDropdown
              label="Status"
              selectedValues={listQuery.table.filters.filters.status ?? []}
              testId="campaigns-status-filter"
              onChange={(vals) => listQuery.table.filters.setFilter("status", vals.length ? vals : undefined)}
              placeholder="All statuses"
              searchPlaceholder="Search status…"
              options={[
                { value: "DRAFT", label: "Draft" },
                { value: "PLANNED", label: "Planned" },
                { value: "PENDING_APPROVAL", label: "Pending Approval" },
                { value: "APPROVED", label: "Approved" },
                { value: "SCHEDULED", label: "Scheduled" },
                { value: "ACTIVE", label: "Active" },
                { value: "PAUSED", label: "Paused" },
                { value: "COMPLETED", label: "Completed" },
              ]}
            />
            <MultiSelectDropdown
              label="Objective"
              selectedValues={listQuery.table.filters.filters.objective ?? []}
              testId="campaigns-objective-filter"
              onChange={(vals) => listQuery.table.filters.setFilter("objective", vals.length ? vals : undefined)}
              placeholder="All objectives"
              searchPlaceholder="Search objective…"
              options={objectives.map((o) => ({ value: o.code, label: o.label }))}
            />
            <MultiSelectDropdown
              label="Channel"
              selectedValues={listQuery.table.filters.filters.provider_key ?? []}
              testId="campaigns-channel-filter"
              onChange={(vals) =>
                listQuery.table.filters.setFilter("provider_key", vals.length ? vals : undefined)
              }
              placeholder="All channels"
              searchPlaceholder="Search channel…"
              options={channelCaps.map((c) => ({ value: c.provider_key, label: c.label }))}
            />
          </FilterBar>

          <DataTable<CampaignSummary>
            columns={columns}
            rows={listQuery.items}
            rowKey={(r) => r.id}
            isLoading={listQuery.isLoading}
            error={listQuery.error}
            onRetry={listQuery.refetch}
            sortBy={listQuery.table.sorting.sortBy}
            sortOrder={listQuery.table.sorting.sortOrder}
            onSort={listQuery.table.sorting.toggleSort}
            onRowClick={(r) => void openCampaignDetail(r.id)}
            emptyTitle="No campaigns match your filters"
            emptyDescription="Create your first omnichannel marketing campaign or clear active filters."
            emptyActionLabel="+ Create Campaign"
            onEmptyAction={() => setWizardOpen(true)}
            testId="campaigns-data-table"
          />

          <Pagination
            page={listQuery.pagination.page}
            pageSize={listQuery.pagination.page_size}
            totalItems={listQuery.pagination.total_items}
            totalPages={listQuery.pagination.total_pages}
            hasNext={listQuery.pagination.has_next}
            hasPrevious={listQuery.pagination.has_previous}
            onPageChange={listQuery.table.pagination.setPage}
            onPageSizeChange={listQuery.table.pagination.setPageSize}
          />
        </div>
      )}

      {section === "calendar" && (
        <PulseCard variant="default" eyebrow="UNIFIED TIMELINE" title="Campaign Windows & Linked Scheduled Posts"
        hint={{
          what: "Displays and manages campaign windows & linked scheduled posts controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes campaign windows & linked scheduled posts governance and day-to-day workflow execution.",
        }}
      >
          {calendarEvents.length === 0 ? (
            <p className="text-xs opacity-70">No scheduled campaigns or posts in the timeline yet.</p>
          ) : (
            <ul className="space-y-2 text-xs">
              {calendarEvents.map((ev) => (
                <li
                  key={`${ev.event_kind}-${ev.id}`}
                  className="flex flex-wrap items-center justify-between gap-2 rounded border border-[var(--brand-ink)]/10 p-3 dark:border-white/10"
                >
                  <div>
                    <span className="font-bold text-[#134E4A] dark:text-[#F59E0B]">{ev.event_kind}</span>
                    <p className="text-sm font-bold">{ev.title}</p>
                    <p className="opacity-75">
                      {ev.starts_at ? ev.starts_at.slice(0, 10) : "TBD"} →{" "}
                      {ev.ends_at ? ev.ends_at.slice(0, 10) : "Single Event"}
                    </p>
                  </div>
                  <StatusBadge status={ev.status} />
                </li>
              ))}
            </ul>
          )}
        </PulseCard>
      )}

      {section === "audiences" && (
        <PulseCard variant="default" eyebrow="INBOX & CONSENT SEGMENTS" title="Reusable Target Audiences"
        hint={{
          what: "Displays and manages reusable target audiences controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes reusable target audiences governance and day-to-day workflow execution.",
        }}
      >
          <div className="mb-4 flex gap-2">
            <input
              value={newSegName}
              onChange={(e) => setNewSegName(e.target.value)}
              placeholder="New segment name (evaluates opted-in Inbox contacts)..."
              data-testid="audience-segment-name-input"
              className="flex-1 rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-sm dark:border-white/20 dark:bg-[var(--brand-ink)]"
            />
            <button
              type="button"
              disabled={auxBusy}
              data-testid="create-audience-segment-btn"
              onClick={() => void handleCreateAudienceSegment()}
              className="rounded-[6px] bg-[var(--brand-primary)] px-4 py-2 text-xs font-bold uppercase text-white"
            >
              Create Segment
            </button>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            {audiences.map((a) => (
              <div key={a.id} className="rounded border border-[var(--brand-ink)]/10 p-3 text-xs dark:border-white/10">
                <p className="text-sm font-bold">{a.name}</p>
                <p className="opacity-75">
                  Reach: {a.estimated_reach} · Opted In: {a.opted_in_count} · Suppressed: {a.suppressed_count}
                </p>
              </div>
            ))}
          </div>
        </PulseCard>
      )}

      {section === "reports" && (
        <PulseCard variant="default" eyebrow="ATTRIBUTION & EXPORT" title="Cross-Channel Campaign Reports"
        hint={{
          what: "Displays and manages cross-channel campaign reports controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes cross-channel campaign reports governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
          <div className="mb-4 flex flex-wrap gap-2">
            <button
              type="button"
              data-testid="export-campaigns-csv-btn"
              onClick={() => handleExportReport("csv")}
              className="rounded-[6px] bg-[var(--brand-ink)] px-4 py-2 text-xs font-bold uppercase text-white hover:bg-[var(--brand-primary)]"
            >
              Export CSV
            </button>
            <button
              type="button"
              data-testid="export-campaigns-json-btn"
              onClick={() => handleExportReport("json")}
              className="rounded-[6px] border border-[var(--brand-ink)]/25 px-4 py-2 text-xs font-bold uppercase dark:border-white/25"
            >
              Export JSON
            </button>
          </div>
          {analytics ? (
            <div className="space-y-3 text-xs">
              <p className="font-bold">
                Impressions: {analytics.total_impressions} · Clicks: {analytics.total_clicks} (CTR{" "}
                {analytics.ctr_pct}%) · Leads: {analytics.total_leads} · ROAS: {analytics.roas}x
              </p>
              {analytics.by_channel.map((ch) => (
                <div
                  key={String(ch.provider_key)}
                  className="flex justify-between rounded border border-[var(--brand-ink)]/10 p-2 dark:border-white/10"
                >
                  <span className="font-bold">{String(ch.provider_key)}</span>
                  <span>
                    {String(ch.impressions)} impr · {String(ch.clicks)} clicks · {String(ch.leads)} leads
                  </span>
                </div>
              ))}
            </div>
          ) : (
            <LoadingState message="Computing multi-channel attribution summary..." />
          )}
        </PulseCard>
      )}

      <CampaignWizardModal
        open={wizardOpen}
        accessToken={accessToken}
        organizationId={activeOrgId}
        objectives={objectives}
        channelCapabilities={channelCaps}
        onClose={() => setWizardOpen(false)}
        onCreated={(created) => {
          listQuery.refetch();
          void loadWorkspaceContext();
          setSelectedCampaign(created);
        }}
      />
    </section>
  );
}
