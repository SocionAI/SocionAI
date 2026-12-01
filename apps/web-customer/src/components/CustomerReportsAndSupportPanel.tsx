"use client";

import type { SupportTicketDTO } from "@damco/ts-types";
import { ApiClientError, PulseCard, StatusBadge, apiRequest } from "@damco/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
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
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const ticketsQuery = useQuery({
    queryKey: ["customer-support-tickets", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<SupportTicketDTO[]>("/api/v1/support/tickets", {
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
      await apiRequest<SupportTicketDTO>("/api/v1/support/tickets", {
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
      await queryClient.invalidateQueries({ queryKey: ["customer-support-tickets"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to submit ticket.");
    }
  };

  return (
    <div className="space-y-6" data-testid="customer-support-panel">
      <PulseCard
        variant="cream"
        eyebrow="SUPPORT & DIAGNOSTICS"
        title="Open Platform Support Tickets"
      >
        {feedback && (
          <p className="mb-3 rounded bg-[#E6F4EA] px-3 py-2 text-xs font-bold text-[#137333]">
            {feedback}
          </p>
        )}
        {errorMsg && (
          <p className="mb-3 rounded bg-[#E32200] px-3 py-2 text-xs font-bold text-white">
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
              className="w-full rounded-[6px] border border-[#100D08]/20 bg-white px-3 py-2 text-sm text-[#100D08] dark:border-white/20 dark:bg-[#100D08] dark:text-white"
            />
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="mb-1 block text-xs font-bold uppercase">Category</label>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="w-full rounded-[6px] border border-[#100D08]/20 bg-white px-3 py-2 text-sm text-[#100D08] dark:border-white/20 dark:bg-[#100D08] dark:text-white"
              >
                <option value="TECHNICAL">TECHNICAL</option>
                <option value="INTEGRATIONS">INTEGRATIONS</option>
                <option value="BILLING">BILLING</option>
                <option value="SECURITY">SECURITY</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-bold uppercase">Priority</label>
              <select
                value={priority}
                onChange={(e) => setPriority(e.target.value)}
                className="w-full rounded-[6px] border border-[#100D08]/20 bg-white px-3 py-2 text-sm text-[#100D08] dark:border-white/20 dark:bg-[#100D08] dark:text-white"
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
              className="w-full rounded-[6px] border border-[#100D08]/20 bg-white px-3 py-2 text-sm text-[#100D08] dark:border-white/20 dark:bg-[#100D08] dark:text-white"
            />
          </div>
          <div>
            <button
              type="submit"
              className="rounded-[6px] bg-[#E32200] px-4 py-2 text-xs font-bold uppercase tracking-wider text-white hover:bg-[#94122C]"
            >
              Submit Support Ticket
            </button>
          </div>
        </form>

        <div className="mt-6 space-y-2">
          {(ticketsQuery.data ?? []).map((t) => (
            <div
              key={t.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded border border-[#E5DDD5] bg-white p-3 text-xs dark:border-[#3A322C] dark:bg-[#100D08]"
            >
              <div>
                <p className="font-bold">
                  [{t.ticket_number}] {t.subject}
                </p>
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
      </PulseCard>
    </div>
  );
}
