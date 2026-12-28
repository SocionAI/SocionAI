import { AlertOctagon, Scale, ShieldCheck, UserCheck } from "lucide-react";
import Link from "next/link";
import React from "react";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function AcceptableUsePage(): React.ReactElement {
  return (
    <PublicComplianceLayout
      title="Acceptable Use &amp; Platform Safety Policy"
      eyebrow="API &amp; Channel Protection"
    >
      <div className="socion-hero-enter space-y-4">
        <section className="rounded-xl border border-[#CBD5E1] bg-white p-5 dark:border-[#334155] dark:bg-[#111827]">
          <h2 className="flex items-center gap-2 text-base font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
            <ShieldCheck
              className="h-4 w-4 text-[var(--brand-primary)] dark:text-[#2DD4BF]"
              aria-hidden="true"
            />
            1. Official APIs Only
          </h2>
          <p className="mt-2 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
            SocionAI operates strictly through official, authorized APIs. Workspace users and
            customer organizations must never use the platform to scrape third-party websites,
            bypass rate limits, or automate unauthorized browser actions.
          </p>
        </section>

        <section className="rounded-xl border border-[#CBD5E1] bg-white p-5 dark:border-[#334155] dark:bg-[#111827]">
          <h2 className="flex items-center gap-2 text-base font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
            <AlertOctagon
              className="h-4 w-4 text-[var(--brand-primary)] dark:text-[#2DD4BF]"
              aria-hidden="true"
            />
            2. Prohibited Automation, Content &amp; Security Abuse
          </h2>
          <ul className="mt-2 list-disc space-y-1.5 pl-5 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
            <li>
              <strong className="text-[var(--brand-ink)] dark:text-[#F8FAFC]">
                Prohibited Engagement &amp; Spam:
              </strong>{" "}
              Generating fake or incentivized reviews on Google Business Profile, sending
              unsolicited bulk messages on WhatsApp without documented opt-in consent, or running
              synthetic likes, follows, or comment spam on Meta, YouTube, X, LinkedIn, Pinterest, or
              TikTok.
            </li>
            <li>
              <strong className="text-[var(--brand-ink)] dark:text-[#F8FAFC]">
                Unlawful Content, Phishing &amp; Malware:
              </strong>{" "}
              Publishing unlawful, defamatory, or infringing material, or distributing phishing
              links, deceptive redirects, or malware through scheduled posts, campaigns, or
              messaging channels.
            </li>
            <li>
              <strong className="text-[var(--brand-primary)] dark:text-[#2DD4BF]">
                Unauthorized Security Probing:
              </strong>{" "}
              Attempting to probe internal network addresses, bypass SSRF outbound protections,
              circumvent tenant isolation, or test platform vulnerabilities without written
              authorization.
            </li>
          </ul>
        </section>

        <section className="rounded-xl border border-[#CBD5E1] bg-white p-5 dark:border-[#334155] dark:bg-[#111827]">
          <h2 className="flex items-center gap-2 text-base font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
            <UserCheck className="h-4 w-4 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />
            3. Human-in-the-Loop Safeguards
          </h2>
          <p className="mt-2 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
            Sensitive customer engagements—including low-rating review replies, pre-approved
            WhatsApp template broadcasts with documented opt-in consent, and outbound campaign
            publications—require explicit workspace approval workflows before publication.
          </p>
        </section>

        <section className="rounded-xl border border-[#CBD5E1] bg-white p-5 dark:border-[#334155] dark:bg-[#111827]">
          <h2 className="flex items-center gap-2 text-base font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
            <Scale className="h-4 w-4 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />
            4. Enforcement, Suspension &amp; Reporting
          </h2>
          <p className="mt-2 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
            Consistent with our Terms of Service, suspected security incidents or policy
            violations may result in temporary workspace suspension during investigation, or
            permanent account termination for severe or repeated breaches. To report suspected
            abuse or a security concern, contact our Help &amp; Compliance Desk.
          </p>

          <div className="mt-4 flex flex-wrap gap-2">
            <Link
              href="/terms"
              aria-label="Read Terms of Service"
              className="inline-flex min-h-11 items-center rounded-lg px-3 py-2 text-xs font-bold text-[var(--brand-primary)] underline underline-offset-4 transition-colors hover:bg-[var(--brand-primary)]/10 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:text-[#2DD4BF] dark:hover:bg-[#2DD4BF]/10 dark:focus-visible:outline-[#2DD4BF]"
            >
              Terms of Service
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
              href="/contact?topic=security"
              aria-label="Report Abuse or Security Concern"
              className="inline-flex min-h-11 items-center rounded-lg bg-[var(--brand-primary)] px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-[#115E59] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:hover:bg-[#14B8A6] dark:focus-visible:outline-[#2DD4BF]"
            >
              Report Abuse or Security Issue
            </Link>
          </div>
        </section>
      </div>
    </PublicComplianceLayout>
  );
}
