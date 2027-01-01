import { Icon3D, PulseCard } from "@socion/ui";
import Link from "next/link";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function PartnerPricingPage() {
  const tiers = [
    {
      eyebrow: "LOCAL OPERATORS",
      title: "Vendor Standard",
      icon: "shop" as const,
      summary:
        "Built for independent restaurants, clinics, salons, and single-location service vendors.",
      features: [
        "Partner KYC document submission and status tracking",
        "Weekday staff availability and booking rules",
        "Local directory NAP sync queue management",
        "Partner Web, Android, and iOS portal access",
        "TOTP MFA and active session revocation controls",
      ],
    },
    {
      eyebrow: "GROWING TEAMS",
      title: "Multi-Location Agency",
      icon: "users" as const,
      summary:
        "Designed for agencies managing multiple client brands with strict tenant separation.",
      features: [
        "Everything in Vendor Standard",
        "Authorized multi-client organization switching",
        "Row-Level Security (RLS) enforced client isolation",
        "Period-based payout ledger visibility",
        "Customer success plan and directory tracking",
      ],
    },
    {
      eyebrow: "ENTERPRISE RESELLERS",
      title: "White-Label Partner",
      icon: "palette" as const,
      summary:
        "For established resellers delivering SocionAI workflows under their own approved brand.",
      features: [
        "Everything in Multi-Location Agency",
        "Tenant brand overrides and custom domain support",
        "Governance review and dedicated onboarding support",
        "Compliance export and audit trail readiness",
        "Custom SLA and settlement cadence review",
      ],
    },
  ];

  return (
    <PublicComplianceLayout
      title="Partner & Agency Tiers"
      eyebrow="Partner Programs"
      lastUpdated="December 31, 2026"
    >
      <div className="space-y-8">
        <p className="text-base leading-relaxed text-[#475569] dark:text-[#94A3B8]">
          SocionAI organizes partner capabilities around operational scale — from individual local
          vendors to multi-client agencies and white-label resellers. Commercial pricing and
          revenue-share schedules are confirmed during partner onboarding so terms accurately match
          your region, volume, and compliance obligations.
        </p>

        <section className="grid gap-6 md:grid-cols-3">
          {tiers.map((tier) => (
            <PulseCard
              key={tier.title}
              eyebrow={tier.eyebrow}
              title={tier.title}
              icon={<Icon3D name={tier.icon} size="h-9 w-9" />}
            >
              <p className="text-sm leading-relaxed text-[#475569] dark:text-[#94A3B8]">
                {tier.summary}
              </p>
              <ul className="mt-4 space-y-2 text-xs leading-relaxed">
                {tier.features.map((feat) => (
                  <li key={feat} className="flex items-start gap-2">
                    <span className="mt-0.5 font-bold text-[#0F766E] dark:text-[#2DD4BF]">✓</span>
                    <span>{feat}</span>
                  </li>
                ))}
              </ul>
            </PulseCard>
          ))}
        </section>

        <section className="rounded-xl border border-[#CBD5E1] bg-white p-6 dark:border-[#334155] dark:bg-[#111827]">
          <h2 className="text-lg font-bold">How Payouts &amp; Commercial Terms Work</h2>
          <div className="mt-4 grid gap-4 text-sm md:grid-cols-3">
            <div>
              <h3 className="font-bold">Transparent Settlement Ledger</h3>
              <p className="mt-1 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
                Approved partner settlements appear inside the Payouts workspace with period labels,
                amounts, currency, and settlement status.
              </p>
            </div>
            <div>
              <h3 className="font-bold">No Surprise Metering</h3>
              <p className="mt-1 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
                AI-powered actions follow two-phase token accounting: estimated credits reserve
                before execution and settle to actual provider usage.
              </p>
            </div>
            <div>
              <h3 className="font-bold">Independent Verification</h3>
              <p className="mt-1 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
                Partner benefits and white-label domains activate only after business verification
                and role authorization are completed.
              </p>
            </div>
          </div>
          <div className="mt-5 flex flex-wrap gap-3">
            <Link
              href="/"
              className="inline-flex min-h-10 items-center rounded-lg bg-[#0F766E] px-4 text-xs font-bold text-white hover:bg-[#115E59]"
            >
              Start Partner Registration
            </Link>
            <Link
              href="/contact"
              className="inline-flex min-h-10 items-center rounded-lg border border-[#CBD5E1] px-4 text-xs font-bold hover:border-[#0F766E] dark:border-[#334155]"
            >
              Request Tier Consultation
            </Link>
          </div>
        </section>
      </div>
    </PublicComplianceLayout>
  );
}
