"use client";

import type {
  Business,
  InboxConversationSummaryDTO,
  InboxLabelDTO,
  InboxSavedViewDTO,
} from "@socion/ts-types";
import React from "react";

export type QueuePreset =
  | "all"
  | "unassigned"
  | "mine"
  | "team"
  | "reviews"
  | "mentions"
  | "sla_risk"
  | "leads"
  | "pinned";

export interface InboxQueueRailProps {
  activePreset: QueuePreset;
  onSelectPreset: (preset: QueuePreset) => void;
  platformFilter: string;
  onPlatformChange: (val: string) => void;
  statusFilter: string;
  onStatusChange: (val: string) => void;
  businessFilter: string;
  onBusinessChange: (val: string) => void;
  labelFilter: string;
  onLabelChange: (val: string) => void;
  searchQuery: string;
  onSearchChange: (val: string) => void;
  businesses: Business[];
  labels: InboxLabelDTO[];
  savedViews: InboxSavedViewDTO[];
  onApplySavedView: (view: InboxSavedViewDTO) => void;
  onSaveCurrentView: (name: string) => void;
  conversations: InboxConversationSummaryDTO[];
  totalCount: number;
  unreadTotal: number;
  selectedConversationId: string | null;
  onSelectConversation: (id: string) => void;
  onTogglePin?: (conversationId: string, nextPinned: boolean) => void;
}

const PLATFORM_LABELS: Record<string, string> = {
  google_business_profile: "GBP",
  facebook: "Facebook",
  instagram: "Instagram",
  linkedin: "LinkedIn",
  x: "X",
  youtube: "YouTube",
  whatsapp_business: "WhatsApp",
  pinterest: "Pinterest",
};

const QUEUE_PRESETS: Array<{ id: QueuePreset; label: string }> = [
  { id: "all", label: "All Interactions" },
  { id: "pinned", label: "Pinned Chats" },
  { id: "unassigned", label: "Unassigned" },
  { id: "mine", label: "Assigned to Me" },
  { id: "team", label: "My Team Queue" },
  { id: "reviews", label: "GBP Reviews" },
  { id: "mentions", label: "X Mentions" },
  { id: "sla_risk", label: "SLA At Risk / Breached" },
  { id: "leads", label: "Potential Leads" },
];

