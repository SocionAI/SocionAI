"use client";

import type { WhatsAppGroupsEligibility } from "@socion/ts-types";
import { PulseCard, StatusBadge } from "@socion/ui";
import React, { useState } from "react";

interface ButtonDraft {
  type: "QUICK_REPLY" | "URL" | "PHONE_NUMBER" | "COPY_CODE";
  text: string;
  value: string;
}

interface WhatsAppGroupsEligibilityCardProps {
  eligibility?: WhatsAppGroupsEligibility;
}

export function WhatsAppGroupsEligibilityCard({
  eligibility,
}: WhatsAppGroupsEligibilityCardProps): React.ReactElement {
  return (
    <PulseCard
      eyebrow="Feature-Flagged Research Gate"
      title="Official Meta WhatsApp Groups API Eligibility"
      actions={
        <StatusBadge status={eligibility?.enabled ? "ENABLED" : "DISABLED"} />
      }
      hint={{
        what: "Documents official Meta Cloud API Groups eligibility criteria under WHATSAPP_OFFICIAL_GROUPS_API_ENABLED.",
        when: "Flag stays OFF until Official Business Account (OBA) status and group webhooks are approved.",
        why: "Protects business numbers by blocking unofficial consumer group scraping and broadcasts (HTTP 422).",
      }}
    >
      <div className="grid grid-cols-1 gap-2 text-xs sm:grid-cols-3">
        <div className="rounded border border-[var(--brand-ink)]/10 p-2.5 dark:border-white/10">
          <p className="text-[10px] font-bold uppercase opacity-65">Required Account</p>
          <p className="mt-1 font-semibold">
            {eligibility?.eligible_account_type ?? "Official Business Account (OBA) on Cloud API"}
          </p>
        </div>
        <div className="rounded border border-[var(--brand-ink)]/10 p-2.5 dark:border-white/10">
          <p className="text-[10px] font-bold uppercase opacity-65">Model &amp; Limits</p>
          <p className="mt-1 font-semibold">
            Invite-Only · Max {eligibility?.max_participants_per_group ?? 8} participants ·{" "}
            {(eligibility?.max_groups_per_phone ?? 10000).toLocaleString()} groups/number
          </p>
        </div>
        <div className="rounded border border-[var(--brand-ink)]/10 p-2.5 dark:border-white/10">
          <p className="text-[10px] font-bold uppercase opacity-65">Consumer Scraping</p>
          <p className="mt-1 font-semibold text-red-600 dark:text-red-400">
            Blocked (HTTP 422 Policy Guard)
          </p>
        </div>
      </div>
      {eligibility && (
        <p className="mt-2.5 text-[11px] opacity-80">{eligibility.policy_note}</p>
      )}
    </PulseCard>
  );
}

interface WhatsAppInteractiveBuilderProps {
  onApplyComponents: (components: Array<Record<string, unknown>>, headerType: string | null) => void;
  bodyText: string;
  footerText: string;
}

