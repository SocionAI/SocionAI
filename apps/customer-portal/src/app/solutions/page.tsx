"use client";

import {
  ArrowRight,
  Building2,
  CheckCircle2,
  Globe,
  ShieldCheck,
  Smartphone,
  TrendingUp,
  User,
} from "lucide-react";
import Link from "next/link";
import React, { useMemo, useState } from "react";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

type SolutionSegment =
  | "All"
  | "Solo & Small Business"
  | "Multi-Location"
  | "Marketing Teams"
  | "Security & Enterprise";

interface SolutionItem {
  id: string;
  segment: Exclude<SolutionSegment, "All">;
  title: string;
  badge: string;
  description: string;
  highlights: string[];
  recommendedPlan: string;
  href: string;
  ctaLabel: string;
  icon: React.ReactNode;
}

const SEGMENTS: SolutionSegment[] = [
  "All",
  "Solo & Small Business",
  "Multi-Location",
  "Marketing Teams",
  "Security & Enterprise",
];

const SOLUTIONS: SolutionItem[] = [
  {
    id: "solo-creators",
    segment: "Solo & Small Business",
    title: "Solo Business Owners & Creators",
    badge: "Starter Workspace",
    description:
      "Run your entire digital presence from one workspace—generate on-brand social posts with AI, schedule campaigns, and reply to inbound customer messages.",
    highlights: [
      "AI Creative Studio with Brand Kit voice & color guardrails",
      "Content calendar across social channels & Google Business",
      "Unified inbox & CRM lead capture with 14-day free trial",
    ],
    recommendedPlan: "Growth Starter ($79/mo)",
    href: "/creative-studio",
    ctaLabel: "Explore AI Studio",
    icon: <User className="h-5 w-5 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />,
  },
  {
    id: "multi-location",
    segment: "Multi-Location",
    title: "Multi-Location & Franchise Brands",
    badge: "Local & Reputation",
    description:
      "Centralize Google Business Profile locations, localized social campaigns, review approvals, and store-level analytics inside one customer organization.",
    highlights: [
      "Bulk GBP post & location sync with validation",
      "Mandatory approval gate for <3-star review replies",
      "Per-location Marketing Score & call tracking",
    ],
    recommendedPlan: "Business Growth Pro ($249/mo)",
    href: "/publishing",
    ctaLabel: "Explore Publishing & GBP",
    icon: <Building2 className="h-5 w-5 text-[#0D9488] dark:text-[#2DD4BF]" aria-hidden="true" />,
  },
  {
    id: "marketing-teams",
    segment: "Marketing Teams",
    title: "High-Velocity Marketing & Growth Teams",
    badge: "AI & Automation",
    description:
      "Accelerate campaign production with AI Creative Studio, CRM lead capture, visual workflow automations, and real-time BI attribution.",
    highlights: [
      "Multi-provider AI routing with hard FinOps token caps",
      "Unified Inbox across social DMs, comments & WhatsApp",
      "Web, Android & iOS mobile parity for on-the-go approvals",
    ],
    recommendedPlan: "Business Growth Pro ($249/mo)",
    href: "/automations",
    ctaLabel: "Explore Automations",
    icon: <TrendingUp className="h-5 w-5 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />,
  },
  {
    id: "enterprise-security",
    segment: "Security & Enterprise",
    title: "Security-First Businesses & Enterprises",
    badge: "Governance & Isolation",
    description:
      "Protect customer data and connected accounts with PostgreSQL Row-Level Security, AES-256-GCM OAuth vaults, optional TOTP MFA, and append-only audit logs.",
    highlights: [
      "Tenant isolation with FORCE ROW LEVEL SECURITY",
      "Connection-time SSRF protection & webhook HMAC verification",
      "Database-enforced append-only audit protections & sandbox mode",
    ],
    recommendedPlan: "Enterprise (Custom Contract)",
    href: "/security",
    ctaLabel: "Security Trust Center",
    icon: <ShieldCheck className="h-5 w-5 text-[#0D9488] dark:text-[#2DD4BF]" aria-hidden="true" />,
  },
];

