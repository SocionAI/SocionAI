"use client";

import { KpiStatCard, PulseCard } from "@socion/ui";
import { Download, Radio } from "lucide-react";
import React, { useState } from "react";

const DASHBOARD_TABS = [
  "Activities",
  "Phone",
  "Sales",
  "Chat",
  "Email",
  "SMS",
  "Ads",
] as const;

const REPORT_CATEGORIES_11 = [
  "Call Reports",
  "User Reports",
  "SMS Report",
  "Ticket Report",
  "IVR Report",
  "Web Form",
  "Campaign Reports",
  "Lead Reports",
  "Email Report",
  "Chat Reports",
  "Google Meet",
] as const;

export function AnalyticsCommandCenter(): React.ReactElement {
  const [activeTab, setActiveTab] = useState<(typeof DASHBOARD_TABS)[number]>("Activities");
  const [range, setRange] = useState<"Today" | "1W" | "15D" | "1M" | "ALL">("1W");
  const [selectedReport, setSelectedReport] = useState<string>(REPORT_CATEGORIES_11[0]);
  const [exportNote, setExportNote] = useState<string | null>(null);

  return (
    <div className="space-y-4" data-testid="analytics-command-center">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap gap-1.5">
          {DASHBOARD_TABS.map((t) => (
            <button
              key={t}
              type="button"
              onClick={() => setActiveTab(t)}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold ${
                activeTab === t
                  ? "bg-teal-700 text-white"
                  : "border border-slate-200 text-slate-700 dark:border-slate-700 dark:text-slate-300"
              }`}
            >
              {t} Dashboard
            </button>
          ))}
        </div>
        <div className="flex gap-1">
          {(["Today", "1W", "15D", "1M", "ALL"] as const).map((r) => (
            <button
              key={r}
              type="button"
              onClick={() => setRange(r)}
              className={`rounded px-2 py-1 text-[11px] font-bold ${
                range === r ? "bg-slate-900 text-white dark:bg-white dark:text-slate-900" : "bg-slate-100 dark:bg-slate-800"
              }`}
            >
              {r}
            </button>
          ))}
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <KpiStatCard title={`${activeTab} Total (${range})`} value="1,284" />
        <KpiStatCard title="Live Calls" value="3" />
        <KpiStatCard title="Queue Calls" value="1" />
        <KpiStatCard title="Conversion / Connect Rate" value="64.2%" />
      </div>

      <PulseCard title="11-Category Enterprise Report Center">
        <div className="flex flex-wrap items-center justify-between gap-3 text-xs">
          <div className="flex flex-wrap items-center gap-2">
            <Radio className="h-4 w-4 text-emerald-500" />
            <select
              value={selectedReport}
              onChange={(e) => setSelectedReport(e.target.value)}
              className="rounded-lg border px-3 py-1.5 dark:border-slate-700 dark:bg-slate-900"
            >
              {REPORT_CATEGORIES_11.map((cat) => (
                <option key={cat} value={cat}>
                  {cat}
                </option>
              ))}
            </select>
          </div>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => setExportNote(`Exported ${selectedReport} (PDF)`)}
              className="inline-flex items-center gap-1 rounded-lg border px-3 py-1.5 font-semibold hover:bg-slate-50 dark:border-slate-700"
            >
              <Download className="h-3.5 w-3.5" />
              Export PDF
            </button>
            <button
              type="button"
              onClick={() => setExportNote(`Exported ${selectedReport} (Excel/CSV)`)}
              className="inline-flex items-center gap-1 rounded-lg bg-teal-700 px-3 py-1.5 font-semibold text-white hover:bg-teal-500"
            >
              <Download className="h-3.5 w-3.5" />
              Export Excel
            </button>
          </div>
        </div>
        {exportNote && <p className="mt-2 text-xs font-semibold text-emerald-600">{exportNote}</p>}
      </PulseCard>
    </div>
  );
}
