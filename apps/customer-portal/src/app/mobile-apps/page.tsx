import { Icon3D, PulseCard } from "@socion/ui";
import Link from "next/link";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function CustomerMobileAppsPage() {
  return (
    <PublicComplianceLayout
      title="SocionAI Customer Mobile Apps (Android & iOS)"
      eyebrow="Mobile Experience"
      lastUpdated="December 31, 2026"
    >
      <div className="space-y-8" data-testid="customer-mobile-apps-page">
        <section className="space-y-3">
          <p className="text-base leading-relaxed">
            Manage AI content generation, team approvals, customer inbox replies, and subscription
            billing directly from native-grade <strong>Customer Android</strong> and{" "}
            <strong>Customer iOS</strong> apps powered by the same verified FastAPI control plane.
          </p>
        </section>

        <section className="grid gap-5 md:grid-cols-3">
          <PulseCard eyebrow="AUTHENTICATION" title="Modal Sign-In, Register & OTP">
            <div className="mb-3">
              <Icon3D name="shield" size="h-9 w-9" />
            </div>
            <p className="text-sm leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Unified popup auth flows support email verification, mobile SMS OTP, forgot-password
              recovery, TOTP MFA, and encrypted Expo SecureStore token storage.
            </p>
          </PulseCard>

          <PulseCard eyebrow="SUBSCRIPTIONS" title="15-Day Trial & 80% Off Month 1">
            <div className="mb-3">
              <Icon3D name="chart" size="h-9 w-9" />
            </div>
            <p className="text-sm leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Review transparent first-month promotional pricing, subsequent full-price renewal
              dates, mandate authorization options, and EMI disclosures inside MobileBillingSheet.
            </p>
          </PulseCard>

          <PulseCard eyebrow="OFFLINE & ALERTS" title="Resilient Queue & Live Sync">
            <div className="mb-3">
              <Icon3D name="rocket" size="h-9 w-9" />
            </div>
            <p className="text-sm leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Draft posts and approve items offline, upload media via pre-signed S3 URLs, and sync
              the latest Brand Studio footer and legal links automatically.
            </p>
          </PulseCard>
        </section>

        <section className="rounded-xl border border-[#CBD5E1] bg-white p-6 dark:border-[#334155] dark:bg-[#111827]">
          <h2 className="text-base font-bold">Strict Persona Isolation Across All Devices</h2>
          <p className="mt-2 text-sm leading-relaxed text-[#475569] dark:text-[#94A3B8]">
            Customer Android and Customer iOS never bundle Partner or Platform Administration modules.
            Looking for agency or vendor tools? Visit our dedicated Partner experience below.
          </p>
          <div className="mt-4 flex flex-wrap gap-3">
            <Link
              href="/features"
              className="inline-flex min-h-10 items-center rounded-lg bg-[#0F766E] px-4 py-2 text-sm font-bold text-white hover:bg-[#115E59]"
            >
              Browse Platform Features
            </Link>
            <Link
              href="/pricing"
              className="inline-flex min-h-10 items-center rounded-lg border border-[#CBD5E1] px-4 py-2 text-sm font-semibold hover:border-[#0F766E] dark:border-[#334155]"
            >
              Compare Plans
            </Link>
          </div>
        </section>
      </div>
    </PublicComplianceLayout>
  );
}
