import { Cookie, Database, FileCheck2, Lock, ShieldCheck } from "lucide-react";
import Link from "next/link";
import React from "react";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function PrivacyPolicyPage(): React.ReactElement {
  return (
    <PublicComplianceLayout title="Privacy Policy" eyebrow="Legal &amp; API Compliance">
      <div className="socion-hero-enter space-y-4">
        <section className="rounded-xl border border-[#CBD5E1] bg-white p-5 dark:border-[#334155] dark:bg-[#111827]">
          <h2 className="flex items-center gap-2 text-base font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
            <Database className="h-4 w-4 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />
            1. Information We Collect
          </h2>
          <p className="mt-2 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
            SocionAI collects account details (name, business email, organization profile), billing
            and subscription identifiers processed through configured payment providers (such as
            Stripe or Razorpay in live billing environments), and authorized OAuth tokens for
            connected channels you explicitly link (such as Google Business Profile, Google Search
            Console, Google Analytics, Google Ads, YouTube, Meta/Facebook/Instagram, WhatsApp
            Business, LinkedIn, X, and Pinterest).
          </p>
        </section>

        <section className="rounded-xl border border-[#CBD5E1] bg-white p-5 dark:border-[#334155] dark:bg-[#111827]">
          <h2 className="flex items-center gap-2 text-base font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
            <ShieldCheck
              className="h-4 w-4 text-[var(--brand-primary)] dark:text-[#2DD4BF]"
              aria-hidden="true"
            />
            2. Google API Services User Data Policy &amp; AI Processing
          </h2>
          <p className="mt-2 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
            SocionAI&apos;s use and transfer to any other app of information received from Google
            APIs adheres to the Google API Services User Data Policy, including the Limited Use
            requirements. Data retrieved from Google Business Profile, Google Search Console,
            YouTube, Google Analytics, and Google Ads is used solely to provide and improve
            user-facing analytics, publishing, and review-management features within your authorized
            workspace, and is never sold or used for third-party advertising or generalized model
            training.
          </p>
          <p className="mt-2 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
            Separately, when you submit user-authored prompts to AI content-generation features
            (routed to configured providers such as Google Gemini, OpenAI, or Anthropic Claude),
            processing is governed by the applicable AI provider API terms and your workspace
            configuration.
          </p>
        </section>

        <section className="rounded-xl border border-[#CBD5E1] bg-white p-5 dark:border-[#334155] dark:bg-[#111827]">
          <h2 className="flex items-center gap-2 text-base font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
            <Lock className="h-4 w-4 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />
            3. Security &amp; Tenant Isolation
          </h2>
          <p className="mt-2 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
            OAuth credentials are encrypted at rest using AES-256-GCM with unique 12-byte
            initialization vectors. Organization data is isolated at the database layer using
            PostgreSQL Row-Level Security (RLS) bound to <code>app.current_tenant_id</code> under a
            non-superuser, <code>NOBYPASSRLS</code> application runtime role; database superuser
            and table-owner administrative roles remain outside the application-role restriction
            boundary.
          </p>
        </section>

        <section className="rounded-xl border border-[#CBD5E1] bg-white p-5 dark:border-[#334155] dark:bg-[#111827]">
          <h2 className="flex items-center gap-2 text-base font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
            <FileCheck2
              className="h-4 w-4 text-[var(--brand-primary)] dark:text-[#2DD4BF]"
              aria-hidden="true"
            />
            4. Your Rights, Disconnection &amp; Data Deletion
          </h2>
          <ul className="mt-2 list-disc space-y-1.5 pl-5 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
            <li>
              <strong className="text-[var(--brand-ink)] dark:text-[#F8FAFC]">
                Self-Service OAuth Disconnection:
              </strong>{" "}
              You can disconnect linked social or business accounts at any time from your workspace
              Connected Accounts settings, which clears stored OAuth tokens and triggers upstream
              revocation where supported by the provider.
            </li>
            <li>
              <strong className="text-[var(--brand-ink)] dark:text-[#F8FAFC]">
                Data Export Requests:
              </strong>{" "}
              To request an export of your account or workspace records, submit a privacy request
              via our Contact desk or email{" "}
              <strong className="text-[var(--brand-ink)] dark:text-[#F8FAFC]">privacy@socionai.com</strong>.
            </li>
            <li>
              <strong className="text-[var(--brand-ink)] dark:text-[#F8FAFC]">
                Permanent Deletion Requests:
              </strong>{" "}
              Verified account and workspace deletion requests are completed within{" "}
              <strong className="text-[var(--brand-ink)] dark:text-[#F8FAFC]">30 calendar days</strong> per
              our Data Deletion Instructions, excluding records retained for statutory tax and
              billing compliance.
            </li>
          </ul>
        </section>

        <section className="rounded-xl border border-[#CBD5E1] bg-white p-5 dark:border-[#334155] dark:bg-[#111827]">
          <h2 className="flex items-center gap-2 text-base font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
            <Cookie className="h-4 w-4 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />
            5. Cookies &amp; Session Storage
          </h2>
          <p className="mt-2 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
            SocionAI uses strictly necessary <code>HttpOnly</code>, <code>SameSite=Strict</code>{" "}
            session cookies for authentication and CSRF protection, along with local browser
            storage for your selected light or dark theme preference.
          </p>

          <div className="mt-4 flex flex-wrap gap-2">
            <Link
              href="/data-deletion"
              aria-label="Read Data Deletion Instructions"
              className="inline-flex min-h-11 items-center rounded-lg px-3 py-2 text-xs font-bold text-[var(--brand-primary)] underline underline-offset-4 transition-colors hover:bg-[var(--brand-primary)]/10 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:text-[#2DD4BF] dark:hover:bg-[#2DD4BF]/10 dark:focus-visible:outline-[#2DD4BF]"
            >
              Data Deletion Instructions
            </Link>
            <Link
              href="/cookies"
              aria-label="Read Cookie and Session Policy"
              className="inline-flex min-h-11 items-center rounded-lg px-3 py-2 text-xs font-bold text-[var(--brand-primary)] underline underline-offset-4 transition-colors hover:bg-[var(--brand-primary)]/10 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:text-[#2DD4BF] dark:hover:bg-[#2DD4BF]/10 dark:focus-visible:outline-[#2DD4BF]"
            >
              Cookie &amp; Session Policy
            </Link>
            <Link
              href="/security"
              aria-label="Visit Security Trust Center"
              className="inline-flex min-h-11 items-center rounded-lg px-3 py-2 text-xs font-bold text-[var(--brand-primary)] underline underline-offset-4 transition-colors hover:bg-[var(--brand-primary)]/10 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:text-[#2DD4BF] dark:hover:bg-[#2DD4BF]/10 dark:focus-visible:outline-[#2DD4BF]"
            >
              Security Trust Center
            </Link>
            <Link
              href="/contact?topic=security"
              aria-label="Submit a Privacy or Data Request"
              className="inline-flex min-h-11 items-center rounded-lg bg-[var(--brand-primary)] px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-[#115E59] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:hover:bg-[#14B8A6] dark:focus-visible:outline-[#2DD4BF]"
            >
              Submit a Privacy Request
            </Link>
          </div>
        </section>
      </div>
    </PublicComplianceLayout>
  );
}
