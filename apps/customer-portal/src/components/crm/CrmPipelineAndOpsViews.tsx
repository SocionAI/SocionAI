"use client";

import type {
  CrmActivityDTO,
  CrmCustomFieldDTO,
  CrmExportJobDTO,
  CrmImportJobDTO,
  CrmLeadSourceDTO,
  CrmLifecycleStageDTO,
  CrmOpportunityDTO,
  CrmPipelineDTO,
  CrmScoringRuleDTO,
  CrmSegmentDTO,
  CrmSettingsDTO,
  CrmTagDTO,
} from "@socion/ts-types";
import {
  DataTable,
  EmptyState,
  Pagination,
  PulseCard,
  SearchInput,
  StatusBadge,
  apiRequest,
  paginatedRequest,
  resolveApiBaseUrl,
  useTableState,
} from "@socion/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
import { useCustomerSessionStore } from "@/store/session";

export function CrmPipelinesView({
  onError,
  onSuccess,
}: {
  onError: (msg: string | null) => void;
  onSuccess: (msg: string) => void;
}): React.ReactElement {
  const { activeOrgId } = useCustomerSessionStore();
  const queryClient = useQueryClient();
  const [viewMode, setViewMode] = useState<"kanban" | "table">("kanban");
  const [selectedPipelineId, setSelectedPipelineId] = useState<string>("");
  const [newTitle, setNewTitle] = useState("");
  const [newAmount, setNewAmount] = useState("2500");
  const [dragOppId, setDragOppId] = useState<string | null>(null);
  const table = useTableState({ initialPageSize: 10, defaultSortBy: "created_at", defaultSortOrder: "desc" });

  const pipelinesQuery = useQuery({
    queryKey: ["crm-pipelines", activeOrgId],
    enabled: Boolean(activeOrgId),
    queryFn: async () => (await apiRequest<CrmPipelineDTO[]>("/api/v1/crm/pipelines", { organizationId: activeOrgId })).data,
  });

  const activePipeline =
    pipelinesQuery.data?.find((p) => p.id === selectedPipelineId) ?? pipelinesQuery.data?.[0];

  const summaryQuery = useQuery({
    queryKey: ["crm-pipeline-summary", activeOrgId, activePipeline?.id],
    enabled: Boolean(activeOrgId && activePipeline?.id),
    queryFn: async () =>
      (
        await apiRequest<{
          open_count: number;
          won_count: number;
          lost_count: number;
          open_pipeline_value_cents: number;
          expected_revenue_cents: number;
          won_revenue_cents: number;
          win_rate_pct: number;
        }>("/api/v1/crm/pipelines/summary", {
          organizationId: activeOrgId,
          query: { pipeline_id: activePipeline?.id },
        })
      ).data,
  });

  const oppsQuery = useQuery({
    queryKey: ["crm-opportunities", activeOrgId, activePipeline?.id, table.queryParams],
    enabled: Boolean(activeOrgId && activePipeline?.id),
    queryFn: async () =>
      paginatedRequest<CrmOpportunityDTO>("/api/v1/crm/opportunities", {
        organizationId: activeOrgId,
        query: { ...table.queryParams, pipeline_id: activePipeline?.id },
      }),
  });

  const handleCreateOpp = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTitle.trim() || !activePipeline) return;
    onError(null);
    try {
      const amountCents = Math.max(0, Math.round(Number.parseFloat(newAmount || "0") * 100));
      await apiRequest("/api/v1/crm/opportunities", {
        method: "POST",
        organizationId: activeOrgId,
        includeIdempotencyKey: true,
        body: {
          pipeline_id: activePipeline.id,
          title: newTitle.trim(),
          amount_cents: amountCents,
          currency: activePipeline.currency || "USD",
        },
      });
      setNewTitle("");
      onSuccess("Opportunity created.");
      await queryClient.invalidateQueries({ queryKey: ["crm-opportunities"] });
      await queryClient.invalidateQueries({ queryKey: ["crm-pipeline-summary"] });
    } catch (err) {
      onError(err instanceof Error ? err.message : "Could not create opportunity.");
    }
  };

  const handleMoveStage = async (oppId: string, stageId: string) => {
    onError(null);
    try {
      await apiRequest(`/api/v1/crm/opportunities/${oppId}/move-stage`, {
        method: "POST",
        organizationId: activeOrgId,
        body: { stage_id: stageId },
      });
      onSuccess("Opportunity stage updated.");
      await queryClient.invalidateQueries({ queryKey: ["crm-opportunities"] });
      await queryClient.invalidateQueries({ queryKey: ["crm-pipeline-summary"] });
    } catch (err) {
      onError(err instanceof Error ? err.message : "Could not move opportunity.");
    }
  };

  const opps = oppsQuery.data?.items ?? [];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Select Pipeline"
            value={activePipeline?.id || ""}
            onChange={(e) => setSelectedPipelineId(e.target.value)}
            className="min-h-10 rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 text-xs font-bold dark:border-white/20 dark:bg-[#1C1813]"
          >
            {(pipelinesQuery.data ?? []).map((p) => (
              <option key={p.id} value={p.id}>
                {p.name} ({p.currency})
              </option>
            ))}
          </select>
          <button
            type="button"
            onClick={() => setViewMode("kanban")}
            className={`min-h-9 rounded-[6px] px-3 text-xs font-bold ${
              viewMode === "kanban" ? "bg-[var(--brand-primary)] text-white" : "border border-[var(--brand-ink)]/20 dark:border-white/20"
            }`}
          >
            Kanban View
          </button>
          <button
            type="button"
            onClick={() => setViewMode("table")}
            className={`min-h-9 rounded-[6px] px-3 text-xs font-bold ${
              viewMode === "table" ? "bg-[var(--brand-primary)] text-white" : "border border-[var(--brand-ink)]/20 dark:border-white/20"
            }`}
          >
            Table View
          </button>
        </div>

        <form onSubmit={(e) => void handleCreateOpp(e)} className="flex flex-wrap items-center gap-2">
          <input
            type="text"
            value={newTitle}
            onChange={(e) => setNewTitle(e.target.value)}
            placeholder="New opportunity title..."
            className="min-h-9 rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 text-xs dark:border-white/20 dark:bg-[#1C1813]"
          />
          <input
            type="number"
            min="0"
            step="1"
            value={newAmount}
            onChange={(e) => setNewAmount(e.target.value)}
            aria-label="Opportunity amount"
            className="min-h-9 w-24 rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2.5 text-xs dark:border-white/20 dark:bg-[#1C1813]"
          />
          <button
            type="submit"
            className="min-h-9 rounded-[6px] bg-[var(--brand-ink)] px-3 text-xs font-bold text-white hover:bg-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)]"
          >
            + Add Deal
          </button>
        </form>
      </div>

      {summaryQuery.data && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <PulseCard title="Open Pipeline"
        hint={{
          what: "Displays and manages open pipeline controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes open pipeline governance and day-to-day workflow execution.",
        }}
      >
            <p className="text-lg font-extrabold">${(summaryQuery.data.open_pipeline_value_cents / 100).toLocaleString()}</p>
          </PulseCard>
          <PulseCard title="Expected Revenue"
        hint={{
          what: "Displays and manages expected revenue controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes expected revenue governance and day-to-day workflow execution.",
          formula: "Net Total = SUM(Settled Line Items) - SUM(Applied Credits / Discounts)",
        }}
      >
            <p className="text-lg font-extrabold">${(summaryQuery.data.expected_revenue_cents / 100).toLocaleString()}</p>
          </PulseCard>
          <PulseCard title="Won Revenue"
        hint={{
          what: "Displays and manages won revenue controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes won revenue governance and day-to-day workflow execution.",
          formula: "Net Total = SUM(Settled Line Items) - SUM(Applied Credits / Discounts)",
        }}
      >
            <p className="text-lg font-extrabold text-emerald-700 dark:text-emerald-400">
              ${(summaryQuery.data.won_revenue_cents / 100).toLocaleString()}
            </p>
          </PulseCard>
          <PulseCard title="Win Rate"
        hint={{
          what: "Displays and manages win rate controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes win rate governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
            <p className="text-lg font-extrabold">{summaryQuery.data.win_rate_pct}%</p>
          </PulseCard>
        </div>
      )}

      {viewMode === "kanban" && activePipeline ? (
        <div className="grid grid-cols-1 gap-3 overflow-x-auto md:grid-cols-3 xl:grid-cols-6">
          {activePipeline.stages.map((stage) => {
            const stageOpps = opps.filter((o) => o.stage_id === stage.id);
            return (
              <div
                key={stage.id}
                onDragOver={(e) => e.preventDefault()}
                onDrop={() => {
                  if (dragOppId) {
                    void handleMoveStage(dragOppId, stage.id);
                    setDragOppId(null);
                  }
                }}
                className="flex min-h-[260px] flex-col gap-2 rounded-[10px] border border-[var(--brand-ink)]/15 bg-[#F0FDFA]/40 p-3 dark:border-white/15 dark:bg-[#1C1813]"
              >
                <div className="flex items-center justify-between border-b border-[var(--brand-ink)]/10 pb-2 dark:border-white/10">
                  <span className="text-xs font-extrabold">{stage.name}</span>
                  <span className="rounded-full bg-[var(--brand-ink)]/10 px-2 py-0.5 text-[10px] font-bold dark:bg-white/10">
                    {stageOpps.length}
                  </span>
                </div>
                {stageOpps.map((opp) => (
                  <div
                    key={opp.id}
                    draggable
                    onDragStart={() => setDragOppId(opp.id)}
                    className="rounded-[8px] border border-[var(--brand-ink)]/15 bg-white p-2.5 text-xs shadow-sm dark:border-white/15 dark:bg-[var(--brand-ink)]"
                  >
                    <p className="font-bold">{opp.title}</p>
                    <p className="mt-1 opacity-75">
                      ${(opp.amount_cents / 100).toLocaleString()} {opp.currency} • {opp.probability}%
                    </p>
                    <div className="mt-2">
                      <select
                        aria-label={`Move stage for ${opp.title}`}
                        value={opp.stage_id}
                        onChange={(e) => void handleMoveStage(opp.id, e.target.value)}
                        className="w-full rounded border border-[var(--brand-ink)]/15 bg-white px-1.5 py-1 text-[11px] dark:border-white/20 dark:bg-[#1E293B]"
                      >
                        {activePipeline.stages.map((st) => (
                          <option key={st.id} value={st.id}>
                            Move: {st.name}
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>
                ))}
              </div>
            );
          })}
        </div>
      ) : (
        <div className="space-y-3">
          <SearchInput
            value={table.search.query}
            onChange={table.search.setQuery}
            placeholder="Search opportunities..."
          />
          <DataTable
            rows={opps}
            rowKey={(r) => r.id}
            isLoading={oppsQuery.isLoading}
            sortBy={table.sorting.sortBy}
            sortOrder={table.sorting.sortOrder}
            onSort={table.sorting.toggleSort}
            emptyTitle="No opportunities in this pipeline"
            columns={[
              { key: "title", header: "Title", sortable: true, render: (r) => <span className="font-bold">{r.title}</span> },
              {
                key: "amount_cents",
                header: "Value",
                sortable: true,
                render: (r) => `$${(r.amount_cents / 100).toLocaleString()} ${r.currency}`,
              },
              { key: "probability", header: "Prob.", sortable: true, render: (r) => `${r.probability}%` },
              { key: "status", header: "Status", render: (r) => <StatusBadge status={r.status} /> },
              {
                key: "move",
                header: "Stage",
                render: (r) =>
                  activePipeline ? (
                    <select
                      aria-label={`Stage for ${r.title}`}
                      value={r.stage_id}
                      onChange={(e) => void handleMoveStage(r.id, e.target.value)}
                      className="rounded border border-[var(--brand-ink)]/20 bg-white px-2 py-1 text-xs dark:border-white/20 dark:bg-[#1C1813]"
                    >
                      {activePipeline.stages.map((st) => (
                        <option key={st.id} value={st.id}>
                          {st.name}
                        </option>
                      ))}
                    </select>
                  ) : (
                    "-"
                  ),
              },
            ]}
          />
          {oppsQuery.data && (
            <Pagination
              page={table.pagination.page}
              pageSize={table.pagination.pageSize}
              totalItems={oppsQuery.data.pagination.total_items}
              totalPages={oppsQuery.data.pagination.total_pages}
              hasNext={oppsQuery.data.pagination.has_next}
              hasPrevious={oppsQuery.data.pagination.has_previous}
              onPageChange={table.pagination.setPage}
              onPageSizeChange={table.pagination.setPageSize}
            />
          )}
        </div>
      )}
    </div>
  );
}

export function CrmActivitiesView({
  onError,
  onSuccess,
}: {
  onError: (msg: string | null) => void;
  onSuccess: (msg: string) => void;
}): React.ReactElement {
  const { activeOrgId } = useCustomerSessionStore();
  const queryClient = useQueryClient();
  const table = useTableState({ initialPageSize: 10, defaultSortBy: "created_at", defaultSortOrder: "desc" });
  const [title, setTitle] = useState("");
  const [activityType, setActivityType] = useState("TASK");
  const [priority, setPriority] = useState("MEDIUM");
  const [statusFilter, setStatusFilter] = useState("");

  const activitiesQuery = useQuery({
    queryKey: ["crm-activities", activeOrgId, table.queryParams, statusFilter],
    enabled: Boolean(activeOrgId),
    queryFn: async () =>
      paginatedRequest<CrmActivityDTO>("/api/v1/crm/activities", {
        organizationId: activeOrgId,
        query: { ...table.queryParams, status: statusFilter || undefined },
      }),
  });

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim()) return;
    onError(null);
    try {
      await apiRequest("/api/v1/crm/activities", {
        method: "POST",
        organizationId: activeOrgId,
        body: { title: title.trim(), activity_type: activityType, priority },
      });
      setTitle("");
      onSuccess("CRM activity scheduled.");
      await queryClient.invalidateQueries({ queryKey: ["crm-activities"] });
    } catch (err) {
      onError(err instanceof Error ? err.message : "Could not create activity.");
    }
  };

  const handleComplete = async (id: string) => {
    try {
      await apiRequest(`/api/v1/crm/activities/${id}`, {
        method: "PATCH",
        organizationId: activeOrgId,
        body: { status: "COMPLETED" },
      });
      onSuccess("Activity marked completed.");
      await queryClient.invalidateQueries({ queryKey: ["crm-activities"] });
    } catch (err) {
      onError(err instanceof Error ? err.message : "Could not update activity.");
    }
  };

  return (
    <div className="space-y-4">
      <form onSubmit={(e) => void handleCreate(e)} className="flex flex-wrap items-center gap-2">
        <input
          type="text"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="New task, call, meeting, or follow-up..."
          className="min-h-9 min-w-[220px] flex-1 rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 text-xs dark:border-white/20 dark:bg-[#1C1813]"
        />
        <select
          aria-label="Activity Type"
          value={activityType}
          onChange={(e) => setActivityType(e.target.value)}
          className="min-h-9 rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2.5 text-xs dark:border-white/20 dark:bg-[#1C1813]"
        >
          {["TASK", "CALL", "MEETING", "EMAIL", "WHATSAPP", "FOLLOW_UP", "NOTE", "REMINDER"].map((t) => (
            <option key={t} value={t}>
              {t}
            </option>
          ))}
        </select>
        <select
          aria-label="Activity Priority"
          value={priority}
          onChange={(e) => setPriority(e.target.value)}
          className="min-h-9 rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2.5 text-xs dark:border-white/20 dark:bg-[#1C1813]"
        >
          {["LOW", "MEDIUM", "HIGH", "URGENT"].map((p) => (
            <option key={p} value={p}>
              {p}
            </option>
          ))}
        </select>
        <button
          type="submit"
          className="min-h-9 rounded-[6px] bg-[var(--brand-primary)] px-3.5 text-xs font-bold text-white"
        >
          + Log Activity
        </button>
      </form>

      <div className="flex flex-wrap items-center gap-2">
        <SearchInput value={table.search.query} onChange={table.search.setQuery} placeholder="Search activities..." />
        <select
          aria-label="Filter Activity Status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="min-h-9 rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2.5 text-xs dark:border-white/20 dark:bg-[#1C1813]"
        >
          <option value="">All Statuses</option>
          <option value="OPEN">OPEN</option>
          <option value="IN_PROGRESS">IN_PROGRESS</option>
          <option value="COMPLETED">COMPLETED</option>
          <option value="CANCELLED">CANCELLED</option>
        </select>
      </div>

      <DataTable
        rows={activitiesQuery.data?.items ?? []}
        rowKey={(r) => r.id}
        isLoading={activitiesQuery.isLoading}
        sortBy={table.sorting.sortBy}
        sortOrder={table.sorting.sortOrder}
        onSort={table.sorting.toggleSort}
        emptyTitle="No CRM activities yet"
        columns={[
          { key: "activity_type", header: "Type", render: (r) => <span className="font-bold">{r.activity_type}</span> },
          { key: "title", header: "Title", render: (r) => r.title },
          { key: "priority", header: "Priority", sortable: true, render: (r) => r.priority },
          { key: "status", header: "Status", sortable: true, render: (r) => <StatusBadge status={r.status} /> },
          {
            key: "actions",
            header: "Action",
            render: (r) =>
              r.status !== "COMPLETED" ? (
                <button
                  type="button"
                  onClick={() => void handleComplete(r.id)}
                  className="rounded bg-emerald-700 px-2.5 py-1 text-[11px] font-bold text-white"
                >
                  Mark Done
                </button>
              ) : (
                <span className="text-[11px] opacity-60">Done</span>
              ),
          },
        ]}
      />
      {activitiesQuery.data && (
        <Pagination
          page={table.pagination.page}
          pageSize={table.pagination.pageSize}
          totalItems={activitiesQuery.data.pagination.total_items}
          totalPages={activitiesQuery.data.pagination.total_pages}
          hasNext={activitiesQuery.data.pagination.has_next}
          hasPrevious={activitiesQuery.data.pagination.has_previous}
          onPageChange={table.pagination.setPage}
          onPageSizeChange={table.pagination.setPageSize}
        />
      )}
    </div>
  );
}

export function CrmSegmentsView({
  onError,
  onSuccess,
}: {
  onError: (msg: string | null) => void;
  onSuccess: (msg: string) => void;
}): React.ReactElement {
  const { activeOrgId } = useCustomerSessionStore();
  const queryClient = useQueryClient();
  const table = useTableState({ initialPageSize: 10, defaultSortBy: "created_at", defaultSortOrder: "desc" });
  const [name, setName] = useState("");
  const [stageFilter, setStageFilter] = useState("");

  const segmentsQuery = useQuery({
    queryKey: ["crm-segments", activeOrgId, table.queryParams],
    enabled: Boolean(activeOrgId),
    queryFn: async () =>
      paginatedRequest<CrmSegmentDTO>("/api/v1/crm/segments", {
        organizationId: activeOrgId,
        query: table.queryParams,
      }),
  });

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    onError(null);
    try {
      await apiRequest("/api/v1/crm/segments", {
        method: "POST",
        organizationId: activeOrgId,
        body: {
          name: name.trim(),
          segment_mode: "DYNAMIC",
          criteria_json: stageFilter ? { lifecycle_stage_key: stageFilter } : {},
        },
      });
      setName("");
      onSuccess("Customer segment saved & calculated.");
      await queryClient.invalidateQueries({ queryKey: ["crm-segments"] });
    } catch (err) {
      onError(err instanceof Error ? err.message : "Could not create segment.");
    }
  };

  const handleRecalc = async (segmentId: string) => {
    try {
      await apiRequest(`/api/v1/crm/segments/${segmentId}/recalculate`, {
        method: "POST",
        organizationId: activeOrgId,
      });
      onSuccess("Segment recalculated.");
      await queryClient.invalidateQueries({ queryKey: ["crm-segments"] });
    } catch (err) {
      onError(err instanceof Error ? err.message : "Could not recalculate segment.");
    }
  };

  return (
    <div className="space-y-4">
      <form onSubmit={(e) => void handleCreate(e)} className="flex flex-wrap items-center gap-2">
        <input
          type="text"
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Segment name (e.g. Active Customers)..."
          className="min-h-9 min-w-[200px] flex-1 rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 text-xs dark:border-white/20 dark:bg-[#1C1813]"
        />
        <select
          aria-label="Segment Lifecycle Filter"
          value={stageFilter}
          onChange={(e) => setStageFilter(e.target.value)}
          className="min-h-9 rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2.5 text-xs dark:border-white/20 dark:bg-[#1C1813]"
        >
          <option value="">All Lifecycle Stages</option>
          <option value="LEAD">LEAD</option>
          <option value="MQL">MQL</option>
          <option value="SQL">SQL</option>
          <option value="CUSTOMER">CUSTOMER</option>
          <option value="ACTIVE_CUSTOMER">ACTIVE_CUSTOMER</option>
          <option value="AT_RISK">AT_RISK</option>
          <option value="INACTIVE">INACTIVE</option>
        </select>
        <button type="submit" className="min-h-9 rounded-[6px] bg-[var(--brand-primary)] px-3.5 text-xs font-bold text-white">
          + Create Segment
        </button>
      </form>

      <DataTable
        rows={segmentsQuery.data?.items ?? []}
        rowKey={(r) => r.id}
        isLoading={segmentsQuery.isLoading}
        emptyTitle="No customer segments saved"
        columns={[
          { key: "name", header: "Segment", render: (r) => <span className="font-bold">{r.name}</span> },
          { key: "segment_mode", header: "Mode", render: (r) => r.segment_mode },
          { key: "member_count", header: "Members", render: (r) => r.member_count },
          {
            key: "actions",
            header: "Actions",
            render: (r) => (
              <button
                type="button"
                onClick={() => void handleRecalc(r.id)}
                className="rounded border border-[var(--brand-ink)]/20 px-2.5 py-1 text-[11px] font-bold hover:border-[var(--brand-primary)]"
              >
                Recalculate
              </button>
            ),
          },
        ]}
      />
    </div>
  );
}

