"use client";

import {
  ArrowRight,
  BarChart3,
  Bot,
  CalendarDays,
  CheckCircle2,
  CreditCard,
  Inbox,
  MapPin,
  Palette,
  PhoneCall,
  Search,
  ShieldCheck,
  Smartphone,
  Users,
  X,
} from "lucide-react";
import Link from "next/link";
import React, { useMemo, useState } from "react";
import { CustomerProviderLogo } from "@/components/CustomerProviderLogo";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

type FeatureCategory =
  | "All"
  | "Content & AI"
  | "Publishing & Inbox"
  | "CRM & Automation"
  | "Analytics & SEO"
  | "Security & Mobile";

type AvailabilityStatus = "Available" | "Requires OAuth" | "Sandbox / Limited";

interface FeatureItem {
  id: string;
  category: Exclude<FeatureCategory, "All">;
  title: string;
  status: AvailabilityStatus;
  description: string;
  highlights: string[];
  href: string;
  ctaLabel: string;
  icon: React.ReactNode;
}

const CATEGORIES: FeatureCategory[] = [
  "All",
  "Content & AI",
  "Publishing & Inbox",
  "CRM & Automation",
  "Analytics & SEO",
  "Security & Mobile",
];

const STATUS_FILTERS: Array<"All Statuses" | AvailabilityStatus> = [
  "All Statuses",
  "Available",
  "Requires OAuth",
  "Sandbox / Limited",
];

