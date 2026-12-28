"use client";

import type {
  CrmAiAssistResponseDTO,
  CrmAnalyticsDTO,
  CrmCompanyDTO,
  CrmContactDTO,
  CrmDuplicateCandidateDTO,
  CrmLeadDTO,
  CrmTimelineItemDTO,
} from "@socion/ts-types";
import {
  ConfirmDialog,
  DataTable,
  FormErrorBanner,
  Pagination,
  PulseCard,
  SearchInput,
  StatusBadge,
  apiRequest,
  paginatedRequest,
  useTableState,
} from "@socion/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
import { useCustomerSessionStore } from "@/store/session";
import {
  CrmActivitiesView,
  CrmImportExportView,
  CrmPipelinesView,
  CrmSettingsView,
  CrmSegmentsView,
} from "./CrmPipelineAndOpsViews";
import { CrmEnterpriseEnhancements } from "./CrmEnterpriseEnhancements";

type CrmSubView =
  | "dashboard"
  | "contacts"
  | "companies"
  | "leads"
  | "pipelines"
  | "activities"
  | "segments"
  | "import_export"
  | "settings";

export function CrmWorkspacePanel({
  onOpenSetup,
}: {
  onOpenSetup?: () => void;
} = {}): React.ReactElement {
  const { activeOrgId } = useCustomerSessionStore();
  const queryClient = useQueryClient();
  const [subView, setSubView] = useState<CrmSubView>("dashboard");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Contact state
  const contactTable = useTableState({ initialPageSize: 10, defaultSortBy: "created_at", defaultSortOrder: "desc" });
  const [selectedContact, setSelectedContact] = useState<CrmContactDTO | null>(null);
  const [newContactName, setNewContactName] = useState("");
  const [newContactEmail, setNewContactEmail] = useState("");
  const [newContactPhone, setNewContactPhone] = useState("");
  const [mergeConfirm, setMergeConfirm] = useState<CrmDuplicateCandidateDTO | null>(null);

  // Company state
  const companyTable = useTableState({ initialPageSize: 10, defaultSortBy: "created_at", defaultSortOrder: "desc" });
  const [newCompanyName, setNewCompanyName] = useState("");

  // Lead state
  const leadTable = useTableState({ initialPageSize: 10, defaultSortBy: "created_at", defaultSortOrder: "desc" });
  const [newLeadName, setNewLeadName] = useState("");
  const [newLeadEmail, setNewLeadEmail] = useState("");
  const [newLeadSource, setNewLeadSource] = useState("WEBSITE_FORM");
  const [selectedLead, setSelectedLead] = useState<CrmLeadDTO | null>(null);

  // 1:1 Comm & AI Assist state
  const [commChannel, setCommChannel] = useState<"EMAIL" | "WHATSAPP">("EMAIL");
  const [commBody, setCommBody] = useState("");
  const [commApproved, setCommApproved] = useState(false);
  const [aiResult, setAiResult] = useState<CrmAiAssistResponseDTO | null>(null);

  const analyticsQuery = useQuery({
    queryKey: ["crm-analytics", activeOrgId],
    enabled: Boolean(activeOrgId),
    queryFn: async () => (await apiRequest<CrmAnalyticsDTO>("/api/v1/crm/analytics", { organizationId: activeOrgId })).data,
  });

  const contactsQuery = useQuery({
    queryKey: ["crm-contacts", activeOrgId, contactTable.queryParams],
    enabled: Boolean(activeOrgId && subView === "contacts"),
    queryFn: async () =>
      paginatedRequest<CrmContactDTO>("/api/v1/crm/contacts", {
        organizationId: activeOrgId,
        query: contactTable.queryParams,
      }),
  });

  const duplicatesQuery = useQuery({
    queryKey: ["crm-duplicates", activeOrgId],
    enabled: Boolean(activeOrgId && subView === "contacts"),
    queryFn: async () => (await apiRequest<CrmDuplicateCandidateDTO[]>("/api/v1/crm/contacts/duplicates", { organizationId: activeOrgId })).data,
  });

  const timelineQuery = useQuery({
    queryKey: ["crm-timeline", activeOrgId, selectedContact?.id],
    enabled: Boolean(activeOrgId && selectedContact?.id),
    queryFn: async () =>
      (await apiRequest<CrmTimelineItemDTO[]>(`/api/v1/crm/contacts/${selectedContact?.id}/timeline`, { organizationId: activeOrgId })).data,
  });

  const companiesQuery = useQuery({
    queryKey: ["crm-companies", activeOrgId, companyTable.queryParams],
    enabled: Boolean(activeOrgId && subView === "companies"),
    queryFn: async () =>
      paginatedRequest<CrmCompanyDTO>("/api/v1/crm/companies", {
        organizationId: activeOrgId,
        query: companyTable.queryParams,
      }),
  });

  const leadsQuery = useQuery({
    queryKey: ["crm-leads", activeOrgId, leadTable.queryParams],
    enabled: Boolean(activeOrgId && subView === "leads"),
    queryFn: async () =>
      paginatedRequest<CrmLeadDTO>("/api/v1/crm/leads", {
        organizationId: activeOrgId,
        query: leadTable.queryParams,
      }),
  });

  const notifyOk = (msg: string) => {
    setErrorMsg(null);
    setSuccessMsg(msg);
  };

  const handleCreateContact = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newContactName.trim()) return;
    setErrorMsg(null);
    try {
      await apiRequest<CrmContactDTO>("/api/v1/crm/contacts", {
        method: "POST",
        organizationId: activeOrgId,
        body: {
          full_name: newContactName.trim(),
          email: newContactEmail.trim() || undefined,
          phone_e164: newContactPhone.trim() || undefined,
          consent_status: "OPTED_IN",
        },
      });
      setNewContactName("");
      setNewContactEmail("");
      setNewContactPhone("");
      notifyOk("Contact created.");
      await queryClient.invalidateQueries({ queryKey: ["crm-contacts"] });
      await queryClient.invalidateQueries({ queryKey: ["crm-analytics"] });
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not create contact.");
    }
  };

  const handleMergeConfirmed = async () => {
    if (!mergeConfirm) return;
    try {
      await apiRequest(`/api/v1/crm/contacts/${mergeConfirm.contact_id}/merge`, {
        method: "POST",
        organizationId: activeOrgId,
        body: {
          duplicate_contact_id: mergeConfirm.duplicate_contact_id,
          reason: "Operator-verified duplicate merge",
        },
      });
      setMergeConfirm(null);
      notifyOk("Duplicate contact merged with audit history.");
      await queryClient.invalidateQueries({ queryKey: ["crm-contacts"] });
      await queryClient.invalidateQueries({ queryKey: ["crm-duplicates"] });
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Merge failed.");
    }
  };

  const handleCreateCompany = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newCompanyName.trim()) return;
    try {
      await apiRequest("/api/v1/crm/companies", {
        method: "POST",
        organizationId: activeOrgId,
        body: { name: newCompanyName.trim() },
      });
      setNewCompanyName("");
      notifyOk("Company created.");
      await queryClient.invalidateQueries({ queryKey: ["crm-companies"] });
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not create company.");
    }
  };

  const handleCreateLead = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newLeadName.trim()) return;
    try {
      await apiRequest<CrmLeadDTO>("/api/v1/crm/leads", {
        method: "POST",
        organizationId: activeOrgId,
        includeIdempotencyKey: true,
        body: {
          full_name: newLeadName.trim(),
          email: newLeadEmail.trim() || undefined,
          source_key: newLeadSource,
          consent_status: "OPTED_IN",
        },
      });
      setNewLeadName("");
      setNewLeadEmail("");
      notifyOk("Lead captured and scored.");
      await queryClient.invalidateQueries({ queryKey: ["crm-leads"] });
      await queryClient.invalidateQueries({ queryKey: ["crm-analytics"] });
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not capture lead.");
    }
  };

  const handleAiScoreLead = async (leadId: string) => {
    try {
      const res = await apiRequest<CrmLeadDTO>(`/api/v1/crm/leads/${leadId}/ai-score`, {
        method: "POST",
        organizationId: activeOrgId,
      });
      setSelectedLead(res.data);
      notifyOk("AI advisory lead score generated (requires human review).");
      await queryClient.invalidateQueries({ queryKey: ["crm-leads"] });
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "AI lead scoring failed.");
    }
  };

  const handleConvertLead = async (leadId: string) => {
    try {
      await apiRequest(`/api/v1/crm/leads/${leadId}/convert`, {
        method: "POST",
        organizationId: activeOrgId,
        body: { create_opportunity: true, amount_cents: 100000 },
      });
      notifyOk("Lead converted into CRM opportunity.");
      await queryClient.invalidateQueries({ queryKey: ["crm-leads"] });
      await queryClient.invalidateQueries({ queryKey: ["crm-analytics"] });
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not convert lead.");
    }
  };

  const handleSendComm = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedContact || !commBody.trim()) return;
    try {
      await apiRequest("/api/v1/crm/communications/send", {
        method: "POST",
        organizationId: activeOrgId,
        body: {
          contact_id: selectedContact.id,
          channel: commChannel,
          body: commBody.trim(),
          human_approved: commApproved,
        },
      });
      setCommBody("");
      setCommApproved(false);
      notifyOk(`CRM ${commChannel} communication logged.`);
      await queryClient.invalidateQueries({ queryKey: ["crm-timeline", activeOrgId, selectedContact.id] });
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Communication blocked or failed.");
    }
  };

  const handleRunAiAssist = async (capability: "interaction_summary" | "draft_email" | "retention_suggestions") => {
    if (!selectedContact) return;
    try {
      const res = await apiRequest<CrmAiAssistResponseDTO>("/api/v1/crm/ai-assist", {
        method: "POST",
        organizationId: activeOrgId,
        body: { capability, contact_id: selectedContact.id },
      });
      setAiResult(res.data);
      if (res.data.draft_body) setCommBody(res.data.draft_body);
      notifyOk("AI recommendation ready for human review.");
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "AI assist unavailable.");
    }
  };

  const subTabs: Array<{ id: CrmSubView; label: string }> = [
    { id: "dashboard", label: "Dashboard" },
    { id: "contacts", label: "Contacts" },
    { id: "companies", label: "Companies" },
    { id: "leads", label: "Leads" },
    { id: "pipelines", label: "Pipelines & Deals" },
    { id: "activities", label: "Activities & Tasks" },
    { id: "segments", label: "Segments" },
    { id: "import_export", label: "Import / Export" },
    { id: "settings", label: "CRM Settings" },
  ];

  return (
    <section data-testid="crm-workspace-panel" className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-extrabold tracking-tight">Enterprise CRM & Lifecycle</h2>
          <p className="text-xs opacity-75">
            Contacts, leads, pipelines, unified customer timelines, segmentation, and consent-gated outreach.
          </p>
        </div>
      </div>

      <div className="flex flex-wrap gap-1.5 border-b border-[var(--brand-ink)]/10 pb-2 dark:border-white/10">
        {subTabs.map((t) => (
          <button
            key={t.id}
            type="button"
            data-testid={`crm-subtab-${t.id}`}
            onClick={() => {
              setErrorMsg(null);
              setSuccessMsg(null);
              setSubView(t.id);
            }}
            className={`min-h-9 rounded-[6px] px-3 text-xs font-bold transition ${
              subView === t.id
                ? "bg-[var(--brand-primary)] text-white"
                : "border border-[var(--brand-ink)]/15 bg-white text-[var(--brand-ink)] hover:border-[var(--brand-primary)] dark:border-white/15 dark:bg-[#1C1813] dark:text-white"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>
      <CrmEnterpriseEnhancements />

      <FormErrorBanner message={errorMsg} />
      {successMsg && (
        <div className="rounded-[8px] border border-emerald-500/30 bg-emerald-50 px-3.5 py-2 text-xs font-semibold text-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-200">
          {successMsg}
        </div>
      )}

      {subView === "dashboard" && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <PulseCard title="Total Contacts"
        hint={{
          what: "Displays and manages total contacts controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes total contacts governance and day-to-day workflow execution.",
        }}
      >
              <p className="text-2xl font-extrabold">{analyticsQuery.data?.total_contacts ?? 0}</p>
            </PulseCard>
            <PulseCard title="Total Leads"
        hint={{
          what: "Displays and manages total leads controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes total leads governance and day-to-day workflow execution.",
        }}
      >
              <p className="text-2xl font-extrabold">{analyticsQuery.data?.total_leads ?? 0}</p>
              <p className="text-[11px] opacity-75">
                Qualified: {analyticsQuery.data?.lead_qualification_rate_pct ?? 0}% • Converted:{" "}
                {analyticsQuery.data?.lead_conversion_rate_pct ?? 0}%
              </p>
            </PulseCard>
            <PulseCard title="Open Pipeline Value"
        hint={{
          what: "Displays and manages open pipeline value controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes open pipeline value governance and day-to-day workflow execution.",
        }}
      >
              <p className="text-2xl font-extrabold">
                ${((analyticsQuery.data?.pipeline_value_cents ?? 0) / 100).toLocaleString()}
              </p>
              <p className="text-[11px] opacity-75">Win rate: {analyticsQuery.data?.opportunity_win_rate_pct ?? 0}%</p>
            </PulseCard>
            <PulseCard title="Won Revenue"
        hint={{
          what: "Displays and manages won revenue controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes won revenue governance and day-to-day workflow execution.",
          formula: "Net Total = SUM(Settled Line Items) - SUM(Applied Credits / Discounts)",
        }}
      >
              <p className="text-2xl font-extrabold text-emerald-700 dark:text-emerald-400">
                ${((analyticsQuery.data?.won_revenue_cents ?? 0) / 100).toLocaleString()}
              </p>
              <p className="text-[11px] opacity-75">
                Won: {analyticsQuery.data?.won_opportunities_count ?? 0} • Lost:{" "}
                {analyticsQuery.data?.lost_opportunities_count ?? 0}
              </p>
            </PulseCard>
          </div>

          {analyticsQuery.data && analyticsQuery.data.data_limitations.length > 0 && (
            <PulseCard title="Data & Attribution Limitations"
        hint={{
          what: "Displays and manages data & attribution limitations controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes data & attribution limitations governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
              <ul className="list-disc space-y-1 pl-4 text-xs opacity-80">
                {analyticsQuery.data.data_limitations.map((lim) => (
                  <li key={lim}>{lim}</li>
                ))}
              </ul>
            </PulseCard>
          )}
        </div>
      )}

      {subView === "contacts" && (
        <div className="space-y-4">
          <form onSubmit={(e) => void handleCreateContact(e)} className="flex flex-wrap items-center gap-2">
            <input
              type="text"
              value={newContactName}
              onChange={(e) => setNewContactName(e.target.value)}
              placeholder="Full name..."
              className="min-h-9 rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 text-xs dark:border-white/20 dark:bg-[#1C1813]"
            />
            <input
              type="email"
              value={newContactEmail}
              onChange={(e) => setNewContactEmail(e.target.value)}
              placeholder="Email..."
              className="min-h-9 rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 text-xs dark:border-white/20 dark:bg-[#1C1813]"
            />
            <input
              type="text"
              value={newContactPhone}
              onChange={(e) => setNewContactPhone(e.target.value)}
              placeholder="+15550101234"
              className="min-h-9 rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 text-xs dark:border-white/20 dark:bg-[#1C1813]"
            />
            <button type="submit" className="min-h-9 rounded-[6px] bg-[var(--brand-primary)] px-3.5 text-xs font-bold text-white">
              + Add Contact
            </button>
          </form>

          {(duplicatesQuery.data?.length ?? 0) > 0 && (
            <PulseCard title={`Possible Duplicate Contacts (${duplicatesQuery.data?.length})`}>
              <div className="space-y-1.5 text-xs">
                {duplicatesQuery.data?.slice(0, 3).map((d) => (
                  <div key={`${d.contact_id}-${d.duplicate_contact_id}`} className="flex items-center justify-between gap-2">
                    <span>
                      <strong>{d.full_name}</strong> ↔ <strong>{d.duplicate_full_name}</strong> ({d.match_reasons.join(", ")})
                    </span>
                    <button
                      type="button"
                      onClick={() => setMergeConfirm(d)}
                      className="rounded bg-[var(--brand-ink)] px-2.5 py-1 text-[11px] font-bold text-white dark:bg-white dark:text-[var(--brand-ink)]"
                    >
                      Merge
                    </button>
                  </div>
                ))}
              </div>
            </PulseCard>
          )}

          <SearchInput
            value={contactTable.search.query}
            onChange={contactTable.search.setQuery}
            placeholder="Search contacts by name, email, phone, company..."
          />

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
            <div className="lg:col-span-2 space-y-3">
              <DataTable
                rows={contactsQuery.data?.items ?? []}
                rowKey={(r) => r.id}
                isLoading={contactsQuery.isLoading}
                sortBy={contactTable.sorting.sortBy}
                sortOrder={contactTable.sorting.sortOrder}
                onSort={contactTable.sorting.toggleSort}
                onRowClick={(r) => setSelectedContact(r)}
                emptyTitle="No CRM contacts found"
                columns={[
                  { key: "full_name", header: "Name", sortable: true, render: (r) => <span className="font-bold">{r.full_name}</span> },
                  { key: "email", header: "Email", render: (r) => r.email || "-" },
                  { key: "lifecycle_stage_key", header: "Lifecycle", sortable: true, render: (r) => <StatusBadge status={r.lifecycle_stage_key || "LEAD"} /> },
                  { key: "consent_status", header: "Consent", render: (r) => r.consent_status },
                ]}
              />
              {contactsQuery.data && (
                <Pagination
                  page={contactTable.pagination.page}
                  pageSize={contactTable.pagination.pageSize}
                  totalItems={contactsQuery.data.pagination.total_items}
                  totalPages={contactsQuery.data.pagination.total_pages}
                  hasNext={contactsQuery.data.pagination.has_next}
                  hasPrevious={contactsQuery.data.pagination.has_previous}
                  onPageChange={contactTable.pagination.setPage}
                  onPageSizeChange={contactTable.pagination.setPageSize}
                />
              )}
            </div>

            <PulseCard title={selectedContact ? `Timeline: ${selectedContact.full_name}` : "Contact 360° Timeline"}>
              {selectedContact ? (
                <div className="space-y-3 text-xs">
                  <div className="flex flex-wrap gap-1.5">
                    <button
                      type="button"
                      onClick={() => void handleRunAiAssist("interaction_summary")}
                      className="rounded border border-[var(--brand-ink)]/20 px-2 py-1 text-[11px] font-bold hover:border-[var(--brand-primary)]"
                    >
                      AI Summary
                    </button>
                    <button
                      type="button"
                      onClick={() => void handleRunAiAssist("draft_email")}
                      className="rounded border border-[var(--brand-ink)]/20 px-2 py-1 text-[11px] font-bold hover:border-[var(--brand-primary)]"
                    >
                      AI Draft Email
                    </button>
                  </div>
                  {aiResult && (
                    <div className="rounded border border-[var(--brand-primary)]/30 bg-[#F0FDFA]/60 p-2 dark:bg-[#1E293B]">
                      <p className="font-bold">AI Recommendation (Human Review Required)</p>
                      <p className="mt-1">{aiResult.summary}</p>
                    </div>
                  )}
                  <form onSubmit={(e) => void handleSendComm(e)} className="space-y-2 border-b border-[var(--brand-ink)]/10 pb-2 dark:border-white/10">
                    <div className="flex items-center gap-2">
                      <select
                        aria-label="Communication Channel"
                        value={commChannel}
                        onChange={(e) => setCommChannel(e.target.value as "EMAIL" | "WHATSAPP")}
                        className="rounded border border-[var(--brand-ink)]/20 bg-white px-2 py-1 dark:border-white/20 dark:bg-[#1C1813]"
                      >
                        <option value="EMAIL">1:1 Email</option>
                        <option value="WHATSAPP">WhatsApp Template</option>
                      </select>
                      <label className="flex items-center gap-1 text-[11px]">
                        <input type="checkbox" checked={commApproved} onChange={(e) => setCommApproved(e.target.checked)} />
                        Human approved
                      </label>
                    </div>
                    <textarea
                      rows={2}
                      value={commBody}
                      onChange={(e) => setCommBody(e.target.value)}
                      placeholder="Write consent-gated message..."
                      className="w-full rounded border border-[var(--brand-ink)]/20 bg-white p-1.5 dark:border-white/20 dark:bg-[#1C1813]"
                    />
                    <button type="submit" className="rounded bg-[var(--brand-primary)] px-2.5 py-1 font-bold text-white">
                      Send
                    </button>
                  </form>
                  <div className="max-h-64 space-y-2 overflow-y-auto">
                    {(timelineQuery.data ?? []).map((item) => (
                      <div key={item.id} className="rounded border border-[var(--brand-ink)]/10 p-2 dark:border-white/10">
                        <div className="flex items-center justify-between text-[10px] opacity-70">
                          <span>{item.source}</span>
                          <span>{new Date(item.occurred_at).toLocaleString()}</span>
                        </div>
                        <p className="font-bold">{item.title}</p>
                        {item.summary && <p className="opacity-80">{item.summary}</p>}
                      </div>
                    ))}
                  </div>
                </div>
              ) : (
                <p className="text-xs opacity-70">Select a contact to inspect their unified timeline, AI insights, and 1:1 outreach.</p>
              )}
            </PulseCard>
          </div>
        </div>
      )}

      {subView === "companies" && (
        <div className="space-y-4">
          <form onSubmit={(e) => void handleCreateCompany(e)} className="flex flex-wrap gap-2">
            <input
              type="text"
              value={newCompanyName}
              onChange={(e) => setNewCompanyName(e.target.value)}
              placeholder="Company name..."
              className="min-h-9 rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 text-xs dark:border-white/20 dark:bg-[#1C1813]"
            />
            <button type="submit" className="min-h-9 rounded-[6px] bg-[var(--brand-primary)] px-3.5 text-xs font-bold text-white">
              + Add Company
            </button>
          </form>
          <DataTable
            rows={companiesQuery.data?.items ?? []}
            rowKey={(r) => r.id}
            isLoading={companiesQuery.isLoading}
            emptyTitle="No companies recorded"
            columns={[
              { key: "name", header: "Company", render: (r) => <span className="font-bold">{r.name}</span> },
              { key: "industry", header: "Industry", render: (r) => r.industry || "-" },
              { key: "country", header: "Country", render: (r) => r.country || "-" },
              { key: "status", header: "Status", render: (r) => <StatusBadge status={r.status} /> },
            ]}
          />
        </div>
      )}

      {subView === "leads" && (
        <div className="space-y-4">
          <form onSubmit={(e) => void handleCreateLead(e)} className="flex flex-wrap items-center gap-2">
            <input
              type="text"
              value={newLeadName}
              onChange={(e) => setNewLeadName(e.target.value)}
              placeholder="Lead full name..."
              className="min-h-9 rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 text-xs dark:border-white/20 dark:bg-[#1C1813]"
            />
            <input
              type="email"
              value={newLeadEmail}
              onChange={(e) => setNewLeadEmail(e.target.value)}
              placeholder="Lead email..."
              className="min-h-9 rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 text-xs dark:border-white/20 dark:bg-[#1C1813]"
            />
            <select
              aria-label="Lead Source"
              value={newLeadSource}
              onChange={(e) => setNewLeadSource(e.target.value)}
              className="min-h-9 rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2.5 text-xs dark:border-white/20 dark:bg-[#1C1813]"
            >
              <option value="WEBSITE_FORM">Website Form</option>
              <option value="LANDING_PAGE">Landing Page</option>
              <option value="CAMPAIGN">Campaign</option>
              <option value="WHATSAPP">WhatsApp</option>
              <option value="MANUAL">Manual</option>
            </select>
            <button type="submit" className="min-h-9 rounded-[6px] bg-[var(--brand-primary)] px-3.5 text-xs font-bold text-white">
              + Capture Lead
            </button>
          </form>

          <SearchInput value={leadTable.search.query} onChange={leadTable.search.setQuery} placeholder="Search leads..." />

          <DataTable
            rows={leadsQuery.data?.items ?? []}
            rowKey={(r) => r.id}
            isLoading={leadsQuery.isLoading}
            sortBy={leadTable.sorting.sortBy}
            sortOrder={leadTable.sorting.sortOrder}
            onSort={leadTable.sorting.toggleSort}
            onRowClick={(r) => setSelectedLead(r)}
            emptyTitle="No leads captured yet"
            columns={[
              { key: "full_name", header: "Lead", sortable: true, render: (r) => <span className="font-bold">{r.full_name}</span> },
              { key: "source_key", header: "Source", render: (r) => r.source_key },
              { key: "lead_score", header: "Score", sortable: true, render: (r) => `${r.lead_score}/100` },
              { key: "status", header: "Status", sortable: true, render: (r) => <StatusBadge status={r.status || "NEW"} /> },
              {
                key: "actions",
                header: "Actions",
                render: (r) => (
                  <div className="flex gap-1.5">
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        void handleAiScoreLead(r.id);
                      }}
                      className="rounded border border-[var(--brand-ink)]/20 px-2 py-0.5 text-[11px] font-bold hover:border-[var(--brand-primary)]"
                    >
                      AI Score
                    </button>
                    {r.status !== "CONVERTED" && (
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          void handleConvertLead(r.id);
                        }}
                        className="rounded bg-emerald-700 px-2 py-0.5 text-[11px] font-bold text-white"
                      >
                        Convert
                      </button>
                    )}
                  </div>
                ),
              },
            ]}
          />
          {leadsQuery.data && (
            <Pagination
              page={leadTable.pagination.page}
              pageSize={leadTable.pagination.pageSize}
              totalItems={leadsQuery.data.pagination.total_items}
              totalPages={leadsQuery.data.pagination.total_pages}
              hasNext={leadsQuery.data.pagination.has_next}
              hasPrevious={leadsQuery.data.pagination.has_previous}
              onPageChange={tablePage => leadTable.pagination.setPage(tablePage)}
              onPageSizeChange={leadTable.pagination.setPageSize}
            />
          )}

          {selectedLead && (
            <PulseCard title={`Lead Details: ${selectedLead.full_name}`}>
              <div className="grid grid-cols-1 gap-2 text-xs md:grid-cols-3">
                <p><strong>Status:</strong> {selectedLead.status}</p>
                <p><strong>Rule Score:</strong> {selectedLead.lead_score}</p>
                <p><strong>AI Advisory Score:</strong> {selectedLead.ai_score ?? "Not run"}</p>
              </div>
            </PulseCard>
          )}
        </div>
      )}

      {subView === "pipelines" && <CrmPipelinesView onError={setErrorMsg} onSuccess={notifyOk} />}
      {subView === "activities" && <CrmActivitiesView onError={setErrorMsg} onSuccess={notifyOk} />}
      {subView === "segments" && <CrmSegmentsView onError={setErrorMsg} onSuccess={notifyOk} />}
      {subView === "import_export" && <CrmImportExportView onError={setErrorMsg} onSuccess={notifyOk} />}
      {subView === "settings" && <CrmSettingsView onError={setErrorMsg} onSuccess={notifyOk} onOpenSetup={onOpenSetup} />}

      <ConfirmDialog
        open={mergeConfirm !== null}
        title="Merge duplicate contacts?"
        description={
          mergeConfirm
            ? `Merge "${mergeConfirm.duplicate_full_name}" into "${mergeConfirm.full_name}" (${mergeConfirm.match_reasons.join(", ")})? This archives the duplicate and records an immutable merge audit entry.`
            : ""
        }
        confirmLabel="Confirm Merge"
        onCancel={() => setMergeConfirm(null)}
        onConfirm={() => void handleMergeConfirmed()}
      />
    </section>
  );
}
