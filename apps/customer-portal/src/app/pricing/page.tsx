"use client";

import { DataTable, EmptyState, ErrorState, SkeletonLoader, apiRequest, type DataTableColumn } from "@socion/ui";
import { useQuery } from "@tanstack/react-query";
import { Building2, CreditCard, Gauge, Info, MessageCircle, ShieldCheck, Sprout, Store } from "lucide-react";
import Link from "next/link";
import React, { useMemo, useState } from "react";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

interface PlanFeatureEntry {
  feature_key: string;
  is_enabled?: boolean;
  allowance?: number | null;
  is_unlimited?: boolean;
}

interface PublicPlanItem {
  id: string;
  code: string;
  name: string;
  description?: string | null;
  price?: string | number | null;
  monthly_price_cents?: number | null;
  annual_price_cents?: number | null;
  billing_cycle?: string | null;
  trial_days?: number | null;
  currency: string;
  features?: PlanFeatureEntry[] | Record<string, unknown> | null;
  limits_payload?: Record<string, unknown> | null;
}

interface ComparisonRow {
  id: string;
  feature: string;
  tier0: string;
  tier1: string;
  tier2: string;
}

function formatPlanPrice(plan: PublicPlanItem): string {
  const currency = (plan.currency || "USD").toUpperCase();
  const amount = Number(plan.price);
  if (!Number.isFinite(amount)) return "Custom";
  try {
    return new Intl.NumberFormat("en-US", {
      style: "currency",
      currency,
      maximumFractionDigits: 0,
    }).format(amount);
  } catch {
    return `$${Math.round(amount)}`;
  }
}

function formatTotalAnnual(plan: PublicPlanItem): string | null {
  const base = Number(plan.price);
  if (!Number.isFinite(base) || base <= 0) return null;
  const annualTotal = Math.round(base * 12);
  const currency = (plan.currency || "USD").toUpperCase();
  try {
    return new Intl.NumberFormat("en-US", {
      style: "currency",
      currency,
      maximumFractionDigits: 0,
    }).format(annualTotal);
  } catch {
    return `$${annualTotal}`;
  }
}

function readFeature(plan: PublicPlanItem | undefined, key: string, fallback: string): string {
  if (!plan) return fallback;
  const limitsVal = plan.limits_payload?.[key];
  if (typeof limitsVal === "number") return `Up to ${limitsVal}`;
  if (Array.isArray(plan.features)) {
    const keyMap: Record<string, string> = {
      ai_tokens_monthly: "ai.tokens.monthly",
      max_businesses: "business.count",
      branch_count: "branch.count",
      max_channels: "integration.connections.max",
      max_users: "max_users",
    };
    const mapped = keyMap[key] ?? key;
    const match = plan.features.find((f) => f.feature_key === mapped || f.feature_key === key);
    if (match) {
      if (match.is_unlimited) return "Unlimited";
      if (typeof match.allowance === "number") {
        if (mapped === "ai.tokens.monthly") return `${match.allowance.toLocaleString()} tokens/mo`;
        return `Up to ${match.allowance}`;
      }
      return match.is_enabled ? "Included" : "—";
    }
  } else if (plan.features && typeof plan.features === "object") {
    const val = (plan.features as Record<string, unknown>)[key];
    if (typeof val === "number") {
      if (key === "ai_tokens_monthly") return `${val.toLocaleString()} tokens/mo`;
      return `${val}`;
    }
    if (typeof val === "boolean") return val ? "Included" : "—";
    if (typeof val === "string" && val.trim()) return val;
  }
  return fallback;
}

