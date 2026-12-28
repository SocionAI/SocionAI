import { Building2, Compass, Layers, Scale } from "lucide-react";
import Link from "next/link";
import React from "react";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function AboutPage(): React.ReactElement {
  return (
    <PublicComplianceLayout title="About SocionAI" eyebrow="Company &amp; Platform">
      <div className="socion-hero-enter space-y-4">
        <section className="rounded-xl border border-[#CBD5E1] bg-white p-5 dark:border-[#334155] dark:bg-[#111827]">
          <h2 className="flex items-center gap-2 text-base font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
            <Compass className="h-4 w-4 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />
            Our Mission
          </h2>
          <p className="mt-2 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
            SocionAI unifies social publishing, Google Business Profile management, local SEO, CRM,
            unified messaging, and policy-aware AI automation for businesses, marketing teams, and
            enterprise organizations across web, Android, and iOS.
          </p>
        </section>

        <section className="rounded-xl border border-[#CBD5E1] bg-white p-5 dark:border-[#334155] dark:bg-[#111827]">
          <h2 className="flex items-center gap-2 text-base font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
            <Layers className="h-4 w-4 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />
            Platform Capabilities &amp; Trust
          </h2>
          <p className="mt-2 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
            Designed for multi-location brands and customer growth teams, SocionAI connects through
            official provider APIs, supports human-in-the-loop approval workflows before
            publication, and isolates customer workspaces with PostgreSQL Row-Level Security (RLS)
            and AES-256-GCM encrypted OAuth credentials.
          </p>
        </section>

        <section className="rounded-xl border border-[#CBD5E1] bg-white p-5 dark:border-[#334155] dark:bg-[#111827]">
          <h2 className="flex items-center gap-2 text-base font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
            <Scale className="h-4 w-4 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />
            Third-Party Trademarks
          </h2>
          <p className="mt-2 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
            Google, Google Business Profile, Google Analytics, Google Ads, YouTube, Meta, Facebook,
            Instagram, LinkedIn, X (Twitter), WhatsApp, Pinterest, and TikTok are trademarks of
            their respective owners. SocionAI is not affiliated with, endorsed by, or sponsored by
            these companies.
          </p>
        </section>

        <section className="rounded-xl border border-[#CBD5E1] bg-white p-5 dark:border-[#334155] dark:bg-[#111827]">
          <h2 className="flex items-center gap-2 text-base font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
            <Building2 className="h-4 w-4 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />
            Business &amp; Verification Inquiries
          </h2>
          <p className="mt-2 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
            Formal legal entity details and contractual terms are provided in executed Customer
            Order Forms or Enterprise Agreements. For customer onboarding, billing, or compliance
            verification inquiries, please reach out through our Help &amp; Compliance Desk.
          </p>

          <div className="mt-4 flex flex-wrap gap-2">
            <Link
              href="/features"
              aria-label="Explore Customer Platform Features"
              className="inline-flex min-h-11 items-center rounded-lg px-3 py-2 text-xs font-bold text-[var(--brand-primary)] underline underline-offset-4 transition-colors hover:bg-[var(--brand-primary)]/10 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:text-[#2DD4BF] dark:hover:bg-[#2DD4BF]/10 dark:focus-visible:outline-[#2DD4BF]"
            >
              Explore Features
            </Link>
            <Link
              href="/pricing"
              aria-label="View Customer Pricing Plans"
              className="inline-flex min-h-11 items-center rounded-lg px-3 py-2 text-xs font-bold text-[var(--brand-primary)] underline underline-offset-4 transition-colors hover:bg-[var(--brand-primary)]/10 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:text-[#2DD4BF] dark:hover:bg-[#2DD4BF]/10 dark:focus-visible:outline-[#2DD4BF]"
            >
              View Pricing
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
              aria-label="Contact Customer Support and Compliance Desk"
              className="inline-flex min-h-11 items-center rounded-lg bg-[var(--brand-primary)] px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-[#115E59] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:hover:bg-[#14B8A6] dark:focus-visible:outline-[#2DD4BF]"
            >
              Contact Us
            </Link>
          </div>
        </section>
      </div>
    </PublicComplianceLayout>
  );
}
