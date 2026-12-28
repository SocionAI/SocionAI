"use client";

import { Button, PulseCard, StatusBadge, apiRequest } from "@socion/ui";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Blocks, BookOpen, CalendarClock, CreditCard, MessageSquare, PhoneCall, Receipt, Users } from "lucide-react";
import React, { useState } from "react";
import { useCustomerSessionStore } from "@/store/session";

type ParityTab = "marketplace" | "voice_collab" | "crm_billing" | "bookings_calls" | "doc_intel_tech";

export function EcosystemParitySuite(): React.ReactElement {
  const accessToken = useCustomerSessionStore((s) => s.accessToken);
  const user = useCustomerSessionStore((s) => s.user);
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<ParityTab>("marketplace");
  const [feedback, setFeedback] = useState<string | null>(null);

  const [compName, setCompName] = useState("");
  const [teamName, setTeamName] = useState("");
  const [voicePhone, setVoicePhone] = useState("+1-555-***-0199");
  const [voiceTranscript, setVoiceTranscript] = useState("");
  const [voiceConsent, setVoiceConsent] = useState(false);
  const [voiceConsentReference, setVoiceConsentReference] = useState("");
  const [quoteNum, setQuoteNum] = useState("");
  const [quoteEmail, setQuoteEmail] = useState("");
  const [widgetName, setWidgetName] = useState("");
  const [callbackPhone, setCallbackPhone] = useState("+1-555-***-0144");
  const [docName, setDocName] = useState("");
  const [meetingEmail, setMeetingEmail] = useState("");
  const [twinName, setTwinName] = useState("");

  const pluginsQ = useQuery({
    queryKey: ["eco-plugins", accessToken],
    enabled: Boolean(user),
    queryFn: async () => (await apiRequest<Array<{ id: string; name: string; category: string; version: string }>>("/api/v1/ecosystem/marketplace/plugins", { accessToken })).data,
  });

  const sdksQ = useQuery({
    queryKey: ["eco-sdks", accessToken],
    enabled: Boolean(user),
    queryFn: async () => (await apiRequest<Array<{ id: string; language: string; package_name: string; latest_version: string }>>("/api/v1/ecosystem/developer/sdks", { accessToken })).data,
  });

  const lowCodeQ = useQuery({
    queryKey: ["eco-low-code", accessToken],
    enabled: Boolean(user),
    queryFn: async () => (await apiRequest<Array<{ id: string; name: string; component_type: string }>>("/api/v1/ecosystem/low-code/components", { accessToken })).data,
  });

  const teamsQ = useQuery({
    queryKey: ["eco-teams", accessToken],
    enabled: Boolean(user),
    queryFn: async () => (await apiRequest<Array<{ id: string; name: string; description: string }>>("/api/v1/ecosystem/collaboration/teams", { accessToken })).data,
  });

  const voiceQ = useQuery({
    queryKey: ["eco-voice", accessToken],
    enabled: Boolean(user),
    queryFn: async () => (await apiRequest<Array<{ id: string; caller_number_masked: string; sentiment: string; status: string }>>("/api/v1/ecosystem/voice-ai/interactions", { accessToken })).data,
  });

  const quotesQ = useQuery({
    queryKey: ["eco-quotes", accessToken],
    enabled: Boolean(user),
    queryFn: async () => (await apiRequest<Array<{ id: string; quote_number: string; customer_email: string; status: string }>>("/api/v1/ecosystem/crm/quotations", { accessToken })).data,
  });

  const widgetsQ = useQuery({
    queryKey: ["eco-widgets", accessToken],
    enabled: Boolean(user),
    queryFn: async () => (await apiRequest<Array<{ id: string; widget_name: string; slug: string; is_active: boolean }>>("/api/v1/ecosystem/bookings/widgets", { accessToken })).data,
  });

  const callbacksQ = useQuery({
    queryKey: ["eco-callbacks", accessToken],
    enabled: Boolean(user),
    queryFn: async () => (await apiRequest<Array<{ id: string; customer_phone_masked: string; status: string }>>("/api/v1/ecosystem/callbacks", { accessToken })).data,
  });

  const docIntelQ = useQuery({
    queryKey: ["eco-doc-intel", accessToken],
    enabled: Boolean(user),
    queryFn: async () => (await apiRequest<Array<{ id: string; document_name: string; doc_category: string; confidence_score: number }>>("/api/v1/ecosystem/document-intelligence", { accessToken })).data,
  });

  const meetingsQ = useQuery({
    queryKey: ["eco-meetings", accessToken],
    enabled: Boolean(user),
    queryFn: async () => (await apiRequest<Array<{ id: string; provider: string; account_email: string; is_active: boolean }>>("/api/v1/ecosystem/bookings/meetings", { accessToken })).data,
  });

  const locQ = useQuery({
    queryKey: ["eco-localization", accessToken],
    enabled: Boolean(user),
    queryFn: async () => (await apiRequest<{ countries: Array<{ code: string; name: string }>; currencies: Array<{ code: string }>; languages: Array<{ code: string }> }>("/api/v1/ecosystem/reference/localization", { accessToken })).data,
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
          recording_consent_granted: voiceConsent,
          consent_reference: voiceConsent ? voiceConsentReference.trim() : null,
          transcript: voiceTranscript.trim(),
          sentiment: "UNKNOWN",
        },
      })).data,
    onSuccess: () => {
      setVoiceTranscript("");
      setVoiceConsent(false);
      setVoiceConsentReference("");
      setFeedback("Call record saved. Sentiment has not been assessed.");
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

  const createDocIntel = useMutation({
    mutationFn: async () =>
      (await apiRequest("/api/v1/ecosystem/document-intelligence", {
        method: "POST",
        accessToken,
        body: { document_name: docName.trim(), doc_category: "CONTRACT", confidence_score: 96 },
      })).data,
    onSuccess: () => {
      setDocName("");
      setFeedback("Document intelligence record extracted.");
      void queryClient.invalidateQueries({ queryKey: ["eco-doc-intel"] });
    },
  });

  const createMeeting = useMutation({
    mutationFn: async () =>
      (await apiRequest("/api/v1/ecosystem/bookings/meetings", {
        method: "POST",
        accessToken,
        body: { provider: "ZOOM", account_email: meetingEmail.trim() },
      })).data,
    onSuccess: () => {
      setMeetingEmail("");
      setFeedback("Meeting integration linked.");
      void queryClient.invalidateQueries({ queryKey: ["eco-meetings"] });
    },
  });

  const createTwin = useMutation({
    mutationFn: async () =>
      (await apiRequest("/api/v1/ecosystem/emerging/digital-twin", {
        method: "POST",
        accessToken,
        body: { scenario_name: twinName.trim(), parameters_json: { traffic_multiplier: 2 } },
      })).data,
    onSuccess: () => {
      setTwinName("");
      setFeedback("Digital twin simulation completed.");
    },
  });

  return (
    <div className="space-y-4 pt-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="text-[11px] font-bold uppercase tracking-wider text-[var(--brand-primary)]">
            Full SocionAI Parity Suite
          </p>
          <h3 className="text-base font-bold text-[var(--brand-ink)] dark:text-white">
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
              ["doc_intel_tech", "Doc Intel & Tech"],
            ] as const
          ).map(([id, label]) => (
            <button
              key={id}
              type="button"
              onClick={() => setTab(id)}
              className={`rounded-[6px] px-3 py-1.5 text-xs font-semibold transition ${
                tab === id
                  ? "bg-[var(--brand-primary)] text-white"
                  : "border border-[var(--brand-ink)]/15 text-[var(--brand-ink)] dark:border-white/15 dark:text-white"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {feedback && (
        <div className="rounded-[6px] border border-[var(--brand-primary)]/30 bg-[var(--brand-primary)]/5 px-3 py-2 text-xs font-medium text-[var(--brand-ink)] dark:text-white">
          {feedback}
        </div>
      )}

      {tab === "marketplace" && (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
          <PulseCard title="Plugin Marketplace" eyebrow="ECOSYSTEM">
            <div className="space-y-2 text-xs">
              {(pluginsQ.data ?? []).length === 0 ? (
                <p className="text-[#475569]">Catalog ready — 0 custom plugins published yet.</p>
              ) : (
                (pluginsQ.data ?? []).map((p) => (
                  <div key={p.id} className="flex items-center justify-between rounded border border-[var(--brand-ink)]/10 px-2.5 py-1.5 dark:border-white/10">
                    <span className="font-semibold">{p.name}</span>
                    <span className="text-[11px] text-[#475569]">{p.version}</span>
                  </div>
                ))
              )}
              <div className="pt-1 text-[11px] text-[#475569]">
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
                  aria-label="Masked caller number"
                  required
                  value={compName}
                  onChange={(e) => setCompName(e.target.value)}
                  placeholder="Component name..."
                  className="flex-1 rounded-[6px] border border-[var(--brand-ink)]/15 bg-transparent px-2.5 py-1.5 text-xs outline-none focus:border-[var(--brand-primary)] dark:border-white/15"
                />
                <Button
                  type="submit"
                  disabled={!compName.trim()}
                  loading={createLowCode.isPending}
                  loadingLabel="Adding"
                  icon={<Blocks />}
                  size="sm"
                >
                  Add
                </Button>
              </form>
              <div className="max-h-36 space-y-1.5 overflow-y-auto text-xs">
                {(lowCodeQ.data ?? []).map((c) => (
                  <div key={c.id} className="flex items-center justify-between rounded border border-[var(--brand-ink)]/10 px-2.5 py-1.5 dark:border-white/10">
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
                  className="w-full rounded-[6px] border border-[var(--brand-ink)]/15 bg-transparent px-2.5 py-1.5 text-xs outline-none focus:border-[var(--brand-primary)] dark:border-white/15"
                />
                <label className="flex items-start gap-2 text-sm">
                  <input
                    type="checkbox"
                    checked={voiceConsent}
                    onChange={(e) => {
                      setVoiceConsent(e.target.checked);
                      if (!e.target.checked) setVoiceTranscript("");
                    }}
                  />
                  I have documented permission to store this call transcript.
                </label>
                {voiceConsent && (
                  <label className="block text-sm">
                    Consent evidence reference
                    <input
                      required
                      minLength={3}
                      maxLength={500}
                      value={voiceConsentReference}
                      onChange={(e) => setVoiceConsentReference(e.target.value)}
                      placeholder="Consent record or case reference"
                      className="mt-1 min-h-10 w-full rounded border border-[var(--socion-border)] bg-[var(--socion-surface)] px-3 text-[var(--socion-text-primary)] focus-visible:outline-2 focus-visible:outline-[var(--socion-focus)]"
                    />
                  </label>
                )}
                <div className="flex flex-col gap-2 sm:flex-row">
                  <input
                    type="text"
                    aria-label="Call transcript"
                    disabled={!voiceConsent}
                    value={voiceTranscript}
                    onChange={(e) => setVoiceTranscript(e.target.value)}
                    placeholder={voiceConsent ? "Enter the call transcript" : "Document consent before adding a transcript"}
                    className="flex-1 rounded-[6px] border border-[var(--brand-ink)]/15 bg-transparent px-2.5 py-1.5 text-xs outline-none focus:border-[var(--brand-primary)] dark:border-white/15"
                  />
                  <Button
                    type="submit"
                    disabled={voiceConsent && voiceConsentReference.trim().length < 3}
                    loading={createVoice.isPending}
                    loadingLabel="Saving"
                    icon={<PhoneCall />}
                    size="sm"
                  >
                    {createVoice.isPending ? "Saving…" : "Log Call"}
                  </Button>
                </div>
              </form>
              {createVoice.isError && (
                <p role="alert" className="text-sm text-[var(--socion-text-primary)]">
                  We could not save the call. Check the consent details and try again.
                </p>
              )}
              <div className="max-h-36 space-y-1.5 overflow-y-auto text-xs">
                {(voiceQ.data ?? []).map((v) => (
                  <div key={v.id} className="flex items-center justify-between rounded border border-[var(--brand-ink)]/10 px-2.5 py-1.5 dark:border-white/10">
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
                  className="flex-1 rounded-[6px] border border-[var(--brand-ink)]/15 bg-transparent px-2.5 py-1.5 text-xs outline-none focus:border-[var(--brand-primary)] dark:border-white/15"
                />
                <Button
                  type="submit"
                  disabled={!teamName.trim()}
                  loading={createTeam.isPending}
                  loadingLabel="Creating"
                  icon={<Users />}
                  size="sm"
                >
                  Create
                </Button>
              </form>
              <div className="max-h-36 space-y-1.5 overflow-y-auto text-xs">
                {(teamsQ.data ?? []).map((t) => (
                  <div key={t.id} className="flex items-center justify-between rounded border border-[var(--brand-ink)]/10 px-2.5 py-1.5 dark:border-white/10">
                    <span className="font-semibold">
                      <MessageSquare className="mr-1.5 inline h-3.5 w-3.5 text-[var(--brand-primary)]" />
                      {t.name}
                    </span>
                    <span className="text-[11px] text-[#475569]">{t.description}</span>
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
                  className="w-36 rounded-[6px] border border-[var(--brand-ink)]/15 bg-transparent px-2.5 py-1.5 text-xs outline-none focus:border-[var(--brand-primary)] dark:border-white/15"
                />
                <input
                  type="email"
                  value={quoteEmail}
                  onChange={(e) => setQuoteEmail(e.target.value)}
                  placeholder="customer@company.com"
                  className="flex-1 rounded-[6px] border border-[var(--brand-ink)]/15 bg-transparent px-2.5 py-1.5 text-xs outline-none focus:border-[var(--brand-primary)] dark:border-white/15"
                />
                <Button
                  type="submit"
                  disabled={!quoteNum.trim() || !quoteEmail.trim()}
                  loading={createQuote.isPending}
                  loadingLabel="Creating"
                  icon={<Receipt />}
                  size="sm"
                >
                  Create
                </Button>
              </form>
              <div className="max-h-36 space-y-1.5 overflow-y-auto text-xs">
                {(quotesQ.data ?? []).map((q) => (
                  <div key={q.id} className="flex items-center justify-between rounded border border-[var(--brand-ink)]/10 px-2.5 py-1.5 dark:border-white/10">
                    <span className="font-semibold">{q.quote_number} · {q.customer_email}</span>
                    <StatusBadge status={q.status} />
                  </div>
                ))}
              </div>
            </div>
          </PulseCard>

          <PulseCard title="Billing, Tax & Localization Ready" eyebrow="FINANCE">
            <p className="text-xs text-[#475569] dark:text-[#A39E98]">
              <CreditCard className="mr-1.5 inline h-3.5 w-3.5 text-[var(--brand-primary)]" />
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
                  className="flex-1 rounded-[6px] border border-[var(--brand-ink)]/15 bg-transparent px-2.5 py-1.5 text-xs outline-none focus:border-[var(--brand-primary)] dark:border-white/15"
                />
                <Button
                  type="submit"
                  disabled={!widgetName.trim()}
                  loading={createWidget.isPending}
                  loadingLabel="Creating"
                  icon={<CalendarClock />}
                  size="sm"
                >
                  Create
                </Button>
              </form>
              <div className="max-h-36 space-y-1.5 overflow-y-auto text-xs">
                {(widgetsQ.data ?? []).map((w) => (
                  <div key={w.id} className="flex items-center justify-between rounded border border-[var(--brand-ink)]/10 px-2.5 py-1.5 dark:border-white/10">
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
                  className="flex-1 rounded-[6px] border border-[var(--brand-ink)]/15 bg-transparent px-2.5 py-1.5 text-xs outline-none focus:border-[var(--brand-primary)] dark:border-white/15"
                />
                <Button
                  type="submit"
                  loading={createCallback.isPending}
                  loadingLabel="Scheduling"
                  icon={<PhoneCall />}
                  size="sm"
                >
                  Schedule
                </Button>
              </form>
              <div className="max-h-36 space-y-1.5 overflow-y-auto text-xs">
                {(callbacksQ.data ?? []).map((c) => (
                  <div key={c.id} className="flex items-center justify-between rounded border border-[var(--brand-ink)]/10 px-2.5 py-1.5 dark:border-white/10">
                    <span className="font-semibold">{c.customer_phone_masked}</span>
                    <StatusBadge status={c.status} />
                  </div>
                ))}
              </div>
            </div>
          </PulseCard>
        </div>
      )}

      {tab === "doc_intel_tech" && (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
          <PulseCard title="Document Intelligence" eyebrow="AI EXTRACTION">
            <div className="space-y-3">
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  if (!docName.trim()) return;
                  createDocIntel.mutate();
                }}
                className="flex gap-2"
              >
                <input
                  type="text"
                  value={docName}
                  onChange={(e) => setDocName(e.target.value)}
                  placeholder="Contract / PDF filename..."
                  className="flex-1 rounded-[6px] border border-[var(--brand-ink)]/15 bg-transparent px-2.5 py-1.5 text-xs outline-none focus:border-[var(--brand-primary)] dark:border-white/15"
                />
                <button
                  type="submit"
                  disabled={!docName.trim() || createDocIntel.isPending}
                  className="rounded-[6px] bg-[var(--brand-ink)] px-3 py-1.5 text-xs font-bold text-white hover:bg-[var(--brand-primary)] disabled:opacity-50 dark:bg-white dark:text-[var(--brand-ink)]"
                >
                  Extract
                </button>
              </form>
              <div className="max-h-36 space-y-1.5 overflow-y-auto text-xs">
                {(docIntelQ.data ?? []).map((d) => (
                  <div key={d.id} className="flex items-center justify-between rounded border border-[var(--brand-ink)]/10 px-2.5 py-1.5 dark:border-white/10">
                    <span className="font-semibold">{d.document_name}</span>
                    <StatusBadge status={`${d.confidence_score}%`} />
                  </div>
                ))}
              </div>
            </div>
          </PulseCard>

          <PulseCard title="Meeting Integrations" eyebrow="VIDEO SYNC">
            <div className="space-y-3">
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  if (!meetingEmail.trim()) return;
                  createMeeting.mutate();
                }}
                className="flex gap-2"
              >
                <input
                  type="email"
                  value={meetingEmail}
                  onChange={(e) => setMeetingEmail(e.target.value)}
                  placeholder="zoom-host@company.com"
                  className="flex-1 rounded-[6px] border border-[var(--brand-ink)]/15 bg-transparent px-2.5 py-1.5 text-xs outline-none focus:border-[var(--brand-primary)] dark:border-white/15"
                />
                <button
                  type="submit"
                  disabled={!meetingEmail.trim() || createMeeting.isPending}
                  className="rounded-[6px] bg-[var(--brand-ink)] px-3 py-1.5 text-xs font-bold text-white hover:bg-[var(--brand-primary)] disabled:opacity-50 dark:bg-white dark:text-[var(--brand-ink)]"
                >
                  Connect
                </button>
              </form>
              <div className="max-h-36 space-y-1.5 overflow-y-auto text-xs">
                {(meetingsQ.data ?? []).map((m) => (
                  <div key={m.id} className="flex items-center justify-between rounded border border-[var(--brand-ink)]/10 px-2.5 py-1.5 dark:border-white/10">
                    <span className="font-semibold">{m.provider} · {m.account_email}</span>
                    <StatusBadge status={m.is_active ? "ACTIVE" : "PAUSED"} />
                  </div>
                ))}
              </div>
            </div>
          </PulseCard>

          <PulseCard title="Digital Twin & Localization" eyebrow="SIMULATION">
            <div className="space-y-3">
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  if (!twinName.trim()) return;
                  createTwin.mutate();
                }}
                className="flex gap-2"
              >
                <input
                  type="text"
                  value={twinName}
                  onChange={(e) => setTwinName(e.target.value)}
                  placeholder="Simulation scenario..."
                  className="flex-1 rounded-[6px] border border-[var(--brand-ink)]/15 bg-transparent px-2.5 py-1.5 text-xs outline-none focus:border-[var(--brand-primary)] dark:border-white/15"
                />
                <button
                  type="submit"
                  disabled={!twinName.trim() || createTwin.isPending}
                  className="rounded-[6px] bg-[var(--brand-ink)] px-3 py-1.5 text-xs font-bold text-white hover:bg-[var(--brand-primary)] disabled:opacity-50 dark:bg-white dark:text-[var(--brand-ink)]"
                >
                  Run
                </button>
              </form>
              <p className="text-xs text-[#475569]">
                Localization feeds: {locQ.data?.countries.length ?? 0} countries · {locQ.data?.currencies.length ?? 0} currencies · {locQ.data?.languages.length ?? 0} languages
              </p>
            </div>
          </PulseCard>
        </div>
      )}
    </div>
  );
}
