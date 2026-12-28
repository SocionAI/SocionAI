"use client";

import {
  ApiClientError,
  FormErrorBanner,
  PulseCard,
  StatusBadge,
  apiRequest,
} from "@socion/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
import { useCustomerSessionStore } from "@/store/session";

interface SupportTicket {
  id: string;
  subject: string;
  category: string;
  priority: string;
  status: string;
}

interface KbArticle {
  id: string;
  title: string;
  slug: string;
  category: string;
  is_published: boolean;
}

interface DirectoryListing {
  id: string;
  directory_key: string;
  business_name: string;
  sync_status: string;
}

interface StaffAvailability {
  id: string;
  staff_name: string;
  day_of_week: number;
  start_time_hhmm: string;
  end_time_hhmm: string;
}

interface IvrQueue {
  id: string;
  queue_name: string;
  require_recording_consent: boolean;
  voice_ai_enabled: boolean;
}

export function EngagementOpsPanel(): React.ReactElement {
  const { accessToken, activeOrgId, user } = useCustomerSessionStore();
  const queryClient = useQueryClient();

  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  // Support ticket form
  const [subject, setSubject] = useState("");
  const [category, setCategory] = useState("GENERAL");
  const [priority, setPriority] = useState("NORMAL");

  // KB article form
  const [kbTitle, setKbTitle] = useState("");
  const [kbSlug, setKbSlug] = useState("");
  const [kbContent, setKbContent] = useState("");

  // Directory listing form
  const [dirKey, setDirKey] = useState("apple_maps");
  const [dirName, setDirName] = useState("");
  const [dirPhone, setDirPhone] = useState("");

  // Staff availability form
  const [staffName, setStaffName] = useState("");
  const [dayOfWeek, setDayOfWeek] = useState(1);
  const [startTime, setStartTime] = useState("09:00");
  const [endTime, setEndTime] = useState("17:00");

  // IVR queue form
  const [queueName, setQueueName] = useState("");
  const greeting = "This call may be recorded. How can we help?";
  const [consentRequired, setConsentRequired] = useState(true);
  const [voiceAi, setVoiceAi] = useState(false);

  const enabled = Boolean(user && activeOrgId);

  const ticketsQuery = useQuery({
    queryKey: ["eng-tickets", activeOrgId],
    enabled,
    queryFn: async () =>
      (await apiRequest<SupportTicket[]>("/api/v1/engagement/tickets", { accessToken, organizationId: activeOrgId })).data,
  });

  const kbQuery = useQuery({
    queryKey: ["eng-kb", activeOrgId],
    enabled,
    queryFn: async () =>
      (await apiRequest<KbArticle[]>("/api/v1/engagement/kb", { accessToken, organizationId: activeOrgId })).data,
  });

  const dirQuery = useQuery({
    queryKey: ["eng-dir", activeOrgId],
    enabled,
    queryFn: async () =>
      (await apiRequest<DirectoryListing[]>("/api/v1/engagement/directories", { accessToken, organizationId: activeOrgId })).data,
  });

  const availQuery = useQuery({
    queryKey: ["eng-avail", activeOrgId],
    enabled,
    queryFn: async () =>
      (await apiRequest<StaffAvailability[]>("/api/v1/engagement/availability", { accessToken, organizationId: activeOrgId })).data,
  });

  const ivrQuery = useQuery({
    queryKey: ["eng-ivr", activeOrgId],
    enabled,
    queryFn: async () =>
      (await apiRequest<IvrQueue[]>("/api/v1/engagement/ivr-queues", { accessToken, organizationId: activeOrgId })).data,
  });

  const runMutation = async (fn: () => Promise<void>, successText: string, key: string): Promise<void> => {
    setErrorMsg(null);
    setFeedback(null);
    try {
      await fn();
      setFeedback(successText);
      await queryClient.invalidateQueries({ queryKey: [key] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Operation failed.");
    }
  };

  return (
    <div className="space-y-4">
      <FormErrorBanner message={errorMsg} />
      {feedback && (
        <div className="rounded border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-700 dark:text-emerald-300">
          {feedback}
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        <PulseCard title="Support Tickets" eyebrow="Customer Help Desk">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void runMutation(
                async () => {
                  await apiRequest("/api/v1/engagement/tickets", {
                    method: "POST",
                    accessToken,
                    organizationId: activeOrgId,
                    body: { subject, category, priority },
                  });
                  setSubject("");
                },
                "Support ticket created.",
                "eng-tickets",
              );
            }}
            className="space-y-2 text-xs"
          >
            <input
              type="text"
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
              placeholder="Ticket subject"
              required
              minLength={3}
              className="w-full rounded border bg-transparent px-2.5 py-1.5"
            />
            <div className="flex gap-2">
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="rounded border bg-transparent px-2 py-1.5"
              >
                <option value="GENERAL">General</option>
                <option value="INTEGRATIONS">Integrations</option>
                <option value="BILLING">Billing</option>
              </select>
              <select
                value={priority}
                onChange={(e) => setPriority(e.target.value)}
                className="rounded border bg-transparent px-2 py-1.5"
              >
                <option value="NORMAL">Normal</option>
                <option value="HIGH">High</option>
              </select>
              <button type="submit" className="rounded bg-[var(--brand-primary)] px-3 py-1.5 font-bold text-white">
                Create Ticket
              </button>
            </div>
          </form>
          <div className="mt-3 space-y-1.5 text-xs">
            {(ticketsQuery.data ?? []).map((t) => (
              <div key={t.id} className="flex items-center justify-between rounded border px-2.5 py-1.5">
                <span className="truncate font-semibold">{t.subject}</span>
                <StatusBadge status={t.status} />
              </div>
            ))}
          </div>
        </PulseCard>

        <PulseCard title="Knowledge Base" eyebrow="Self-Service Articles">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void runMutation(
                async () => {
                  await apiRequest("/api/v1/engagement/kb", {
                    method: "POST",
                    accessToken,
                    organizationId: activeOrgId,
                    body: { title: kbTitle, slug: kbSlug, content: kbContent },
                  });
                  setKbTitle("");
                  setKbSlug("");
                  setKbContent("");
                },
                "Knowledge base article published.",
                "eng-kb",
              );
            }}
            className="space-y-2 text-xs"
          >
            <div className="grid gap-2 sm:grid-cols-2">
              <input
                type="text"
                value={kbTitle}
                onChange={(e) => setKbTitle(e.target.value)}
                placeholder="Article title"
                required
                className="rounded border bg-transparent px-2.5 py-1.5"
              />
              <input
                type="text"
                value={kbSlug}
                onChange={(e) => setKbSlug(e.target.value)}
                placeholder="url-slug"
                required
                className="rounded border bg-transparent px-2.5 py-1.5"
              />
            </div>
            <textarea
              value={kbContent}
              onChange={(e) => setKbContent(e.target.value)}
              placeholder="Article content (min 10 chars)"
              required
              minLength={10}
              rows={2}
              className="w-full rounded border bg-transparent px-2.5 py-1.5"
            />
            <button type="submit" className="rounded bg-[var(--brand-primary)] px-3 py-1.5 font-bold text-white">
              Publish Article
            </button>
          </form>
          <div className="mt-3 space-y-1.5 text-xs">
            {(kbQuery.data ?? []).map((a) => (
              <div key={a.id} className="flex items-center justify-between rounded border px-2.5 py-1.5">
                <span className="truncate font-semibold">{a.title}</span>
                <StatusBadge status={a.is_published ? "PUBLISHED" : "DRAFT"} />
              </div>
            ))}
          </div>
        </PulseCard>

        <PulseCard title="Directory NAP Listings" eyebrow="Multi-Directory Sync">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void runMutation(
                async () => {
                  await apiRequest("/api/v1/engagement/directories", {
                    method: "PUT",
                    accessToken,
                    organizationId: activeOrgId,
                    body: { directory_key: dirKey, business_name: dirName, phone: dirPhone || null },
                  });
                  setDirName("");
                  setDirPhone("");
                },
                "Directory listing queued for sync.",
                "eng-dir",
              );
            }}
            className="space-y-2 text-xs"
          >
            <div className="grid gap-2 sm:grid-cols-3">
              <select
                value={dirKey}
                onChange={(e) => setDirKey(e.target.value)}
                className="rounded border bg-transparent px-2 py-1.5"
              >
                <option value="apple_maps">Apple Maps</option>
                <option value="bing_places">Bing Places</option>
                <option value="yelp">Yelp</option>
              </select>
              <input
                type="text"
                value={dirName}
                onChange={(e) => setDirName(e.target.value)}
                placeholder="Business name"
                required
                className="rounded border bg-transparent px-2.5 py-1.5"
              />
              <input
                type="text"
                value={dirPhone}
                onChange={(e) => setDirPhone(e.target.value)}
                placeholder="Phone"
                className="rounded border bg-transparent px-2.5 py-1.5"
              />
            </div>
            <button type="submit" className="rounded bg-[var(--brand-primary)] px-3 py-1.5 font-bold text-white">
              Sync Listing
            </button>
          </form>
          <div className="mt-3 space-y-1.5 text-xs">
            {(dirQuery.data ?? []).map((d) => (
              <div key={d.id} className="flex items-center justify-between rounded border px-2.5 py-1.5">
                <span className="font-semibold">
                  {d.directory_key}: {d.business_name}
                </span>
                <StatusBadge status={d.sync_status} />
              </div>
            ))}
          </div>
        </PulseCard>

        <PulseCard title="Staff Availability & Consent-Gated IVR" eyebrow="Bookings & Call Queues">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void runMutation(
                async () => {
                  await apiRequest("/api/v1/engagement/availability", {
                    method: "POST",
                    accessToken,
                    organizationId: activeOrgId,
                    body: {
                      staff_name: staffName,
                      day_of_week: dayOfWeek,
                      start_time_hhmm: startTime,
                      end_time_hhmm: endTime,
                    },
                  });
                  setStaffName("");
                },
                "Availability rule added.",
                "eng-avail",
              );
            }}
            className="space-y-2 text-xs"
          >
            <div className="grid gap-2 sm:grid-cols-4">
              <input
                type="text"
                value={staffName}
                onChange={(e) => setStaffName(e.target.value)}
                placeholder="Staff name"
                required
                className="rounded border bg-transparent px-2 py-1.5"
              />
              <input
                type="number"
                min={0}
                max={6}
                value={dayOfWeek}
                onChange={(e) => setDayOfWeek(Number(e.target.value))}
                className="rounded border bg-transparent px-2 py-1.5"
              />
              <input
                type="text"
                value={startTime}
                onChange={(e) => setStartTime(e.target.value)}
                className="rounded border bg-transparent px-2 py-1.5"
              />
              <input
                type="text"
                value={endTime}
                onChange={(e) => setEndTime(e.target.value)}
                className="rounded border bg-transparent px-2 py-1.5"
              />
            </div>
            <button type="submit" className="rounded bg-[var(--brand-primary)] px-3 py-1.5 font-bold text-white">
              Add Availability
            </button>
          </form>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              void runMutation(
                async () => {
                  await apiRequest("/api/v1/engagement/ivr-queues", {
                    method: "POST",
                    accessToken,
                    organizationId: activeOrgId,
                    body: {
                      queue_name: queueName,
                      greeting_prompt: greeting,
                      require_recording_consent: consentRequired,
                      voice_ai_enabled: voiceAi,
                    },
                  });
                  setQueueName("");
                },
                "IVR queue configured.",
                "eng-ivr",
              );
            }}
            className="mt-3 space-y-2 border-t pt-3 text-xs"
          >
            <input
              type="text"
              value={queueName}
              onChange={(e) => setQueueName(e.target.value)}
              placeholder="IVR Queue name"
              required
              className="w-full rounded border bg-transparent px-2 py-1.5"
            />
            <div className="flex flex-wrap items-center gap-3">
              <label className="flex items-center gap-1">
                <input
                  type="checkbox"
                  checked={consentRequired}
                  onChange={(e) => setConsentRequired(e.target.checked)}
                />
                Recording Consent
              </label>
              <label className="flex items-center gap-1">
                <input
                  type="checkbox"
                  checked={voiceAi}
                  onChange={(e) => setVoiceAi(e.target.checked)}
                />
                Voice AI
              </label>
              <button type="submit" className="rounded border px-3 py-1 font-bold">
                Save IVR Queue
              </button>
            </div>
          </form>

          <div className="mt-2 space-y-1 text-xs">
            {(availQuery.data ?? []).map((a) => (
              <p key={a.id} className="opacity-80">
                • {a.staff_name}: Day {a.day_of_week} ({a.start_time_hhmm}–{a.end_time_hhmm})
              </p>
            ))}
            {(ivrQuery.data ?? []).map((q) => (
              <p key={q.id} className="opacity-80">
                • IVR {q.queue_name} {q.voice_ai_enabled ? "(Voice AI)" : ""}
              </p>
            ))}
          </div>
        </PulseCard>
      </div>
    </div>
  );
}