export function InboxQueueRail({
  activePreset,
  onSelectPreset,
  platformFilter,
  onPlatformChange,
  statusFilter,
  onStatusChange,
  businessFilter,
  onBusinessChange,
  labelFilter,
  onLabelChange,
  searchQuery,
  onSearchChange,
  businesses,
  labels,
  savedViews,
  onApplySavedView,
  onSaveCurrentView,
  conversations,
  totalCount,
  unreadTotal,
  selectedConversationId,
  onSelectConversation,
  onTogglePin,
}: InboxQueueRailProps): React.ReactElement {
  const [newViewName, setNewViewName] = React.useState("");

  const handleSaveView = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = newViewName.trim();
    if (!trimmed) return;
    onSaveCurrentView(trimmed);
    setNewViewName("");
  };

  return (
    <aside
      data-testid="inbox-queue-rail"
      className="flex flex-col gap-3 rounded-[8px] border border-[var(--brand-ink)]/15 bg-white p-3.5 shadow-sm dark:border-white/15 dark:bg-[#090D16]"
    >
      <div className="flex items-center justify-between">
        <h3 className="text-xs font-extrabold uppercase tracking-wider text-[var(--brand-ink)] dark:text-white">
          Queues & Filters
        </h3>
        <span className="rounded-full bg-[var(--brand-primary)] px-2 py-0.5 text-[11px] font-bold text-white">
          {unreadTotal} Unread
        </span>
      </div>

      <div className="grid grid-cols-2 gap-1.5">
        {QUEUE_PRESETS.map((preset) => (
          <button
            key={preset.id}
            type="button"
            data-testid={`inbox-preset-${preset.id}`}
            onClick={() => onSelectPreset(preset.id)}
            className={`rounded-[6px] px-2.5 py-1.5 text-left text-[11px] font-bold transition-colors ${
              activePreset === preset.id
                ? "bg-[var(--brand-primary)] text-white"
                : "bg-[#F0FDFA]/70 text-[var(--brand-ink)] hover:bg-[var(--brand-ink)] hover:text-white dark:bg-[#1E293B] dark:text-white"
            }`}
          >
            {preset.label}
          </button>
        ))}
      </div>

      <div className="space-y-2 border-t border-[var(--brand-ink)]/10 pt-2.5 dark:border-white/10">
        <input
          type="search"
          data-testid="inbox-search-input"
          value={searchQuery}
          onChange={(e) => onSearchChange(e.target.value)}
          placeholder="Search customer, text, handle..."
          className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-[#F0FDFA]/30 px-2.5 py-1.5 text-xs text-[var(--brand-ink)] placeholder:text-[var(--brand-ink)]/50 dark:border-white/20 dark:bg-[#1E293B] dark:text-white dark:placeholder:text-white/50"
        />

        <div className="grid grid-cols-2 gap-1.5">
          <select
            aria-label="Filter by Platform"
            data-testid="inbox-platform-filter"
            value={platformFilter}
            onChange={(e) => onPlatformChange(e.target.value)}
            className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2 py-1.5 text-xs text-[var(--brand-ink)] dark:border-white/20 dark:bg-[#1E293B] dark:text-white"
          >
            <option value="">All Platforms</option>
            <option value="whatsapp_business">WhatsApp</option>
            <option value="google_business_profile">GBP Reviews</option>
            <option value="facebook">Facebook</option>
            <option value="instagram">Instagram</option>
            <option value="linkedin">LinkedIn</option>
            <option value="x">X (Twitter)</option>
            <option value="youtube">YouTube</option>
          </select>

          <select
            aria-label="Filter by Status"
            data-testid="inbox-status-filter"
            value={statusFilter}
            onChange={(e) => onStatusChange(e.target.value)}
            className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2 py-1.5 text-xs text-[var(--brand-ink)] dark:border-white/20 dark:bg-[#1E293B] dark:text-white"
          >
            <option value="">All Statuses</option>
            <option value="NEW">New</option>
            <option value="OPEN">Open</option>
            <option value="ASSIGNED">Assigned</option>
            <option value="IN_PROGRESS">In Progress</option>
            <option value="WAITING_FOR_CUSTOMER">Waiting on Customer</option>
            <option value="WAITING_FOR_INTERNAL_TEAM">Waiting on Team</option>
            <option value="RESOLVED">Resolved</option>
            <option value="CLOSED">Closed</option>
          </select>
        </div>

        <div className="grid grid-cols-2 gap-1.5">
          <select
            aria-label="Filter by Business"
            value={businessFilter}
            onChange={(e) => onBusinessChange(e.target.value)}
            className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2 py-1.5 text-xs text-[var(--brand-ink)] dark:border-white/20 dark:bg-[#1E293B] dark:text-white"
          >
            <option value="">All Businesses</option>
            {businesses.map((b) => (
              <option key={b.id} value={b.id}>
                {b.name}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter by Label"
            value={labelFilter}
            onChange={(e) => onLabelChange(e.target.value)}
            className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2 py-1.5 text-xs text-[var(--brand-ink)] dark:border-white/20 dark:bg-[#1E293B] dark:text-white"
          >
            <option value="">All Labels</option>
            {labels.map((lbl) => (
              <option key={lbl.id} value={lbl.id}>
                {lbl.name}
              </option>
            ))}
          </select>
        </div>
      </div>

      {savedViews.length > 0 && (
        <div className="space-y-1 border-t border-[var(--brand-ink)]/10 pt-2 dark:border-white/10">
          <p className="text-[10px] font-bold uppercase tracking-wider opacity-70">Saved Views</p>
          <div className="flex flex-wrap gap-1">
            {savedViews.map((sv) => (
              <button
                key={sv.id}
                type="button"
                onClick={() => onApplySavedView(sv)}
                className="rounded border border-[var(--brand-ink)]/20 px-2 py-0.5 text-[11px] font-semibold hover:bg-[#F0FDFA] dark:border-white/20 dark:hover:bg-[#1E293B]"
              >
                {sv.name}
              </button>
            ))}
          </div>
        </div>
      )}

      <form onSubmit={handleSaveView} className="flex gap-1.5">
        <input
          type="text"
          value={newViewName}
          onChange={(e) => setNewViewName(e.target.value)}
          placeholder="Save filter as view..."
          className="min-w-0 flex-1 rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2 py-1 text-[11px] dark:border-white/20 dark:bg-[#1E293B] dark:text-white"
        />
        <button
          type="submit"
          className="rounded-[6px] bg-[var(--brand-ink)] px-2.5 py-1 text-[11px] font-bold text-white hover:bg-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)]"
        >
          Save
        </button>
      </form>

      <div className="flex items-center justify-between border-t border-[var(--brand-ink)]/10 pt-2 dark:border-white/10">
        <span className="text-xs font-bold opacity-80">Conversations ({totalCount})</span>
      </div>

      <div
        data-testid="inbox-conversation-list"
        className="flex max-h-[520px] flex-col gap-1.5 overflow-y-auto pr-1"
      >
        {conversations.length === 0 ? (
          <div className="rounded-[6px] border border-dashed border-[var(--brand-ink)]/20 p-4 text-center text-xs opacity-70 dark:border-white/20">
            No conversations match these filters. Try syncing connected channels.
          </div>
        ) : (
          conversations.map((conv) => {
            const active = conv.id === selectedConversationId;
            return (
              <button
                key={conv.id}
                type="button"
                data-testid={`inbox-conv-row-${conv.id}`}
                onClick={() => onSelectConversation(conv.id)}
                className={`w-full rounded-[6px] border p-2.5 text-left transition-colors ${
                  active
                    ? "border-[var(--brand-primary)] bg-[#F0FDFA]/60 dark:bg-[#2E1E18]"
                    : "border-[var(--brand-ink)]/10 bg-white hover:bg-[#F0FDFA]/30 dark:border-white/10 dark:bg-[#1E1A15] dark:hover:bg-[#1E293B]"
                }`}
              >
                <div className="flex items-center justify-between gap-1">
                  <span className="rounded bg-[var(--brand-ink)]/10 px-1.5 py-0.5 text-[10px] font-extrabold uppercase dark:bg-white/10">
                    {PLATFORM_LABELS[conv.platform] || conv.platform}
                  </span>
                  <div className="flex items-center gap-1">
                    {conv.is_pinned && (
                      <span
                        title="Pinned priority chat"
                        className="rounded bg-amber-100 px-1 py-0.5 text-[9px] font-extrabold text-amber-800 dark:bg-amber-900/40 dark:text-amber-200"
                      >
                        PIN
                      </span>
                    )}
                    {onTogglePin && (
                      <span
                        role="button"
                        tabIndex={0}
                        aria-label={conv.is_pinned ? "Unpin conversation" : "Pin conversation"}
                        onClick={(e) => {
                          e.stopPropagation();
                          onTogglePin(conv.id, !conv.is_pinned);
                        }}
                        onKeyDown={(e) => {
                          if (e.key === "Enter" || e.key === " ") {
                            e.preventDefault();
                            e.stopPropagation();
                            onTogglePin(conv.id, !conv.is_pinned);
                          }
                        }}
                        className="rounded px-1 py-0.5 text-[10px] font-bold opacity-60 hover:bg-[var(--brand-ink)]/10 hover:opacity-100"
                      >
                        {conv.is_pinned ? "Unpin" : "Pin"}
                      </span>
                    )}
                    {conv.star_rating ? (
                      <span className="text-[11px] font-bold text-amber-600 dark:text-amber-400">
                        {conv.star_rating}★
                      </span>
                    ) : null}
                    {conv.unread_count > 0 && (
                      <span className="rounded-full bg-[var(--brand-primary)] px-1.5 py-0.5 text-[10px] font-bold text-white">
                        {conv.unread_count}
                      </span>
                    )}
                    {conv.sla_status === "BREACHED" && (
                      <span className="rounded bg-red-600 px-1.5 py-0.5 text-[10px] font-bold text-white">
                        SLA!
                      </span>
                    )}
                  </div>
                </div>
                <p className="mt-1 truncate text-xs font-bold text-[var(--brand-ink)] dark:text-white">
                  {conv.primary_contact?.display_name || conv.subject_title || conv.external_conversation_id}
                </p>
                <p className="mt-0.5 line-clamp-2 text-[11px] opacity-75">
                  {conv.last_message_preview || "No preview text"}
                </p>
                <div className="mt-1.5 flex items-center justify-between text-[10px] font-semibold opacity-70">
                  <span>{conv.status}</span>
                  <span>{conv.priority}</span>
                </div>
              </button>
            );
          })
        )}
      </div>
    </aside>
  );
}
