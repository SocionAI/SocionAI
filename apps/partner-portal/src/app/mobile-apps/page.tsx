import { Icon3D, PulseCard } from "@socion/ui";
import Link from "next/link";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function PartnerMobileAppsPage() {
  return (
    <PublicComplianceLayout
      title="Partner Android & iOS Mobile Apps"
      eyebrow="Partner Mobility"
      lastUpdated="December 31, 2026"
    >
      <div className="space-y-8" data-testid="partner-mobile-apps-page">
        <section className="space-y-3">
          <p className="text-base leading-relaxed">
            Operate your agency, restaurant, or service business on the move with{" "}
            <strong>Partner Android</strong> and <strong>Partner iOS</strong>. Dedicated role
            checks restrict login exclusively to Partner/Agency organizations with MFA and encrypted
            device session persistence.
          </p>
        </section>

        <section className="grid gap-5 md:grid-cols-2">
          <PulseCard eyebrow="ONBOARDING" title="Mobile KYC & Bookings">
            <div className="mb-3">
              <Icon3D name="calendar" size="h-9 w-9" />
            </div>
            <p className="text-sm leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Upload compliance documents, configure staff weekday hours, manage client bookings,
              and track real-time directory queue health directly from mobile tabs.
            </p>
          </PulseCard>

          <PulseCard eyebrow="COMMERCIAL" title="Payout Ledger & Subscriptions">
            <div className="mb-3">
              <Icon3D name="chart" size="h-9 w-9" />
            </div>
            <p className="text-sm leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Inspect period payout settlements, activate eligible Partner trial plans with 80%
              Month-1 promotional pricing, and manage recurring payment mandates cleanly.
            </p>
          </PulseCard>
        </section>

        <div className="flex flex-wrap gap-3">
          <Link
            href="/capabilities"
            className="inline-flex min-h-10 items-center rounded-lg border border-[#CBD5E1] px-4 py-2 text-sm font-semibold hover:border-[#0F766E] dark:border-[#334155]"
          >
            Partner Capabilities
          </Link>
          <Link
            href="/security"
            className="inline-flex min-h-10 items-center rounded-lg bg-[#0F766E] px-4 py-2 text-sm font-bold text-white hover:bg-[#115E59]"
          >
            Partner Security Model
          </Link>
        </div>
      </div>
    </PublicComplianceLayout>
  );
}
