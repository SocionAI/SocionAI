"use client";

import { PulseCard } from "@socion/ui";
import React from "react";

export interface StudioSeoTabProps {
  seoContentType: string;
  setSeoContentType: (value: string) => void;
  topic: string;
  setTopic: (value: string) => void;
  busy: boolean;
  onGenerateSeo: () => void;
}

export function StudioSeoTab({
  seoContentType,
  setSeoContentType,
  topic,
  setTopic,
  busy,
  onGenerateSeo,
}: StudioSeoTabProps): React.ReactElement {
  return (
    <PulseCard
      title="SEO, Advertising & WhatsApp Template Suggestions"
      eyebrow="WhatsApp Outputs Are Editable Drafts Only — Require Meta Business Template Approval Before Broadcast"
      data-testid="ai-seo-studio-card"
      hint={{
        what: "Displays and manages seo, advertising & whatsapp template suggestions controls, records, and operational status.",
        when: "Updates automatically on load and after mutations or background syncs.",
        why: "Centralizes seo, advertising & whatsapp template suggestions governance and day-to-day workflow execution.",
        formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
      }}
    >
      <div className="grid gap-4 md:grid-cols-3">
        <div>
          <label className="mb-1 block text-xs font-bold uppercase">Copy Format</label>
          <select
            value={seoContentType}
            onChange={(e) => setSeoContentType(e.target.value)}
            data-testid="ai-seo-type-select"
            className="w-full rounded-[6px] border border-[#D4C8BE] px-3 py-2 text-sm dark:border-[#334155] dark:bg-[var(--brand-ink)] dark:text-white"
          >
            <option value="SEO_COPY">SEO Metadata & Landing Copy</option>
            <option value="ADVERTISING_COPY">Google Ads & Paid Social Copy</option>
            <option value="PRODUCT_DESCRIPTION">Product Description</option>
            <option value="SERVICE_DESCRIPTION">Service Description</option>
            <option value="WHATSAPP_DRAFT">WhatsApp Broadcast / Reply Draft Suggestion</option>
          </select>
        </div>
        <div className="md:col-span-2">
          <label className="mb-1 block text-xs font-bold uppercase">Topic / Offering Details</label>
          <input
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            className="w-full rounded-[6px] border border-[#D4C8BE] px-3 py-2 text-sm dark:border-[#334155] dark:bg-[var(--brand-ink)] dark:text-white"
          />
        </div>
      </div>
      {seoContentType === "WHATSAPP_DRAFT" && (
        <p className="mt-3 rounded bg-[#FFF4E5] px-3 py-2 text-xs font-semibold text-[#B25E09]">
          WhatsApp Policy Notice: Generated copy is strictly an editable draft or template suggestion. Business-initiated broadcasts still require Meta WhatsApp template approval and prepaid wallet confirmation.
        </p>
      )}
      <button
        type="button"
        disabled={busy}
        onClick={onGenerateSeo}
        data-testid="ai-generate-seo-btn"
        className="mt-4 rounded-[6px] bg-[var(--brand-primary)] px-4 py-2 text-sm font-bold text-white"
      >
        Generate Marketing Draft
      </button>
    </PulseCard>
  );
}
