import { CreditCard, FileText, PlugZap, Scale, ShieldAlert } from "lucide-react";
import Link from "next/link";
import React from "react";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function TermsOfServicePage(): React.ReactElement {
  return (
    <PublicComplianceLayout title="Terms of Service" eyebrow="Legal Agreements">
      <div className="socion-hero-enter space-y-4">
        <section className="rounded-xl border border-[#CBD5E1] bg-white p-5 dark:border-[#334155] dark:bg-[#111827]">
          <h2 className="flex items-center gap-2 text-base font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
            <FileText className="h-4 w-4 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />
            1. Scope of Service
          </h2>
          <p className="mt-2 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
            These Terms of Service govern access to and use of the{" "}
            <strong className="text-[var(--brand-ink)] dark:text-[#F8FAFC]">
              SocionAI Workspace
            </strong>{" "}
            and companion{" "}
            <strong className="text-[var(--brand-ink)] dark:text-[#F8FAFC]">
              Customer Android and iOS mobile applications
            </strong>
            . By creating or accessing a customer workspace, you represent that you are authorized
            to accept these Terms on behalf of your business or organization.
          </p>
        </section>

        <section className="rounded-xl border border-[#CBD5E1] bg-white p-5 dark:border-[#334155] dark:bg-[#111827]">
          <h2 className="flex items-center gap-2 text-base font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
            <PlugZap className="h-4 w-4 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />
            2. Authorized Third-Party Integrations
          </h2>
          <p className="mt-2 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
            When connecting external platforms (such as Google, Meta, YouTube, WhatsApp, LinkedIn,
            X, Pinterest, and TikTok), you must comply with each provider&apos;s applicable terms,
            policies, and rate limits. Third-party integrations depend on external provider
            availability and API changes; uninterrupted external service availability is not
            guaranteed. Automated or AI-assisted actions remain subject to your workspace&apos;s
            approval and compliance controls.
          </p>
        </section>

        <section className="rounded-xl border border-[#CBD5E1] bg-white p-5 dark:border-[#334155] dark:bg-[#111827]">
          <h2 className="flex items-center gap-2 text-base font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
            <CreditCard
              className="h-4 w-4 text-[var(--brand-primary)] dark:text-[#2DD4BF]"
              aria-hidden="true"
            />
            3. Subscriptions, Renewals, Grace Period &amp; Token Caps
          </h2>
          <p className="mt-2 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
            Eligible first-time subscriptions of at least 1 month may include a{" "}
            <strong className="text-[var(--brand-ink)] dark:text-[#F8FAFC]">
              15-day trial embedded inside Month 1 (with 80% first-month discount)
            </strong>
            , activated only after registration, OTP verification, and verified checkout; Month 2+ bills at the full published price. Paid
            subscriptions operate on a monthly renewal cycle and renew automatically at the end of
            each billing period unless cancelled prior to the renewal date. A{" "}
            <strong className="text-[var(--brand-ink)] dark:text-[#F8FAFC]">
              7-day read-only grace period
            </strong>{" "}
            applies after a failed renewal payment, subject to the applicable subscription terms. AI
            usage is enforced with{" "}
            <strong className="text-[var(--brand-ink)] dark:text-[#F8FAFC]">
              hard monthly token caps
            </strong>
            , with no automatic AI token overage charges. Applicable taxes may be presented at
            checkout. Cancellation and refund eligibility are governed strictly by our Refund &amp;
            Cancellation Policy.
          </p>
        </section>

        <section className="rounded-xl border border-[#CBD5E1] bg-white p-5 dark:border-[#334155] dark:bg-[#111827]">
          <h2 className="flex items-center gap-2 text-base font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
            <ShieldAlert
              className="h-4 w-4 text-[var(--brand-primary)] dark:text-[#2DD4BF]"
              aria-hidden="true"
            />
            4. Customer Content, Acceptable Use, Suspension &amp; Termination
          </h2>
          <ul className="mt-2 list-disc space-y-1.5 pl-5 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
            <li>
              <strong className="text-[var(--brand-ink)] dark:text-[#F8FAFC]">
                Customer Content Ownership:
              </strong>{" "}
              You retain ownership of all content, media, and business data you submit to your
              workspace. You grant SocionAI only the limited operational license necessary to host,
              process, secure, and deliver the services at your direction.
            </li>
            <li>
              <strong className="text-[var(--brand-ink)] dark:text-[#F8FAFC]">Acceptable Use:</strong> Use
              of the platform must comply with our Acceptable Use &amp; Platform Safety Policy.
            </li>
            <li>
              <strong className="text-[var(--brand-ink)] dark:text-[#F8FAFC]">
                Suspension vs. Termination:
              </strong>{" "}
              We may temporarily suspend workspace access to investigate security incidents,
              prevent abuse, or address non-payment after applicable grace periods. Permanent
              account termination ends active service access; post-termination data retention and
              deletion requests are handled under our Privacy Policy and Data Deletion Instructions
              rather than immediate deletion.
            </li>
          </ul>
        </section>

        <section className="rounded-xl border border-[#CBD5E1] bg-white p-5 dark:border-[#334155] dark:bg-[#111827]">
          <h2 className="flex items-center gap-2 text-base font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
            <Scale className="h-4 w-4 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />
            5. Disclaimers, Liability &amp; Governing Agreements
          </h2>
          <p className="mt-2 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
            To the extent permitted by applicable law, the Workspace and mobile applications
            are provided on an &ldquo;as is&rdquo; and &ldquo;as available&rdquo; basis without
            implied warranties. Any specific warranty exclusions, monetary liability caps,
            indemnification provisions, governing law, and dispute-resolution venue are governed by
            your executed{" "}
            <strong className="text-[var(--brand-ink)] dark:text-[#F8FAFC]">
              Customer Order Form or Enterprise Agreement
            </strong>{" "}
            (subject to mandatory statutory rights and final legal review where no separate
            written agreement specifies those terms). For legal or contractual inquiries, please
            contact us via the Help &amp; Compliance Desk.
          </p>

          <div className="mt-4 flex flex-wrap gap-2">
            <Link
              href="/refund-policy"
              aria-label="Read Refund and Cancellation Policy"
              className="inline-flex min-h-11 items-center rounded-lg px-3 py-2 text-xs font-bold text-[var(--brand-primary)] underline underline-offset-4 transition-colors hover:bg-[var(--brand-primary)]/10 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:text-[#2DD4BF] dark:hover:bg-[#2DD4BF]/10 dark:focus-visible:outline-[#2DD4BF]"
            >
              Refund &amp; Cancellation Policy
            </Link>
            <Link
              href="/acceptable-use"
              aria-label="Read Acceptable Use Policy"
              className="inline-flex min-h-11 items-center rounded-lg px-3 py-2 text-xs font-bold text-[var(--brand-primary)] underline underline-offset-4 transition-colors hover:bg-[var(--brand-primary)]/10 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:text-[#2DD4BF] dark:hover:bg-[#2DD4BF]/10 dark:focus-visible:outline-[#2DD4BF]"
            >
              Acceptable Use Policy
            </Link>
            <Link
              href="/privacy"
              aria-label="Read Privacy Policy"
              className="inline-flex min-h-11 items-center rounded-lg px-3 py-2 text-xs font-bold text-[var(--brand-primary)] underline underline-offset-4 transition-colors hover:bg-[var(--brand-primary)]/10 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:text-[#2DD4BF] dark:hover:bg-[#2DD4BF]/10 dark:focus-visible:outline-[#2DD4BF]"
            >
              Privacy Policy
            </Link>
            <Link
              href="/security"
              aria-label="Visit Security Trust Center"
              className="inline-flex min-h-11 items-center rounded-lg px-3 py-2 text-xs font-bold text-[var(--brand-primary)] underline underline-offset-4 transition-colors hover:bg-[var(--brand-primary)]/10 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:text-[#2DD4BF] dark:hover:bg-[#2DD4BF]/10 dark:focus-visible:outline-[#2DD4BF]"
            >
              Security Trust Center
            </Link>
            <Link
              href="/contact"
              aria-label="Contact Legal and Compliance Desk"
              className="inline-flex min-h-11 items-center rounded-lg bg-[var(--brand-primary)] px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-[#115E59] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:hover:bg-[#14B8A6] dark:focus-visible:outline-[#2DD4BF]"
            >
              Contact Compliance Desk
            </Link>
          </div>
        </section>
      </div>
    </PublicComplianceLayout>
  );
}
