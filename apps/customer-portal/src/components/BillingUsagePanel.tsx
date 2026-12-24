"use client";

import type {
  BillingProfile,
  Invoice,
  Subscription,
  SubscriptionPlan,
  UsageSummary,
} from "@damco/ts-types";
import { apiRequest, ApiClientError, PulseCard, StatusBadge } from "@damco/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
import { useCustomerSessionStore } from "@/store/session";

export function BillingUsagePanel(): React.ReactElement {
  const accessToken = useCustomerSessionStore((s) => s.accessToken);
  const user = useCustomerSessionStore((s) => s.user);
  const activeOrgId = useCustomerSessionStore((s) => s.activeOrgId);
  const queryClient = useQueryClient();

  const [couponCode, setCouponCode] = useState("");
  const [legalNameInput, setLegalNameInput] = useState("");
  const [billingEmailInput, setBillingEmailInput] = useState("");
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const plansQuery = useQuery({
    queryKey: ["public-plans"],
    queryFn: async () => (await apiRequest<SubscriptionPlan[]>("/api/v1/plans")).data,
  });

  const subQuery = useQuery({
    queryKey: ["customer-subscription", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<Subscription | null>("/api/v1/subscriptions/current", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const usageQuery = useQuery({
    queryKey: ["customer-usage-summary", activeOrgId, user?.id, subQuery.data?.id],
    enabled: Boolean(user && activeOrgId && subQuery.data),
    queryFn: async () =>
      (
        await apiRequest<UsageSummary>("/api/v1/usage/summary", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const profileQuery = useQuery({
    queryKey: ["customer-billing-profile", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<BillingProfile | null>("/api/v1/billing/profile", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const invoicesQuery = useQuery({
    queryKey: ["customer-invoices", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<Invoice[]>("/api/v1/invoices", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const handleCheckout = async (plan: SubscriptionPlan): Promise<void> => {
    if (!user || !activeOrgId) return;
    setFeedback(null);
    setErrorMsg(null);
    try {
      await apiRequest<Record<string, unknown>>("/api/v1/subscriptions/checkout", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        includeIdempotencyKey: true,
        body: {
          plan_code: plan.code,
          billing_cycle: plan.billing_cycle,
          coupon_code: couponCode.trim() ? couponCode.trim().toUpperCase() : undefined,
          payment_provider: "mock",
          success_url: "http://localhost:3001/?checkout=success",
          cancel_url: "http://localhost:3001/?checkout=cancelled",
        },
      });
      setFeedback(`Subscribed cleanly to "${plan.name}" via Sandbox Payment Gateway.`);
      await queryClient.invalidateQueries({ queryKey: ["customer-subscription", activeOrgId] });
      await queryClient.invalidateQueries({ queryKey: ["customer-usage-summary", activeOrgId] });
      await queryClient.invalidateQueries({ queryKey: ["customer-invoices", activeOrgId] });
      await queryClient.invalidateQueries({ queryKey: ["customer-billing-profile", activeOrgId] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Checkout failed");
    }
  };

  const handleUpdateBillingProfile = async (
    e: React.FormEvent<HTMLFormElement>
  ): Promise<void> => {
    e.preventDefault();
    if (!user || !activeOrgId) return;
    setFeedback(null);
    setErrorMsg(null);
    try {
      await apiRequest<BillingProfile>("/api/v1/billing/profile", {
        method: "PATCH",
        accessToken,
        organizationId: activeOrgId,
        body: {
          legal_name: legalNameInput.trim() || undefined,
          billing_email: billingEmailInput.trim() || undefined,
        },
      });
      setFeedback("Billing profile saved.");
      await queryClient.invalidateQueries({ queryKey: ["customer-billing-profile", activeOrgId] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to save billing profile");
    }
  };

  const handleCancelSubscription = async (): Promise<void> => {
    if (!user || !activeOrgId) return;
    setFeedback(null);
    setErrorMsg(null);
    try {
      await apiRequest<Subscription>("/api/v1/subscriptions/cancel", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: { reason: "Customer portal cancellation", immediate: false },
      });
      setFeedback("Subscription scheduled to cancel at period end.");
      await queryClient.invalidateQueries({ queryKey: ["customer-subscription", activeOrgId] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Cancellation failed");
    }
  };

  return (
    <div className="space-y-6">
      {feedback && (
        <div
          data-testid="billing-feedback"
          className="rounded-[6px] bg-[#100D08] px-4 py-2.5 text-sm font-bold text-white dark:bg-[#FBEEDB] dark:text-[#100D08]"
        >
          {feedback}
        </div>
      )}
      {errorMsg && (
        <div
          data-testid="billing-error"
          className="rounded-[6px] bg-[#E32200] px-4 py-2.5 text-sm font-bold text-white"
        >
          {errorMsg}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <PulseCard
          eyebrow="ACTIVE SUBSCRIPTION"
          title={subQuery.data?.plan_name || "No Active Plan Selected"}
          actions={
            subQuery.data ? (
              <StatusBadge status={subQuery.data.status} />
            ) : (
              <StatusBadge status="PENDING" />
            )
          }
        
        hint={{
          what: "Displays and manages active subscription controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes active subscription governance and day-to-day workflow execution.",
        }}
      >
          {subQuery.data ? (
            <div className="space-y-3 text-sm" data-testid="current-subscription-card">
              <div className="flex justify-between">
                <span className="opacity-75">Plan Code</span>
                <span className="font-mono font-bold">{subQuery.data.plan_code}</span>
              </div>
              <div className="flex justify-between">
                <span className="opacity-75">Cycle Price</span>
                <span className="font-bold">
                  {subQuery.data.currency} {subQuery.data.unit_price} / {subQuery.data.billing_cycle}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="opacity-75">Cancel at Period End</span>
                <span>{subQuery.data.cancel_at_period_end ? "Yes" : "No"}</span>
              </div>
              {!subQuery.data.cancel_at_period_end && (
                <button
                  type="button"
                  data-testid="cancel-sub-btn"
                  onClick={() => void handleCancelSubscription()}
                  className="mt-2 rounded-[6px] border border-[#E32200] px-3 py-1.5 text-xs font-bold uppercase text-[#E32200] hover:bg-[#E32200] hover:text-white"
                >
                  Cancel at Period End
                </button>
              )}
            </div>
          ) : (
            <p className="text-sm opacity-75">
              Choose a commercial plan below to unlock multi-business creation and AI quotas.
            </p>
          )}
        </PulseCard>

        <PulseCard variant="cream" eyebrow="FINOPS USAGE LEDGER" title="Entitlement & Quota Summary"
        hint={{
          what: "Displays and manages entitlement & quota summary controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes entitlement & quota summary governance and day-to-day workflow execution.",
          formula: "Net Total = SUM(Settled Line Items) - SUM(Applied Credits / Discounts)",
        }}
      >
          {usageQuery.data ? (
            <ul className="space-y-2 text-sm" data-testid="usage-summary-list">
              {usageQuery.data.items.map((item) => (
                <li
                  key={item.feature_key}
                  className="flex items-center justify-between rounded-[6px] border border-[#100D08]/15 bg-white px-3 py-2 dark:border-white/15 dark:bg-[#100D08]"
                >
                  <span className="font-mono font-bold">{item.feature_key}</span>
                  <span>
                    {item.consumed} / {item.is_unlimited ? "∞" : (item.allowance ?? 0)}
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm opacity-75">Subscribe to a plan to view live metered usage.</p>
          )}
        </PulseCard>
      </div>

      <PulseCard
        eyebrow="SUBSCRIPTION CATALOGUE"
        title="Available Commercial Plans"
        actions={
          <input
            type="text"
            data-testid="checkout-coupon-input"
            value={couponCode}
            onChange={(e) => setCouponCode(e.target.value)}
            placeholder="Promo code (e.g. DAMCO25)"
            className="rounded-[6px] border border-[#100D08]/25 bg-white px-3 py-1.5 text-xs font-bold uppercase dark:border-white/25 dark:bg-[#100D08]"
          />
        }
      
        hint={{
          what: "Displays and manages available commercial plans controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes available commercial plans governance and day-to-day workflow execution.",
        }}
      >
        <div className="grid gap-4 md:grid-cols-3" data-testid="available-plans-grid">
          {(plansQuery.data ?? []).map((plan) => (
            <div
              key={plan.id}
              data-testid={`plan-card-${plan.code}`}
              className="flex flex-col justify-between rounded-[10px] border border-[#100D08]/20 p-4 dark:border-white/20"
            >
              <div>
                <div className="flex items-center justify-between">
                  <span className="font-mono text-xs font-bold text-[#E32200]">{plan.code}</span>
                  <StatusBadge status={plan.plan_type} />
                </div>
                <h3 className="font-heading mt-1 text-lg font-bold">{plan.name}</h3>
                <p className="mt-1 text-2xl font-bold">
                  {plan.currency} {plan.price}
                  <span className="text-xs font-normal opacity-75"> / {plan.billing_cycle}</span>
                </p>
                <p className="mt-2 text-xs opacity-80">{plan.description}</p>
              </div>
              <button
                type="button"
                data-testid={`subscribe-plan-${plan.code}`}
                onClick={() => void handleCheckout(plan)}
                className="mt-4 w-full rounded-[6px] bg-[#E32200] px-4 py-2 text-xs font-bold uppercase tracking-wider text-white hover:bg-[#94122C]"
              >
                Activate {plan.trial_days > 0 ? `(${plan.trial_days}d Trial)` : "Plan"}
              </button>
            </div>
          ))}
          {!plansQuery.isLoading && (plansQuery.data ?? []).length === 0 && (
            <p className="text-sm opacity-75">No public plans published by Platform Admin yet.</p>
          )}
        </div>
      </PulseCard>

      <div className="grid gap-6 lg:grid-cols-2">
        <PulseCard eyebrow="TAX & ENTITY" title="Billing Profile"
        hint={{
          what: "Displays and manages billing profile controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes billing profile governance and day-to-day workflow execution.",
          formula: "Net Total = SUM(Settled Line Items) - SUM(Applied Credits / Discounts)",
        }}
      >
          <form onSubmit={handleUpdateBillingProfile} className="space-y-3">
            <input
              type="text"
              data-testid="billing-legal-name-input"
              value={legalNameInput}
              onChange={(e) => setLegalNameInput(e.target.value)}
              placeholder={profileQuery.data?.legal_name || "Legal Entity Name"}
              className="w-full rounded-[6px] border border-[#100D08]/25 bg-white px-3 py-2 text-sm dark:border-white/25 dark:bg-[#100D08]"
            />
            <input
              type="email"
              data-testid="billing-email-input"
              value={billingEmailInput}
              onChange={(e) => setBillingEmailInput(e.target.value)}
              placeholder={profileQuery.data?.billing_email || "ap@company.com"}
              className="w-full rounded-[6px] border border-[#100D08]/25 bg-white px-3 py-2 text-sm dark:border-white/25 dark:bg-[#100D08]"
            />
            <button
              type="submit"
              data-testid="save-billing-profile-submit"
              className="rounded-[6px] bg-[#100D08] px-4 py-2 text-xs font-bold uppercase text-white hover:bg-[#E32200] dark:bg-[#E32200]"
            >
              Update Billing Profile
            </button>
          </form>
        </PulseCard>

        <PulseCard eyebrow="LEDGER" title="Invoices"
        hint={{
          what: "Displays and manages invoices controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes invoices governance and day-to-day workflow execution.",
          formula: "Net Total = SUM(Settled Line Items) - SUM(Applied Credits / Discounts)",
        }}
      >
          <ul className="space-y-2 text-sm" data-testid="invoices-list">
            {(invoicesQuery.data ?? []).map((inv) => (
              <li
                key={inv.id}
                className="flex items-center justify-between gap-3 rounded-[var(--gbs-radius-control)] border border-[var(--gbs-border)] px-3 py-2"
              >
                <div className="min-w-0">
                  <div className="break-all font-mono font-bold">{inv.invoice_number}</div>
                  <div className="text-xs opacity-75">
                    {inv.currency} {inv.total_amount}
                  </div>
                </div>
                <StatusBadge status={inv.status} className="shrink-0" />
              </li>
            ))}
            {(invoicesQuery.data ?? []).length === 0 && (
              <li className="text-xs opacity-70">No invoices generated yet.</li>
            )}
          </ul>
        </PulseCard>
      </div>
    </div>
  );
}
