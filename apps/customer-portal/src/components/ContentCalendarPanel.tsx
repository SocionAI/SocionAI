"use client";

import type {
  Business,
  BusinessLocation,
  PublishingCalendarItemDTO,
  PublishingCalendarResponseDTO,
  PublishingDestinationDTO,
  UnifiedCalendarItem,
} from "@socion/ts-types";
import { PulseCard, StatusBadge, apiRequest } from "@socion/ui";
import { useQuery } from "@tanstack/react-query";
import React, { useMemo, useState } from "react";
import { PublishingComposerModal } from "@/components/publishing/PublishingComposerModal";
import { PublishingEventDrawer } from "@/components/publishing/PublishingEventDrawer";
import { PublishingHistoryView } from "@/components/publishing/PublishingHistoryView";
import { PublishingNotificationsBar } from "@/components/publishing/PublishingNotificationsBar";
import { PublishingQueueView } from "@/components/publishing/PublishingQueueView";
import { useCustomerSessionStore } from "@/store/session";

interface Props {
  onSelectProvider?: (providerKey: string) => void;
}

type MainSectionTab = "calendar" | "queue" | "history";
type CalendarViewMode = "month" | "week" | "day" | "agenda";

const STATUSES = [
  "",
  "DRAFT",
  "SCHEDULED",
  "QUEUED",
  "PROCESSING",
  "UPLOADING",
  "PUBLISHING",
  "PUBLISHED",
  "PARTIALLY_PUBLISHED",
  "FAILED",
  "PAUSED",
  "CANCELLED",
  "REQUIRES_ATTENTION",
] as const;

const CONTENT_TYPES = [
  "",
  "SOCIAL_POST",
  "EVENT_POST",
  "OFFER_POST",
  "ARTICLE",
  "VIDEO",
  "SHORT_VIDEO",
  "PIN",
  "THREAD",
  "WHATSAPP_TEMPLATE",
] as const;

const TIMEZONE_OPTIONS = [
  "Asia/Kolkata",
  "UTC",
  "America/New_York",
  "America/Los_Angeles",
  "Europe/London",
  "Asia/Dubai",
  "Australia/Sydney",
] as const;