export function CrmImportExportView({
  onError,
  onSuccess,
}: {
  onError: (msg: string | null) => void;
  onSuccess: (msg: string) => void;
}): React.ReactElement {
  const { activeOrgId } = useCustomerSessionStore();
  const queryClient = useQueryClient();
  const [csvText, setCsvText] = useState("full_name,email,phone_e164,company_name\nJane Doe,jane@example.com,+15550101234,Acme Corp");
  const [entityType, setEntityType] = useState<"CONTACT" | "LEAD">("CONTACT");
  const [exportFormat, setExportFormat] = useState<"CSV" | "XLSX">("CSV");
  const [previewJob, setPreviewJob] = useState<CrmImportJobDTO | null>(null);

  const importsQuery = useQuery({
    queryKey: ["crm-imports", activeOrgId],
    enabled: Boolean(activeOrgId),
    queryFn: async () => (await apiRequest<CrmImportJobDTO[]>("/api/v1/crm/imports", { organizationId: activeOrgId })).data,
  });

  const exportsQuery = useQuery({
    queryKey: ["crm-exports", activeOrgId],
    enabled: Boolean(activeOrgId),
    queryFn: async () => (await apiRequest<CrmExportJobDTO[]>("/api/v1/crm/exports", { organizationId: activeOrgId })).data,
  });

  const handlePreview = async () => {
    onError(null);
    try {
      const b64 = typeof window !== "undefined" ? window.btoa(unescape(encodeURIComponent(csvText))) : "";
      const res = await apiRequest<CrmImportJobDTO>("/api/v1/crm/imports/preview", {
        method: "POST",
        organizationId: activeOrgId,
        includeIdempotencyKey: true,
        body: {
          entity_type: entityType,
          filename: `crm-${entityType.toLowerCase()}.csv`,
          file_format: "CSV",
          content_base64: b64,
          duplicate_policy: "SKIP",
        },
      });
      setPreviewJob(res.data);
      onSuccess(`Preview validated: ${res.data.valid_rows} valid rows, ${res.data.duplicate_count} duplicates.`);
    } catch (err) {
      onError(err instanceof Error ? err.message : "Could not preview import.");
    }
  };

  const handleExecuteImport = async () => {
    if (!previewJob) return;
    onError(null);
    try {
      const res = await apiRequest<CrmImportJobDTO>(`/api/v1/crm/imports/${previewJob.id}/execute`, {
        method: "POST",
        organizationId: activeOrgId,
      });
      setPreviewJob(res.data);
      onSuccess(`Import completed: ${res.data.created_count} created, ${res.data.skipped_count} skipped.`);
      await queryClient.invalidateQueries({ queryKey: ["crm-imports"] });
      await queryClient.invalidateQueries({ queryKey: ["crm-contacts"] });
      await queryClient.invalidateQueries({ queryKey: ["crm-leads"] });
    } catch (err) {
      onError(err instanceof Error ? err.message : "Import execution failed.");
    }
  };

  const handleExport = async () => {
    onError(null);
    try {
      const res = await apiRequest<CrmExportJobDTO>("/api/v1/crm/exports", {
        method: "POST",
        organizationId: activeOrgId,
        body: { entity_type: entityType, export_format: exportFormat },
      });
      onSuccess(`Export ready (${res.data.row_count} rows): ${res.data.filename}`);
      await queryClient.invalidateQueries({ queryKey: ["crm-exports"] });
    } catch (err) {
      onError(err instanceof Error ? err.message : "Export failed.");
    }
  };

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
      <PulseCard title="Bulk CSV Import & Validation"
        hint={{
          what: "Displays and manages bulk csv import & validation controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes bulk csv import & validation governance and day-to-day workflow execution.",
        }}
      >
        <div className="space-y-3 text-xs">
          <div className="flex items-center gap-2">
            <select
              aria-label="Import Entity Type"
              value={entityType}
              onChange={(e) => setEntityType(e.target.value as "CONTACT" | "LEAD")}
              className="min-h-9 rounded border border-[var(--brand-ink)]/20 bg-white px-2.5 dark:border-white/20 dark:bg-[#1C1813]"
            >
              <option value="CONTACT">Contacts</option>
              <option value="LEAD">Leads</option>
            </select>
            <button
              type="button"
              onClick={() => void handlePreview()}
              className="min-h-9 rounded bg-[var(--brand-ink)] px-3 font-bold text-white dark:bg-white dark:text-[var(--brand-ink)]"
            >
              Preview & Validate
            </button>
            {previewJob && previewJob.status === "VALIDATED" && (
              <button
                type="button"
                onClick={() => void handleExecuteImport()}
                className="min-h-9 rounded bg-[var(--brand-primary)] px-3 font-bold text-white"
              >
                Execute Import ({previewJob.valid_rows})
              </button>
            )}
          </div>
          <textarea
            aria-label="CSV Import Content"
            rows={5}
            value={csvText}
            onChange={(e) => setCsvText(e.target.value)}
            className="w-full rounded border border-[var(--brand-ink)]/20 bg-white p-2 font-mono text-[11px] dark:border-white/20 dark:bg-[#1C1813]"
          />
          <p className="font-bold opacity-75">Recent Imports ({importsQuery.data?.length ?? 0})</p>
          {(importsQuery.data ?? []).slice(0, 4).map((j) => (
            <div key={j.id} className="flex items-center justify-between rounded border border-[var(--brand-ink)]/10 px-2.5 py-1.5 dark:border-white/10">
              <span>{j.filename} ({j.entity_type})</span>
              <StatusBadge status={j.status} />
            </div>
          ))}
        </div>
      </PulseCard>

      <PulseCard title="Permissioned Secure Exports"
        hint={{
          what: "Displays and manages permissioned secure exports controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes permissioned secure exports governance and day-to-day workflow execution.",
        }}
      >
        <div className="space-y-3 text-xs">
          <div className="flex items-center gap-2">
            <select
              aria-label="Export Format"
              value={exportFormat}
              onChange={(e) => setExportFormat(e.target.value as "CSV" | "XLSX")}
              className="min-h-9 rounded border border-[var(--brand-ink)]/20 bg-white px-2.5 dark:border-white/20 dark:bg-[#1C1813]"
            >
              <option value="CSV">CSV</option>
              <option value="XLSX">XLSX</option>
            </select>
            <button
              type="button"
              onClick={() => void handleExport()}
              className="min-h-9 rounded bg-[var(--brand-primary)] px-3 font-bold text-white"
            >
              Generate {entityType} Export
            </button>
          </div>
          <p className="text-[11px] opacity-75">
            Exports enforce tenant isolation, PII access permissions, formula-injection sanitization, and automatic expiration.
          </p>
          {(exportsQuery.data ?? []).slice(0, 6).map((ex) => (
            <div key={ex.id} className="flex items-center justify-between rounded border border-[var(--brand-ink)]/10 px-2.5 py-1.5 dark:border-white/10">
              <span>
                {ex.filename} ({ex.row_count} rows)
              </span>
              <a
                href={`${resolveApiBaseUrl()}/api/v1/crm/exports/${ex.id}/download`}
                target="_blank"
                rel="noreferrer"
                className="font-bold text-[var(--brand-primary)] underline"
              >
                Download
              </a>
            </div>
          ))}
        </div>
      </PulseCard>
    </div>
  );
}

