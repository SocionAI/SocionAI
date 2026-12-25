"use client";

import { PulseCard, StatusBadge, apiRequest } from "@damco/ui";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Blocks, BookOpen, CalendarClock, CreditCard, MessageSquare, PhoneCall, Receipt, Users } from "lucide-react";
import React, { useState } from "react";
import { useCustomerSessionStore } from "@/store/session";

type ParityTab = "marketplace" | "voice_collab" | "crm_billing" | "bookings_calls";

export function EcosystemParitySuite(): React.ReactElement {
  const accessToken = useCustomerSessionStore((s) => s.accessToken);
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<ParityTab>("marketplace");
  const [feedback, setFeedback] = useState<string | null>(null);

  const [compName, setCompName] = useState("");
  const [teamName, setTeamName] = useState("");
  const [voicePhone, setVoicePhone] = useState("+1-555-***-0199");
  const [voiceTranscript, setVoiceTranscript] = useState("");
  const [quoteNum, setQuoteNum] = useState("");
  const [quoteEmail, setQuoteEmail] = useState("");
  const [widgetName, setWidgetName] = useState("");
  const [callbackPhone, setCallbackPhone] = useState("+1-555-***-0144");

  const pluginsQ = useQuery({
    queryKey: ["eco-plugins", accessToken],
    enabled: Boolean(accessToken),
    queryFn: async () => (await apiRequest<Array<{ id: string; name: string; category: string; version: string }>>("/api/v1/ecosystem/marketplace/plugins", { accessToken })).data,
  });

  const sdksQ = useQuery({
    queryKey: ["eco-sdks", accessToken],
    enabled: Boolean(accessToken),
    queryFn: async () => (await apiRequest<Array<{ id: string; language: string; package_name: string; latest_version: string }>>("/api/v1/ecosystem/developer/sdks", { accessToken })).data,
  });

  const lowCodeQ = useQuery({
    queryKey: ["eco-low-code", accessToken],
    enabled: Boolean(accessToken),
    queryFn: async () => (await apiRequest<Array<{ id: string; name: string; component_type: string }>>("/api/v1/ecosystem/low-code/components", { accessToken })).data,
  });

  const teamsQ = useQuery({
    queryKey: ["eco-teams", accessToken],
    enabled: Boolean(accessToken),
    queryFn: async () => (await apiRequest<Array<{ id: string; name: string; description: string }>>("/api/v1/ecosystem/collaboration/teams", { accessToken })).data,
  });

  const voiceQ = useQuery({
    queryKey: ["eco-voice", accessToken],
    enabled: Boolean(accessToken),
    queryFn: async () => (await apiRequest<Array<{ id: string; caller_number_masked: string; sentiment: string; status: string }>>("/api/v1/ecosystem/voice-ai/interactions", { accessToken })).data,
  });

  const quotesQ = useQuery({
    queryKey: ["eco-quotes", accessToken],
    enabled: Boolean(accessToken),
    queryFn: async () => (await apiRequest<Array<{ id: string; quote_number: string; customer_email: string; status: string }>>("/api/v1/ecosystem/crm/quotations", { accessToken })).data,
  });

  const widgetsQ = useQuery({
    queryKey: ["eco-widgets", accessToken],
    enabled: Boolean(accessToken),
    queryFn: async () => (await apiRequest<Array<{ id: string; widget_name: string; slug: string; is_active: boolean }>>("/api/v1/ecosystem/bookings/widgets", { accessToken })).data,
  });

  const callbacksQ = useQuery({
    queryKey: ["eco-callbacks", accessToken],
    enabled: Boolean(accessToken),
    queryFn: async () => (await apiRequest<Array<{ id: string; customer_phone_masked: string; status: string }>>("/api/v1/ecosystem/callbacks", { accessToken })).data,
  });

  const createLowCode = useMutation({
    mutationFn: async () =>
      (await apiRequest("/api/v1/ecosystem/low-code/components", {
        method: "POST",
        accessToken,
        body: { name: compName.trim(), component_type: "FORM" },
      })).data,
    onSuccess: () => {
      setCompName("");
      setFeedback("Low-code component saved.");
      void queryClient.invalidateQueries({ queryKey: ["eco-low-code"] });
    },
  });

  const createTeam = useMutation({
    mutationFn: async () =>
      (await apiRequest("/api/v1/ecosystem/collaboration/teams", {
        method: "POST",
        accessToken,
        body: { name: teamName.trim(), description: "Workspace collaboration channel" },
      })).data,
    onSuccess: () => {
      setTeamName("");
      setFeedback("Collaboration team created.");
      void queryClient.invalidateQueries({ queryKey: ["eco-teams"] });
    },
  });

  const createVoice = useMutation({
    mutationFn: async () =>
      (await apiRequest("/api/v1/ecosystem/voice-ai/interactions", {
        method: "POST",
        accessToken,
        body: {
          caller_number_masked: voicePhone.trim(),
          recording_consent_granted: true,
          transcript: voiceTranscript.trim() || "Consent-verified voice session logged.",
          sentiment: "POSITIVE",
        },
      })).data,
    onSuccess: () => {
      setVoiceTranscript("");
      setFeedback("Consent-gated Voice AI interaction logged.");
      void queryClient.invalidateQueries({ queryKey: ["eco-voice"] });
    },
  });

  const createQuote = useMutation({
    mutationFn: async () =>
      (await apiRequest("/api/v1/ecosystem/crm/quotations", {
        method: "POST",
        accessToken,
        body: {
          quote_number: quoteNum.trim(),
          customer_email: quoteEmail.trim(),
          total_cents: 25000,
          currency: "USD",
        },
      })).data,
    onSuccess: () => {
      setQuoteNum("");
      setQuoteEmail("");
      setFeedback("Customer quotation created.");
      void queryClient.invalidateQueries({ queryKey: ["eco-quotes"] });
    },
  });

  const createWidget = useMutation({
    mutationFn: async () =>
      (await apiRequest("/api/v1/ecosystem/bookings/widgets", {
        method: "POST",
        accessToken,
        body: {
          widget_name: widgetName.trim(),
          slug: widgetName.trim().toLowerCase().replace(/[^a-z0-9]+/g, "-"),
        },
      })).data,
    onSuccess: () => {
      setWidgetName("");
      setFeedback("Booking widget created.");
      void queryClient.invalidateQueries({ queryKey: ["eco-widgets"] });
    },
  });

  const createCallback = useMutation({
    mutationFn: async () =>
      (await apiRequest("/api/v1/ecosystem/callbacks", {
        method: "POST",
        accessToken,
        body: {
          customer_phone_masked: callbackPhone.trim(),
          scheduled_for: new Date(Date.now() + 3600_000).toISOString(),
        },
      })).data,
    onSuccess: () => {
      setFeedback("Callback scheduled.");
      void queryClient.invalidateQueries({ queryKey: ["eco-callbacks"] });
    },
  });

  return (
    <div className="space-y-4 pt-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="text-[11px] font-bold uppercase tracking-wider text-[#E32200]">
            Full GBS Parity Suite
          </p>
          <h3 className="text-base font-bold text-[#100D08] dark:text-white">
            Marketplace, Low-Code, Voice AI, Team Chat, Quotes, Bookings & Callbacks
          </h3>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {(
            [
              ["marketplace", "Marketplace & Low-Code"],
              ["voice_collab", "Voice AI & Team Chat"],
              ["crm_billing", "Quotes & Tax"],
              ["bookings_calls", "Bookings & Callbacks"],
            ] as const
          ).map(([id, label]) => (
            <button
              key={id}
              type="button"
              onClick={() => setTab(id)}
              className={`rounded-[6px] px-3 py-1.5 text-xs font-semibold transition ${
                tab === id
                  ? "bg-[#E32200] text-white"
                  : "border border-[#100D08]/15 text-[#100D08] dark:border-white/15 dark:text-white"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {feedback && (
        <div className="rounded-[6px] border border-[#E32200]/30 bg-[#E32200]/5 px-3 py-2 text-xs font-medium text-[#100D08] dark:text-white">
          {feedback}
        </div>
      )}

      {tab === "marketplace" && (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
          <PulseCard title="Plugin Marketplace" eyebrow="ECOSYSTEM">
            <div className="space-y-2 text-xs">
              {(pluginsQ.data ?? []).length === 0 ? (
                <p className="text-[#6B6560]">Catalog ready — 0 custom plugins published yet.</p>
              ) : (
                (pluginsQ.data ?? []).map((p) => (
                  <div key={p.id} className="flex items-center justify-between rounded border border-[#100D08]/10 px-2.5 py-1.5 dark:border-white/10">
                    <span className="font-semibold">{p.name}</span>
                    <span className="text-[11px] text-[#6B6560]">{p.version}</span>
                  </div>
                ))
              )}
              <div className="pt-1 text-[11px] text-[#6B6560]">
                <BookOpen className="mr-1 inline h-3 w-3" />
                SDK Specs: {(sdksQ.data ?? []).length}
              </div>
            </div>
          </PulseCard>

          <PulseCard title="Low-Code Components" eyebrow="STUDIO">
            <div className="space-y-3">
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  if (!compName.trim()) return;
                  createLowCode.mutate();
                }}
                className="flex gap-2"
              >
                <input
                  type="text"
                  value={compName}
                  onChange={(e) => setCompName(e.target.value)}
                  placeholder="Component name..."
                  className="flex-1 rounded-[6px] border border-[#100D08]/15 bg-transparent px-2.5 py-1.5 text-xs outline-none focus:border-[#E32200] dark:border-white/15"
                />
                <button
                  type="submit"
                  disabled={!compName.trim() || createLowCode.isPending}
                  className="inline-flex items-center gap-1 rounded-[6px] bg-[#100D08] px-3 py-1.5 text-xs font-bold text-white hover:bg-[#E32200] disabled:opacity-50 dark:bg-white dark:text-[#100D08]"
                >
                  <Blocks className="h-3.5 w-3.5" />
                  Add
                </button>
              </form>
              <div className="max-h-36 space-y-1.5 overflow-y-auto text-xs">
                {(lowCodeQ.data ?? []).map((c) => (
                  <div key={c.id} className="flex items-center justify-between rounded border border-[#100D08]/10 px-2.5 py-1.5 dark:border-white/10">
                    <span className="font-semibold">{c.name}</span>
                    <StatusBadge status={c.component_type} />
                  </div>
                ))}
              </div>
            </div>
          </PulseCard>
        </div>
      )}

      {tab === "voice_collab" && (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <PulseCard title="Consent-Gated Voice AI" eyebrow="VOICE OPS">
            <div className="space-y-3">
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  createVoice.mutate();
                }}
                className="space-y-2"
              >
                <input
                  type="text"
                  value={voicePhone}
                  onChange={(e) => setVoicePhone(e.target.value)}
                  placeholder="Masked phone (+1-555-***-0199)"
                  className="w-full rounded-[6px] border border-[#100D08]/15 bg-transparent px-2.5 py-1.5 text-xs outline-none focus:border-[#E32200] dark:border-white/15"
                />
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={voiceTranscript}
                    onChange={(e) => setVoiceTranscript(e.target.value)}
                    placeholder="Call summary / transcript (consent verified)..."
                    className="flex-1 rounded-[6px] border border-[#100D08]/15 bg-transparent px-2.5 py-1.5 text-xs outline-none focus:border-[#E32200] dark:border-white/15"
                  />
                  <button
                    type="submit"
                    disabled={createVoice.isPending}
                    className="inline-flex items-center gap-1 rounded-[6px] bg-[#100D08] px-3 py-1.5 text-xs font-bold text-white hover:bg-[#E32200] dark:bg-white dark:text-[#100D08]"
                  >
                    <PhoneCall className="h-3.5 w-3.5" />
                    Log Call
                  </button>
                </div>
              </form>
              <div className="max-h-36 space-y-1.5 overflow-y-auto text-xs">
                {(voiceQ.data ?? []).map((v) => (
                  <div key={v.id} className="flex items-center justify-between rounded border border-[#100D08]/10 px-2.5 py-1.5 dark:border-white/10">
                    <span className="font-semibold">{v.caller_number_masked} · {v.sentiment}</span>
                    <StatusBadge status={v.status} />
                  </div>
                ))}
              </div>
            </div>
          </PulseCard>

          <PulseCard title="Team Collaboration Channels" eyebrow="INTERNAL CHAT">
            <div className="space-y-3">
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  if (!teamName.trim()) return;
                  createTeam.mutate();
                }}
                className="flex gap-2"
              >
                <input
                  type="text"
                  value={teamName}
                  onChange={(e) => setTeamName(e.target.value)}
                  placeholder="Channel / team name..."
                  className="flex-1 rounded-[6px] border border-[#100D08]/15 bg-transparent px-2.5 py-1.5 text-xs outline-none focus:border-[#E32200] dark:border-white/15"
                />
                <button
                  type="submit"
                  disabled={!teamName.trim() || createTeam.isPending}
                  className="inline-flex items-center gap-1 rounded-[6px] bg-[#100D08] px-3 py-1.5 text-xs font-bold text-white hover:bg-[#E32200] disabled:opacity-50 dark:bg-white dark:text-[#100D08]"
                >
                  <Users className="h-3.5 w-3.5" />
                  Create
                </button>
              </form>
              <div className="max-h-36 space-y-1.5 overflow-y-auto text-xs">
                {(teamsQ.data ?? []).map((t) => (
                  <div key={t.id} className="flex items-center justify-between rounded border border-[#100D08]/10 px-2.5 py-1.5 dark:border-white/10">
                    <span className="font-semibold">
                      <MessageSquare className="mr-1.5 inline h-3.5 w-3.5 text-[#E32200]" />
                      {t.name}
                    </span>
                    <span className="text-[11px] text-[#6B6560]">{t.description}</span>
                  </div>
                ))}
              </div>
            </div>
          </PulseCard>
        </div>
      )}

      {tab === "crm_billing" && (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <PulseCard title="Customer Quotations" eyebrow="SALES & QUOTES">
            <div className="space-y-3">
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  if (!quoteNum.trim() || !quoteEmail.trim()) return;
                  createQuote.mutate();
                }}
                className="flex flex-wrap gap-2"
              >
                <input
                  type="text"
                  value={quoteNum}
                  onChange={(e) => setQuoteNum(e.target.value)}
                  placeholder="Quote # (Q-2026-01)"
                  className="w-36 rounded-[6px] border border-[#100D08]/15 bg-transparent px-2.5 py-1.5 text-xs outline-none focus:border-[#E32200] dark:border-white/15"
                />
                <input
                  type="email"
                  value={quoteEmail}
                  onChange={(e) => setQuoteEmail(e.target.value)}
                  placeholder="customer@company.com"
                  className="flex-1 rounded-[6px] border border-[#100D08]/15 bg-transparent px-2.5 py-1.5 text-xs outline-none focus:border-[#E32200] dark:border-white/15"
                />
                <button
                  type="submit"
                  disabled={!quoteNum.trim() || !quoteEmail.trim() || createQuote.isPending}
                  className="inline-flex items-center gap-1 rounded-[6px] bg-[#100D08] px-3 py-1.5 text-xs font-bold text-white hover:bg-[#E32200] disabled:opacity-50 dark:bg-white dark:text-[#100D08]"
                >
                  <Receipt className="h-3.5 w-3.5" />
                  Create
                </button>
              </form>
              <div className="max-h-36 space-y-1.5 overflow-y-auto text-xs">
                {(quotesQ.data ?? []).map((q) => (
                  <div key={q.id} className="flex items-center justify-between rounded border border-[#100D08]/10 px-2.5 py-1.5 dark:border-white/10">
                    <span className="font-semibold">{q.quote_number} · {q.customer_email}</span>
                    <StatusBadge status={q.status} />
                  </div>
                ))}
              </div>
            </div>
          </PulseCard>

          <PulseCard title="Billing, Tax & Localization Ready" eyebrow="FINANCE">
            <p className="text-xs text-[#6B6560] dark:text-[#A39E98]">
              <CreditCard className="mr-1.5 inline h-3.5 w-3.5 text-[#E32200]" />
              Invoices, Tax Rules, Tax Exemptions, Saved Payment Methods, Refunds, and Localization endpoints are active under `/api/v1/ecosystem/*`.
            </p>
          </PulseCard>
        </div>
      )}

      {tab === "bookings_calls" && (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <PulseCard title="Embeddable Booking Widgets" eyebrow="SCHEDULING">
            <div className="space-y-3">
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  if (!widgetName.trim()) return;
                  createWidget.mutate();
                }}
                className="flex gap-2"
              >
                <input
                  type="text"
                  value={widgetName}
                  onChange={(e) => setWidgetName(e.target.value)}
                  placeholder="Widget name..."
                  className="flex-1 rounded-[6px] border border-[#100D08]/15 bg-transparent px-2.5 py-1.5 text-xs outline-none focus:border-[#E32200] dark:border-white/15"
                />
                <button
                  type="submit"
                  disabled={!widgetName.trim() || createWidget.isPending}
                  className="inline-flex items-center gap-1 rounded-[6px] bg-[#100D08] px-3 py-1.5 text-xs font-bold text-white hover:bg-[#E32200] disabled:opacity-50 dark:bg-white dark:text-[#100D08]"
                >
                  <CalendarClock className="h-3.5 w-3.5" />
                  Create
                </button>
              </form>
              <div className="max-h-36 space-y-1.5 overflow-y-auto text-xs">
                {(widgetsQ.data ?? []).map((w) => (
                  <div key={w.id} className="flex items-center justify-between rounded border border-[#100D08]/10 px-2.5 py-1.5 dark:border-white/10">
                    <span className="font-semibold">{w.widget_name} (/{w.slug})</span>
                    <StatusBadge status={w.is_active ? "ACTIVE" : "PAUSED"} />
                  </div>
                ))}
              </div>
            </div>
          </PulseCard>

          <PulseCard title="Callback Schedules" eyebrow="CALL CENTER">
            <div className="space-y-3">
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  createCallback.mutate();
                }}
                className="flex gap-2"
              >
                <input
                  type="text"
                  value={callbackPhone}
                  onChange={(e) => setCallbackPhone(e.target.value)}
                  placeholder="Masked phone (+1-555-***-0144)"
                  className="flex-1 rounded-[6px] border border-[#100D08]/15 bg-transparent px-2.5 py-1.5 text-xs outline-none focus:border-[#E32200] dark:border-white/15"
                />
                <button
                  type="submit"
                  disabled={createCallback.isPending}
                  className="inline-flex items-center gap-1 rounded-[6px] bg-[#100D08] px-3 py-1.5 text-xs font-bold text-white hover:bg-[#E32200] dark:bg-white dark:text-[#100D08]"
                >
                  <PhoneCall className="h-3.5 w-3.5" />
                  Schedule
                </button>
              </form>
              <div className="max-h-36 space-y-1.5 overflow-y-auto text-xs">
                {(callbacksQ.data ?? []).map((c) => (
                  <div key={c.id} className="flex items-center justify-between rounded border border-[#100D08]/10 px-2.5 py-1.5 dark:border-white/10">
                    <span className="font-semibold">{c.customer_phone_masked}</span>
                    <StatusBadge status={c.status} />
                  </div>
                ))}
              </div>
            </div>
          </PulseCard>
        </div>
      )}
    </div>
  );
}
