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
  planValues: Record<string, string>;
  enterprise: string;
}

function EnterprisePlanCard(): React.ReactElement {
  return (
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
          Negotiated AI token quotas, dedicated isolation, SAML/Okta SSO,
          white-label domains, and custom WhatsApp volume terms.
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
  );
}

function getPlanAmount(plan: PublicPlanItem): number | null {
  if (typeof plan.price === "number" && Number.isFinite(plan.price)) {
    return plan.price;
  }
  if (typeof plan.price === "string" && plan.price.trim()) {
    const amount = Number(plan.price);
    if (Number.isFinite(amount)) return amount;
  }
  if (
    typeof plan.monthly_price_cents === "number" &&
    Number.isFinite(plan.monthly_price_cents)
  ) {
    return plan.monthly_price_cents / 100;
  }
  return null;
}

function getAnnualBillingMultiplier(cycle?: string | null): number | null {
  switch (cycle?.toUpperCase()) {
    case "MONTHLY":
      return 12;
    case "QUARTERLY":
      return 4;
    case "YEARLY":
      return 1;
    default:
      return null;
  }
}

function formatPlanPrice(plan: PublicPlanItem): string | null {
  const amount = getPlanAmount(plan);
  if (amount === null) return null;
  try {
    return new Intl.NumberFormat("en-US", {
      style: "currency",
      currency: plan.currency.toUpperCase(),
      maximumFractionDigits: 2,
      minimumFractionDigits: 0,
    }).format(amount);
  } catch {
    return `$${amount.toFixed(2)}`;
  }
}

function formatTotalAnnual(plan: PublicPlanItem): string | null {
  const amount = getPlanAmount(plan);
  const annualMultiplier = getAnnualBillingMultiplier(plan.billing_cycle);
  if (amount === null || amount <= 0 || annualMultiplier === null) return null;
  const annualTotal = amount * annualMultiplier;
  try {
    return new Intl.NumberFormat("en-US", {
      style: "currency",
      currency: plan.currency.toUpperCase(),
      maximumFractionDigits: 2,
      minimumFractionDigits: 0,
    }).format(annualTotal);
  } catch {
    return `$${annualTotal.toFixed(2)}`;
  }
}

