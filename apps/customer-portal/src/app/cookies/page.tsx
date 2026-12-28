import { Cookie, KeyRound, SlidersHorizontal } from "lucide-react";
import Link from "next/link";
import React from "react";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function CookiePolicyPage(): React.ReactElement {
  return (
    <PublicComplianceLayout title="Cookie &amp; Session Policy" eyebrow="Privacy &amp; Storage">
      <div className="socion-hero-enter space-y-4">
        <section className="rounded-xl border border-[#CBD5E1] bg-white p-5 dark:border-[#334155] dark:bg-[#111827]">
          <h2 className="flex items-center gap-2 text-base font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
            <KeyRound className="h-4 w-4 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />
            1. Strictly Necessary Authentication Cookies
          </h2>
          <p className="mt-2 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
            The Workspace uses two strictly necessary authentication cookies to maintain
            authenticated sessions and protect against cross-site request forgery (CSRF). Both
            cookies are set with the <code>Secure</code> attribute in QA, Staging, and Production
            environments (omitted on local HTTP development):
          </p>
          <ul className="mt-2 list-disc space-y-1.5 pl-5 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
            <li>
              <code>access_token</code> — <code>HttpOnly</code>, <code>SameSite=Strict</code>,{" "}
              <code>Path=/</code>, configured maximum lifetime of{" "}
              <strong className="text-[var(--brand-ink)] dark:text-[#F8FAFC]">60 minutes</strong> (subject
              to earlier sign-out or session revocation).
            </li>
            <li>
              <code>refresh_token</code> — <code>HttpOnly</code>, <code>SameSite=Strict</code>,{" "}
              <code>Path=/api/v1/auth</code>, configured maximum lifetime of{" "}
              <strong className="text-[var(--brand-ink)] dark:text-[#F8FAFC]">30 days</strong> (subject to
              earlier sign-out or session revocation).
            </li>
          </ul>
        </section>

        <section className="rounded-xl border border-[#CBD5E1] bg-white p-5 dark:border-[#334155] dark:bg-[#111827]">
          <h2 className="flex items-center gap-2 text-base font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
            <Cookie className="h-4 w-4 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />
            2. Functional Preferences &amp; Browser Storage
          </h2>
          <p className="mt-2 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
            In addition to authentication cookies, the Workspace uses a client-readable
            preference cookie and browser <code>localStorage</code> entries for essential UI and
            workspace functionality:
          </p>
          <ul className="mt-2 list-disc space-y-1.5 pl-5 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
            <li>
              <code>socion-ai-theme</code> (cookie) — client-readable, <code>SameSite=Lax</code>,{" "}
              <code>Path=/</code>, configured maximum lifetime of{" "}
              <strong className="text-[var(--brand-ink)] dark:text-[#F8FAFC]">up to 1 year</strong>, used
              to remember your light or dark theme preference.
            </li>
            <li>
              <code>socion-ai-theme-v1</code> (<code>localStorage</code>) — persistent browser storage
              fallback for your light or dark theme preference.
            </li>
            <li>
              <strong className="text-[var(--brand-ink)] dark:text-[#F8FAFC]">
                Active Workspace &amp; OAuth Correlation (<code>localStorage</code>):
              </strong>{" "}
              stores your selected active workspace organization and temporary OAuth callback
              correlation state (<code>socion-ai:oauth-pending:*</code>) during channel connection
              flows.
            </li>
          </ul>
          <p className="mt-2 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
            The Workspace currently uses{" "}
            <strong className="text-[var(--brand-ink)] dark:text-[#F8FAFC]">
              no optional advertising or third-party tracking cookies
            </strong>
            .
          </p>
        </section>

        <section className="rounded-xl border border-[#CBD5E1] bg-white p-5 dark:border-[#334155] dark:bg-[#111827]">
          <h2 className="flex items-center gap-2 text-base font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
            <SlidersHorizontal
              className="h-4 w-4 text-[var(--brand-primary)] dark:text-[#2DD4BF]"
              aria-hidden="true"
            />
            3. Managing Preferences &amp; Browser Controls
          </h2>
          <p className="mt-2 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
            You can clear or block cookies and browser <code>localStorage</code> in your browser
            settings at any time. Disabling strictly necessary authentication cookies will prevent
            Workspace sign-in. Clearing browser cookies or local storage removes local
            browser state only—it does not delete server-side account records or revoke third-party
            OAuth provider access (see our Data Deletion Instructions and Privacy Policy for
            account removal and token revocation).
          </p>

          <div className="mt-4 flex flex-wrap gap-2">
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
              href="/data-deletion"
              aria-label="Read User Data Deletion Instructions"
              className="inline-flex min-h-11 items-center rounded-lg px-3 py-2 text-xs font-bold text-[var(--brand-primary)] underline underline-offset-4 transition-colors hover:bg-[var(--brand-primary)]/10 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:text-[#2DD4BF] dark:hover:bg-[#2DD4BF]/10 dark:focus-visible:outline-[#2DD4BF]"
            >
              Data Deletion Instructions
            </Link>
            <Link
              href="/contact?topic=security"
              aria-label="Contact Privacy and Security Desk"
              className="inline-flex min-h-11 items-center rounded-lg bg-[var(--brand-primary)] px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-[#115E59] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:hover:bg-[#14B8A6] dark:focus-visible:outline-[#2DD4BF]"
            >
              Contact Privacy Desk
            </Link>
          </div>
        </section>
      </div>
    </PublicComplianceLayout>
  );
}
