"use client";

import type { WhatsAppStatusSummary } from "@socion/ts-types";
import { PulseCard } from "@socion/ui";
import Link from "next/link";
import React from "react";

interface WhatsAppAppCenterProps {
  status?: WhatsAppStatusSummary;
  onJumpSection: (sectionId: string) => void;
}

const APP_TILES: Array<{ id: string; title: string; subtitle: string; badge?: string; href?: string }> = [
  { id: "wa-accounts", title: "WhatsApp Accounts", subtitle: "WABAs & registered numbers" },
  { id: "inbox", title: "Live Inbox", subtitle: "Pinned chats & auto-translate", href: "/inbox" },
  { id: "wa-bulk", title: "Bulk Messaging", subtitle: "CSV/XLSX, pacing & funnel" },
  { id: "wa-groups", title: "Official Groups Gate", subtitle: "OBA eligibility (flag OFF)", badge: "FLAG" },
  { id: "wa-ai", title: "AI Agent (RAG)", subtitle: "24/7 KB replies & handoff", badge: "AI" },
  { id: "wa-drip", title: "Drip Sequences", subtitle: "Multi-day follow-up flows", badge: "NEW" },
  { id: "wa-radar", title: "Lead Radar", subtitle: "Recover quiet buyer chats", badge: "AI" },
  { id: "wa-contacts", title: "Contacts & Opt-In", subtitle: "Consent & 131049 hygiene" },
  { id: "wa-templates", title: "Template Studio", subtitle: "Interactive buttons & preview" },
  { id: "inbox-qr", title: "Quick Replies", subtitle: "/shortcut slash commands", href: "/inbox" },
  { id: "wa-optout", title: "Unsubscribe List", subtitle: "Blacklist & CSV export" },
  { id: "wa-calling", title: "Voice & Video Calls", subtitle: "Screen share & call logs", badge: "NEW" },
  { id: "wa-reports", title: "Pricing & Reports", subtitle: "Per-message spend analytics" },
];

