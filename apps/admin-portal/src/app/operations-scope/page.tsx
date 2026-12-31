import { Icon3D, PulseCard } from "@socion/ui";
import Link from "next/link";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function AdminOperationsScopePage() {
  return (
    <PublicComplianceLayout
      title="Platform Operations Scope & Runtime Control"
      eyebrow="Control Plane"
      lastUpdated="December 31, 2026"
    >
      <div className="space-y-8" data-testid="admin-operations-scope-page">
        <section className="space-y-3">
          <p className="text-base leading-relaxed">
            Authorized platform operators supervise billing policy, external payment and SMS
            providers, verification rules, Brand Studio publishing, and environment promotion across
            Customer, Partner, and Admin Web and Mobile applications.
          </p>
        </section>

        <section className="grid gap-5 md:grid-cols-2 lg:grid-cols-4">
          <PulseCard eyebrow="BILLING POLICY" title="Trials, 80% Promo & Mandates">
            <div className="mb-3">
              <Icon3D name="chart" size="h-9 w-9" />
            </div>
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Configure subscription plans, 15-day embedded trials, first-month 80% discount caps,
              renewal retries, grace periods, and EMI availability policies.
            </p>
          </PulseCard>

          <PulseCard eyebrow="PROVIDER VAULT" title="Stripe, Razorpay, Twilio & MSG91">
            <div className="mb-3">
              <Icon3D name="gear" size="h-9 w-9" />
            </div>
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Manage encrypted payment gateway and SMS OTP credentials directly from Admin Web and
              Admin Mobile with sandbox verification indicators.
            </p>
          </PulseCard>

          <PulseCard eyebrow="OTP POLICY" title="Verification & Resend Limits">
            <div className="mb-3">
              <Icon3D name="shield" size="h-9 w-9" />
            </div>
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Control OTP expiration windows, resend cooldowns, max verification attempts, and
              persona-mandatory channel requirements (Email, Mobile, MFA).
            </p>
          </PulseCard>

          <PulseCard eyebrow="PROMOTIONS" title="DEV → QA → PROD Governance">
            <div className="mb-3">
              <Icon3D name="rocket" size="h-9 w-9" />
            </div>
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Enforce strict environment separation, automated Change Impact Analysis, and explicit
              approval gates prior to production release.
            </p>
          </PulseCard>
        </section>

        <div className="flex flex-wrap gap-3">
          <Link
            href="/security-controls"
            className="inline-flex min-h-10 items-center rounded-lg border border-[#CBD5E1] px-4 py-2 text-sm font-semibold hover:border-[#0F766E] dark:border-[#334155]"
          >
            Security &amp; Access Controls
          </Link>
          <Link
            href="/pricing"
            className="inline-flex min-h-10 items-center rounded-lg bg-[#0F766E] px-4 py-2 text-sm font-bold text-white hover:bg-[#115E59]"
          >
            View Commercial Plans
          </Link>
        </div>
      </div>
    </PublicComplianceLayout>
  );
}
