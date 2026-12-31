"use client";

import type {
  BillingProfile,
  Invoice,
  PaymentMandate,
  Subscription,
  SubscriptionPlan,
  UsageSummary,
} from "@socion/ts-types";
import {
  apiRequest,
  ApiClientError,
  Button,
  CheckoutSummaryModal,
  ConfirmDialog,
  ErrorState,
  MandateManagerCard,
  PulseCard,
  SkeletonLoader,
  StatusBadge,
} from "@socion/ui";
import { CreditCard, Save } from "lucide-react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useEffect, useState } from "react";
import { useCustomerSessionStore } from "@/store/session";
import { readPricingIntent } from "@/utils/session-destination";

export function BillingUsagePanel(): React.ReactElement {
  const accessToken = useCustomerSessionStore((s) => s.accessToken);
  const user = useCustomerSessionStore((s) => s.user);
  const activeOrgId = useCustomerSessionStore((s) => s.activeOrgId);
  const organizations = useCustomerSessionStore((s) => s.organizations);
  const activeOrg = organizations.find((o) => o.organization_id === activeOrgId) ?? null;
  const canManageBilling = !activeOrg || activeOrg.role === "OWNER" || activeOrg.role === "ADMIN";
  const queryClient = useQueryClient();

  const [couponCode, setCouponCode] = useState("");
  const [selectedProvider, setSelectedProvider] = useState<"stripe" | "razorpay">("stripe");
  const [legalNameInput, setLegalNameInput] = useState("");
  const [billingEmailInput, setBillingEmailInput] = useState("");
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [busyPlanCode, setBusyPlanCode] = useState<string | null>(null);
  const [isCancelling, setIsCancelling] = useState(false);
  const [isSavingProfile, setIsSavingProfile] = useState(false);
  const [showCancelConfirm, setShowCancelConfirm] = useState(false);
  const [previewPlan, setPreviewPlan] = useState<SubscriptionPlan | null>(null);
  const [pricingIntent] = useState(() =>
    typeof window === "undefined" ? null : readPricingIntent(new URLSearchParams(window.location.search)),
  );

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

  useEffect(() => {
    if (profileQuery.data?.legal_name && !legalNameInput) {
      setLegalNameInput(profileQuery.data.legal_name);
    }
    if (profileQuery.data?.billing_email && !billingEmailInput) {
      setBillingEmailInput(profileQuery.data.billing_email);
    }
  }, [billingEmailInput, legalNameInput, profileQuery.data?.billing_email, profileQuery.data?.legal_name]);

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

  const mandatesQuery = useQuery({
    queryKey: ["customer-mandates", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<PaymentMandate[]>("/api/v1/billing/mandates", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const handleCheckout = async (plan: SubscriptionPlan): Promise<void> => {
    if (!user || !activeOrgId || !canManageBilling) return;
    setPreviewPlan(plan);
    void couponCode;
    void setBusyPlanCode;
  };

  const handleUpdateBillingProfile = async (
    e: React.FormEvent<HTMLFormElement>
  ): Promise<void> => {
    e.preventDefault();
    if (!user || !activeOrgId || !canManageBilling || isSavingProfile) return;
    setIsSavingProfile(true);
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
    } finally {
      setIsSavingProfile(false);
    }
  };

  const handleCancelSubscription = async (): Promise<void> => {
    if (!user || !activeOrgId || !canManageBilling || isCancelling) return;
    setIsCancelling(true);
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
      setShowCancelConfirm(false);
      await queryClient.invalidateQueries({ queryKey: ["customer-subscription", activeOrgId] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Cancellation failed");
      setShowCancelConfirm(false);
    } finally {
      setIsCancelling(false);
    }
  };

  return (
    <div className="space-y-6">
      {feedback && (
        <div
          role="status"
          data-testid="billing-feedback"
          className="rounded-[6px] border border-emerald-300 bg-[#E6F4EA] px-4 py-2.5 text-sm font-bold text-[#137333] dark:border-emerald-500/40 dark:bg-emerald-950/40 dark:text-emerald-200"
        >
          {feedback}
        </div>
      )}
      {errorMsg && (
        <div
          role="alert"
          data-testid="billing-error"
          className="rounded-[6px] border border-red-300 bg-red-50 px-4 py-2.5 text-sm font-bold text-red-900 dark:border-red-500/40 dark:bg-red-950/50 dark:text-red-200"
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
          {subQuery.isLoading ? (
            <SkeletonLoader lines={3} />
          ) : subQuery.isError ? (
            <ErrorState
              title="Unable to load subscription"
              message="Retry fetching your current subscription status."
              onRetry={() => void subQuery.refetch()}
            />
          ) : subQuery.data ? (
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
              {canManageBilling && !subQuery.data.cancel_at_period_end && (
                <button
                  type="button"
                  data-testid="cancel-sub-btn"
                  disabled={isCancelling}
                  onClick={() => setShowCancelConfirm(true)}
                  className="mt-2 min-h-11 rounded-[6px] border border-[var(--brand-primary)] px-4 py-2 text-xs font-bold uppercase text-[var(--brand-primary)] hover:bg-[var(--brand-primary)] hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--brand-primary)] disabled:opacity-50 dark:border-[#2DD4BF] dark:text-[#2DD4BF] dark:hover:bg-[var(--brand-primary)] dark:hover:text-white dark:focus-visible:ring-[#2DD4BF]"
                >
                  {isCancelling ? "Cancelling..." : "Cancel at Period End"}
                </button>
              )}
            </div>
          ) : (
            <p className="text-sm opacity-75">
              Choose a commercial plan below to unlock multi-business creation and AI quotas.
            </p>
          )}
        </PulseCard>

        <PulseCard eyebrow="FINOPS USAGE LEDGER" title="Entitlement & Quota Summary"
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
                  className="flex items-center justify-between rounded-[6px] border border-[var(--brand-ink)]/15 bg-white px-3 py-2 dark:border-white/15 dark:bg-[var(--brand-ink)]"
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
          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="Payment provider"
              data-testid="checkout-provider-select"
              value={selectedProvider}
              onChange={(e) => setSelectedProvider(e.target.value as "stripe" | "razorpay")}
              className="min-h-11 rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-xs font-bold uppercase focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--brand-primary)] dark:border-white/25 dark:bg-[var(--brand-ink)] dark:focus-visible:ring-[#2DD4BF]"
            >
              <option value="stripe">Stripe</option>
              <option value="razorpay">Razorpay</option>
            </select>
            <input
              type="text"
              aria-label="Promo code"
              data-testid="checkout-coupon-input"
              value={couponCode}
              onChange={(e) => setCouponCode(e.target.value)}
              placeholder="Promo code (e.g. SOCION25)"
              className="min-h-11 rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-xs font-bold uppercase focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--brand-primary)] dark:border-white/25 dark:bg-[var(--brand-ink)] dark:focus-visible:ring-[#2DD4BF]"
            />
          </div>
        }
      
        hint={{
          what: "Displays and manages available commercial plans controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes available commercial plans governance and day-to-day workflow execution.",
        }}
      >
        {plansQuery.isLoading ? (
          <SkeletonLoader lines={4} />
        ) : plansQuery.isError ? (
          <ErrorState
            title="Unable to load plans"
            message="Retry fetching available subscription plans."
            onRetry={() => void plansQuery.refetch()}
          />
        ) : (
        <div className="grid gap-4 md:grid-cols-3" data-testid="available-plans-grid">
          {(plansQuery.data ?? [])
            .filter((p) => !p.code.toUpperCase().startsWith("E2E_") && !p.name.toUpperCase().startsWith("E2E "))
            .map((plan) => {
              const isPreselected = pricingIntent?.plan === plan.code &&
                (!pricingIntent.cycle || pricingIntent.cycle === plan.billing_cycle);
              return (
            <div
              key={plan.id}
              data-testid={`plan-card-${plan.code}`}
              data-selected={isPreselected ? "true" : "false"}
              className={`flex flex-col justify-between rounded-[10px] border p-4 ${
                isPreselected
                  ? "border-[var(--brand-primary)] ring-2 ring-[var(--brand-primary)]/30 dark:border-[#2DD4BF] dark:ring-[#2DD4BF]/30"
                  : "border-[var(--brand-ink)]/20 dark:border-white/20"
              }`}
            >
              <div>
                <div className="flex items-center justify-between">
                  <span className="font-mono text-xs font-bold text-[var(--brand-primary)] dark:text-[#2DD4BF]">{plan.code}</span>
                  <div className="flex items-center gap-1.5">
                    {isPreselected ? <StatusBadge status="SELECTED" /> : null}
                    <StatusBadge status={plan.plan_type} />
                  </div>
                </div>
                <h3 className="font-heading mt-1 text-lg font-bold">{plan.name}</h3>
                <p className="mt-1 text-2xl font-bold">
                  {plan.currency} {plan.price}
                  <span className="text-xs font-normal opacity-75"> / {plan.billing_cycle}</span>
                </p>
                <p className="mt-2 text-xs opacity-80">{plan.description}</p>
              </div>
              {canManageBilling && (
                <Button
                  data-testid={`subscribe-plan-${plan.code}`}
                  loading={busyPlanCode === plan.code}
                  loadingLabel="Processing"
                  onClick={() => void handleCheckout(plan)}
                  icon={<CreditCard />}
                  fullWidth
                  className="mt-4"
                >
                  {busyPlanCode === plan.code
                    ? "Processing..."
                    : `Activate ${plan.trial_days > 0 ? `(${plan.trial_days}d Trial)` : "Plan"}`}
                </Button>
              )}
              {canManageBilling &&
                subQuery.data &&
                (subQuery.data.status === "ACTIVE" || subQuery.data.status === "TRIALING") &&
                subQuery.data.plan_code !== plan.code && (
                  <Button
                    type="button"
                    variant="secondary"
                    data-testid={`change-plan-${plan.code}`}
                    fullWidth
                    className="mt-2"
                    onClick={() => {
                      setFeedback(null);
                      setErrorMsg(null);
                      void apiRequest<{
                        change_type: string;
                        proration_amount: string;
                        currency: string;
                        new_plan_code: string;
                      }>("/api/v1/billing/subscriptions/change-plan", {
                        method: "POST",
                        accessToken,
                        organizationId: activeOrgId,
                        body: { target_plan_code: plan.code },
                      })
                        .then((res) => {
                          setFeedback(
                            `Plan ${res.data.change_type.toLowerCase()}d to ${res.data.new_plan_code} (proration: ${res.data.currency} ${res.data.proration_amount}).`,
                          );
                          void queryClient.invalidateQueries({
                            queryKey: ["customer-subscription", activeOrgId],
                          });
                          void queryClient.invalidateQueries({
                            queryKey: ["customer-invoices", activeOrgId],
                          });
                        })
                        .catch((err) => {
                          setErrorMsg(
                            err instanceof ApiClientError
                              ? err.message
                              : "Plan change failed.",
                          );
                        });
                    }}
                  >
                    Switch to {plan.name} (Prorated)
                  </Button>
                )}
            </div>
              );
            })}
          {!plansQuery.isLoading && (plansQuery.data ?? []).length === 0 && (
            <p className="text-sm opacity-75">No public plans published by Platform Admin yet.</p>
          )}
        </div>
        )}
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
            <div>
              <label htmlFor="billing-legal-name" className="mb-1 block text-xs font-bold uppercase opacity-75">
                Legal Entity Name
              </label>
              <input
                id="billing-legal-name"
                type="text"
                data-testid="billing-legal-name-input"
                value={legalNameInput}
                disabled={!canManageBilling}
                onChange={(e) => setLegalNameInput(e.target.value)}
                placeholder={profileQuery.data?.legal_name || "Legal Entity Name"}
                className="min-h-11 w-full rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--brand-primary)] disabled:opacity-60 dark:border-white/25 dark:bg-[var(--brand-ink)] dark:focus-visible:ring-[#2DD4BF]"
              />
            </div>
            <div>
              <label htmlFor="billing-email" className="mb-1 block text-xs font-bold uppercase opacity-75">
                Billing Email
              </label>
              <input
                id="billing-email"
                type="email"
                data-testid="billing-email-input"
                value={billingEmailInput}
                disabled={!canManageBilling}
                onChange={(e) => setBillingEmailInput(e.target.value)}
                placeholder={profileQuery.data?.billing_email || "ap@company.com"}
                className="min-h-11 w-full rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--brand-primary)] disabled:opacity-60 dark:border-white/25 dark:bg-[var(--brand-ink)] dark:focus-visible:ring-[#2DD4BF]"
              />
            </div>
            {canManageBilling && (
              <Button
                type="submit"
                data-testid="save-billing-profile-submit"
                loading={isSavingProfile}
                loadingLabel="Saving"
                icon={<Save />}
                variant="dark"
              >
                {isSavingProfile ? "Saving..." : "Update Billing Profile"}
              </Button>
            )}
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
          {invoicesQuery.isLoading ? (
            <SkeletonLoader lines={3} />
          ) : invoicesQuery.isError ? (
            <ErrorState
              title="Unable to load invoices"
              message="Retry fetching billing ledger invoices."
              onRetry={() => void invoicesQuery.refetch()}
            />
          ) : (
          <ul className="space-y-2 text-sm" data-testid="invoices-list">
            {(invoicesQuery.data ?? []).map((inv) => (
              <li
                key={inv.id}
                className="flex items-center justify-between gap-3 rounded-[var(--socion-radius-control)] border border-[var(--socion-border)] px-3 py-2"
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
          )}
        </PulseCard>
      </div>

      <MandateManagerCard
        mandates={Array.isArray(mandatesQuery.data) ? mandatesQuery.data : []}
        accessToken={accessToken}
        organizationId={activeOrgId}
        canManage={canManageBilling}
        onChanged={() => {
          void queryClient.invalidateQueries({ queryKey: ["customer-mandates", activeOrgId] });
          void queryClient.invalidateQueries({ queryKey: ["customer-subscription", activeOrgId] });
        }}
      />

      {previewPlan && (
        <CheckoutSummaryModal
          open={Boolean(previewPlan)}
          onClose={() => setPreviewPlan(null)}
          planCode={previewPlan.code}
          billingCycle={previewPlan.billing_cycle}
          durationMonths={1}
          provider={selectedProvider}
          accessToken={accessToken}
          organizationId={activeOrgId}
          onCheckoutStaged={() => {
            setFeedback(
              `Checkout staged for "${previewPlan.name}". Your 15-day trial activates only after verified payment/mandate webhook confirmation.`,
            );
            void queryClient.invalidateQueries({ queryKey: ["customer-subscription", activeOrgId] });
            void queryClient.invalidateQueries({ queryKey: ["customer-invoices", activeOrgId] });
            void queryClient.invalidateQueries({ queryKey: ["customer-mandates", activeOrgId] });
          }}
        />
      )}

      <ConfirmDialog
        open={showCancelConfirm}
        title="Schedule Subscription Cancellation?"
        description="Your subscription will remain active through the end of the current billing period, and future renewals will stop."
        confirmLabel="Cancel at Period End"
        destructive
        onCancel={() => setShowCancelConfirm(false)}
        onConfirm={() => void handleCancelSubscription()}
      />
    </div>
  );
}
