"use client";

import { PulseCard, StatusBadge, apiRequest } from "@damco/ui";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FileCheck2, Headset, LifeBuoy, RefreshCw } from "lucide-react";
import React, { useState } from "react";
import { useAdminSessionStore } from "@/store/session";
import { AdminParityOversightSection } from "./AdminParityOversightSection";

interface TicketDTO {
  id: string;
  subject: string;
  category: string;
  priority: string;
  status: string;
  created_at?: string;
}

interface VerificationDocDTO {
  id: string;
  doc_type: string;
  document_url: string;
  status: string;
  created_at?: string;
}

interface IvrQueueDTO {
  id: string;
  queue_name: string;
  greeting_text?: string;
  consent_required?: boolean;
  status: string;
}

export function AdminEngagementOpsSection() {
  const accessToken = useAdminSessionStore((s) => s.accessToken);
  const queryClient = useQueryClient();

  const [subject, setSubject] = useState("");
  const [category, setCategory] = useState("governance");
  const [priority, setPriority] = useState("normal");
  const [feedback, setFeedback] = useState<string | null>(null);

  const ticketsQuery = useQuery({
    queryKey: ["admin-engagement-tickets", accessToken],
    enabled: Boolean(accessToken),
    queryFn: async () =>
      (
        await apiRequest<TicketDTO[]>("/api/v1/engagement/tickets", {
          accessToken,
        })
      ).data,
  });

  const docsQuery = useQuery({
    queryKey: ["admin-engagement-partner-docs", accessToken],
    enabled: Boolean(accessToken),
    queryFn: async () =>
      (
        await apiRequest<VerificationDocDTO[]>("/api/v1/engagement/partner/verification-docs", {
          accessToken,
        })
      ).data,
  });

  const ivrQuery = useQuery({
    queryKey: ["admin-engagement-ivr-queues", accessToken],
    enabled: Boolean(accessToken),
    queryFn: async () =>
      (
        await apiRequest<IvrQueueDTO[]>("/api/v1/engagement/ivr/queues", {
          accessToken,
        })
      ).data,
  });

  const createTicketMutation = useMutation({
    mutationFn: async () =>
      (
        await apiRequest<TicketDTO>("/api/v1/engagement/tickets", {
          method: "POST",
          accessToken,
          body: { subject: subject.trim(), category, priority },
        })
      ).data,
    onSuccess: () => {
      setSubject("");
      setFeedback("Governance support ticket logged.");
      void queryClient.invalidateQueries({ queryKey: ["admin-engagement-tickets"] });
    },
    onError: (err: unknown) => {
      setFeedback(err instanceof Error ? err.message : "Failed to create ticket.");
    },
  });

  return (
    <div className="space-y-4 pt-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="text-[11px] font-bold uppercase tracking-wider text-[#E32200]">
            Platform Engagement Oversight
          </p>
          <h3 className="text-base font-bold text-[#100D08] dark:text-white">
            Support Tickets, Partner KYC Docs & IVR Queues
          </h3>
        </div>
        <button
          type="button"
          onClick={() => {
            void ticketsQuery.refetch();
            void docsQuery.refetch();
            void ivrQuery.refetch();
          }}
          className="inline-flex items-center gap-1.5 rounded-[6px] border border-[#100D08]/15 px-3 py-1.5 text-xs font-semibold text-[#100D08] hover:border-[#E32200] dark:border-white/15 dark:text-white"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh Engagement Feeds
        </button>
      </div>

      {feedback && (
        <div className="rounded-[6px] border border-[#E32200]/30 bg-[#E32200]/5 px-3 py-2 text-xs font-medium text-[#100D08] dark:text-white">
          {feedback}
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <PulseCard title="Support Tickets" eyebrow="HELP DESK">
          <div className="space-y-3">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (!subject.trim()) return;
                createTicketMutation.mutate();
              }}
              className="space-y-2"
            >
              <input
                type="text"
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
                placeholder="Ticket subject..."
                className="w-full rounded-[6px] border border-[#100D08]/15 bg-transparent px-2.5 py-1.5 text-xs text-[#100D08] outline-none focus:border-[#E32200] dark:border-white/15 dark:text-white"
              />
              <div className="flex gap-2">
                <select
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                  className="flex-1 rounded-[6px] border border-[#100D08]/15 bg-transparent px-2 py-1.5 text-xs text-[#100D08] dark:border-white/15 dark:bg-[#161412] dark:text-white"
                >
                  <option value="governance">governance</option>
                  <option value="billing">billing</option>
                  <option value="technical">technical</option>
                </select>
                <select
                  value={priority}
                  onChange={(e) => setPriority(e.target.value)}
                  className="flex-1 rounded-[6px] border border-[#100D08]/15 bg-transparent px-2 py-1.5 text-xs text-[#100D08] dark:border-white/15 dark:bg-[#161412] dark:text-white"
                >
                  <option value="low">low</option>
                  <option value="normal">normal</option>
                  <option value="high">high</option>
                </select>
                <button
                  type="submit"
                  disabled={createTicketMutation.isPending || !subject.trim()}
                  className="inline-flex items-center gap-1 rounded-[6px] bg-[#100D08] px-3 py-1.5 text-xs font-bold text-white hover:bg-[#E32200] disabled:opacity-50 dark:bg-white dark:text-[#100D08]"
                >
                  <LifeBuoy className="h-3.5 w-3.5" />
                  Log
                </button>
              </div>
            </form>

            <div className="max-h-52 space-y-1.5 overflow-y-auto">
              {(ticketsQuery.data ?? []).length === 0 ? (
                <p className="text-xs text-[#6B6560] dark:text-[#A39E98]">
                  No support tickets recorded.
                </p>
              ) : (
                (ticketsQuery.data ?? []).map((t) => (
                  <div
                    key={t.id}
                    className="flex items-center justify-between gap-2 rounded border border-[#100D08]/10 px-2.5 py-2 text-xs dark:border-white/10"
                  >
                    <div className="min-w-0">
                      <p className="truncate font-semibold text-[#100D08] dark:text-white">
                        {t.subject}
                      </p>
                      <p className="text-[11px] text-[#6B6560] dark:text-[#A39E98]">
                        {t.category} · {t.priority}
                      </p>
                    </div>
                    <StatusBadge status={t.status} />
                  </div>
                ))
              )}
            </div>
          </div>
        </PulseCard>

        <PulseCard title="Partner Verification Docs" eyebrow="KYC REVIEW">
          <div className="max-h-64 space-y-1.5 overflow-y-auto">
            {(docsQuery.data ?? []).length === 0 ? (
              <p className="text-xs text-[#6B6560] dark:text-[#A39E98]">
                No partner KYC documents submitted yet.
              </p>
            ) : (
              (docsQuery.data ?? []).map((doc) => (
                <div
                  key={doc.id}
                  className="flex items-center justify-between gap-2 rounded border border-[#100D08]/10 px-2.5 py-2 text-xs dark:border-white/10"
                >
                  <div className="min-w-0">
                    <p className="flex items-center gap-1 font-semibold text-[#100D08] dark:text-white">
                      <FileCheck2 className="h-3.5 w-3.5 shrink-0 text-[#E32200]" />
                      <span className="truncate">{doc.doc_type}</span>
                    </p>
                    <p className="truncate text-[11px] text-[#6B6560] dark:text-[#A39E98]">
                      {doc.document_url}
                    </p>
                  </div>
                  <StatusBadge status={doc.status} />
                </div>
              ))
            )}
          </div>
        </PulseCard>

        <PulseCard title="Consent-Gated IVR Queues" eyebrow="VOICE OPS">
          <div className="max-h-64 space-y-1.5 overflow-y-auto">
            {(ivrQuery.data ?? []).length === 0 ? (
              <p className="text-xs text-[#6B6560] dark:text-[#A39E98]">
                No IVR queues configured.
              </p>
            ) : (
              (ivrQuery.data ?? []).map((q) => (
                <div
                  key={q.id}
                  className="flex items-center justify-between gap-2 rounded border border-[#100D08]/10 px-2.5 py-2 text-xs dark:border-white/10"
                >
                  <div className="min-w-0">
                    <p className="flex items-center gap-1 font-semibold text-[#100D08] dark:text-white">
                      <Headset className="h-3.5 w-3.5 shrink-0 text-[#E32200]" />
                      <span className="truncate">{q.queue_name}</span>
                    </p>
                    <p className="truncate text-[11px] text-[#6B6560] dark:text-[#A39E98]">
                      {q.consent_required ? "Consent required" : "Standard queue"}
                    </p>
                  </div>
                  <StatusBadge status={q.status} />
                </div>
              ))
            )}
          </div>
        </PulseCard>
      </div>

      <AdminParityOversightSection />
    </div>
  );
}