export function WhatsAppInteractiveBuilder({
  onApplyComponents,
  bodyText,
  footerText,
}: WhatsAppInteractiveBuilderProps): React.ReactElement {
  const [headerType, setHeaderType] = useState<"NONE" | "TEXT" | "IMAGE" | "VIDEO" | "DOCUMENT">(
    "NONE"
  );
  const [headerText, setHeaderText] = useState("");
  const [buttons, setButtons] = useState<ButtonDraft[]>([
    { type: "QUICK_REPLY", text: "View Details", value: "" },
  ]);

  const addButton = (): void => {
    if (buttons.length >= 3) return;
    setButtons((prev) => [...prev, { type: "QUICK_REPLY", text: "Talk to Sales", value: "" }]);
  };

  const applyToTemplate = (): void => {
    const components: Array<Record<string, unknown>> = [];
    if (headerType !== "NONE") {
      components.push(
        headerType === "TEXT"
          ? { type: "HEADER", format: "TEXT", text: headerText }
          : { type: "HEADER", format: headerType }
      );
    }
    components.push({ type: "BODY", text: bodyText });
    if (footerText.trim()) {
      components.push({ type: "FOOTER", text: footerText.trim() });
    }
    if (buttons.length > 0) {
      components.push({
        type: "BUTTONS",
        buttons: buttons.map((b) => {
          if (b.type === "URL") return { type: "URL", text: b.text.slice(0, 20), url: b.value };
          if (b.type === "PHONE_NUMBER") {
            return { type: "PHONE_NUMBER", text: b.text.slice(0, 20), phone_number: b.value };
          }
          if (b.type === "COPY_CODE") {
            return { type: "COPY_CODE", example: b.value || "SAVE20" };
          }
          return { type: "QUICK_REPLY", text: b.text.slice(0, 20) };
        }),
      });
    }
    onApplyComponents(components, headerType === "NONE" ? null : headerType);
  };

  return (
    <div className="mt-3 grid grid-cols-1 gap-3 rounded-[8px] border border-[var(--brand-ink)]/15 bg-[#F8FAFC] p-3 lg:grid-cols-2 dark:border-white/15 dark:bg-[#0F172A]">
      <div className="space-y-2 text-xs">
        <p className="font-bold">Interactive Header &amp; Buttons (Max 3)</p>
        <div className="flex flex-wrap gap-2">
          <select
            value={headerType}
            onChange={(e) =>
              setHeaderType(e.target.value as "NONE" | "TEXT" | "IMAGE" | "VIDEO" | "DOCUMENT")
            }
            className="rounded border border-[var(--brand-ink)]/20 bg-white px-2 py-1 text-xs dark:border-white/20 dark:bg-[#1E293B]"
          >
            <option value="NONE">No Header</option>
            <option value="TEXT">Text Header</option>
            <option value="IMAGE">Image Header</option>
            <option value="VIDEO">Video Header</option>
            <option value="DOCUMENT">PDF Document Header</option>
          </select>
          {headerType === "TEXT" && (
            <input
              type="text"
              value={headerText}
              onChange={(e) => setHeaderText(e.target.value)}
              placeholder="Header text"
              className="flex-1 rounded border border-[var(--brand-ink)]/20 bg-white px-2 py-1 text-xs dark:border-white/20 dark:bg-[#1E293B]"
            />
          )}
        </div>

        <div className="space-y-1.5">
          {buttons.map((b, i) => (
            <div key={i} className="flex flex-wrap items-center gap-1.5">
              <select
                value={b.type}
                onChange={(e) =>
                  setButtons((prev) =>
                    prev.map((item, idx) =>
                      idx === i
                        ? { ...item, type: e.target.value as ButtonDraft["type"] }
                        : item
                    )
                  )
                }
                className="rounded border border-[var(--brand-ink)]/20 bg-white px-2 py-1 text-[11px] dark:border-white/20 dark:bg-[#1E293B]"
              >
                <option value="QUICK_REPLY">Quick Reply</option>
                <option value="URL">Website URL</option>
                <option value="PHONE_NUMBER">Call Phone</option>
                <option value="COPY_CODE">Copy Code</option>
              </select>
              <input
                type="text"
                maxLength={20}
                value={b.text}
                onChange={(e) =>
                  setButtons((prev) =>
                    prev.map((item, idx) => (idx === i ? { ...item, text: e.target.value } : item))
                  )
                }
                placeholder="Button label (<=20)"
                className="w-32 rounded border border-[var(--brand-ink)]/20 bg-white px-2 py-1 text-[11px] dark:border-white/20 dark:bg-[#1E293B]"
              />
              {b.type !== "QUICK_REPLY" && (
                <input
                  type="text"
                  value={b.value}
                  onChange={(e) =>
                    setButtons((prev) =>
                      prev.map((item, idx) => (idx === i ? { ...item, value: e.target.value } : item))
                    )
                  }
                  placeholder={b.type === "URL" ? "https://..." : b.type === "PHONE_NUMBER" ? "+1555..." : "SAVE20"}
                  className="flex-1 rounded border border-[var(--brand-ink)]/20 bg-white px-2 py-1 text-[11px] dark:border-white/20 dark:bg-[#1E293B]"
                />
              )}
              <button
                type="button"
                onClick={() => setButtons((prev) => prev.filter((_, idx) => idx !== i))}
                className="rounded px-1.5 py-0.5 text-[11px] text-red-600 hover:bg-red-50 dark:hover:bg-red-950/30"
              >
                Remove
              </button>
            </div>
          ))}
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            disabled={buttons.length >= 3}
            onClick={addButton}
            className="rounded border border-[var(--brand-ink)]/20 px-2.5 py-1 text-[11px] font-bold disabled:opacity-50 dark:border-white/20"
          >
            + Add Button
          </button>
          <button
            type="button"
            onClick={applyToTemplate}
            className="rounded bg-[var(--brand-primary)] px-2.5 py-1 text-[11px] font-bold text-white"
          >
            Attach Components
          </button>
        </div>
      </div>

      {/* Live Mobile WhatsApp Bubble Preview */}
      <div className="flex items-center justify-center rounded-[8px] bg-[#E5DDD5] p-3 dark:bg-[#0B141A]">
        <div className="w-full max-w-[260px] rounded-[10px] bg-white p-2.5 text-xs shadow-sm dark:bg-[#202C33]">
          {headerType !== "NONE" && (
            <div className="mb-1.5 rounded bg-slate-100 px-2 py-1.5 text-[10px] font-bold text-slate-600 dark:bg-slate-700 dark:text-slate-200">
              {headerType === "TEXT" ? headerText || "Header Text" : `[${headerType} ATTACHMENT]`}
            </div>
          )}
          <p className="whitespace-pre-wrap text-[11px] text-slate-900 dark:text-slate-100">
            {bodyText || "Message body preview..."}
          </p>
          {footerText.trim() && (
            <p className="mt-1 text-[10px] text-slate-500 dark:text-slate-400">{footerText}</p>
          )}
          {buttons.length > 0 && (
            <div className="mt-2 space-y-1 border-t border-slate-200 pt-1.5 dark:border-slate-600">
              {buttons.map((b, idx) => (
                <div
                  key={idx}
                  className="rounded py-1 text-center text-[11px] font-semibold text-[#00A884]"
                >
                  {b.text || b.type}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