export default function SolutionsPage(): React.ReactElement {
  const [selectedSegment, setSelectedSegment] = useState<SolutionSegment>("All");
  const partnerUrl = process.env.NEXT_PUBLIC_PARTNER_PORTAL_URL ?? "http://localhost:3001";

  const visibleSolutions = useMemo(() => {
    if (selectedSegment === "All") return SOLUTIONS;
    return SOLUTIONS.filter((s) => s.segment === selectedSegment);
  }, [selectedSegment]);

  return (
    <PublicComplianceLayout title="Customer Solutions by Business Stage" eyebrow="SocionAI Customer Suite">
      {/* Intro & Filter */}
      <section className="socion-hero-enter space-y-4 rounded-xl border border-[#CBD5E1] bg-white p-6 dark:border-[#334155] dark:bg-[#111827]">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="max-w-2xl space-y-1">
            <p className="text-xs font-extrabold tracking-wider text-[var(--brand-primary)] uppercase dark:text-[#2DD4BF]">
              Tailored For Customers &amp; Businesses
            </p>
            <h2 className="text-lg font-black text-[var(--brand-ink)] dark:text-white">
              Choose the Workspace Setup That Fits Your Team
            </h2>
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Whether you operate a single brand or manage dozens of business locations, every
              solution shares one synchronized backend across Web, Android, and iOS.
            </p>
          </div>
          <Link
            href="/features"
            className="inline-flex min-h-11 items-center gap-1.5 rounded-[8px] border border-[#CBD5E1] px-4 py-2 text-xs font-bold transition-colors hover:bg-[#F1F5F9] focus-visible:outline-2 focus-visible:outline-[var(--brand-primary)] dark:border-[#334155] dark:hover:bg-[#1E293B]"
          >
            Browse All Features
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
        </div>

        <div className="flex flex-wrap gap-2 pt-1" role="tablist" aria-label="Solution Segments">
          {SEGMENTS.map((seg) => (
            <button
              key={seg}
              type="button"
              role="tab"
              aria-selected={selectedSegment === seg}
              aria-controls="solutions-cards-grid"
              data-testid={`solution-seg-${seg}`}
              onClick={() => setSelectedSegment(seg)}
              className={`min-h-11 rounded-lg px-3.5 py-2 text-xs font-bold transition-colors focus-visible:outline-2 focus-visible:outline-[var(--brand-primary)] ${
                selectedSegment === seg
                  ? "bg-[var(--brand-primary)] text-white"
                  : "border border-[#CBD5E1] bg-[#F8FAFC] text-[#334155] hover:border-[var(--brand-primary)] dark:border-[#334155] dark:bg-[#090D16] dark:text-slate-300"
              }`}
            >
              {seg}
            </button>
          ))}
        </div>
        <p
          data-testid="solutions-result-count"
          aria-live="polite"
          className="text-xs font-semibold text-[#475569] dark:text-[#94A3B8]"
        >
          Showing {visibleSolutions.length} of {SOLUTIONS.length} solutions
        </p>
      </section>

      {/* Customer Solution Cards */}
      <section id="solutions-cards-grid" aria-label="Customer Solutions" className="grid gap-5 md:grid-cols-2">
        {visibleSolutions.map((sol) => (
          <article
            key={sol.id}
            data-testid={`solution-card-${sol.id}`}
            className="flex flex-col justify-between rounded-xl border border-[#CBD5E1] bg-white p-6 shadow-xs transition-all duration-200 hover:-translate-y-0.5 hover:shadow-md dark:border-[#334155] dark:bg-[#111827]"
          >
            <div>
              <div className="flex items-center justify-between gap-3">
                <span className="inline-flex h-10 w-10 items-center justify-center rounded-lg bg-[#F0FDFA] dark:bg-[#1E293B]">
                  {sol.icon}
                </span>
                <span className="rounded-full bg-[#F0FDFA] px-2.5 py-1 text-[11px] font-bold text-[var(--brand-primary)] dark:bg-[#1E293B] dark:text-[#2DD4BF]">
                  {sol.badge}
                </span>
              </div>
              <h3 className="mt-4 text-base font-bold text-[var(--brand-ink)] dark:text-white">
                {sol.title}
              </h3>
              <p className="mt-2 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
                {sol.description}
              </p>
              <ul className="mt-4 space-y-1.5 text-xs text-[#334155] dark:text-[#CBD5E1]">
                {sol.highlights.map((item) => (
                  <li key={item} className="flex items-center gap-2">
                    <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-[#0D9488] dark:text-[#2DD4BF]" aria-hidden="true" />
                    <span>{item}</span>
                  </li>
                ))}
              </ul>
            </div>

            <div className="mt-5 flex flex-wrap items-center justify-between gap-2 border-t border-[#E2E8F0] pt-4 text-xs dark:border-[#334155]">
              <span className="font-semibold text-[#475569] dark:text-[#94A3B8]">
                Recommended: <strong className="text-[var(--brand-ink)] dark:text-white">{sol.recommendedPlan}</strong>
              </span>
              <Link
                href={sol.href}
                className="inline-flex min-h-11 items-center gap-1 rounded-md py-2 font-bold text-[var(--brand-primary)] hover:underline focus-visible:outline-2 focus-visible:outline-[var(--brand-primary)] dark:text-[#2DD4BF]"
              >
                {sol.ctaLabel}
                <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Link>
            </div>
          </article>
        ))}
      </section>

      {/* Cross-Platform Mobile & Web Banner */}
      <section className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-[#CBD5E1] bg-white p-6 dark:border-[#334155] dark:bg-[#111827]">
        <div className="flex items-start gap-3">
          <span className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-[#F0FDFA] dark:bg-[#1E293B]">
            <Smartphone className="h-5 w-5 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />
          </span>
          <div>
            <h2 className="text-sm font-bold">Synchronized Across Web, Android &amp; iOS</h2>
            <p className="mt-1 text-xs text-[#475569] dark:text-[#94A3B8]">
              Your brand kit, scheduled posts, CRM pipeline, and review approvals stay in sync
              across the Customer Web Portal and native 5-tab Android/iOS apps.
            </p>
          </div>
        </div>
        <div className="flex flex-wrap gap-3">
          <Link
            href="/pricing"
            className="inline-flex min-h-11 items-center rounded-[8px] bg-[var(--brand-primary)] px-4 py-2 text-xs font-bold text-white transition-colors hover:bg-[#134E4A] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)]"
          >
            Compare Plans
          </Link>
          <Link
            href="/contact"
            className="inline-flex min-h-11 items-center rounded-[8px] border border-[#CBD5E1] px-4 py-2 text-xs font-bold transition-colors hover:bg-[#F1F5F9] focus-visible:outline-2 focus-visible:outline-[var(--brand-primary)] dark:border-[#334155] dark:hover:bg-[#1E293B]"
          >
            Contact Sales
          </Link>
        </div>
      </section>

      {/* Single Separated Partner Entry Point */}
      <section
        aria-label="Partner Entry Point"
        className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-dashed border-[#CBD5E1] bg-white/70 px-5 py-4 text-xs dark:border-[#334155] dark:bg-[#111827]/70"
      >
        <div className="flex items-center gap-2 text-[#475569] dark:text-[#94A3B8]">
          <Globe className="h-4 w-4 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />
          <span>
            Looking for multi-client agency or service-provider partner tools? Visit SocionAI
            for Partners.
          </span>
        </div>
        <a
          href={partnerUrl}
          data-testid="solutions-partner-link"
          className="inline-flex min-h-11 items-center gap-1 rounded-md border border-[var(--brand-primary)]/40 px-3.5 py-2 font-bold text-[var(--brand-primary)] transition-colors hover:bg-[#F0FDFA] focus-visible:outline-2 focus-visible:outline-[var(--brand-primary)] dark:border-[#2DD4BF]/40 dark:text-[#2DD4BF] dark:hover:bg-white/10"
        >
          Partner with us
          <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
        </a>
      </section>
    </PublicComplianceLayout>
  );
}
