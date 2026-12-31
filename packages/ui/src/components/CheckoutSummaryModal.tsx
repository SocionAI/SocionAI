"use client";

import React, { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import type { CheckoutPreviewResponse, EmiOption } from "@socion/ts-types";
import { apiRequest, ApiClientError } from "../api-client";
import { Button } from "./Button";

const IconX = () => (<svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2"><path d="M18 6 6 18M6 6l12 12" /></svg>);
const IconShield = ({ className = "h-4 w-4" }: { className?: string }) => (<svg viewBox="0 0 24 24" className={className} fill="none" stroke="currentColor" strokeWidth="2"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z" /><path d="m9 12 2 2 4-4" /></svg>);
const IconCheck = ({ className = "h-4 w-4" }: { className?: string }) => (<svg viewBox="0 0 24 24" className={className} fill="none" stroke="currentColor" strokeWidth="2"><circle cx="12" cy="12" r="10" /><path d="m9 12 2 2 4-4" /></svg>);
const IconAlert = ({ className = "h-4 w-4" }: { className?: string }) => (<svg viewBox="0 0 24 24" className={className} fill="none" stroke="currentColor" strokeWidth="2"><path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z" /><path d="M12 9v4M12 17h.01" /></svg>);
const IconCard = ({ className = "h-4 w-4" }: { className?: string }) => (<svg viewBox="0 0 24 24" className={className} fill="none" stroke="currentColor" strokeWidth="2"><rect x="2" y="5" width="20" height="14" rx="2" /><path d="M2 10h20" /></svg>);

export interface CheckoutSummaryModalProps {
  open: boolean;
  onClose: () => void;
  planCode: string;
  billingCycle: string;
  durationMonths?: number;
  provider: "mock" | "razorpay" | "stripe";
  countryCode?: string;
  accessToken: string | null;
  organizationId: string | null;
  onCheckoutStaged?: (result: Record<string, unknown>) => void;
}

export function CheckoutSummaryModal({
  open,
  onClose,
  planCode,
  billingCycle,
  durationMonths = 1,
  provider,
  countryCode = "IN",
  accessToken,
  organizationId,
  onCheckoutStaged,
}: CheckoutSummaryModalProps): React.ReactElement | null {
  const [mounted, setMounted] = useState(false);
  const [preview, setPreview] = useState<CheckoutPreviewResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [renewalMode, setRenewalMode] = useState<"AUTO_MANDATE" | "MANUAL">("AUTO_MANDATE");
  const [mandateMethod, setMandateMethod] = useState<"CARD" | "UPI_AUTOPAY" | "EMANDATE">("CARD");
  const [consentAccepted, setConsentAccepted] = useState(false);
  const [selectedEmi, setSelectedEmi] = useState<EmiOption | null>(null);

  useEffect(() => setMounted(true), []);

  useEffect(() => {
    if (!open || !organizationId) return;
    let cancelled = false;
    setLoading(true);
    setErrorMsg(null);
    setSelectedEmi(null);
    apiRequest<CheckoutPreviewResponse>("/api/v1/billing/checkout/preview", {
      method: "POST",
      accessToken,
      organizationId,
      body: {
        plan_code: planCode,
        billing_cycle: billingCycle,
        duration_months: durationMonths,
        payment_provider: provider,
        country_code: countryCode,
      },
    })
      .then((res) => {
        if (!cancelled) setPreview(res.data);
      })
      .catch((err) => {
        if (!cancelled) {
          setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to calculate checkout summary.");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [open, planCode, billingCycle, durationMonths, provider, countryCode, accessToken, organizationId]);

  const handleConfirm = async (): Promise<void> => {
    if (!preview || submitting) return;
    if (renewalMode === "AUTO_MANDATE" && !consentAccepted) {
      setErrorMsg("Please explicitly accept the recurring payment mandate disclosure.");
      return;
    }
    setSubmitting(true);
    setErrorMsg(null);
    try {
      const origin = typeof window !== "undefined" ? window.location.origin : "http://localhost:3000";
      const res = await apiRequest<Record<string, unknown>>("/api/v1/billing/checkout/start", {
        method: "POST",
        accessToken,
        organizationId,
        includeIdempotencyKey: true,
        body: {
          plan_code: planCode,
          billing_cycle: billingCycle,
          duration_months: durationMonths,
          payment_provider: provider,
          country_code: countryCode,
          renewal_mode: selectedEmi && !selectedEmi.supports_recurring ? "MANUAL" : renewalMode,
          mandate_method_type: renewalMode === "AUTO_MANDATE" ? mandateMethod : null,
          mandate_consent_accepted: renewalMode === "AUTO_MANDATE" ? consentAccepted : false,
          emi_plan_ref: selectedEmi?.plan_ref ?? null,
          success_url: `${origin}/billing?checkout=success`,
          cancel_url: `${origin}/billing?checkout=cancel`,
        },
      });
      onCheckoutStaged?.(res.data);
      onClose();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Checkout initiation failed.");
    } finally {
      setSubmitting(false);
    }
  };

  if (!open || !mounted) return null;

  return createPortal(
    <div
      className="fixed inset-0 z-[110] flex items-end justify-center bg-[#0F172A]/70 p-0 backdrop-blur-sm sm:items-center sm:p-4"
      role="presentation"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget && !submitting) onClose();
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Subscription checkout summary"
        className="max-h-[94dvh] w-full overflow-y-auto rounded-t-2xl border border-[#CBD5E1] bg-white p-5 text-[#0F172A] shadow-2xl dark:border-[#334155] dark:bg-[#0F172A] dark:text-[#F8FAFC] sm:max-w-2xl sm:rounded-2xl sm:p-6"
      >
        <div className="flex items-start justify-between border-b border-[#E2E8F0] pb-3 dark:border-[#334155]">
          <div>
            <p className="text-[11px] font-bold uppercase tracking-wider text-[#0F766E] dark:text-[#2DD4BF]">
              Transparent Billing Summary
            </p>
            <h2 className="mt-0.5 text-lg font-bold">
              {preview?.plan_name ?? planCode} ({billingCycle})
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close checkout modal"
            className="rounded-lg p-1.5 text-[#64748B] hover:bg-[#F1F5F9] dark:hover:bg-[#1E293B]"
          >
            <IconX />
          </button>
        </div>

        {loading && <p className="py-6 text-center text-sm text-[#64748B]">Calculating authoritative pricing...</p>}
        {errorMsg && (
          <div role="alert" className="mt-3 rounded-lg border border-[#EF4444]/40 bg-[#FEF2F2] p-3 text-xs text-[#991B1B] dark:bg-[#450A0A]/50 dark:text-[#FECACA]">
            {errorMsg}
          </div>
        )}

        {preview && !loading && (
          <div className="mt-4 space-y-4 text-sm">
            {/* Trial Eligibility Disclosure */}
            <div
              className={`rounded-xl border p-3 text-xs ${
                preview.trial_eligible
                  ? "border-[#10B981]/40 bg-[#ECFDF5] text-[#065F46] dark:bg-[#064E3B]/40 dark:text-[#A7F3D0]"
                  : "border-[#F59E0B]/40 bg-[#FFFBEB] text-[#78350F] dark:bg-[#451A03]/40 dark:text-[#FDE68A]"
              }`}
            >
              <div className="flex items-center gap-2 font-bold">
                {preview.trial_eligible ? <IconCheck className="h-4 w-4" /> : <IconAlert className="h-4 w-4" />}
                {preview.trial_eligible
                  ? `${preview.trial_duration_days}-Day Trial Eligible (Inside Month 1)`
                  : "Trial Not Eligible"}
              </div>
              <p className="mt-1">{preview.trial_rule_summary}</p>
              {preview.trial_block_reasons.map((r) => (
                <p key={r} className="mt-1 font-medium">• {r}</p>
              ))}
            </div>

            {/* Pricing Breakdown: Month 1 vs Month 2+ */}
            <div className="rounded-xl border border-[#CBD5E1] bg-[#F8FAFC] p-4 dark:border-[#334155] dark:bg-[#1E293B]/60">
              <div className="flex justify-between py-1 text-xs">
                <span>Original monthly subscription price</span>
                <span className="font-semibold">{preview.currency} {preview.original_price}</span>
              </div>
              {preview.promo_eligible && (
                <div className="flex justify-between py-1 text-xs font-semibold text-[#0F766E] dark:text-[#2DD4BF]">
                  <span>Introductory discount ({preview.promo_discount_percent}% off Month 1 only)</span>
                  <span>- {preview.currency} {preview.discount_amount}</span>
                </div>
              )}
              <div className="flex justify-between py-1 text-xs">
                <span>Applicable tax ({preview.tax_rate_percent}%)</span>
                <span>{preview.currency} {preview.tax_amount}</span>
              </div>
              <div className="mt-2 flex justify-between border-t border-[#CBD5E1] pt-2 text-base font-bold dark:border-[#334155]">
                <span>First-month payable today</span>
                <span>{preview.currency} {preview.first_month_payable_amount}</span>
              </div>
              <div className="mt-2 rounded-lg border border-[#0F766E]/30 bg-white p-2.5 text-xs dark:bg-[#0F172A]">
                <p className="font-bold text-[#0F172A] dark:text-white">
                  From Month 2 onward (full regular price): {preview.currency} {preview.recurring_payment_amount} / {preview.billing_cycle.toLowerCase()}
                </p>
                <p className="mt-0.5 text-[#475569] dark:text-[#94A3B8]">
                  Next billing date: {new Date(preview.next_billing_date).toLocaleDateString()} · 80% discount applies to Month 1 only.
                </p>
              </div>
            </div>

            {/* Recurring Mandate vs Manual Renewal */}
            <div className="space-y-2">
              <p className="text-xs font-bold uppercase tracking-wider text-[#475569] dark:text-[#94A3B8]">
                Renewal & Payment Authorization
              </p>
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                <button
                  type="button"
                  onClick={() => setRenewalMode("AUTO_MANDATE")}
                  className={`rounded-xl border p-3 text-left text-xs ${
                    renewalMode === "AUTO_MANDATE"
                      ? "border-[#0F766E] bg-[#F0FDFA] dark:bg-[#134E4A]/30"
                      : "border-[#CBD5E1] dark:border-[#334155]"
                  }`}
                >
                  <p className="font-bold">Authorized Recurring Mandate</p>
                  <p className="mt-0.5 text-[#475569] dark:text-[#94A3B8]">
                    Card / UPI AutoPay / Bank e-Mandate. Activated only after provider bank auth callback.
                  </p>
                </button>
                <button
                  type="button"
                  onClick={() => setRenewalMode("MANUAL")}
                  className={`rounded-xl border p-3 text-left text-xs ${
                    renewalMode === "MANUAL"
                      ? "border-[#0F766E] bg-[#F0FDFA] dark:bg-[#134E4A]/30"
                      : "border-[#CBD5E1] dark:border-[#334155]"
                  }`}
                >
                  <p className="font-bold">Manual Renewal (No Auto-Debit)</p>
                  <p className="mt-0.5 text-[#475569] dark:text-[#94A3B8]">
                    Pay each renewal invoice manually before due date. No mandate created.
                  </p>
                </button>
              </div>

              {renewalMode === "AUTO_MANDATE" && (
                <div className="space-y-2 rounded-xl border border-[#CBD5E1] p-3 text-xs dark:border-[#334155]">
                  <div className="flex flex-wrap gap-2">
                    {(["CARD", "UPI_AUTOPAY", "EMANDATE"] as const).map((m) => {
                      const cap = preview.payment_methods.find((pm) => pm.method_code === m);
                      const available = cap ? cap.available : m === "CARD";
                      return (
                        <button
                          key={m}
                          type="button"
                          disabled={!available}
                          onClick={() => setMandateMethod(m)}
                          title={cap?.reason ?? undefined}
                          className={`rounded-lg border px-3 py-1.5 font-semibold disabled:opacity-40 ${
                            mandateMethod === m
                              ? "border-[#0F766E] bg-[#0F766E] text-white"
                              : "border-[#CBD5E1] dark:border-[#334155]"
                          }`}
                        >
                          {m === "UPI_AUTOPAY" ? "UPI AutoPay" : m === "EMANDATE" ? "Bank e-Mandate" : "Card Mandate"}
                        </button>
                      );
                    })}
                  </div>
                  <label className="flex items-start gap-2 pt-1">
                    <input
                      type="checkbox"
                      checked={consentAccepted}
                      onChange={(e) => setConsentAccepted(e.target.checked)}
                      className="mt-0.5"
                    />
                    <span>
                      I explicitly authorize recurring debits up to{" "}
                      <strong>{preview.currency} {preview.recurring_payment_amount}</strong> per{" "}
                      {preview.billing_cycle.toLowerCase()} starting{" "}
                      {new Date(preview.next_billing_date).toLocaleDateString()}. I can revoke this
                      mandate anytime from Billing Settings.
                    </span>
                  </label>
                </div>
              )}
            </div>

            {/* Provider-confirmed EMI Options */}
            {preview.emi_options.length > 0 && (
              <div className="space-y-2">
                <p className="text-xs font-bold uppercase tracking-wider text-[#475569] dark:text-[#94A3B8]">
                  Available Installment / EMI Options (One-Time Payment Only)
                </p>
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  {preview.emi_options.map((opt) => (
                    <button
                      key={opt.plan_ref}
                      type="button"
                      onClick={() => setSelectedEmi(selectedEmi?.plan_ref === opt.plan_ref ? null : opt)}
                      className={`rounded-xl border p-3 text-left text-xs ${
                        selectedEmi?.plan_ref === opt.plan_ref
                          ? "border-[#0F766E] bg-[#F0FDFA] dark:bg-[#134E4A]/30"
                          : "border-[#CBD5E1] dark:border-[#334155]"
                      }`}
                    >
                      <div className="flex items-center justify-between font-bold">
                        <span>{opt.tenure_months} Months · {opt.currency} {opt.monthly_installment_amount}/mo</span>
                        <span className="rounded bg-[#0F766E]/10 px-1.5 py-0.5 text-[10px] text-[#0F766E] dark:text-[#2DD4BF]">
                          {opt.is_no_cost_emi ? "No-Cost EMI" : `${opt.interest_rate_percent}% p.a.`}
                        </span>
                      </div>
                      <p className="mt-1 text-[#475569] dark:text-[#94A3B8]">
                        {opt.issuer_name} · Total payable: {opt.currency} {opt.total_payable_amount}
                      </p>
                      {opt.is_sandbox && (
                        <p className="mt-0.5 text-[10px] font-semibold text-[#B45309]">Sandbox preview offer</p>
                      )}
                      {!opt.supports_recurring && (
                        <p className="mt-0.5 text-[10px] text-[#64748B]">Does not auto-renew future cycles.</p>
                      )}
                    </button>
                  ))}
                </div>
              </div>
            )}

            <p className="text-[11px] text-[#475569] dark:text-[#94A3B8]">{preview.renewal_terms}</p>

            <div className="flex flex-wrap items-center justify-end gap-2 border-t border-[#E2E8F0] pt-3 dark:border-[#334155]">
              <Button type="button" variant="secondary" onClick={onClose} disabled={submitting}>
                Cancel
              </Button>
              <Button
                type="button"
                loading={submitting}
                loadingLabel="Staging checkout..."
                icon={renewalMode === "AUTO_MANDATE" ? <IconShield className="h-4 w-4" /> : <IconCard className="h-4 w-4" />}
                onClick={() => void handleConfirm()}
              >
                Proceed to Payment Authorization
              </Button>
            </div>
          </div>
        )}
      </div>
    </div>,
    document.body,
  );
}
