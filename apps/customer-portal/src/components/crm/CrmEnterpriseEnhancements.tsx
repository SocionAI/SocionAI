"use client";

import { PulseCard } from "@socion/ui";
import { FileText, Plus, Upload, X } from "lucide-react";
import React, { useState } from "react";

const PIPELINE_STAGES_20 = [
  "Lead",
  "Ringing No Answer",
  "Warm Leads",
  "Hot Leads",
  "Demo Done",
  "AutoSignup",
  "PIPELINE",
  "Closed Won",
  "TRIAL HOLD",
  "Demo Hold",
  "Hold",
  "Cold Leads",
  "Future Prospect",
  "Whatsapp leads",
  "International Leads",
  "Reseller Leads",
  "Language Barrier",
  "ClosedLost",
  "Junk Lead",
  "OPT OUT",
] as const;

export function CrmEnterpriseEnhancements(): React.ReactElement {
  const [activeStage, setActiveStage] = useState<string>("Warm Leads");
  const [showQuote, setShowQuote] = useState(false);
  const [showImport, setShowImport] = useState(false);
  const [importStep, setImportStep] = useState<1 | 2>(1);
  const [segmentName, setSegmentName] = useState("Default Inbound");
  const [newSegment, setNewSegment] = useState("");
  const [csvRowCount, setCsvRowCount] = useState<number>(0);

  const [productName, setProductName] = useState("SocionAI Growth Suite (Quarterly)");
  const [unitPrice, setUnitPrice] = useState<number>(7200);
  const [qty, setQty] = useState<number>(1);
  const [discountPct, setDiscountPct] = useState<number>(0);
  const [gstPct, setGstPct] = useState<number>(18);
  const [quoteStatus, setQuoteStatus] = useState<string | null>(null);

  const subtotal = unitPrice * qty * (1 - Math.min(60, Math.max(0, discountPct)) / 100);
  const gstAmount = subtotal * (gstPct / 100);
  const totalAmount = Math.round(subtotal + gstAmount);

  return (
    <div className="space-y-4" data-testid="crm-enterprise-enhancements">
      <PulseCard title="20-Stage Revenue Chevron Pipeline">
        <div className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs font-semibold text-slate-600 dark:text-slate-400">
              Active Stage: <strong className="text-teal-700">{activeStage}</strong>
            </span>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => setShowImport(true)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800"
              >
                <Upload className="h-3.5 w-3.5" />
                Import CSV Contacts
              </button>
              <button
                type="button"
                onClick={() => setShowQuote((v) => !v)}
                className="inline-flex items-center gap-1.5 rounded-lg bg-teal-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-teal-500"
              >
                <FileText className="h-3.5 w-3.5" />
                {showQuote ? "Hide GST Quotation" : "Add GST Quotation"}
              </button>
            </div>
          </div>

          <div className="flex flex-wrap gap-1.5">
            {PIPELINE_STAGES_20.map((stage, idx) => (
              <button
                key={stage}
                type="button"
                onClick={() => setActiveStage(stage)}
                className={`rounded-md px-2.5 py-1 text-[11px] font-semibold transition-colors ${
                  activeStage === stage
                    ? "bg-teal-700 text-white"
                    : "bg-slate-100 text-slate-700 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300"
                }`}
              >
                {idx + 1}. {stage}
              </button>
            ))}
          </div>
        </div>
      </PulseCard>

      {showQuote && (
        <PulseCard title="GST Quotation &amp; Invoice Builder">
          <div className="grid gap-3 md:grid-cols-5 text-xs">
            <label className="block font-semibold md:col-span-2">
              Product / Plan
              <input
                value={productName}
                onChange={(e) => setProductName(e.target.value)}
                className="mt-1 w-full rounded-lg border px-2.5 py-1.5 dark:border-slate-700 dark:bg-slate-900"
              />
            </label>
            <label className="block font-semibold">
              Unit Price
              <input
                type="number"
                value={unitPrice}
                onChange={(e) => setUnitPrice(Number(e.target.value) || 0)}
                className="mt-1 w-full rounded-lg border px-2.5 py-1.5 dark:border-slate-700 dark:bg-slate-900"
              />
            </label>
            <label className="block font-semibold">
              Qty / Discount %
              <div className="mt-1 flex gap-1.5">
                <input
                  type="number"
                  min={1}
                  value={qty}
                  onChange={(e) => setQty(Math.max(1, Number(e.target.value) || 1))}
                  className="w-1/2 rounded-lg border px-2 py-1.5 dark:border-slate-700 dark:bg-slate-900"
                />
                <input
                  type="number"
                  min={0}
                  max={60}
                  value={discountPct}
                  onChange={(e) => setDiscountPct(Number(e.target.value) || 0)}
                  className="w-1/2 rounded-lg border px-2 py-1.5 dark:border-slate-700 dark:bg-slate-900"
                />
              </div>
            </label>
            <label className="block font-semibold">
              GST %
              <input
                type="number"
                value={gstPct}
                onChange={(e) => setGstPct(Number(e.target.value) || 0)}
                className="mt-1 w-full rounded-lg border px-2.5 py-1.5 dark:border-slate-700 dark:bg-slate-900"
              />
            </label>
          </div>
          <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t pt-3 text-xs dark:border-slate-800">
            <div>
              Subtotal: <strong>{subtotal.toFixed(2)}</strong> · GST ({gstPct}%):{" "}
              <strong>{gstAmount.toFixed(2)}</strong> · Total: <strong>{totalAmount}</strong>
            </div>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => setQuoteStatus("Quotation PDF queued for Email delivery.")}
                className="rounded-lg border px-3 py-1.5 font-semibold hover:bg-slate-50 dark:border-slate-700"
              >
                Share via Email
              </button>
              <button
                type="button"
                onClick={() => setQuoteStatus("Quotation PDF queued for WhatsApp delivery.")}
                className="rounded-lg bg-emerald-600 px-3 py-1.5 font-semibold text-white hover:bg-emerald-500"
              >
                Share via WhatsApp
              </button>
            </div>
          </div>
          {quoteStatus && <p className="mt-2 text-xs text-emerald-600 font-semibold">{quoteStatus}</p>}
        </PulseCard>
      )}

      {showImport && (
        <div className="fixed inset-0 z-50 flex justify-end bg-black/40" onClick={() => setShowImport(false)}>
          <aside
            className="h-full w-full max-w-md bg-white p-5 shadow-2xl dark:bg-slate-900 space-y-4"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between border-b pb-3 dark:border-slate-800">
              <h3 className="text-sm font-bold">Imports Contact — Step {importStep} of 2</h3>
              <button type="button" onClick={() => setShowImport(false)}>
                <X className="h-4 w-4" />
              </button>
            </div>
            {importStep === 1 ? (
              <div className="space-y-3 text-xs">
                <label className="block font-semibold">
                  Select CSV File (Max 5 MB)
                  <input
                    type="file"
                    accept=".csv"
                    onChange={(e) => {
                      if (e.target.files?.[0]) setCsvRowCount(25);
                    }}
                    className="mt-1 block w-full"
                  />
                </label>
                {csvRowCount > 0 && <p className="text-emerald-600 font-semibold">Total Rows found: {csvRowCount}</p>}
                <label className="block font-semibold">
                  Select segment for this file
                  <div className="mt-1 flex gap-1.5">
                    <input
                      value={segmentName}
                      onChange={(e) => setSegmentName(e.target.value)}
                      className="flex-1 rounded-lg border px-2.5 py-1.5 dark:border-slate-700 dark:bg-slate-800"
                    />
                    <button
                      type="button"
                      onClick={() => {
                        if (newSegment.trim()) setSegmentName(newSegment.trim());
                      }}
                      className="rounded-lg border px-2 py-1.5"
                      title="Create segment"
                    >
                      <Plus className="h-4 w-4" />
                    </button>
                  </div>
                </label>
                <input
                  value={newSegment}
                  onChange={(e) => setNewSegment(e.target.value)}
                  placeholder="Or type new segment name..."
                  className="w-full rounded-lg border px-2.5 py-1.5 dark:border-slate-700 dark:bg-slate-800"
                />
                <button
                  type="button"
                  onClick={() => setImportStep(2)}
                  className="w-full rounded-lg bg-teal-700 py-2 font-bold text-white"
                >
                  Next &rarr;
                </button>
              </div>
            ) : (
              <div className="space-y-3 text-xs">
                <p>Ready to import {csvRowCount || 0} rows into segment <strong>{segmentName}</strong>.</p>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => setImportStep(1)}
                    className="flex-1 rounded-lg border py-2 font-semibold"
                  >
                    Back
                  </button>
                  <button
                    type="button"
                    onClick={() => setShowImport(false)}
                    className="flex-1 rounded-lg bg-emerald-600 py-2 font-bold text-white"
                  >
                    Confirm Import
                  </button>
                </div>
              </div>
            )}
          </aside>
        </div>
      )}
    </div>
  );
}
