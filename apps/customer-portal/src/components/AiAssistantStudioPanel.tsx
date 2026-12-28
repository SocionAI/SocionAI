"use client";

import { Button, PulseCard, apiRequest } from "@socion/ui";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  BookOpen,
  Bot,
  Calendar,
  CheckCircle2,
  Database,
  FileSearch,
  HelpCircle,
  LifeBuoy,
  Send,
  Sparkles,
  Store,
} from "lucide-react";
import React, { useState } from "react";
import { useCustomerSessionStore } from "@/store/session";

interface KnowledgeBaseDTO {
  id: string;
  name: string;
  description: string;
  embedding_model: string;
  status: string;
  created_at: string;
}

interface DocumentDTO {
  id: string;
  title: string;
  chunk_count: number;
  status: string;
}

interface MarketplaceItemDTO {
  id: string;
  slug: string;
  name: string;
  category: string;
  description: string;
  default_model: string;
  installed: boolean;
}

interface AssistantReplyDTO {
  mode: string;
  reply: string;
  citations: Array<{ chunk_id: string; score: number; excerpt: string }>;
  faqs: Array<{ q: string; a: string; category: string }>;
}

const ASSISTANT_MODES = [
  { id: "help", label: "AI Help Assistant", desc: "General workspace guidance", icon: <Bot className="h-4 w-4 text-[var(--brand-primary)]" /> },
  { id: "knowledge_search", label: "AI Knowledge Search", desc: "Query uploaded RAG docs", icon: <BookOpen className="h-4 w-4 text-[var(--brand-primary)]" /> },
  { id: "faq", label: "AI FAQ Assistant", desc: "Instant billing & platform FAQ", icon: <HelpCircle className="h-4 w-4 text-[var(--brand-primary)]" /> },
  { id: "document_search", label: "AI Document Search", desc: "Scan contracts & briefs", icon: <FileSearch className="h-4 w-4 text-[var(--brand-primary)]" /> },
  { id: "recommendations", label: "Recommendation Engine", desc: "Growth & campaign tips", icon: <Sparkles className="h-4 w-4 text-[var(--brand-primary)]" /> },
  { id: "appointments", label: "Appointment Assistant", desc: "Schedule & booking help", icon: <Calendar className="h-4 w-4 text-[var(--brand-primary)]" /> },
  { id: "support", label: "AI Support Assistant", desc: "Troubleshoot & draft tickets", icon: <LifeBuoy className="h-4 w-4 text-[var(--brand-primary)]" /> },
];

