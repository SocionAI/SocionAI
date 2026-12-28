"use client";

import { PulseCard } from "@socion/ui";
import { FolderOpen } from "lucide-react";
import React, { useState } from "react";

const ASSET_TABS = [
  "SMS Template",
  "Email Template",
  "Media File",
  "WhatsApp",
  "Landing Pages",
  "Ads Media File",
] as const;

export function DigitalAssetsLibrarySection(): React.ReactElement {
  const [tab, setTab] = useState<(typeof ASSET_TABS)[number]>("WhatsApp");
  const [templateBody, setTemplateBody] = useState(
    "Hello {#var#}, thank you for connecting with SocionAI!",
  );
  const varCount = (templateBody.match(/\{#var#\}/g) || []).length;

  return (
    <PulseCard title="6-Tab Digital Assets Library">
      <div className="space-y-3 text-xs" data-testid="digital-assets-library-section">
        <div className="flex flex-wrap gap-1.5">
          {ASSET_TABS.map((t) => (
            <button
              key={t}
              type="button"
              onClick={() => setTab(t)}
              className={`rounded-lg px-3 py-1.5 font-semibold ${
                tab === t
                  ? "bg-teal-700 text-white"
                  : "border border-slate-200 text-slate-700 dark:border-slate-700 dark:text-slate-300"
              }`}
            >
              {t}
            </button>
          ))}
        </div>
        <div className="flex items-center justify-between text-slate-500">
          <span className="inline-flex items-center gap-1.5 font-semibold">
            <FolderOpen className="h-3.5 w-3.5" />
            Active Tab: {tab}
          </span>
          <span>Limit: 100 · Placeholders detected: {varCount}</span>
        </div>
        <textarea
          rows={3}
          value={templateBody}
          onChange={(e) => setTemplateBody(e.target.value)}
          className="w-full rounded-lg border px-3 py-2 dark:border-slate-700 dark:bg-slate-900"
        />
      </div>
    </PulseCard>
  );
}