const FEATURES: FeatureItem[] = [
  {
    id: "ai-studio",
    category: "Content & AI",
    title: "AI Creative Studio & Multi-Provider Routing",
    status: "Available",
    description:
      "Generate on-brand social captions, posters, Google Business updates, and campaign copy using Gemini, OpenAI, and Anthropic with hard monthly token caps.",
    highlights: ["Brand Kit voice & color guardrails", "Automatic provider failover", "Real-time token metering"],
    href: "/creative-studio",
    ctaLabel: "Open AI Studio",
    icon: <Palette className="h-5 w-5 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />,
  },
  {
    id: "publishing",
    category: "Publishing & Inbox",
    title: "Content Calendar & Omnichannel Publishing",
    status: "Requires OAuth",
    description:
      "Plan, schedule, and publish posts across Meta, LinkedIn, X, YouTube, Pinterest, and Google Business Profile from a unified calendar.",
    highlights: ["Visual calendar & queue views", "Per-channel formatting", "Scheduled & immediate publishing"],
    href: "/publishing",
    ctaLabel: "Open Publishing",
    icon: <CalendarDays className="h-5 w-5 text-[#0D9488] dark:text-[#2DD4BF]" aria-hidden="true" />,
  },
  {
    id: "gbp",
    category: "Publishing & Inbox",
    title: "Google Business Profile Management",
    status: "Requires OAuth",
    description:
      "Sync verified business locations, publish local updates, and respond to customer reviews faster across every store or branch.",
    highlights: ["Multi-location profile sync", "Review monitoring & drafts", "Local post scheduling"],
    href: "/publishing",
    ctaLabel: "Manage Locations",
    icon: <MapPin className="h-5 w-5 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />,
  },
  {
    id: "approvals",
    category: "Content & AI",
    title: "Human-in-the-Loop Content Approvals",
    status: "Available",
    description:
      "Route campaign drafts and sensitive replies (such as reviews under 3 stars) through team sign-off before anything goes live.",
    highlights: ["Configurable approval gates", "Revision & comment history", "Role-based reviewer permissions"],
    href: "/approvals",
    ctaLabel: "View Approvals",
    icon: <CheckCircle2 className="h-5 w-5 text-[#0D9488] dark:text-[#2DD4BF]" aria-hidden="true" />,
  },
  {
    id: "inbox",
    category: "Publishing & Inbox",
    title: "Unified Customer Inbox & WhatsApp Messaging",
    status: "Requires OAuth",
    description:
      "Respond to WhatsApp Business messages, Meta comments, LinkedIn inquiries, and Google reviews from one prioritized queue.",
    highlights: ["24-hour messaging window tracking", "Pre-approved WhatsApp templates", "One-click lead capture"],
    href: "/inbox",
    ctaLabel: "Open Unified Inbox",
    icon: <Inbox className="h-5 w-5 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />,
  },
  {
    id: "crm",
    category: "CRM & Automation",
    title: "CRM & Lead Pipeline Management",
    status: "Available",
    description:
      "Capture inbound leads from social, inbox, and campaigns; track pipeline stages, activities, and CSV imports/exports.",
    highlights: ["Companies, contacts & deals", "Activity & follow-up timeline", "Bulk import & export"],
    href: "/crm",
    ctaLabel: "Open CRM",
    icon: <Users className="h-5 w-5 text-[#0D9488] dark:text-[#2DD4BF]" aria-hidden="true" />,
  },
  {
    id: "automation",
    category: "CRM & Automation",
    title: "Visual Marketing Automation",
    status: "Available",
    description:
      "Build multi-step marketing workflows with graph orchestration, execution logs, and safety guardrails.",
    highlights: ["Visual workflow builder", "Live run & error monitoring", "Approval-gated actions"],
    href: "/automations",
    ctaLabel: "Open Automations",
    icon: <Bot className="h-5 w-5 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />,
  },
  {
    id: "telephony",
    category: "CRM & Automation",
    title: "Business Calling & Softphone",
    status: "Sandbox / Limited",
    description:
      "Place and log customer calls directly inside your workspace with call notes and CRM follow-up (live phone calling requires a configured provider).",
    highlights: ["In-app dialer & call logs", "Disposition & follow-up tasks", "Sandbox test mode supported"],
    href: "/crm",
    ctaLabel: "View Call Workflows",
    icon: <PhoneCall className="h-5 w-5 text-[#0D9488] dark:text-[#2DD4BF]" aria-hidden="true" />,
  },
  {
    id: "seo",
    category: "Analytics & SEO",
    title: "SEO Audits & Search Console Insights",
    status: "Available",
    description:
      "Verify site ownership, run SSRF-hardened page crawls, track competitor benchmarks, and monitor Search Console visibility.",
    highlights: ["On-page SEO & CRO audits", "Competitor tracking", "Site verification workflows"],
    href: "/seo",
    ctaLabel: "Open SEO Tools",
    icon: <Search className="h-5 w-5 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />,
  },
  {
    id: "analytics",
    category: "Analytics & SEO",
    title: "Analytics BI, GA4 & Scheduled Reports",
    status: "Available",
    description:
      "Combine Marketing Score, campaign ROI, and connected GA4 / Google Ads metrics into exportable CSV and PDF executive reports.",
    highlights: ["Cross-channel KPIs", "GA4 & Ads attribution (with OAuth)", "Downloadable BI exports"],
    href: "/analytics",
    ctaLabel: "Open Analytics",
    icon: <BarChart3 className="h-5 w-5 text-[#0D9488] dark:text-[#2DD4BF]" aria-hidden="true" />,
  },
  {
    id: "security-billing",
    category: "Security & Mobile",
    title: "Workspace Isolation, MFA & Billing",
    status: "Available",
    description:
      "Keep every business workspace isolated at the database layer, protect logins with optional TOTP MFA, and manage subscriptions transparently.",
    highlights: ["PostgreSQL RLS isolation", "Encrypted OAuth credential vault", "Self-serve billing & invoices"],
    href: "/settings/security",
    ctaLabel: "Security Settings",
    icon: <ShieldCheck className="h-5 w-5 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />,
  },
  {
    id: "mobile",
    category: "Security & Mobile",
    title: "Customer Android & iOS Mobile Apps",
    status: "Available",
    description:
      "Operate your workspace on the go with native 5-tab Expo apps (Home, Studio, Inbox, Growth, Account), encrypted token storage, and offline draft sync.",
    highlights: ["Shared backend source of truth", "Expo SecureStore token encryption", "Offline mutation queue"],
    href: "/dashboard",
    ctaLabel: "Open Web Dashboard",
    icon: <Smartphone className="h-5 w-5 text-[#0D9488] dark:text-[#2DD4BF]" aria-hidden="true" />,
  },
];