export default function PricingPage(): React.ReactElement {
  const [annual, setAnnual] = useState(false);

  const plansQuery = useQuery({
    queryKey: ["public-pricing-plans"],
    queryFn: async () => (await apiRequest<PublicPlanItem[]>("/api/v1/plans")).data,
    retry: false,
  });

  const plans = useMemo(
    () =>
      (plansQuery.data ?? []).filter(
        (p) =>
          !p.code?.toUpperCase().startsWith("E2E_") &&
          !p.name?.toUpperCase().startsWith("E2E ") &&
          !p.description?.includes("Playwright automated E2E"),
      ),
    [plansQuery.data],
  );

  const topPlans = plans.slice(0, 3);

  const comparisonRows: ComparisonRow[] = useMemo(() => {
    const [p0, p1] = topPlans;
    return [
      {
        id: "tokens",
        feature: "AI Token Credits / Month",
        tier0: readFeature(p0, "ai_tokens_monthly", "500,000 tokens/mo"),
        tier1: readFeature(p1, "ai_tokens_monthly", "3,000,000 tokens/mo"),
        tier2: "Negotiated (Subject to Contract)",
      },
      {
        id: "users",
        feature: "Team Users & Roles",
        tier0: readFeature(p0, "max_users", "Up to 25"),
        tier1: readFeature(p1, "max_users", "Up to 25"),
        tier2: "Custom (Subject to Contract)",
      },
      {
        id: "businesses",
        feature: "Businesses",
        tier0: readFeature(p0, "max_businesses", "Up to 5"),
        tier1: readFeature(p1, "max_businesses", "Up to 25"),
        tier2: "Custom (Subject to Contract)",
      },
      {
        id: "branches",
        feature: "Branches / Locations",
        tier0: readFeature(p0, "branch_count", "Up to 15"),
        tier1: readFeature(p1, "branch_count", "Up to 100"),
        tier2: "Custom (Subject to Contract)",
      },
      {
        id: "channels",
        feature: "Connected Social & Ad Channels",
        tier0: readFeature(p0, "max_channels", "Up to 10"),
        tier1: readFeature(p1, "max_channels", "Up to 50"),
        tier2: "Custom (Subject to Contract)",
      },
      {
        id: "approvals",
        feature: "Human-in-the-Loop Approvals",
        tier0: readFeature(p0, "approvals.multistage.enabled", "Included") === "Included" ? "Multi-stage + Review Gate" : "Standard",
        tier1: readFeature(p1, "approvals.multistage.enabled", "Included") === "Included" ? "Multi-stage + <3★ Review Gate" : "Standard",
        tier2: "Custom SLA (Subject to Contract)",
      },
      {
        id: "security",
        feature: "Tenant Data Isolation & Encrypted Vault",
        tier0: "Included",
        tier1: "Included",
        tier2: "Included + Custom Audit Terms",
      },
      {
        id: "whitelabel",
        feature: "White-Label & Custom Domain",
        tier0: readFeature(p0, "white_label", "—"),
        tier1: readFeature(p1, "white_label", "Optional add-on"),
        tier2: "Subject to Contract",
      },
    ];
  }, [topPlans]);

  const comparisonColumns: DataTableColumn<ComparisonRow>[] = [
    { key: "feature", header: "Capability / Limit", render: (r) => <span className="font-semibold">{r.feature}</span> },
    { key: "tier0", header: topPlans[0]?.name ?? "Starter", render: (r) => r.tier0 },
    { key: "tier1", header: topPlans[1]?.name ?? "Growth", render: (r) => r.tier1 },
    {
      key: "tier2",
      header: topPlans[2]?.name ?? "Enterprise",
      render: (r) => <span className="font-semibold text-[var(--brand-primary)] dark:text-[#2DD4BF]">{r.tier2}</span>,
    },
  ];

  return (
    <PublicComplianceLayout title="Transparent Plans &amp; Pricing" eyebrow="Subscriptions &amp; Metering">
      <div className="socion-hero-enter flex flex-wrap items-center justify-between gap-4">
        <p className="max-w-2xl text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
          Live monthly subscription plans configured via the Platform Billing Catalog. Cancel
          anytime to stop future renewals. A 7-day read-only grace period applies after a failed
          renewal payment, subject to the applicable subscription terms. See our{" "}
          <Link
            href="/refund-policy"
            className="font-semibold text-[var(--brand-primary)] underline focus-visible:outline-2 focus-visible:outline-[var(--brand-primary)] dark:text-[#2DD4BF]"
          >
            Refund &amp; Cancellation Policy
          </Link>
          .
        </p>
        <div
          role="group"
          aria-label="Billing display mode"
          className="inline-flex items-center gap-1 rounded-lg border border-[#CBD5E1] bg-white p-1 text-xs font-bold dark:border-[#334155] dark:bg-[#111827]"
        >
          <button
            type="button"
            data-testid="pricing-cycle-monthly"
            aria-pressed={!annual}
            onClick={() => setAnnual(false)}
            className={`min-h-11 rounded-md px-3.5 py-2 transition-colors focus-visible:outline-2 focus-visible:outline-[var(--brand-primary)] ${!annual ? "bg-[var(--brand-primary)] text-white" : "hover:bg-[#F1F5F9] dark:hover:bg-[#1E293B]"}`}
          >
            Monthly Billing
          </button>
          <button
            type="button"
            data-testid="pricing-cycle-yearly"
            aria-pressed={annual}
            onClick={() => setAnnual(true)}
            className={`min-h-11 rounded-md px-3.5 py-2 transition-colors focus-visible:outline-2 focus-visible:outline-[var(--brand-primary)] ${annual ? "bg-[var(--brand-primary)] text-white" : "hover:bg-[#F1F5F9] dark:hover:bg-[#1E293B]"}`}
          >
            12-Month Total
          </button>
        </div>
      </div>

      {plansQuery.isLoading ? (
        <div className="grid gap-4 md:grid-cols-3" data-testid="pricing-loading-skeleton">
          {[0, 1, 2].map((idx) => (
            <div
              key={idx}
              className="rounded-xl border border-[#CBD5E1] bg-white p-5 dark:border-[#334155] dark:bg-[#111827]"
            >
              <SkeletonLoader lines={5} />
            </div>
          ))}
        </div>
      ) : plansQuery.isError ? (
        <ErrorState
          title="Unable to load live pricing catalog"
          message={
            plansQuery.isFetching
              ? "Retrying connection to the billing catalog..."
              : "We could not reach the subscription catalog right now. Please retry."
          }
          onRetry={() => void plansQuery.refetch()}
        />
      ) : topPlans.length === 0 ? (
        <EmptyState
          title="No public plans published"
          description="No public subscription plans are currently published in this environment. Contact Sales for assistance."
        />
      ) : (
        <div className="grid gap-4 md:grid-cols-3">
          {topPlans.map((plan, idx) => (
            <div
              key={plan.id}
              className={`flex flex-col justify-between rounded-xl border bg-white p-5 transition-all duration-200 hover:-translate-y-0.5 hover:shadow-md dark:bg-[#111827] ${
                idx === 1 ? "border-[var(--brand-primary)]" : "border-[#CBD5E1] dark:border-[#334155]"
              }`}
            >
              <div>
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span
                      aria-hidden="true"
                      className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-[var(--brand-primary)]/10 text-[var(--brand-primary)] dark:bg-[var(--brand-primary)]/20 dark:text-[#2DD4BF]"
                    >
                      {idx === 0 ? <Sprout className="h-4 w-4" /> : <Store className="h-4 w-4" />}
                    </span>
                    <h2 className="text-lg font-bold">{plan.name}</h2>
                  </div>
                  {idx === 1 ? (
                    <span className="rounded-full bg-[var(--brand-primary)] px-2.5 py-0.5 text-[10px] font-bold text-white uppercase">
                      Recommended
                    </span>
                  ) : null}
                </div>
                <p className="mt-1 text-2xl font-extrabold text-[var(--brand-primary)] dark:text-[#2DD4BF]">
                  {formatPlanPrice(plan)}
                  <span className="text-xs font-normal text-[#475569] dark:text-[#94A3B8]">
                    {" "}
                    / {(plan.billing_cycle || "month").toLowerCase()}
                  </span>
                </p>
                {annual && formatTotalAnnual(plan) ? (
                  <p className="mt-0.5 text-[11px] font-semibold text-[#0D9488]">
                    12-month cost projection: {formatTotalAnnual(plan)}/yr (billed monthly) · {plan.trial_days ?? 14}-day free trial
                  </p>
                ) : (
                  <p className="mt-0.5 text-[11px] text-[#475569] dark:text-[#94A3B8]">
                    {plan.trial_days ?? 14}-day free trial · Cancel anytime
                  </p>
                )}
                <p className="mt-2 text-xs text-[#475569] dark:text-[#94A3B8]">
                  {plan.description ?? "Multi-tenant workspace access with AI FinOps metering."}
                </p>
              </div>
              <Link
                href={`/?tab=billing&plan=${encodeURIComponent(plan.code)}&cycle=MONTHLY`}
                data-testid={`pricing-subscribe-${plan.code}`}
                className="mt-5 inline-flex min-h-11 items-center justify-center gap-2 rounded-[6px] bg-[var(--brand-primary)] px-4 py-2 text-xs font-bold text-white uppercase transition-colors hover:bg-[#115E59] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)]"
              >
                <CreditCard className="h-3.5 w-3.5" aria-hidden="true" />
                Subscribe in Workspace
              </Link>
            </div>
          ))}
          <div className="flex flex-col justify-between rounded-xl border border-[#CBD5E1] bg-white p-5 transition-all duration-200 hover:-translate-y-0.5 hover:shadow-md dark:border-[#334155] dark:bg-[#111827]">
            <div>
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span
                    aria-hidden="true"
                    className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-[var(--brand-primary)]/10 text-[var(--brand-primary)] dark:bg-[var(--brand-primary)]/20 dark:text-[#2DD4BF]"
                  >
                    <Building2 className="h-4 w-4" />
                  </span>
                  <h2 className="text-lg font-bold">Enterprise</h2>
                </div>
                <span className="rounded-full bg-[#F0FDFA] px-2.5 py-0.5 text-[10px] font-bold text-[var(--brand-primary)] uppercase dark:bg-[#1E293B] dark:text-[#2DD4BF]">
                  Custom Contract
                </span>
              </div>
              <p className="mt-1 text-2xl font-extrabold text-[var(--brand-primary)] dark:text-[#2DD4BF]">
                Custom
              </p>
              <p className="mt-0.5 text-[11px] text-[#475569] dark:text-[#94A3B8]">
                Subject to contract &amp; Sales confirmation
              </p>
              <p className="mt-2 text-xs text-[#475569] dark:text-[#94A3B8]">
                Negotiated AI token quotas, dedicated isolation, SAML/Okta SSO, white-label
                domains, and custom WhatsApp volume terms.
              </p>
            </div>
            <Link
              href="/contact"
              data-testid="pricing-enterprise-contact"
              className="mt-5 inline-flex min-h-11 items-center justify-center gap-2 rounded-[6px] border border-[#CBD5E1] px-4 py-2 text-xs font-bold uppercase transition-colors hover:bg-[#F1F5F9] focus-visible:outline-2 focus-visible:outline-[var(--brand-primary)] dark:border-[#334155] dark:hover:bg-[#1E293B]"
            >
              Contact Sales
            </Link>
          </div>
        </div>
      )}

      <section className="space-y-3">
        <h2 className="text-base font-bold">Feature &amp; Quota Comparison</h2>
        <DataTable<ComparisonRow>
          columns={comparisonColumns}
          rows={comparisonRows}
          rowKey={(r) => r.id}
          testId="pricing-comparison-table"
        />
      </section>

      <section className="rounded-xl border border-[#CBD5E1] bg-white p-5 dark:border-[#334155] dark:bg-[#111827]">
        <h2 className="flex items-center gap-2 text-base font-bold">
          <Info className="h-4 w-4 shrink-0 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />
          Additional Usage &amp; Overage Charges
        </h2>
        <ul className="mt-3 space-y-2.5 text-xs text-[#475569] dark:text-[#94A3B8]">
          <li className="flex items-start gap-2.5">
            <MessageCircle className="mt-0.5 h-4 w-4 shrink-0 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />
            <span>
              <strong>WhatsApp Business Messaging:</strong> Billed from your prepaid organization
              wallet per Meta conversation category (rate card configured per WABA country/category
              in Workspace → WhatsApp); no automatic surprise charges.
            </span>
          </li>
          <li className="flex items-start gap-2.5">
            <Gauge className="mt-0.5 h-4 w-4 shrink-0 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />
            <span>
              <strong>AI Token Metering &amp; Hard Caps:</strong> Two-phase Redis reserve &amp;
              PostgreSQL settle strictly enforces your plan&apos;s monthly cap (500,000 or
              3,000,000 tokens/mo) with zero automatic overage fees. Track live consumption and
              remaining allowance anytime in Workspace → Billing; custom top-up packs are available
              via Contact Sales.
            </span>
          </li>
          <li className="flex items-start gap-2.5">
            <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />
            <span>
              <strong>Lifecycle, Grace Period, Tax &amp; Refunds:</strong> Includes a 14-day free
              trial, 7-day read-only grace period on failed renewal payments, period-end or
              immediate cancellation, gateway-managed refunds, and tax/entity details via Workspace
              → Billing Profile (0.00% in sandbox mode).
            </span>
          </li>
        </ul>
      </section>
    </PublicComplianceLayout>
  );
}