export function WhatsAppAppCenter({
  status,
  onJumpSection,
}: WhatsAppAppCenterProps): React.ReactElement {
  return (
    <PulseCard
      eyebrow="Phase 4 App Center"
      title="WhatsApp Workspace Launcher & System Announcements"
      actions={
        <Link
          href="/contact"
          className="rounded-[6px] border border-[var(--brand-primary)]/40 px-3 py-1.5 text-xs font-bold text-[var(--brand-primary)] hover:bg-[#F0FDFA] dark:hover:bg-slate-800"
        >
          Request a Feature
        </Link>
      }
      hint={{
        what: "Provides one-click module launching across all 13 WhatsApp CRM, Bulk Sender, AI, Calling, and Compliance tools plus live KPIs.",
        when: "Reflects real-time WABA counts, active 24h windows, templates, and wallet balance.",
        why: "Matches desktop App Center ergonomics inside SocionAI's responsive web workspace.",
      }}
    >
      <div className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <div className="rounded-[8px] border border-[var(--brand-ink)]/10 bg-[#F8FAFC] p-3 dark:border-white/10 dark:bg-[#0F172A]">
          <p className="text-[10px] font-bold uppercase opacity-65">Connected Numbers</p>
          <p className="mt-1 text-lg font-extrabold text-[var(--brand-ink)] dark:text-white">
            {status?.registered_phones_count ?? 0}{" "}
            <span className="text-xs font-semibold opacity-65">
              / {status?.connected_wabas_count ?? 0} WABAs
            </span>
          </p>
        </div>
        <div className="rounded-[8px] border border-[var(--brand-ink)]/10 bg-[#F8FAFC] p-3 dark:border-white/10 dark:bg-[#0F172A]">
          <p className="text-[10px] font-bold uppercase opacity-65">Active Chats / 24h</p>
          <p className="mt-1 text-lg font-extrabold text-[var(--brand-ink)] dark:text-white">
            {status?.open_conversations_count ?? 0}{" "}
            <span className="text-xs font-semibold text-emerald-600">
              ({status?.active_windows_count ?? 0} CSW)
            </span>
          </p>
        </div>
        <div className="rounded-[8px] border border-[var(--brand-ink)]/10 bg-[#F8FAFC] p-3 dark:border-white/10 dark:bg-[#0F172A]">
          <p className="text-[10px] font-bold uppercase opacity-65">Approved Templates</p>
          <p className="mt-1 text-lg font-extrabold text-[var(--brand-ink)] dark:text-white">
            {status?.approved_templates_count ?? 0}
          </p>
        </div>
        <div className="rounded-[8px] border border-[var(--brand-ink)]/10 bg-[#F8FAFC] p-3 dark:border-white/10 dark:bg-[#0F172A]">
          <p className="text-[10px] font-bold uppercase opacity-65">Wallet Balance</p>
          <p className="mt-1 text-lg font-extrabold text-[var(--brand-primary)]">
            ${Number(status?.wallet_available_usd ?? 0).toFixed(2)}
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-4">
        <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3 lg:col-span-3">
          {APP_TILES.map((tile) =>
            tile.href ? (
              <Link
                key={tile.id}
                href={tile.href}
                className="flex flex-col justify-between rounded-[8px] border border-[var(--brand-ink)]/10 bg-white p-3 text-left transition hover:border-[var(--brand-primary)] hover:bg-[#F0FDFA]/50 dark:border-white/10 dark:bg-[#1E293B] dark:hover:bg-slate-700"
              >
                <div className="flex items-start justify-between gap-1">
                  <span className="text-xs font-bold text-[var(--brand-ink)] dark:text-white">
                    {tile.title}
                  </span>
                  {tile.badge && (
                    <span className="rounded bg-[var(--brand-primary)]/15 px-1.5 py-0.5 text-[9px] font-extrabold text-[var(--brand-primary)]">
                      {tile.badge}
                    </span>
                  )}
                </div>
                <span className="mt-1 text-[11px] opacity-70">{tile.subtitle}</span>
              </Link>
            ) : (
              <button
                key={tile.id}
                type="button"
                onClick={() => onJumpSection(tile.id)}
                className="flex flex-col justify-between rounded-[8px] border border-[var(--brand-ink)]/10 bg-white p-3 text-left transition hover:border-[var(--brand-primary)] hover:bg-[#F0FDFA]/50 dark:border-white/10 dark:bg-[#1E293B] dark:hover:bg-slate-700"
              >
                <div className="flex w-full items-start justify-between gap-1">
                  <span className="text-xs font-bold text-[var(--brand-ink)] dark:text-white">
                    {tile.title}
                  </span>
                  {tile.badge && (
                    <span className="rounded bg-[var(--brand-primary)]/15 px-1.5 py-0.5 text-[9px] font-extrabold text-[var(--brand-primary)]">
                      {tile.badge}
                    </span>
                  )}
                </div>
                <span className="mt-1 text-[11px] opacity-70">{tile.subtitle}</span>
              </button>
            )
          )}
        </div>

        <div className="rounded-[8px] border border-[var(--brand-ink)]/10 bg-[#F8FAFC] p-3 text-xs dark:border-white/10 dark:bg-[#0F172A]">
          <p className="font-bold uppercase tracking-wide opacity-70">System Announcements</p>
          <ul className="mt-2 space-y-2 text-[11px]">
            <li className="border-b border-[var(--brand-ink)]/10 pb-1.5">
              <strong>Phase 1 Live:</strong> CSV/XLSX bulk sender, pacing, funnel &amp; pinned chats
            </li>
            <li className="border-b border-[var(--brand-ink)]/10 pb-1.5">
              <strong>Phase 2 Live:</strong> RAG AI agent, auto-translate, drips &amp; Lead Radar
            </li>
            <li className="border-b border-[var(--brand-ink)]/10 pb-1.5">
              <strong>Phase 3–4 Live:</strong> Calling overlay, 9 languages &amp; AA text scaling
            </li>
            <li>
              <strong>Groups API:</strong> Gated behind feature flag pending Meta OBA verification
            </li>
          </ul>
        </div>
      </div>
    </PulseCard>
  );
}