const INTEGRATION_GROUPS = [
  {
    category: "Social Publishing",
    items: [
      { key: "meta", label: "Meta (FB & IG)", status: "Requires OAuth" },
      { key: "linkedin", label: "LinkedIn", status: "Requires OAuth" },
      { key: "x", label: "X (Twitter)", status: "Requires OAuth" },
      { key: "youtube", label: "YouTube", status: "Requires OAuth" },
      { key: "pinterest", label: "Pinterest", status: "Requires OAuth" },
      { key: "tiktok", label: "TikTok", status: "Sandbox Verified" },
    ],
  },
  {
    category: "Business Profile & Messaging",
    items: [
      { key: "google_business", label: "Google Business Profile", status: "Requires OAuth" },
      { key: "whatsapp", label: "WhatsApp Business", status: "Requires OAuth" },
    ],
  },
  {
    category: "Advertising & Analytics",
    items: [
      { key: "google_ads", label: "Google Ads", status: "Requires OAuth" },
      { key: "google_analytics", label: "Google Analytics 4 (GA4)", status: "Requires OAuth" },
      { key: "google_search_console", label: "Google Search Console", status: "Available" },
    ],
  },
  {
    category: "AI Providers",
    items: [
      { key: "gemini", label: "Google Gemini", status: "Available" },
      { key: "openai", label: "OpenAI", status: "Available" },
      { key: "anthropic", label: "Anthropic Claude", status: "Available" },
    ],
  },
] as const;

function statusBadgeClass(status: AvailabilityStatus): string {
  if (status === "Available") {
    return "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300";
  }
  if (status === "Requires OAuth") {
    return "bg-[#F0FDFA] text-[var(--brand-primary)] dark:bg-[#1E293B] dark:text-[#2DD4BF]";
  }
  return "bg-amber-500/15 text-amber-700 dark:text-amber-300";
}