export function CrmSettingsView({
  onError,
  onSuccess,
  onOpenSetup,
}: {
  onError: (msg: string | null) => void;
  onSuccess: (msg: string) => void;
  onOpenSetup?: () => void;
}): React.ReactElement {
  const { activeOrgId } = useCustomerSessionStore();
  const queryClient = useQueryClient();
  const [sourceName, setSourceName] = useState("");
  const [sourceKey, setSourceKey] = useState("");
  const [ruleName, setRuleName] = useState("");
  const [ruleDelta, setRuleDelta] = useState("15");

  const settingsQuery = useQuery({
    queryKey: ["crm-settings", activeOrgId],
    enabled: Boolean(activeOrgId),
    queryFn: async () => (await apiRequest<CrmSettingsDTO>("/api/v1/crm/settings", { organizationId: activeOrgId })).data,
  });
  const sourcesQuery = useQuery({
    queryKey: ["crm-lead-sources", activeOrgId],
    enabled: Boolean(activeOrgId),
    queryFn: async () => (await apiRequest<CrmLeadSourceDTO[]>("/api/v1/crm/lead-sources", { organizationId: activeOrgId })).data,
  });
  const rulesQuery = useQuery({
    queryKey: ["crm-scoring-rules", activeOrgId],
    enabled: Boolean(activeOrgId),
    queryFn: async () => (await apiRequest<CrmScoringRuleDTO[]>("/api/v1/crm/scoring-rules", { organizationId: activeOrgId })).data,
  });
  const stagesQuery = useQuery({
    queryKey: ["crm-lifecycle-stages", activeOrgId],
    enabled: Boolean(activeOrgId),
    queryFn: async () => (await apiRequest<CrmLifecycleStageDTO[]>("/api/v1/crm/lifecycle-stages", { organizationId: activeOrgId })).data,
  });
  const fieldsQuery = useQuery({
    queryKey: ["crm-custom-fields", activeOrgId],
    enabled: Boolean(activeOrgId),
    queryFn: async () => (await apiRequest<CrmCustomFieldDTO[]>("/api/v1/crm/custom-fields", { organizationId: activeOrgId })).data,
  });
  const tagsQuery = useQuery({
    queryKey: ["crm-tags", activeOrgId],
    enabled: Boolean(activeOrgId),
    queryFn: async () => (await apiRequest<CrmTagDTO[]>("/api/v1/crm/tags", { organizationId: activeOrgId })).data,
  });

  const handleToggleAiCap = async (capKey: string, currentVal: boolean) => {
    if (!settingsQuery.data) return;
    onError(null);
    try {
      await apiRequest("/api/v1/crm/settings", {
        method: "PATCH",
        organizationId: activeOrgId,
        body: {
          ai_capabilities_json: {
            ...settingsQuery.data.ai_capabilities_json,
            [capKey]: !currentVal,
          },
        },
      });
      onSuccess(`Updated AI capability '${capKey}'.`);
      await queryClient.invalidateQueries({ queryKey: ["crm-settings"] });
    } catch (err) {
      onError(err instanceof Error ? err.message : "Could not update settings.");
    }
  };

  const handleAddSource = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!sourceName.trim() || !sourceKey.trim()) return;
    try {
      await apiRequest("/api/v1/crm/lead-sources", {
        method: "POST",
        organizationId: activeOrgId,
        body: { name: sourceName.trim(), source_key: sourceKey.trim().toUpperCase(), channel_type: "WEBSITE_FORM" },
      });
      setSourceName("");
      setSourceKey("");
      onSuccess("Lead source added.");
      await queryClient.invalidateQueries({ queryKey: ["crm-lead-sources"] });
    } catch (err) {
      onError(err instanceof Error ? err.message : "Could not add lead source.");
    }
  };

  const handleAddRule = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!ruleName.trim()) return;
    try {
      await apiRequest("/api/v1/crm/scoring-rules", {
        method: "POST",
        organizationId: activeOrgId,
        body: {
          name: ruleName.trim(),
          rule_type: "RULE",
          field_key: "consent_status",
          operator: "equals",
          expected_value: "OPTED_IN",
          score_delta: Number.parseInt(ruleDelta || "10", 10),
        },
      });
      setRuleName("");
      onSuccess("Scoring rule created.");
      await queryClient.invalidateQueries({ queryKey: ["crm-scoring-rules"] });
    } catch (err) {
      onError(err instanceof Error ? err.message : "Could not create scoring rule.");
    }
  };

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
      <PulseCard title="Lead Sources & Scoring Rules"
        hint={{
          what: "Displays and manages lead sources & scoring rules controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes lead sources & scoring rules governance and day-to-day workflow execution.",
        }}
      >
        <div className="space-y-3 text-xs">
          <form onSubmit={(e) => void handleAddSource(e)} className="flex gap-2">
            <input
              type="text"
              value={sourceName}
              onChange={(e) => setSourceName(e.target.value)}
              placeholder="Source name..."
              className="flex-1 rounded border border-[var(--brand-ink)]/20 bg-white px-2.5 py-1.5 dark:border-white/20 dark:bg-[#1C1813]"
            />
            <input
              type="text"
              value={sourceKey}
              onChange={(e) => setSourceKey(e.target.value)}
              placeholder="SOURCE_KEY"
              className="w-32 rounded border border-[var(--brand-ink)]/20 bg-white px-2.5 py-1.5 dark:border-white/20 dark:bg-[#1C1813]"
            />
            <button type="submit" className="rounded bg-[var(--brand-ink)] px-3 font-bold text-white dark:bg-white dark:text-[var(--brand-ink)]">
              Add
            </button>
          </form>
          <div className="space-y-1">
            {(sourcesQuery.data ?? []).map((s) => (
              <div key={s.id} className="flex justify-between rounded bg-[#F0FDFA]/40 px-2.5 py-1 dark:bg-[#1C1813]">
                <span className="font-bold">{s.name} ({s.source_key})</span>
                <span className="opacity-75">{s.capability_status}</span>
              </div>
            ))}
            {(sourcesQuery.data?.length ?? 0) === 0 && <EmptyState title="No custom lead sources configured" />}
          </div>

          <form onSubmit={(e) => void handleAddRule(e)} className="flex gap-2 border-t border-[var(--brand-ink)]/10 pt-3 dark:border-white/10">
            <input
              type="text"
              value={ruleName}
              onChange={(e) => setRuleName(e.target.value)}
              placeholder="Scoring rule name..."
              className="flex-1 rounded border border-[var(--brand-ink)]/20 bg-white px-2.5 py-1.5 dark:border-white/20 dark:bg-[#1C1813]"
            />
            <input
              type="number"
              value={ruleDelta}
              onChange={(e) => setRuleDelta(e.target.value)}
              className="w-20 rounded border border-[var(--brand-ink)]/20 bg-white px-2 py-1.5 dark:border-white/20 dark:bg-[#1C1813]"
            />
            <button type="submit" className="rounded bg-[var(--brand-primary)] px-3 font-bold text-white">
              + Rule
            </button>
          </form>
          {(rulesQuery.data ?? []).map((r) => (
            <div key={r.id} className="flex justify-between rounded border border-[var(--brand-ink)]/10 px-2.5 py-1 dark:border-white/10">
              <span>{r.name}</span>
              <span className="font-bold">{r.score_delta >= 0 ? `+${r.score_delta}` : r.score_delta} pts</span>
            </div>
          ))}
        </div>
      </PulseCard>

      <PulseCard title="Lifecycle Stages, Tags, Custom Fields & AI Governance"
        hint={{
          what: "Displays and manages lifecycle stages, tags, custom fields & ai governance controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes lifecycle stages, tags, custom fields & ai governance governance and day-to-day workflow execution.",
        }}
      >
        <div className="space-y-3 text-xs">
          {onOpenSetup && (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-[6px] border border-[#CBD5E1] bg-[#F8FAFC] px-3 py-2 dark:border-[#334155] dark:bg-[#111827]">
              <span>Need to connect Google Calendar, WhatsApp, Meta Lead Ads, or X BYOK?</span>
              <button
                type="button"
                data-testid="crm-open-setup-hub-btn"
                onClick={onOpenSetup}
                className="rounded bg-[var(--brand-primary)] px-2.5 py-1 font-bold text-white"
              >
                Open Setup & Service Connections
              </button>
            </div>
          )}
          <div>
            <p className="mb-1 font-bold">Configured Lifecycle Stages ({stagesQuery.data?.length ?? 0})</p>
            <div className="flex flex-wrap gap-1.5">
              {(stagesQuery.data ?? []).map((st) => (
                <span key={st.id} className="rounded-full bg-[#F0FDFA] px-2.5 py-0.5 text-[11px] font-bold text-[var(--brand-ink)] dark:bg-[#1E293B] dark:text-white">
                  {st.display_order}. {st.display_name}
                </span>
              ))}
            </div>
          </div>
          <div>
            <p className="mb-1 font-bold">Tags ({tagsQuery.data?.length ?? 0}) & Custom Fields ({fieldsQuery.data?.length ?? 0})</p>
          </div>
          {settingsQuery.data && (
            <div className="space-y-1.5 border-t border-[var(--brand-ink)]/10 pt-2 dark:border-white/10">
              <p className="font-bold">AI Capabilities (Human-Review Required)</p>
              <div className="grid grid-cols-2 gap-1.5">
                {Object.entries(settingsQuery.data.ai_capabilities_json).map(([cap, enabled]) => (
                  <label key={cap} className="flex items-center gap-2 rounded border border-[var(--brand-ink)]/10 px-2 py-1 dark:border-white/10">
                    <input
                      type="checkbox"
                      checked={Boolean(enabled)}
                      onChange={() => void handleToggleAiCap(cap, Boolean(enabled))}
                    />
                    <span className="truncate">{cap.replace(/_/g, " ")}</span>
                  </label>
                ))}
              </div>
            </div>
          )}
        </div>
      </PulseCard>
    </div>
  );
}