function todayIsoDate(): string {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  const d = String(now.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

function parseIsoParts(isoDate: string): [number, number, number] {
  const parts = isoDate.split("-").map(Number);
  return [parts[0] || 2026, parts[1] || 1, parts[2] || 1];
}

function addDaysIso(isoDate: string, days: number): string {
  const [y, m, d] = parseIsoParts(isoDate);
  const dt = new Date(Date.UTC(y, m - 1, d));
  dt.setUTCDate(dt.getUTCDate() + days);
  return dt.toISOString().slice(0, 10);
}

function buildMonthGridDays(anchorIso: string): string[] {
  const [y, m] = parseIsoParts(anchorIso);
  const firstDay = new Date(Date.UTC(y, m - 1, 1));
  const startWeekday = (firstDay.getUTCDay() + 6) % 7; // Monday = 0
  const gridStart = new Date(firstDay);
  gridStart.setUTCDate(1 - startWeekday);
  const cells: string[] = [];
  for (let i = 0; i < 42; i++) {
    const d = new Date(gridStart);
    d.setUTCDate(gridStart.getUTCDate() + i);
    cells.push(d.toISOString().slice(0, 10));
  }
  return cells;
}

function buildWeekDays(anchorIso: string): string[] {
  const [y, m, d] = parseIsoParts(anchorIso);
  const ref = new Date(Date.UTC(y, m - 1, d));
  const mondayOffset = (ref.getUTCDay() + 6) % 7;
  const mon = new Date(ref);
  mon.setUTCDate(ref.getUTCDate() - mondayOffset);
  const out: string[] = [];
  for (let i = 0; i < 7; i++) {
    const dt = new Date(mon);
    dt.setUTCDate(mon.getUTCDate() + i);
    out.push(dt.toISOString().slice(0, 10));
  }
  return out;
}

function localDateKey(isoStr: string | null | undefined, tz: string): string {
  if (!isoStr) return "";
  try {
    const dt = new Date(isoStr);
    if (Number.isNaN(dt.getTime())) return "";
    const parts = new Intl.DateTimeFormat("en-CA", {
      timeZone: tz,
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
    }).formatToParts(dt);
    const get = (t: string) => parts.find((p) => p.type === t)?.value ?? "01";
    return `${get("year")}-${get("month")}-${get("day")}`;
  } catch {
    return isoStr.slice(0, 10);
  }
}

function normalizeLegacyItem(raw: UnifiedCalendarItem, tz: string): PublishingCalendarItemDTO {
  return {
    id: String(raw.id),
    source_origin: "CHANNEL_MODULE",
    provider: String(raw.provider_key || raw.platform || "unknown").toLowerCase(),
    entity_type: String(raw.post_type || "POST"),
    business_id: raw.business_id ?? null,
    location_id: raw.location_id ?? null,
    title: raw.title,
    text_preview: raw.summary ?? raw.title ?? "",
    status: String(raw.status || "PUBLISHED").toUpperCase(),
    destination_label: raw.target_label || raw.platform,
    content_type: raw.post_type,
    timezone: tz,
    scheduled_at: raw.scheduled_at ?? null,
    scheduled_local_iso: raw.scheduled_at ?? raw.created_at,
    published_at: raw.published_at ?? null,
    external_id: raw.external_id ?? null,
    permalink: raw.permalink ?? null,
    attempt_count: 0,
    max_attempts: 3,
    created_at: raw.created_at,
  };
}

export function ContentCalendarPanel({ onSelectProvider }: Props) {
  const { user, accessToken, activeOrgId, organizations = [] } = useCustomerSessionStore();
  const activeOrg = organizations.find((o) => o.organization_id === activeOrgId) ?? organizations[0];
  const isViewer = activeOrg?.role === "VIEWER";
  const [sectionTab, setSectionTab] = useState<MainSectionTab>("calendar");
  const [viewMode, setViewMode] = useState<CalendarViewMode>("month");
  const [anchorDate, setAnchorDate] = useState<string>(todayIsoDate);
  const [timezoneName, setTimezoneName] = useState<string>("Asia/Kolkata");

  const [businessFilter, setBusinessFilter] = useState("");
  const [locationFilter, setLocationFilter] = useState("");
  const [providerFilter, setProviderFilter] = useState("");
  const [accountFilter, setAccountFilter] = useState("");
  const [contentTypeFilter, setContentTypeFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [assignedUserFilter, setAssignedUserFilter] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [campaignFilter, setCampaignFilter] = useState("");
  const [searchText, setSearchText] = useState("");

  const [composerOpen, setComposerOpen] = useState(false);
  const [inspectedScheduleId, setInspectedScheduleId] = useState<string | null>(null);

  const authOpts = { accessToken, organizationId: activeOrgId };

  const businessesQuery = useQuery({
    queryKey: ["cal-businesses", activeOrgId],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () => {
      const res = await apiRequest<Business[]>("/api/v1/businesses", authOpts);
      if (!Array.isArray(res.data)) return [];
      return res.data.filter(
        (b): b is Business => Boolean(b && typeof b === "object" && "name" in b)
      );
    },
  });

  const locationsQuery = useQuery({
    queryKey: ["cal-locations", activeOrgId, businessFilter],
    enabled: Boolean(user && activeOrgId && businessFilter),
    queryFn: async () => {
      const res = await apiRequest<BusinessLocation[]>(
        `/api/v1/businesses/${businessFilter}/locations`,
        authOpts
      );
      if (!Array.isArray(res.data)) return [];
      return res.data.filter(
        (loc): loc is BusinessLocation =>
          Boolean(loc && typeof loc === "object" && "id" in loc && "name" in loc)
      );
    },
  });

  const destinationsQuery = useQuery({
    queryKey: ["cal-destinations", activeOrgId, businessFilter, providerFilter],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () => {
      const qs = new URLSearchParams();
      if (businessFilter) qs.set("business_id", businessFilter);
      if (providerFilter) qs.set("provider_key", providerFilter);
      const res = await apiRequest<PublishingDestinationDTO[]>(
        `/api/v1/publishing/destinations?${qs.toString()}`,
        authOpts
      );
      if (!Array.isArray(res.data)) return [];
      return res.data.filter(
        (d): d is PublishingDestinationDTO =>
          Boolean(d && typeof d === "object" && "external_account_ref_id" in d)
      );
    },
  });

  const membersQuery = useQuery({
    queryKey: ["cal-members", activeOrgId],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () => {
      try {
        const res = await apiRequest<Array<{ user_id: string; full_name?: string; email?: string }>>(
          `/api/v1/organizations/${activeOrgId}/members`,
          authOpts
        );
        if (!Array.isArray(res.data)) return [];
        return res.data.filter(
          (m): m is { user_id: string; full_name?: string; email?: string } =>
            Boolean(m && typeof m === "object" && typeof m.user_id === "string")
        );
      } catch {
        return [];
      }
    },
  });

  const calendarQuery = useQuery({
    queryKey: [
      "publishing-calendar",
      activeOrgId,
      viewMode,
      anchorDate,
      timezoneName,
      businessFilter,
      locationFilter,
      providerFilter,
      accountFilter,
      contentTypeFilter,
      statusFilter,
      assignedUserFilter,
      categoryFilter,
      campaignFilter,
      searchText,
    ],
    enabled: Boolean(user && activeOrgId),
    queryFn: async (): Promise<PublishingCalendarResponseDTO> => {
      const qs = new URLSearchParams({
        view_mode: viewMode,
        anchor_date: anchorDate,
        timezone: timezoneName,
      });
      if (businessFilter) qs.set("business_id", businessFilter);
      if (locationFilter) qs.set("location_id", locationFilter);
      if (providerFilter) qs.set("provider_key", providerFilter);
      if (accountFilter) qs.set("external_account_ref_id", accountFilter);
      if (contentTypeFilter) qs.set("content_type", contentTypeFilter);
      if (statusFilter) qs.set("status", statusFilter);
      if (assignedUserFilter) qs.set("assigned_user_id", assignedUserFilter);
      if (categoryFilter) qs.set("content_category", categoryFilter);
      if (campaignFilter) qs.set("campaign_label", campaignFilter);
      if (searchText.trim()) qs.set("search", searchText.trim());

      const res = await apiRequest<PublishingCalendarResponseDTO | UnifiedCalendarItem[]>(
        `/api/v1/publishing/calendar?${qs.toString()}`,
        authOpts
      );
      const raw = res.data;
      if (Array.isArray(raw)) {
        const normalized = raw.map((it) => normalizeLegacyItem(it, timezoneName));
        return {
          view_mode: viewMode,
          anchor_date: anchorDate,
          timezone: timezoneName,
          range_start_utc: new Date().toISOString(),
          range_end_utc: new Date().toISOString(),
          total: normalized.length,
          items: normalized,
          schedules: [],
        };
      }
      return raw;
    },
  });

  const items = calendarQuery.data?.items ?? [];

  const itemsByDay = useMemo(() => {
    const grouped: Record<string, PublishingCalendarItemDTO[]> = {};
    for (const item of items) {
      const refIso = item.scheduled_at || item.published_at || item.created_at;
      const key = localDateKey(refIso, timezoneName);
      if (!grouped[key]) grouped[key] = [];
      grouped[key].push(item);
    }
    return grouped;
  }, [items, timezoneName]);

  const monthCells = useMemo(() => buildMonthGridDays(anchorDate), [anchorDate]);
  const weekCells = useMemo(() => buildWeekDays(anchorDate), [anchorDate]);

  const shiftAnchor = (direction: -1 | 1) => {
    if (viewMode === "day") {
      setAnchorDate((prev) => addDaysIso(prev, direction));
    } else if (viewMode === "week") {
      setAnchorDate((prev) => addDaysIso(prev, direction * 7));
    } else {
      const [y, m] = parseIsoParts(anchorDate);
      const dt = new Date(Date.UTC(y, m - 1 + direction, 1));
      setAnchorDate(dt.toISOString().slice(0, 10));
    }
  };

  return (
    <div className="space-y-6" data-testid="unified-calendar-panel">
      {/* Header & Top Action Bar */}
      <PulseCard title="Omnichannel Content Calendar & Publishing Scheduler"
        hint={{
          what: "Displays and manages omnichannel content calendar & publishing scheduler controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes omnichannel content calendar & publishing scheduler governance and day-to-day workflow execution.",
        }}
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              data-testid="section-tab-calendar"
              onClick={() => setSectionTab("calendar")}
              className={`rounded-[6px] px-4 py-2 text-xs font-bold uppercase tracking-wider ${
                sectionTab === "calendar"
                  ? "bg-[var(--brand-primary)] text-white"
                  : "bg-[#F0FDFA] text-[var(--brand-ink)] hover:bg-[var(--brand-ink)] hover:text-white dark:bg-[#1E293B] dark:text-white"
              }`}
            >
              Calendar Views
            </button>
            <button
              type="button"
              data-testid="section-tab-queue"
              onClick={() => setSectionTab("queue")}
              className={`rounded-[6px] px-4 py-2 text-xs font-bold uppercase tracking-wider ${
                sectionTab === "queue"
                  ? "bg-[var(--brand-primary)] text-white"
                  : "bg-[#F0FDFA] text-[var(--brand-ink)] hover:bg-[var(--brand-ink)] hover:text-white dark:bg-[#1E293B] dark:text-white"
              }`}
            >
              Publishing Queue
            </button>
            <button
              type="button"
              data-testid="section-tab-history"
              onClick={() => setSectionTab("history")}
              className={`rounded-[6px] px-4 py-2 text-xs font-bold uppercase tracking-wider ${
                sectionTab === "history"
                  ? "bg-[var(--brand-primary)] text-white"
                  : "bg-[#F0FDFA] text-[var(--brand-ink)] hover:bg-[var(--brand-ink)] hover:text-white dark:bg-[#1E293B] dark:text-white"
              }`}
            >
              History & Failures
            </button>
          </div>

          <button
            type="button"
            data-testid="open-publishing-composer"
            disabled={isViewer}
            title={isViewer ? "Read-only Viewer role cannot compose or schedule posts." : undefined}
            onClick={() => {
              if (!isViewer) setComposerOpen(true);
            }}
            className="rounded-[6px] bg-[var(--brand-primary)] px-4 py-2 text-xs font-extrabold uppercase tracking-wider text-white hover:bg-[#134E4A] disabled:cursor-not-allowed disabled:opacity-50"
          >
            + Compose / Schedule Post
          </button>
        </div>

        {/* Multi-Axis Filters */}
        <div className="mt-4 grid gap-2.5 sm:grid-cols-3 lg:grid-cols-6">
          <select
            aria-label="Filter by Business"
            data-testid="cal-filter-business"
            value={businessFilter}
            onChange={(e) => {
              setBusinessFilter(e.target.value);
              setLocationFilter("");
              setAccountFilter("");
            }}
            className="rounded border border-[#CBD5E1] bg-white px-2.5 py-1.5 text-xs dark:border-[#334155] dark:bg-[#111827]"
          >
            <option value="">All Businesses</option>
            {(businessesQuery.data ?? []).map((b) => (
              <option key={b.id} value={b.id}>
                {b.name}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter by Branch Location"
            value={locationFilter}
            onChange={(e) => setLocationFilter(e.target.value)}
            className="rounded border border-[#CBD5E1] bg-white px-2.5 py-1.5 text-xs dark:border-[#334155] dark:bg-[#111827]"
          >
            <option value="">All Branches</option>
            {(locationsQuery.data ?? []).map((loc) => (
              <option key={loc.id} value={loc.id}>
                {loc.name}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter by Platform"
            data-testid="calendar-provider-filter"
            value={providerFilter}
            onChange={(e) => {
              setProviderFilter(e.target.value);
              setAccountFilter("");
            }}
            className="rounded border border-[#CBD5E1] bg-white px-2.5 py-1.5 text-xs dark:border-[#334155] dark:bg-[#111827]"
          >
            {[
              ["", "All Platforms"],
              ["google_business_profile", "Google Business Profile"],
              ["facebook", "Facebook"],
              ["instagram", "Instagram"],
              ["linkedin", "LinkedIn"],
              ["x", "X (Twitter)"],
              ["youtube", "YouTube"],
              ["pinterest", "Pinterest"],
              ["whatsapp_business", "WhatsApp Business"],
            ].map(([val, label]) => (
              <option key={val || "ALL"} value={val}>
                {label}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter by Connected Account"
            value={accountFilter}
            onChange={(e) => setAccountFilter(e.target.value)}
            className="rounded border border-[#CBD5E1] bg-white px-2.5 py-1.5 text-xs dark:border-[#334155] dark:bg-[#111827]"
          >
            <option value="">All Accounts</option>
            {(destinationsQuery.data ?? []).map((d) => (
              <option
                key={`${d.provider_key}:${d.external_account_ref_id}`}
                value={d.external_account_ref_id}
              >
                [{d.provider_key}] {d.destination_label}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter by Content Type"
            value={contentTypeFilter}
            onChange={(e) => setContentTypeFilter(e.target.value)}
            className="rounded border border-[#CBD5E1] bg-white px-2.5 py-1.5 text-xs dark:border-[#334155] dark:bg-[#111827]"
          >
            {CONTENT_TYPES.map((ct) => (
              <option key={ct || "ALL"} value={ct}>
                {ct || "All Content Types"}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter by Publishing Status"
            data-testid="cal-filter-status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded border border-[#CBD5E1] bg-white px-2.5 py-1.5 text-xs dark:border-[#334155] dark:bg-[#111827]"
          >
            {STATUSES.map((s) => (
              <option key={s || "ALL"} value={s}>
                {s || "All Statuses"}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter by Assignee"
            value={assignedUserFilter}
            onChange={(e) => setAssignedUserFilter(e.target.value)}
            className="rounded border border-[#CBD5E1] bg-white px-2.5 py-1.5 text-xs dark:border-[#334155] dark:bg-[#111827]"
          >
            <option value="">All Team Members</option>
            {(membersQuery.data ?? []).map((m) => (
              <option key={m.user_id} value={m.user_id}>
                {m.full_name || m.email || m.user_id}
              </option>
            ))}
          </select>

          <input
            type="text"
            aria-label="Filter by Category"
            placeholder="Category (e.g. PROMOTION)"
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            className="rounded border border-[#CBD5E1] bg-white px-2.5 py-1.5 text-xs dark:border-[#334155] dark:bg-[#111827]"
          />

          <input
            type="text"
            aria-label="Filter by Campaign"
            placeholder="Campaign label..."
            value={campaignFilter}
            onChange={(e) => setCampaignFilter(e.target.value)}
            className="rounded border border-[#CBD5E1] bg-white px-2.5 py-1.5 text-xs dark:border-[#334155] dark:bg-[#111827]"
          />

          <input
            type="text"
            aria-label="Search Calendar Content"
            data-testid="cal-filter-search"
            placeholder="Search posts..."
            value={searchText}
            onChange={(e) => setSearchText(e.target.value)}
            className="rounded border border-[#CBD5E1] bg-white px-2.5 py-1.5 text-xs dark:border-[#334155] dark:bg-[#111827]"
          />

          <select
            aria-label="Display Timezone"
            data-testid="cal-timezone-select"
            value={timezoneName}
            onChange={(e) => setTimezoneName(e.target.value)}
            className="rounded border border-[#CBD5E1] bg-white px-2.5 py-1.5 text-xs dark:border-[#334155] dark:bg-[#111827]"
          >
            {TIMEZONE_OPTIONS.map((tz) => (
              <option key={tz} value={tz}>
                TZ: {tz}
              </option>
            ))}
          </select>

          <input
            type="date"
            aria-label="Anchor Date"
            value={anchorDate}
            onChange={(e) => {
              if (e.target.value) setAnchorDate(e.target.value);
            }}
            className="rounded border border-[#CBD5E1] bg-white px-2.5 py-1.5 text-xs dark:border-[#334155] dark:bg-[#111827]"
          />
        </div>
      </PulseCard>

      <PublishingNotificationsBar businessId={businessFilter || undefined} />

      {/* Section: Calendar Views (Month / Week / Day / Agenda) */}
      {sectionTab === "calendar" && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap gap-1.5">
              {(["month", "week", "day", "agenda"] as const).map((vm) => (
                <button
                  key={vm}
                  type="button"
                  data-testid={`cal-view-${vm}`}
                  onClick={() => setViewMode(vm)}
                  className={`rounded px-3 py-1.5 text-xs font-bold uppercase ${
                    viewMode === vm
                      ? "bg-[var(--brand-ink)] text-white dark:bg-[var(--brand-primary)]"
                      : "border border-[#CBD5E1] bg-white text-[var(--brand-ink)] hover:bg-[#F0FDFA] dark:border-[#334155] dark:bg-[#111827] dark:text-white"
                  }`}
                >
                  {vm}
                </button>
              ))}
            </div>

            <div className="flex items-center gap-2 text-xs">
              <button
                type="button"
                onClick={() => shiftAnchor(-1)}
                className="rounded border border-[#CBD5E1] px-2.5 py-1 font-bold hover:bg-[#F0FDFA] dark:border-[#334155]"
              >
                Prev
              </button>
              <button
                type="button"
                onClick={() => setAnchorDate(todayIsoDate())}
                className="rounded border border-[#CBD5E1] px-2.5 py-1 font-bold hover:bg-[#F0FDFA] dark:border-[#334155]"
              >
                Today ({anchorDate})
              </button>
              <button
                type="button"
                onClick={() => shiftAnchor(1)}
                className="rounded border border-[#CBD5E1] px-2.5 py-1 font-bold hover:bg-[#F0FDFA] dark:border-[#334155]"
              >
                Next
              </button>
            </div>
          </div>

          {calendarQuery.isLoading ? (
            <p className="text-sm text-[#6B6257]">Loading calendar schedule...</p>
          ) : (
            <>
              {viewMode === "month" && (
                <div
                  className="grid grid-cols-7 gap-2 rounded-lg border border-[#CBD5E1] bg-[#F8FAFC] p-2 dark:border-[#334155] dark:bg-[#0F172A]"
                  data-testid="calendar-month-grid"
                >
                  {["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((wd) => (
                    <div
                      key={wd}
                      className="px-2 py-1 text-center text-[11px] font-extrabold uppercase text-[#475569] dark:text-[#CBD5E1]"
                    >
                      {wd}
                    </div>
                  ))}
                  {monthCells.map((dayIso) => {
                    const dayItems = itemsByDay[dayIso] ?? [];
                    const isSameMonth = dayIso.slice(0, 7) === anchorDate.slice(0, 7);
                    return (
                      <div
                        key={dayIso}
                        className={`min-h-[92px] rounded border p-1.5 text-xs ${
                          isSameMonth
                            ? "border-[#E2E8F0] bg-white dark:border-[#334155] dark:bg-[#111827]"
                            : "border-transparent bg-white/40 opacity-60 dark:bg-[#0F172A]"
                        }`}
                      >
                        <div className="mb-1 text-[10px] font-bold text-[#6B6257]">
                          {dayIso.slice(8)}
                        </div>
                        <div className="space-y-1">
                          {dayItems.slice(0, 3).map((it) => (
                            <button
                              key={it.id}
                              type="button"
                              onClick={() => {
                                if (it.schedule_id) setInspectedScheduleId(it.schedule_id);
                                else if (onSelectProvider) onSelectProvider(it.provider);
                              }}
                              className="block w-full truncate rounded bg-[#F0FDFA] px-1.5 py-0.5 text-left text-[10px] font-bold text-[var(--brand-ink)] hover:bg-[var(--brand-primary)] hover:text-white dark:bg-[#1E293B] dark:text-white"
                            >
                              [{it.provider.slice(0, 3).toUpperCase()}] {it.title || "Post"}
                            </button>
                          ))}
                          {dayItems.length > 3 && (
                            <span className="block text-[10px] font-semibold text-[var(--brand-primary)]">
                              +{dayItems.length - 3} more
                            </span>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}

              {viewMode === "week" && (
                <div
                  className="grid gap-2 sm:grid-cols-7"
                  data-testid="calendar-week-grid"
                >
                  {weekCells.map((dayIso) => {
                    const dayItems = itemsByDay[dayIso] ?? [];
                    return (
                      <div
                        key={dayIso}
                        className="min-h-[180px] rounded-lg border border-[#CBD5E1] bg-white p-2.5 text-xs dark:border-[#334155] dark:bg-[#111827]"
                      >
                        <div className="mb-2 border-b border-[#E2E8F0] pb-1 font-extrabold text-[var(--brand-ink)] dark:border-[#334155] dark:text-white">
                          {dayIso}
                        </div>
                        <div className="space-y-1.5">
                          {dayItems.map((it) => (
                            <div
                              key={it.id}
                              className="cursor-pointer rounded border border-[#E2E8F0] bg-[#F8FAFC] p-2 hover:border-[var(--brand-primary)] dark:border-[#334155] dark:bg-[#1E293B]"
                              onClick={() => {
                                if (it.schedule_id) setInspectedScheduleId(it.schedule_id);
                                else if (onSelectProvider) onSelectProvider(it.provider);
                              }}
                            >
                              <div className="font-bold text-[var(--brand-ink)] dark:text-white">
                                {it.title || "Scheduled Item"}
                              </div>
                              <div className="text-[10px] uppercase text-[#6B6257]">
                                {it.provider} · {it.status}
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}

              {viewMode === "day" && (
                <PulseCard title={`Daily Timeline — ${anchorDate} (${timezoneName})`}>
                  <div className="space-y-2" data-testid="calendar-day-view">
                    {(itemsByDay[anchorDate] ?? []).length === 0 ? (
                      <p className="text-xs text-[#6B6257]">
                        No items scheduled on {anchorDate} in {timezoneName}.
                      </p>
                    ) : (
                      (itemsByDay[anchorDate] ?? []).map((it) => (
                        <div
                          key={it.id}
                          className="flex flex-wrap items-center justify-between gap-2 rounded border border-[#E2E8F0] p-3 text-xs dark:border-[#334155]"
                        >
                          <div>
                            <div className="font-bold">{it.title || "Scheduled Post"}</div>
                            <div className="text-[#475569] dark:text-[#CBD5E1]">
                              {it.destination_label || it.provider} · {it.scheduled_local_iso}
                            </div>
                          </div>
                          <div className="flex items-center gap-2">
                            <StatusBadge status={it.status} />
                            {it.schedule_id && (
                              <button
                                type="button"
                                onClick={() => setInspectedScheduleId(it.schedule_id ?? null)}
                                className="rounded bg-[var(--brand-ink)] px-2.5 py-1 text-[11px] font-bold text-white"
                              >
                                Manage
                              </button>
                            )}
                          </div>
                        </div>
                      ))
                    )}
                  </div>
                </PulseCard>
              )}

              {/* Upcoming / Agenda Summary List (always rendered below grid or primary in Agenda mode) */}
              <PulseCard
                title={
                  viewMode === "agenda"
                    ? `Agenda List (${items.length})`
                    : `Items in Window (${items.length})`
                }
              >
                {items.length === 0 ? (
                  <p className="text-xs text-[#6B6257]">
                    No scheduled or published items match your current filter selection.
                  </p>
                ) : (
                  <div className="space-y-2" data-testid="calendar-agenda-list">
                    {items.map((it) => (
                      <div
                        key={it.id}
                        className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#E2E8F0] p-3 text-xs hover:border-[var(--brand-primary)] dark:border-[#334155]"
                      >
                        <div className="space-y-0.5">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="font-extrabold text-[var(--brand-ink)] dark:text-white">
                              {it.title || "Untitled Post"}
                            </span>
                            <span className="rounded bg-[#F0FDFA] px-1.5 py-0.5 text-[10px] font-bold uppercase text-[#475569] dark:bg-[#1E293B] dark:text-[#CBD5E1]">
                              {it.provider.replace(/_/g, " ")}
                            </span>
                            {it.destination_label && (
                              <span className="text-[#6B6257]">{it.destination_label}</span>
                            )}
                          </div>
                          <p className="line-clamp-1 text-[#475569] dark:text-[#CBD5E1]">
                            {it.text_preview}
                          </p>
                          <div className="text-[11px] text-[#6B6257]">
                            {it.scheduled_local_iso
                              ? `Scheduled (${it.timezone}): ${it.scheduled_local_iso}`
                              : it.published_at
                                ? `Published: ${it.published_at}`
                                : `Created: ${it.created_at}`}
                          </div>
                        </div>

                        <div className="flex flex-wrap items-center gap-2">
                          <StatusBadge status={it.status} />
                          {it.schedule_id ? (
                            <button
                              type="button"
                              data-testid={`inspect-schedule-${it.schedule_id}`}
                              onClick={() => setInspectedScheduleId(it.schedule_id ?? null)}
                              className="rounded bg-[var(--brand-ink)] px-3 py-1.5 text-[11px] font-bold text-white hover:bg-[var(--brand-primary)]"
                            >
                              Details / Reschedule
                            </button>
                          ) : (
                            onSelectProvider && (
                              <button
                                type="button"
                                onClick={() => onSelectProvider(it.provider)}
                                className="rounded border border-[#CBD5E1] px-2.5 py-1 text-[11px] font-bold"
                              >
                                Open Channel
                              </button>
                            )
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </PulseCard>
            </>
          )}
        </div>
      )}

      {sectionTab === "queue" && (
        <PublishingQueueView
          businessId={businessFilter || undefined}
          providerFilter={providerFilter || undefined}
          onInspectSchedule={(sid) => setInspectedScheduleId(sid)}
        />
      )}

      {sectionTab === "history" && (
        <PublishingHistoryView
          businessId={businessFilter || undefined}
          providerFilter={providerFilter || undefined}
        />
      )}

      <PublishingComposerModal
        open={composerOpen}
        onClose={() => setComposerOpen(false)}
        onSelectProvider={onSelectProvider}
        defaultBusinessId={businessFilter || undefined}
      />

      <PublishingEventDrawer
        scheduleId={inspectedScheduleId}
        onClose={() => setInspectedScheduleId(null)}
      />
    </div>
  );
}