export function AiAssistantStudioPanel(): React.ReactElement {
  const { accessToken, activeOrgId, user } = useCustomerSessionStore();
  const queryClient = useQueryClient();

  const [section, setSection] = useState<"assistant" | "knowledge" | "marketplace">("assistant");
  const [mode, setMode] = useState<string>("help");
  const [selectedKbId, setSelectedKbId] = useState<string>("");
  const [question, setQuestion] = useState("");
  const [chatReply, setChatReply] = useState<AssistantReplyDTO | null>(null);

  const [kbName, setKbName] = useState("");
  const [kbDesc, setKbDesc] = useState("");
  const [docTitle, setDocTitle] = useState("");
  const [docText, setDocText] = useState("");

  const kbsQuery = useQuery({
    queryKey: ["ai-knowledge-bases", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<KnowledgeBaseDTO[]>("/api/v1/ai/knowledge-bases", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
    retry: false,
  });

  const docsQuery = useQuery({
    queryKey: ["ai-kb-documents", activeOrgId, selectedKbId],
    enabled: Boolean(user && activeOrgId && selectedKbId),
    queryFn: async () =>
      (
        await apiRequest<DocumentDTO[]>(`/api/v1/ai/knowledge-bases/${selectedKbId}/documents`, {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
    retry: false,
  });

  const marketplaceQuery = useQuery({
    queryKey: ["ai-marketplace", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<MarketplaceItemDTO[]>("/api/v1/ai/marketplace", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
    retry: false,
  });

  const chatMutation = useMutation({
    mutationFn: async () =>
      (
        await apiRequest<AssistantReplyDTO>("/api/v1/ai/assistant/chat", {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          body: {
            mode,
            message: question,
            kb_id: selectedKbId || null,
          },
        })
      ).data,
    onSuccess: (data) => setChatReply(data),
  });

  const createKbMutation = useMutation({
    mutationFn: async () =>
      (
        await apiRequest<KnowledgeBaseDTO>("/api/v1/ai/knowledge-bases", {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          body: { name: kbName, description: kbDesc },
        })
      ).data,
    onSuccess: (kb) => {
      setKbName("");
      setKbDesc("");
      setSelectedKbId(kb.id);
      void queryClient.invalidateQueries({ queryKey: ["ai-knowledge-bases"] });
    },
  });

  const ingestDocMutation = useMutation({
    mutationFn: async () =>
      (
        await apiRequest<DocumentDTO>(`/api/v1/ai/knowledge-bases/${selectedKbId}/documents`, {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          body: { title: docTitle, content_text: docText, source_type: "TEXT" },
        })
      ).data,
    onSuccess: () => {
      setDocTitle("");
      setDocText("");
      void queryClient.invalidateQueries({ queryKey: ["ai-kb-documents"] });
    },
  });

  const toggleInstallMutation = useMutation({
    mutationFn: async (item: MarketplaceItemDTO) => {
      if (item.installed) {
        return apiRequest(`/api/v1/ai/marketplace/${item.id}/uninstall`, {
          method: "DELETE",
          accessToken,
          organizationId: activeOrgId,
        });
      }
      return apiRequest(`/api/v1/ai/marketplace/${item.id}/install`, {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
      });
    },
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["ai-marketplace"] }),
  });

  const kbs = kbsQuery.data ?? [];

  return (
    <div className="space-y-6" data-testid="ai-assistant-studio-panel">
      <PulseCard
        variant="hero"
        eyebrow="ENTERPRISE AI PLATFORM"
        title="Specialized AI Assistant, RAG Knowledge & Marketplace"
      >
        <div className="flex flex-wrap gap-2">
          {[
            { id: "assistant" as const, label: "7-Mode AI Assistant & FAQ", icon: <Bot className="h-3.5 w-3.5" /> },
            { id: "knowledge" as const, label: `RAG Knowledge Bases (${kbs.length})`, icon: <Database className="h-3.5 w-3.5" /> },
            { id: "marketplace" as const, label: "AI Marketplace", icon: <Store className="h-3.5 w-3.5" /> },
          ].map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => setSection(tab.id)}
              className={`inline-flex items-center gap-1.5 rounded-[6px] px-3 py-1.5 text-xs font-bold uppercase tracking-wider transition-colors ${
                section === tab.id
                  ? "bg-[var(--brand-primary)] text-white"
                  : "bg-[#F0FDFA] text-[var(--brand-ink)] hover:bg-[var(--brand-ink)] hover:text-white dark:bg-[#1E293B] dark:text-white"
              }`}
            >
              {tab.icon}
              {tab.label}
            </button>
          ))}
        </div>
      </PulseCard>

      {section === "assistant" && (
        <div className="space-y-4">
          <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
            {ASSISTANT_MODES.map((m) => (
              <button
                key={m.id}
                type="button"
                onClick={() => setMode(m.id)}
                className={`flex flex-col items-start rounded-[10px] border p-3 text-left transition-colors ${
                  mode === m.id
                    ? "border-[var(--brand-primary)] bg-[#F0FDFA]/70 dark:bg-[#1E293B]"
                    : "border-[var(--brand-ink)]/10 bg-white hover:border-[var(--brand-primary)]/50 dark:border-white/10 dark:bg-[#090D16]"
                }`}
              >
                <div className="rounded-[6px] bg-[var(--brand-primary)]/10 p-1.5">{m.icon}</div>
                <p className="mt-2 text-xs font-extrabold">{m.label}</p>
                <p className="mt-0.5 text-[11px] opacity-70">{m.desc}</p>
              </button>
            ))}
          </div>

          <PulseCard title="Ask Specialized AI Assistant" eyebrow={mode.toUpperCase()}>
            <div className="space-y-3">
              <div className="flex flex-wrap gap-2">
                <select
                  aria-label="Ground with Knowledge Base"
                  value={selectedKbId}
                  onChange={(e) => setSelectedKbId(e.target.value)}
                  className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-[#F8FAFC] px-3 py-2 text-xs font-semibold dark:border-white/20 dark:bg-[#1E293B]"
                >
                  <option value="">No Knowledge Base (General / FAQ)</option>
                  {kbs.map((kb) => (
                    <option key={kb.id} value={kb.id}>
                      RAG: {kb.name}
                    </option>
                  ))}
                </select>
                <input
                  type="text"
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  placeholder="Ask a question or search your knowledge base..."
                  className="min-w-[220px] flex-1 rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs dark:border-white/20 dark:bg-[#090D16]"
                />
                <Button
                  disabled={!question.trim()}
                  loading={chatMutation.isPending}
                  loadingLabel="Asking"
                  onClick={() => chatMutation.mutate()}
                  icon={<Send />}
                  size="sm"
                >
                  Ask AI
                </Button>
              </div>
              {chatReply ? (
                <div className="rounded-[8px] border border-[var(--brand-ink)]/10 bg-[#F8FAFC] p-4 text-xs whitespace-pre-wrap dark:border-white/10 dark:bg-[#1E293B]">
                  {chatReply.reply}
                </div>
              ) : null}
            </div>
          </PulseCard>
        </div>
      )}

      {section === "knowledge" && (
        <div className="grid gap-6 lg:grid-cols-2">
          <PulseCard title="Create Knowledge Base" eyebrow="RAG VECTOR STORE">
            <div className="space-y-3">
              <input
                type="text"
                value={kbName}
                onChange={(e) => setKbName(e.target.value)}
                placeholder="Knowledge Base Name (e.g., Product Playbook)"
                className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 px-3 py-2 text-xs dark:border-white/20 dark:bg-[#090D16]"
              />
              <input
                type="text"
                value={kbDesc}
                onChange={(e) => setKbDesc(e.target.value)}
                placeholder="Description"
                className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 px-3 py-2 text-xs dark:border-white/20 dark:bg-[#090D16]"
              />
              <Button
                disabled={kbName.trim().length < 2}
                loading={createKbMutation.isPending}
                loadingLabel="Creating"
                onClick={() => createKbMutation.mutate()}
                icon={<Database />}
                size="sm"
              >
                Create Knowledge Base
              </Button>

              <div className="space-y-2 pt-2">
                {kbs.map((kb) => (
                  <button
                    key={kb.id}
                    type="button"
                    onClick={() => setSelectedKbId(kb.id)}
                    className={`flex w-full items-center justify-between rounded-[8px] border p-3 text-left text-xs ${
                      selectedKbId === kb.id
                        ? "border-[var(--brand-primary)] bg-[#F0FDFA]/60 dark:bg-[#1E293B]"
                        : "border-[var(--brand-ink)]/10 dark:border-white/10"
                    }`}
                  >
                    <span className="font-bold">{kb.name}</span>
                    <span className="opacity-65">{kb.embedding_model}</span>
                  </button>
                ))}
              </div>
            </div>
          </PulseCard>

          <PulseCard title="Ingest & Index Document" eyebrow="CHUNKING & EMBEDDINGS">
            {!selectedKbId ? (
              <p className="text-xs opacity-70">Select or create a Knowledge Base first.</p>
            ) : (
              <div className="space-y-3">
                <input
                  type="text"
                  value={docTitle}
                  onChange={(e) => setDocTitle(e.target.value)}
                  placeholder="Document Title"
                  className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 px-3 py-2 text-xs dark:border-white/20 dark:bg-[#090D16]"
                />
                <textarea
                  rows={4}
                  value={docText}
                  onChange={(e) => setDocText(e.target.value)}
                  placeholder="Paste document content to chunk and index..."
                  className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 px-3 py-2 text-xs dark:border-white/20 dark:bg-[#090D16]"
                />
                <Button
                  disabled={docTitle.trim().length < 2 || docText.trim().length < 10}
                  loading={ingestDocMutation.isPending}
                  loadingLabel="Indexing"
                  onClick={() => ingestDocMutation.mutate()}
                  icon={<BookOpen />}
                  variant="dark"
                  size="sm"
                >
                  Index Document
                </Button>
                <div className="space-y-1.5 pt-2">
                  {(docsQuery.data ?? []).map((doc) => (
                    <div key={doc.id} className="flex items-center justify-between rounded border border-[var(--brand-ink)]/10 px-3 py-2 text-xs dark:border-white/10">
                      <span className="font-semibold">{doc.title}</span>
                      <span className="opacity-65">{doc.chunk_count} chunks • {doc.status}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </PulseCard>
        </div>
      )}

      {section === "marketplace" && (
        <div className="grid gap-4 sm:grid-cols-2">
          {(marketplaceQuery.data ?? []).map((item) => (
            <PulseCard key={item.id} title={item.name} eyebrow={item.category.toUpperCase()}>
              <p className="text-xs opacity-80">{item.description}</p>
              <div className="mt-4 flex items-center justify-between">
                <span className="text-[11px] font-semibold opacity-65">Model: {item.default_model}</span>
                <button
                  type="button"
                  onClick={() => toggleInstallMutation.mutate(item)}
                  className={`inline-flex items-center gap-1 rounded-[6px] px-3 py-1.5 text-xs font-bold ${
                    item.installed
                      ? "border border-emerald-600 text-emerald-700 dark:text-emerald-400"
                      : "bg-[var(--brand-primary)] text-white hover:bg-[#134E4A]"
                  }`}
                >
                  {item.installed ? <><CheckCircle2 className="h-3.5 w-3.5" /> Installed</> : "Install Pack"}
                </button>
              </div>
            </PulseCard>
          ))}
        </div>
      )}
    </div>
  );
}
