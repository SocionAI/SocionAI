"use client";

import type { SupportCommentDTO, SupportTicketDTO } from "@socion/ts-types";
import {
  ApiClientError,
  Pagination,
  PulseCard,
  SearchInput,
  SearchableMultiSelect,
  StatusBadge,
  apiRequest,
  usePagination,
} from "@socion/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import React, { useState } from "react";
import { EcosystemHubPanel } from "@/components/EcosystemHubPanel";
import { EngagementOpsPanel } from "@/components/EngagementOpsPanel";
import { useCustomerSessionStore } from "@/store/session";

export function CustomerReportsAndSupportPanel(): React.ReactElement {
  const accessToken = useCustomerSessionStore((s) => s.accessToken);
  const user = useCustomerSessionStore((s) => s.user);
  const activeOrgId = useCustomerSessionStore((s) => s.activeOrgId);
  const queryClient = useQueryClient();

  const [subject, setSubject] = useState("");
  const [category, setCategory] = useState("TECHNICAL");
  const [priority, setPriority] = useState("NORMAL");
  const [description, setDescription] = useState("");
  const [search, setSearch] = useState("");
  const [selectedStatuses, setSelectedStatuses] = useState<string[]>([]);
  const [selectedTicketId, setSelectedTicketId] = useState<string | null>(null);
  const [replyBody, setReplyBody] = useState("");
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const { page, pageSize, setPage, setPageSize } = usePagination({ initialPageSize: 10 });

  const singleStatusParam = selectedStatuses.length === 1 ? selectedStatuses[0] : "";
  const ticketsQuery = useQuery({
    queryKey: ["customer-support-tickets", activeOrgId, user?.id, search, selectedStatuses, page, pageSize],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () => {
      if (!search && selectedStatuses.length === 0 && page === 1 && pageSize === 10) {
        const res = await apiRequest<SupportTicketDTO[]>("/api/v1/support/tickets", {
          accessToken,
          organizationId: activeOrgId,
        });
        return {
          items: res.data,
          totalItems: res.data.length,
          totalPages: 1,
          hasNext: false,
          hasPrevious: false,
        };
      }
      const qs = new URLSearchParams({
        page: String(page),
        page_size: String(pageSize),
      });
      if (search) qs.set("search", search);
      if (singleStatusParam) qs.set("status", singleStatusParam);
      const res = await apiRequest<SupportTicketDTO[]>(
        `/api/v1/support/tickets/search?${qs.toString()}`,
        { accessToken, organizationId: activeOrgId },
      );
      const meta = (res.meta ?? {}) as Record<string, unknown>;
      return {
        items: res.data,
        totalItems: Number(meta.total_items ?? res.data.length),
        totalPages: Number(meta.total_pages ?? 1),
        hasNext: Boolean(meta.has_next),
        hasPrevious: Boolean(meta.has_previous),
      };
    },
  });

  const detailQuery = useQuery({
    queryKey: ["customer-ticket-detail", activeOrgId, selectedTicketId],
    enabled: Boolean(user && activeOrgId && selectedTicketId),
    queryFn: async () =>
      (
        await apiRequest<{
          ticket: SupportTicketDTO;
          comments: SupportCommentDTO[];
        }>(`/api/v1/support/tickets/${selectedTicketId}`, {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const handleSubmit = async (e: React.FormEvent<HTMLFormElement>): Promise<void> => {
    e.preventDefault();
    if (!user || !activeOrgId) return;
    setFeedback(null);
    setErrorMsg(null);
    try {
      const res = await apiRequest<SupportTicketDTO>("/api/v1/support/tickets", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        includeIdempotencyKey: true,
        body: {
          subject,
          category,
          priority,
          description,
          diagnostics_snapshot_json: {
            user_agent: typeof navigator !== "undefined" ? navigator.userAgent : "unknown",
            active_org_id: activeOrgId,
          },
        },
      });
      setSubject("");
      setDescription("");
      setFeedback("Support diagnostic ticket created.");
      queryClient.setQueriesData<{
        items: SupportTicketDTO[];
        totalItems: number;
        totalPages: number;
        hasNext: boolean;
        hasPrevious: boolean;
      }>({ queryKey: ["customer-support-tickets"] }, (prev) => {
        if (!prev) {
          return {
            items: [res.data],
            totalItems: 1,
            totalPages: 1,
            hasNext: false,
            hasPrevious: false,
          };
        }
        if (prev.items.some((t) => t.id === res.data.id)) return prev;
        return {
          ...prev,
          items: [res.data, ...prev.items],
          totalItems: prev.totalItems + 1,
        };
      });
      await queryClient.refetchQueries({ queryKey: ["customer-support-tickets"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to submit ticket.");
    }
  };

  const handleSendReply = async (e: React.FormEvent<HTMLFormElement>): Promise<void> => {
    e.preventDefault();
    if (!selectedTicketId || !replyBody.trim() || !activeOrgId) return;
    setFeedback(null);
    setErrorMsg(null);
    try {
      await apiRequest(`/api/v1/support/tickets/${selectedTicketId}/comments`, {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        includeIdempotencyKey: true,
        body: { body: replyBody, is_internal: false },
      });
      setReplyBody("");
      setFeedback("Reply posted to support thread.");
      await queryClient.invalidateQueries({ queryKey: ["customer-ticket-detail"] });
      await queryClient.invalidateQueries({ queryKey: ["customer-support-tickets"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to send reply.");
    }
  };

  const rawItems = ticketsQuery.data?.items ?? [];
  const items =
    selectedStatuses.length > 0
      ? rawItems.filter((t) => selectedStatuses.includes(t.status))
      : rawItems;

  return (
    <div className="space-y-6" data-testid="customer-support-panel">
      <PulseCard
        variant="cream"
        eyebrow="SUPPORT & DIAGNOSTICS"
        title="Open Platform Support Tickets"
        actions={
          <Link
            href="/status"
            className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-1.5 text-xs font-bold uppercase text-[var(--brand-ink)] hover:border-[var(--brand-primary)] dark:border-white/20 dark:bg-[var(--brand-ink)] dark:text-white"
          >
            System Status Page
          </Link>
        }
      
        hint={{
          what: "Displays and manages open platform support tickets controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes open platform support tickets governance and day-to-day workflow execution.",
        }}
      >
        {feedback && (
          <p className="mb-3 rounded bg-[#E6F4EA] px-3 py-2 text-xs font-bold text-[#137333]">
            {feedback}
          </p>
        )}
        {errorMsg && (
          <p className="mb-3 rounded bg-[var(--brand-primary)] px-3 py-2 text-xs font-bold text-white">
            {errorMsg}
          </p>
        )}

        <form onSubmit={(e) => void handleSubmit(e)} className="grid gap-3 md:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs font-bold uppercase">Subject</label>
            <input
              type="text"
              required
              minLength={4}
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
              placeholder="e.g., Instagram OAuth webhook verification issue"
              className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-sm text-[var(--brand-ink)] dark:border-white/20 dark:bg-[var(--brand-ink)] dark:text-white"
            />
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="mb-1 block text-xs font-bold uppercase">Category</label>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-sm text-[var(--brand-ink)] dark:border-white/20 dark:bg-[var(--brand-ink)] dark:text-white"
              >
                <option value="TECHNICAL">TECHNICAL</option>
                <option value="INTEGRATIONS">INTEGRATIONS</option>
                <option value="BILLING">BILLING</option>
                <option value="FEATURE_REQUEST">FEATURE_REQUEST</option>
                <option value="BUG_REPORT">BUG_REPORT</option>
                <option value="GENERAL">GENERAL</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-bold uppercase">Priority</label>
              <select
                value={priority}
                onChange={(e) => setPriority(e.target.value)}
                className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-sm text-[var(--brand-ink)] dark:border-white/20 dark:bg-[var(--brand-ink)] dark:text-white"
              >
                <option value="LOW">LOW</option>
                <option value="NORMAL">NORMAL</option>
                <option value="HIGH">HIGH</option>
                <option value="URGENT">URGENT</option>
              </select>
            </div>
          </div>
          <div className="md:col-span-2">
            <label className="mb-1 block text-xs font-bold uppercase">Description</label>
            <textarea
              required
              minLength={10}
              rows={3}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Include business/account details and observed error message..."
              className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-sm text-[var(--brand-ink)] dark:border-white/20 dark:bg-[var(--brand-ink)] dark:text-white"
            />
          </div>
          <div>
            <button
              type="submit"
              className="rounded-[6px] bg-[var(--brand-primary)] px-4 py-2 text-xs font-bold uppercase tracking-wider text-white hover:bg-[#134E4A]"
            >
              Submit Support Ticket
            </button>
          </div>
        </form>

        <div className="mt-6 flex flex-wrap gap-2">
          <div className="min-w-[200px] flex-1">
            <SearchInput
              value={search}
              onChange={(val) => {
                setSearch(val);
                setPage(1);
              }}
              placeholder="Search tickets by subject or number..."
            />
          </div>
          <div className="min-w-[210px]">
            <SearchableMultiSelect
              label="Ticket Status"
              options={["OPEN", "ASSIGNED", "IN_PROGRESS", "WAITING_CUSTOMER", "ESCALATED", "RESOLVED", "CLOSED"].map((s) => ({
                value: s,
                label: s.replaceAll("_", " "),
              }))}
              selectedValues={selectedStatuses}
              onChange={(vals) => {
                setSelectedStatuses(vals);
                setPage(1);
              }}
              placeholder="All Statuses"
              searchPlaceholder="Search status..."
              testId="support-status-multiselect"
            />
          </div>
        </div>

        <div className="mt-4 space-y-2">
          {items.map((t) => (
            <div
              key={t.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded border border-[#CBD5E1] bg-white p-3 text-xs dark:border-[#334155] dark:bg-[var(--brand-ink)]"
            >
              <div>
                <button
                  type="button"
                  onClick={() => setSelectedTicketId(t.id)}
                  className="text-left font-bold hover:text-[var(--brand-primary)]"
                >
                  [{t.ticket_number}] {t.subject}
                </button>
                <p className="opacity-70">
                  {t.category} · Priority {t.priority} · Env {t.environment_key}
                </p>
                {t.resolution_notes && (
                  <p className="mt-1 text-[#137333]">Resolution: {t.resolution_notes}</p>
                )}
              </div>
              <StatusBadge status={t.status} />
            </div>
          ))}
        </div>

        {ticketsQuery.data && ticketsQuery.data.totalPages > 1 && (
          <div className="mt-4">
            <Pagination
              page={page}
              pageSize={pageSize}
              totalItems={ticketsQuery.data.totalItems}
              totalPages={ticketsQuery.data.totalPages}
              hasNext={ticketsQuery.data.hasNext}
              hasPrevious={ticketsQuery.data.hasPrevious}
              onPageChange={setPage}
              onPageSizeChange={setPageSize}
            />
          </div>
        )}

        {selectedTicketId && detailQuery.data && (
          <div className="mt-4 rounded border bg-white p-4 text-xs dark:bg-[var(--brand-ink)]">
            <p className="font-bold">
              Conversation: [{detailQuery.data.ticket.ticket_number}]{" "}
              {detailQuery.data.ticket.subject}
            </p>
            <div className="mt-2 space-y-1.5">
              {detailQuery.data.comments.map((c) => (
                <div key={c.id} className="rounded border p-2">
                  <span className="font-bold">{c.author_role}:</span> {c.body}
                </div>
              ))}
            </div>
            <form onSubmit={(e) => void handleSendReply(e)} className="mt-3 flex gap-2">
              <input
                type="text"
                required
                value={replyBody}
                onChange={(e) => setReplyBody(e.target.value)}
                placeholder="Write a reply..."
                className="flex-1 rounded border px-3 py-1.5 dark:bg-[var(--brand-ink)]"
              />
              <button
                type="submit"
                className="rounded bg-[var(--brand-primary)] px-3 py-1.5 font-bold text-white"
              >
                Reply
              </button>
            </form>
          </div>
        )}
      </PulseCard>

      <EngagementOpsPanel />
      <EcosystemHubPanel />
    </div>
  );
}
