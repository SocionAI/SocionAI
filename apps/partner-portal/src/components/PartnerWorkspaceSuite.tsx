"use client";

import { PulseCard, StatusBadge, apiRequest } from "@socion/ui";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Briefcase, FileText, FolderKanban, MessageSquare, Sparkles } from "lucide-react";
import React, { useState } from "react";

interface PartnerWorkspaceSuiteProps {
  accessToken: string;
}

export function PartnerWorkspaceSuite({ accessToken }: PartnerWorkspaceSuiteProps): React.ReactElement {
  const queryClient = useQueryClient();
  const [section, setSection] = useState<"crm" | "inbox" | "docs" | "ai">("crm");
  const [leadEmail, setLeadEmail] = useState("");
  const [planTitle, setPlanTitle] = useState("");
  const [docTitle, setDocTitle] = useState("");
  const [docUrl, setDocUrl] = useState("");
  const [aiPrompt, setAiPrompt] = useState("");
  const [aiReply, setAiReply] = useState<string | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const plansQ = useQuery({
    queryKey: ["partner-success-plans", accessToken],
    enabled: Boolean(accessToken),
    queryFn: async () => (await apiRequest<Array<{ id: string; customer_email: string; plan_title: string; status: string }>>("/api/v1/ecosystem/crm/success-plans", { accessToken })).data,
  });

  const inboxQ = useQuery({
    queryKey: ["partner-inbox-providers", accessToken],
    enabled: Boolean(accessToken),
    queryFn: async () => (await apiRequest<Array<{ id: string; provider: string; channel_address: string; is_active: boolean }>>("/api/v1/ecosystem/inbox/providers", { accessToken })).data,
  });

  const docsQ = useQuery({
    queryKey: ["partner-crm-docs", accessToken],
    enabled: Boolean(accessToken),
    queryFn: async () => (await apiRequest<Array<{ id: string; title: string; doc_type: string }>>("/api/v1/ecosystem/crm/documents", { accessToken })).data,
  });

  const createPlan = useMutation({
    mutationFn: async () =>
      (await apiRequest("/api/v1/ecosystem/crm/success-plans", {
        method: "POST",
        accessToken,
        body: { customer_email: leadEmail.trim(), plan_title: planTitle.trim(), milestones_json: ["Kickoff", "Launch"] },
      })).data,
    onSuccess: () => {
      setLeadEmail("");
      setPlanTitle("");
      setStatusMsg("Partner customer success plan created.");
      void queryClient.invalidateQueries({ queryKey: ["partner-success-plans"] });
    },
  });

  const createDoc = useMutation({
    mutationFn: async () =>
      (await apiRequest("/api/v1/ecosystem/crm/documents", {
        method: "POST",
        accessToken,
        body: { title: docTitle.trim(), file_url: docUrl.trim(), doc_type: "PROPOSAL" },
      })).data,
    onSuccess: () => {
      setDocTitle("");
      setDocUrl("");
      setStatusMsg("Partner document saved.");
      void queryClient.invalidateQueries({ queryKey: ["partner-crm-docs"] });
    },
  });

  return (
    <div className="space-y-4 pt-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="text-[11px] font-bold uppercase tracking-wider text-[var(--brand-primary)]">
            Partner Operations Expansion
          </p>
          <h3 className="text-base font-bold text-[var(--brand-ink)] dark:text-white">
            Partner CRM, Unified Inbox Channels, File Manager & AI Assistant
          </h3>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {(
            [
              ["crm", "CRM & Success"],
              ["inbox", "Inbox Channels"],
              ["docs", "Files & Proposals"],
              ["ai", "AI Assistant"],
            ] as const
          ).map(([id, label]) => (
            <button
              key={id}
              type="button"
              onClick={() => setSection(id)}
              className={`rounded-[6px] px-3 py-1.5 text-xs font-semibold transition ${
                section === id
                  ? "bg-[var(--brand-primary)] text-white"
                  : "border border-[var(--brand-ink)]/15 text-[var(--brand-ink)] dark:border-white/15 dark:text-white"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {statusMsg && (
        <div className="rounded-[6px] border border-[var(--brand-primary)]/30 bg-[var(--brand-primary)]/5 px-3 py-2 text-xs font-medium text-[var(--brand-ink)] dark:text-white">
          {statusMsg}
        </div>
      )}

      {section === "crm" && (
        <PulseCard title="Partner Customer Success Plans" eyebrow="PARTNER CRM">
          <div className="space-y-3">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (!leadEmail.trim() || !planTitle.trim()) return;
                createPlan.mutate();
              }}
              className="flex flex-wrap gap-2"
            >
              <input
                type="email"
                value={leadEmail}
                onChange={(e) => setLeadEmail(e.target.value)}
                placeholder="client@company.com"
                className="flex-1 rounded-[6px] border border-[var(--brand-ink)]/15 bg-transparent px-2.5 py-1.5 text-xs outline-none focus:border-[var(--brand-primary)] dark:border-white/15"
              />
              <input
                type="text"
                value={planTitle}
                onChange={(e) => setPlanTitle(e.target.value)}
                placeholder="Onboarding / renewal plan title..."
                className="flex-1 rounded-[6px] border border-[var(--brand-ink)]/15 bg-transparent px-2.5 py-1.5 text-xs outline-none focus:border-[var(--brand-primary)] dark:border-white/15"
              />
              <button
                type="submit"
                disabled={!leadEmail.trim() || !planTitle.trim() || createPlan.isPending}
                className="inline-flex items-center gap-1 rounded-[6px] bg-[var(--brand-ink)] px-3 py-1.5 text-xs font-bold text-white hover:bg-[var(--brand-primary)] disabled:opacity-50 dark:bg-white dark:text-[var(--brand-ink)]"
              >
                <Briefcase className="h-3.5 w-3.5" />
                Save Plan
              </button>
            </form>
            <div className="max-h-40 space-y-1.5 overflow-y-auto text-xs">
              {(plansQ.data ?? []).map((p) => (
                <div key={p.id} className="flex items-center justify-between rounded border border-[var(--brand-ink)]/10 px-2.5 py-1.5 dark:border-white/10">
                  <span className="font-semibold">{p.plan_title} · {p.customer_email}</span>
                  <StatusBadge status={p.status} />
                </div>
              ))}
            </div>
          </div>
        </PulseCard>
      )}

      {section === "inbox" && (
        <PulseCard title="Partner Inbox Provider Channels" eyebrow="UNIFIED INBOX">
          <div className="space-y-2 text-xs">
            {(inboxQ.data ?? []).length === 0 ? (
              <p className="text-[#475569]">
                <MessageSquare className="mr-1.5 inline h-3.5 w-3.5 text-[var(--brand-primary)]" />
                No external inbox provider channels connected yet.
              </p>
            ) : (
              (inboxQ.data ?? []).map((ch) => (
                <div key={ch.id} className="flex items-center justify-between rounded border border-[var(--brand-ink)]/10 px-2.5 py-1.5 dark:border-white/10">
                  <span className="font-semibold">{ch.provider} · {ch.channel_address}</span>
                  <StatusBadge status={ch.is_active ? "ACTIVE" : "PAUSED"} />
                </div>
              ))
            )}
          </div>
        </PulseCard>
      )}

      {section === "docs" && (
        <PulseCard title="Partner Proposals & Files" eyebrow="FILE MANAGER">
          <div className="space-y-3">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (!docTitle.trim() || !docUrl.trim()) return;
                createDoc.mutate();
              }}
              className="flex flex-wrap gap-2"
            >
              <input
                type="text"
                value={docTitle}
                onChange={(e) => setDocTitle(e.target.value)}
                placeholder="Document title..."
                className="flex-1 rounded-[6px] border border-[var(--brand-ink)]/15 bg-transparent px-2.5 py-1.5 text-xs outline-none focus:border-[var(--brand-primary)] dark:border-white/15"
              />
              <input
                type="url"
                value={docUrl}
                onChange={(e) => setDocUrl(e.target.value)}
                placeholder="https://storage.example.com/proposal.pdf"
                className="flex-1 rounded-[6px] border border-[var(--brand-ink)]/15 bg-transparent px-2.5 py-1.5 text-xs outline-none focus:border-[var(--brand-primary)] dark:border-white/15"
              />
              <button
                type="submit"
                disabled={!docTitle.trim() || !docUrl.trim() || createDoc.isPending}
                className="inline-flex items-center gap-1 rounded-[6px] bg-[var(--brand-ink)] px-3 py-1.5 text-xs font-bold text-white hover:bg-[var(--brand-primary)] disabled:opacity-50 dark:bg-white dark:text-[var(--brand-ink)]"
              >
                <FolderKanban className="h-3.5 w-3.5" />
                Save File
              </button>
            </form>
            <div className="max-h-40 space-y-1.5 overflow-y-auto text-xs">
              {(docsQ.data ?? []).map((d) => (
                <div key={d.id} className="flex items-center justify-between rounded border border-[var(--brand-ink)]/10 px-2.5 py-1.5 dark:border-white/10">
                  <span className="font-semibold">
                    <FileText className="mr-1.5 inline h-3.5 w-3.5 text-[var(--brand-primary)]" />
                    {d.title}
                  </span>
                  <StatusBadge status={d.doc_type} />
                </div>
              ))}
            </div>
          </div>
        </PulseCard>
      )}

      {section === "ai" && (
        <PulseCard title="Partner AI Assistant" eyebrow="SocionAI">
          <div className="space-y-3">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (!aiPrompt.trim()) return;
                setAiReply(`Partner Readiness Summary for "${aiPrompt.trim()}": Ensure KYC docs are verified, NAP listings match GBP, and staff availability is published.`);
              }}
              className="flex gap-2"
            >
              <input
                type="text"
                value={aiPrompt}
                onChange={(e) => setAiPrompt(e.target.value)}
                placeholder="Ask SocionAI for partner onboarding or booking optimization..."
                className="flex-1 rounded-[6px] border border-[var(--brand-ink)]/15 bg-transparent px-2.5 py-1.5 text-xs outline-none focus:border-[var(--brand-primary)] dark:border-white/15"
              />
              <button
                type="submit"
                className="inline-flex items-center gap-1 rounded-[6px] bg-[var(--brand-primary)] px-3 py-1.5 text-xs font-bold text-white"
              >
                <Sparkles className="h-3.5 w-3.5" />
                Ask AI
              </button>
            </form>
            {aiReply && (
              <div className="rounded-[6px] border border-[var(--brand-ink)]/10 bg-[#F8FAFC] p-3 text-xs dark:border-white/10 dark:bg-[#161412]">
                {aiReply}
              </div>
            )}
          </div>
        </PulseCard>
      )}
    </div>
  );
}