function readFeature(plan: PublicPlanItem, key: string): string {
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
        if (mapped === "ai.tokens.monthly") {
          return `${match.allowance.toLocaleString("en-US")} tokens/mo`;
        }
        return `Up to ${match.allowance}`;
      }
      return match.is_enabled ? "Included" : "—";
    }
  } else if (plan.features && typeof plan.features === "object") {
    const val = (plan.features as Record<string, unknown>)[key];
    if (typeof val === "number") {
      if (key === "ai_tokens_monthly") {
        return `${val.toLocaleString("en-US")} tokens/mo`;
      }
      return `${val}`;
    }
    if (typeof val === "boolean") return val ? "Included" : "—";
    if (typeof val === "string" && val.trim()) return val;
  }
  return "—";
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

  const comparisonRows: ComparisonRow[] = useMemo(() => {
    const definitions = [
      {
        id: "tokens",
        feature: "AI Token Credits / Month",
        key: "ai_tokens_monthly",
        enterprise: "Negotiated (Subject to Contract)",
      },
      {
        id: "users",
        feature: "Team Users & Roles",
        key: "max_users",
        enterprise: "Custom (Subject to Contract)",
      },
      {
        id: "businesses",
        feature: "Businesses",
        key: "max_businesses",
        enterprise: "Custom (Subject to Contract)",
      },
      {
        id: "branches",
        feature: "Branches / Locations",
        key: "branch_count",
        enterprise: "Custom (Subject to Contract)",
      },
      {
        id: "channels",
        feature: "Connected Social & Ad Channels",
        key: "max_channels",
        enterprise: "Custom (Subject to Contract)",
      },
      {
        id: "approvals",
        feature: "Human-in-the-Loop Approvals",
        key: "approvals.multistage.enabled",
        enterprise: "Custom SLA (Subject to Contract)",
      },
      {
        id: "security",
        feature: "Tenant Data Isolation & Encrypted Vault",
        key: null,
        enterprise: "Included + Custom Audit Terms",
      },
      {
        id: "whitelabel",
        feature: "White-Label & Custom Domain",
        key: "white_label",
        enterprise: "Subject to Contract",
      },
    ];
    return definitions.map((definition): ComparisonRow => ({
      id: definition.id,
      feature: definition.feature,
      planValues: Object.fromEntries(
        plans.map((plan) => [
          plan.id,
          definition.key
            ? readFeature(plan, definition.key)
            : "Included",
        ]),
      ),
      enterprise: definition.enterprise,
    }));
  }, [plans]);

  const comparisonColumns: DataTableColumn<ComparisonRow>[] = [
    {
      key: "feature",
      header: "Capability / Limit",
      render: (row) => <span className="font-semibold">{row.feature}</span>,
    },
    ...plans.map((plan) => ({
      key: `plan-${plan.id}`,
      header: plan.name,
      render: (row: ComparisonRow) => row.planValues[plan.id] ?? "—",
    })),
    {
      key: "enterprise",
      header: "Enterprise",
      render: (row) => (
        <span className="font-semibold text-[var(--brand-primary)] dark:text-[#2DD4BF]">
          {row.enterprise}
        </span>
      ),
    },
  ];

  return (
    <PublicComplianceLayout title="Transparent Plans &amp; Pricing" eyebrow="Subscriptions &amp; Metering">
      <div className="socion-hero-enter flex flex-wrap items-center justify-between gap-4">
        <p className="max-w-2xl text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
          Live subscription plans configured via the Platform Billing Catalog. Cancel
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
            <svg aria-hidden="true" viewBox="0 0 24 24" className="mr-1.5 inline h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2">
              <rect x="3" y="5" width="18" height="16" rx="2" />
              <path d="M16 3v4M8 3v4M3 11h18" />
            </svg>
            Monthly Billing
          </button>
          <button
            type="button"
            data-testid="pricing-cycle-yearly"
            aria-pressed={annual}
            onClick={() => setAnnual(true)}
            className={`min-h-11 rounded-md px-3.5 py-2 transition-colors focus-visible:outline-2 focus-visible:outline-[var(--brand-primary)] ${annual ? "bg-[var(--brand-primary)] text-white" : "hover:bg-[#F1F5F9] dark:hover:bg-[#1E293B]"}`}
          >
            <svg aria-hidden="true" viewBox="0 0 24 24" className="mr-1.5 inline h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2">
              <rect x="3" y="5" width="18" height="16" rx="2" />
              <path d="M16 3v4M8 3v4M3 11h18M8 15h2M14 15h2" />
            </svg>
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
      ) : plans.length === 0 ? (
        <>
          <EmptyState
            title="No public plans published"
            description="The billing catalog has no public subscription plans in this environment. Plans will appear here after an authorized catalog publication."
          />
          <div className="grid gap-4 md:grid-cols-3">
            <EnterprisePlanCard />
          </div>
        </>
      ) : (
        <div className="grid gap-4 md:grid-cols-3">
          {plans.map((plan, idx) => (
            <div
              key={plan.id}
              className="flex flex-col justify-between rounded-xl border border-[#CBD5E1] bg-white p-5 transition-all duration-200 hover:-translate-y-0.5 hover:shadow-md dark:border-[#334155] dark:bg-[#111827]"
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
                </div>
                <p className="mt-1 text-2xl font-extrabold text-[var(--brand-primary)] dark:text-[#2DD4BF]">
                  {formatPlanPrice(plan) ?? "Price not published"}
                  {plan.billing_cycle ? (
                    <span className="text-xs font-normal text-[#475569] dark:text-[#94A3B8]">
                      {" "}
                      / {plan.billing_cycle.toLowerCase()}
                    </span>
                  ) : null}
                </p>
                {annual && formatTotalAnnual(plan) ? (
                  <p className="mt-0.5 text-[11px] font-semibold text-[#0D9488]">
                    12-month cost projection: {formatTotalAnnual(plan)}/yr
                  </p>
                ) : typeof plan.trial_days === "number" && plan.trial_days > 0 ? (
                  <p className="mt-0.5 text-[11px] text-[#475569] dark:text-[#94A3B8]">
                    {plan.trial_days}-day embedded trial (80% off Month 1)
                  </p>
                ) : null}
                {plan.description ? (
                  <p className="mt-2 text-xs text-[#475569] dark:text-[#94A3B8]">
                    {plan.description}
                  </p>
                ) : null}
              </div>
              <Link
                href={`/?tab=billing&plan=${encodeURIComponent(plan.code)}&cycle=${encodeURIComponent(plan.billing_cycle?.toUpperCase() ?? "")}`}
                data-testid={`pricing-subscribe-${plan.code}`}
                className="mt-5 inline-flex min-h-11 items-center justify-center gap-2 rounded-[6px] bg-[var(--brand-primary)] px-4 py-2 text-xs font-bold text-white uppercase transition-colors hover:bg-[#115E59] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)]"
              >
                <CreditCard className="h-3.5 w-3.5" aria-hidden="true" />
                Subscribe in Workspace
              </Link>
            </div>
          ))}
          <EnterprisePlanCard />
        </div>
      )}

      {plans.length > 0 ? (
        <section className="space-y-3">
          <h2 className="text-base font-bold">Feature &amp; Quota Comparison</h2>
          <DataTable<ComparisonRow>
            columns={comparisonColumns}
            rows={comparisonRows}
            rowKey={(row) => row.id}
            testId="pricing-comparison-table"
          />
        </section>
      ) : null}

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
              PostgreSQL settle strictly enforces the monthly cap defined by your published plan.
              Track live consumption and remaining allowance in Workspace → Billing; contact Sales
              about any custom usage terms.
            </span>
          </li>
          <li className="flex items-start gap-2.5">
            <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />
            <span>
              <strong>Lifecycle, Grace Period, Tax &amp; Refunds:</strong> Trial availability is
              defined by each published plan; a 7-day read-only grace period applies to failed renewal payments, period-end or
              immediate cancellation, gateway-managed refunds, and tax/entity details via Workspace
              → Billing Profile (0.00% in sandbox mode).
            </span>
          </li>
        </ul>
      </section>
    </PublicComplianceLayout>
  );
}
