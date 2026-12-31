import { Ban, Coins, RotateCcw } from "lucide-react";
import Link from "next/link";
import React from "react";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function RefundPolicyPage(): React.ReactElement {
  return (
    <PublicComplianceLayout
      title="Refund &amp; Cancellation Policy"
      eyebrow="Billing &amp; Payment Compliance"
    >
      <div className="socion-hero-enter space-y-4">
        <section className="rounded-xl border border-[#CBD5E1] bg-white p-5 dark:border-[#334155] dark:bg-[#111827]">
          <h2 className="flex items-center gap-2 text-base font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
            <Ban className="h-4 w-4 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />
            1. Monthly Subscription Cancellations
          </h2>
          <p className="mt-2 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
            Eligible new subscriptions of at least 1 month may include a{" "}
            <strong className="text-[var(--brand-ink)] dark:text-[#F8FAFC]">
              15-day trial embedded inside Month 1
            </strong>{" "}
            alongside our introductory 80% first-month offer once verified checkout completes;
            Month 2+ renews at the regular published monthly price. You may cancel your monthly subscription at any
            time from Billing &amp; Usage in your Workspace (sign-in required). Standard
            period-end cancellations stop future renewals while preserving workspace access through
            the end of the current paid billing period.
          </p>
        </section>

        <section className="rounded-xl border border-[#CBD5E1] bg-white p-5 dark:border-[#334155] dark:bg-[#111827]">
          <h2 className="flex items-center gap-2 text-base font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
            <RotateCcw className="h-4 w-4 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />
            2. Refund Eligibility &amp; Billing Errors
          </h2>
          <p className="mt-2 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
            Cancellation and refund eligibility are separate decisions: cancelling a subscription
            (including immediate cancellation) does not automatically generate a refund, and unused
            partial months are not automatically refundable unless required by applicable law or due
            to a verified billing error. Verified duplicate charges or billing errors are refunded
            to the original payment method upon review, subject to payment-provider (such as Stripe
            or Razorpay) and card-issuer settlement timelines.
          </p>
        </section>

        <section className="rounded-xl border border-[#CBD5E1] bg-white p-5 dark:border-[#334155] dark:bg-[#111827]">
          <h2 className="flex items-center gap-2 text-base font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
            <Coins className="h-4 w-4 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />
            3. Usage-Based &amp; Messaging Credits
          </h2>
          <p className="mt-2 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
            Prepaid AI token packs and WhatsApp messaging credits that have already been consumed
            are non-refundable. Unconsumed credit balances resulting from erroneous charges will be
            reviewed and refunded upon support verification.
          </p>

          <div className="mt-4 flex flex-wrap gap-2">
            <Link
              href="/billing"
              aria-label="Open Billing and Usage (sign-in required)"
              className="inline-flex min-h-11 items-center rounded-lg px-3 py-2 text-xs font-bold text-[var(--brand-primary)] underline underline-offset-4 transition-colors hover:bg-[var(--brand-primary)]/10 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:text-[#2DD4BF] dark:hover:bg-[#2DD4BF]/10 dark:focus-visible:outline-[#2DD4BF]"
            >
              Billing &amp; Usage (Sign-In Required)
            </Link>
            <Link
              href="/pricing"
              aria-label="View Customer Pricing Plans"
              className="inline-flex min-h-11 items-center rounded-lg px-3 py-2 text-xs font-bold text-[var(--brand-primary)] underline underline-offset-4 transition-colors hover:bg-[var(--brand-primary)]/10 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:text-[#2DD4BF] dark:hover:bg-[#2DD4BF]/10 dark:focus-visible:outline-[#2DD4BF]"
            >
              View Pricing
            </Link>
            <Link
              href="/terms"
              aria-label="Read Terms of Service"
              className="inline-flex min-h-11 items-center rounded-lg px-3 py-2 text-xs font-bold text-[var(--brand-primary)] underline underline-offset-4 transition-colors hover:bg-[var(--brand-primary)]/10 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:text-[#2DD4BF] dark:hover:bg-[#2DD4BF]/10 dark:focus-visible:outline-[#2DD4BF]"
            >
              Terms of Service
            </Link>
            <Link
              href="/contact?topic=billing"
              aria-label="Contact Billing Support"
              className="inline-flex min-h-11 items-center rounded-lg bg-[var(--brand-primary)] px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-[#115E59] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:hover:bg-[#14B8A6] dark:focus-visible:outline-[#2DD4BF]"
            >
              Contact Billing Support
            </Link>
          </div>
        </section>
      </div>
    </PublicComplianceLayout>
  );
}