export default function FeaturesPage(): React.ReactElement {
  const [selectedCategory, setSelectedCategory] = useState<FeatureCategory>("All");
  const [selectedStatus, setSelectedStatus] = useState<"All Statuses" | AvailabilityStatus>("All Statuses");
  const [searchQuery, setSearchQuery] = useState("");

  const filteredFeatures = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return FEATURES.filter((item) => {
      if (selectedCategory !== "All" && item.category !== selectedCategory) return false;
      if (selectedStatus !== "All Statuses" && item.status !== selectedStatus) return false;
      if (!q) return true;
      return (
        item.title.toLowerCase().includes(q) ||
        item.description.toLowerCase().includes(q) ||
        item.category.toLowerCase().includes(q) ||
        item.highlights.some((h) => h.toLowerCase().includes(q))
      );
    });
  }, [selectedCategory, selectedStatus, searchQuery]);

  const resetFilters = (): void => {
    setSelectedCategory("All");
    setSelectedStatus("All Statuses");
    setSearchQuery("");
  };

  return (
    <PublicComplianceLayout title="Customer Platform Features" eyebrow="SocionAI Customer Suite">
      {/* Overview Summary */}
      <section className="socion-hero-enter rounded-xl border border-[#CBD5E1] bg-white p-6 dark:border-[#334155] dark:bg-[#111827]">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="max-w-2xl space-y-1.5">
            <p className="text-xs font-extrabold tracking-wider text-[var(--brand-primary)] uppercase dark:text-[#2DD4BF]">
              Verified Customer Capabilities
            </p>
            <h2 className="text-lg font-black text-[var(--brand-ink)] dark:text-white">
              Everything Your Business Needs to Create, Publish, Convert, and Measure
            </h2>
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Filter by category or availability status below. Every capability links directly to its
              live Workspace route.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Link
              href="/pricing"
              className="inline-flex min-h-11 items-center gap-1.5 rounded-[8px] bg-[var(--brand-primary)] px-4 py-2 text-xs font-bold text-white transition-colors hover:bg-[#134E4A] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)]"
            >
              <CreditCard className="h-3.5 w-3.5" aria-hidden="true" />
              View Plans &amp; 14-Day Trial
            </Link>
            <a
              href="#integrations"
              className="inline-flex min-h-11 items-center gap-1.5 rounded-[8px] border border-[#CBD5E1] px-4 py-2 text-xs font-bold transition-colors hover:bg-[#F1F5F9] focus-visible:outline-2 focus-visible:outline-[var(--brand-primary)] dark:border-[#334155] dark:hover:bg-[#1E293B]"
            >
              Connected Accounts
            </a>
          </div>
        </div>
      </section>

      {/* Filter & Search Bar */}
      <section
        aria-label="Filter Features"
        className="space-y-4 rounded-xl border border-[#CBD5E1] bg-white p-5 dark:border-[#334155] dark:bg-[#111827]"
      >
        <div className="flex flex-wrap items-center gap-2" role="tablist" aria-label="Feature Categories">
          {CATEGORIES.map((cat) => (
            <button
              key={cat}
              type="button"
              role="tab"
              aria-selected={selectedCategory === cat}
              aria-controls="features-capabilities-grid"
              data-testid={`feature-cat-${cat}`}
              onClick={() => setSelectedCategory(cat)}
              className={`min-h-11 rounded-lg px-3.5 py-2 text-xs font-bold transition-colors focus-visible:outline-2 focus-visible:outline-[var(--brand-primary)] ${
                selectedCategory === cat
                  ? "bg-[var(--brand-primary)] text-white"
                  : "border border-[#CBD5E1] bg-[#F8FAFC] text-[#334155] hover:border-[var(--brand-primary)] dark:border-[#334155] dark:bg-[#090D16] dark:text-slate-300"
              }`}
            >
              {cat}
            </button>
          ))}
        </div>

        <div className="grid gap-3 sm:grid-cols-12">
          <div className="relative sm:col-span-8">
            <Search
              className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#64748B]"
              aria-hidden="true"
            />
            <input
              type="search"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search capabilities (e.g. AI Studio, WhatsApp, SEO, CRM)..."
              aria-label="Search capabilities"
              data-testid="feature-search-input"
              className="min-h-11 w-full rounded-lg border border-[#CBD5E1] bg-[#F8FAFC] pl-9 pr-11 text-xs text-[var(--brand-ink)] focus:border-[var(--brand-primary)] focus:outline-none dark:border-[#334155] dark:bg-[#090D16] dark:text-white"
            />
            {searchQuery ? (
              <button
                type="button"
                aria-label="Clear search"
                onClick={() => setSearchQuery("")}
                className="absolute right-1 top-1/2 inline-flex min-h-9 min-w-9 -translate-y-1/2 items-center justify-center rounded text-[#64748B] hover:text-[var(--brand-ink)] focus-visible:outline-2 focus-visible:outline-[var(--brand-primary)] dark:hover:text-white"
              >
                <X className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            ) : null}
          </div>
          <div className="sm:col-span-4">
            <select
              aria-label="Filter by availability status"
              data-testid="feature-status-select"
              value={selectedStatus}
              onChange={(e) => setSelectedStatus(e.target.value as "All Statuses" | AvailabilityStatus)}
              className="min-h-11 w-full rounded-lg border border-[#CBD5E1] bg-[#F8FAFC] px-3 text-xs font-semibold text-[var(--brand-ink)] focus:border-[var(--brand-primary)] focus:outline-none dark:border-[#334155] dark:bg-[#090D16] dark:text-white"
            >
              {STATUS_FILTERS.map((st) => (
                <option key={st} value={st}>
                  {st}
                </option>
              ))}
            </select>
          </div>
        </div>
        <p
          data-testid="features-result-count"
          aria-live="polite"
          className="text-xs font-semibold text-[#475569] dark:text-[#94A3B8]"
        >
          Showing {filteredFeatures.length} of {FEATURES.length} capabilities
        </p>
      </section>

      {/* Capabilities Grid / Empty State */}
      {filteredFeatures.length === 0 ? (
        <section
          id="features-capabilities-grid"
          data-testid="features-empty-state"
          className="rounded-xl border border-dashed border-[#CBD5E1] bg-white p-8 text-center dark:border-[#334155] dark:bg-[#111827]"
        >
          <p className="text-sm font-bold text-[var(--brand-ink)] dark:text-white">
            No matching capabilities found
          </p>
          <p className="mt-1 text-xs text-[#475569] dark:text-[#94A3B8]">
            Try clearing your search query or switching to another category or status filter.
          </p>
          <button
            type="button"
            data-testid="features-reset-filters-btn"
            onClick={resetFilters}
            className="mt-4 inline-flex min-h-11 items-center rounded-lg bg-[var(--brand-primary)] px-4 py-2 text-xs font-bold text-white transition-colors hover:bg-[#134E4A] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)]"
          >
            Reset Filters
          </button>
        </section>
      ) : (
        <section id="features-capabilities-grid" aria-label="Capabilities List" className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {filteredFeatures.map((cap) => (
            <article
              key={cap.id}
              data-testid={`feature-card-${cap.id}`}
              className="flex flex-col justify-between rounded-xl border border-[#CBD5E1] bg-white p-5 shadow-xs transition-all duration-200 hover:-translate-y-0.5 hover:shadow-md dark:border-[#334155] dark:bg-[#111827]"
            >
              <div>
                <div className="mb-3 flex items-center justify-between gap-2">
                  <div className="inline-flex h-10 w-10 items-center justify-center rounded-lg bg-[#F0FDFA] dark:bg-[#1E293B]">
                    {cap.icon}
                  </div>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold ${statusBadgeClass(cap.status)}`}
                  >
                    {cap.status}
                  </span>
                </div>
                <p className="text-[10px] font-bold tracking-wider text-[var(--brand-primary)] uppercase dark:text-[#2DD4BF]">
                  {cap.category}
                </p>
                <h3 className="mt-1 text-sm font-bold text-[var(--brand-ink)] dark:text-white">
                  {cap.title}
                </h3>
                <p className="mt-2 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
                  {cap.description}
                </p>
                <ul className="mt-3 space-y-1.5 text-[11px] text-[#334155] dark:text-slate-300">
                  {cap.highlights.map((h) => (
                    <li key={h} className="flex items-center gap-1.5">
                      <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-[#0D9488] dark:text-[#2DD4BF]" aria-hidden="true" />
                      <span>{h}</span>
                    </li>
                  ))}
                </ul>
              </div>
              <div className="mt-4 border-t border-[#E2E8F0] pt-3 dark:border-[#334155]">
                <Link
                  href={cap.href}
                  className="inline-flex min-h-11 items-center gap-1 rounded-md py-2 text-xs font-bold text-[var(--brand-primary)] hover:underline focus-visible:outline-2 focus-visible:outline-[var(--brand-primary)] dark:text-[#2DD4BF]"
                >
                  {cap.ctaLabel}
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Link>
              </div>
            </article>
          ))}
        </section>
      )}

      {/* Categorized Channel, Analytics & AI Integrations */}
      <section
        id="integrations"
        className="space-y-4 rounded-xl border border-[#CBD5E1] bg-white p-6 dark:border-[#334155] dark:bg-[#111827]"
      >
        <div className="flex flex-wrap items-end justify-between gap-2">
          <div>
            <h2 className="text-base font-bold">Categorized Channel, Analytics &amp; AI Integrations</h2>
            <p className="mt-1 text-xs text-[#475569] dark:text-[#94A3B8]">
              OAuth 2.0 credentials are encrypted at rest with AES-256-GCM; sandbox mode is supported
              for safe testing.
            </p>
          </div>
          <Link
            href="/security"
            className="inline-flex min-h-11 items-center rounded-md py-2 text-xs font-bold text-[var(--brand-primary)] hover:underline focus-visible:outline-2 focus-visible:outline-[var(--brand-primary)] dark:text-[#2DD4BF]"
          >
            Security Trust Center →
          </Link>
        </div>

        <div className="grid gap-4 md:grid-cols-2">
          {INTEGRATION_GROUPS.map((group) => (
            <div
              key={group.category}
              className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4 dark:border-[#334155] dark:bg-[#090D16]"
            >
              <h3 className="text-xs font-extrabold tracking-wider text-[var(--brand-primary)] uppercase dark:text-[#2DD4BF]">
                {group.category}
              </h3>
              <div className="mt-3 grid gap-2 sm:grid-cols-2">
                {group.items.map((item) => (
                  <div
                    key={item.key}
                    className="flex items-center justify-between gap-2 rounded-lg border border-[#E2E8F0] bg-white px-3 py-2 text-xs dark:border-[#334155] dark:bg-[#111827]"
                  >
                    <div className="flex min-w-0 items-center gap-2">
                      <CustomerProviderLogo providerKey={item.key} size="sm" />
                      <span className="truncate font-semibold">{item.label}</span>
                    </div>
                    <span className="shrink-0 rounded-full bg-[#F0FDFA] px-2 py-0.5 text-[10px] font-bold text-[var(--brand-primary)] dark:bg-[#1E293B] dark:text-[#2DD4BF]">
                      {item.status}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>

        <div className="flex flex-wrap gap-3 pt-2">
          <Link
            href="/pricing"
            className="inline-flex min-h-11 items-center rounded-[8px] bg-[var(--brand-primary)] px-4 py-2 text-xs font-bold text-white transition-colors hover:bg-[#134E4A] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)]"
          >
            View Plans &amp; Pricing
          </Link>
          <Link
            href="/solutions"
            className="inline-flex min-h-11 items-center rounded-[8px] border border-[#CBD5E1] px-4 py-2 text-xs font-bold transition-colors hover:bg-[#F1F5F9] focus-visible:outline-2 focus-visible:outline-[var(--brand-primary)] dark:border-[#334155] dark:hover:bg-[#1E293B]"
          >
            Explore Solutions
          </Link>
        </div>
      </section>
    </PublicComplianceLayout>
  );
}
