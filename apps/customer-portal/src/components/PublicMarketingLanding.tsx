"use client";

import {
  EmptyState,
  ErrorState,
  LoadingState,
  PulseCard,
  apiRequest,
  useBrand,
  Icon3D,
} from "@socion/ui";
import { SiteFooter } from "@/components/SiteFooter";
import { SiteHeader } from "@/components/SiteHeader";
import { customerFooterGroups } from "@/lib/site-footer";
import { CustomerProviderLogo } from "@/components/CustomerProviderLogo";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowRight,
  Building2,
  CheckCircle2,
  Cpu,
  Database,
  Gauge,
  Layers,
  Lock,
  LogIn,
  ShieldCheck,
  Sparkles,
  Sprout,
  Store,
  UserCheck,
} from "lucide-react";
import React, { useState } from "react";

interface PlanFeatureEntry {
  feature_key: string;
  is_enabled?: boolean;
  allowance?: number | null;
  is_unlimited?: boolean;
}

interface PublicPlanItem {
  id: string;
  code: string;
  name: string;
  description?: string | null;
  price?: string | number | null;
  monthly_price_cents?: number | null;
  annual_price_cents?: number | null;
  billing_cycle?: string | null;
  trial_days?: number | null;
  currency: string;
  features?: PlanFeatureEntry[] | Record<string, unknown> | null;
  limits_payload?: Record<string, unknown> | null;
}

export interface PublicMarketingLandingProps {
  banner?: React.ReactNode;
  onOpenAuth: (options?: {
    mode?: "login" | "register";
    postLoginTab?: string;
    planCode?: string;
    billingCycle?: string;
  }) => void;
}

type PreviewTab = "overview" | "creative" | "approvals" | "inbox";

const INTEGRATION_CATEGORIES = [
  {
    category: "Social Publishing",
    items: [
      {
        key: "meta",
        label: "Meta (FB & IG)",
        status: "Requires OAuth",
        capability: "Posts, reels & comments",
      },
      {
        key: "linkedin",
        label: "LinkedIn",
        status: "Requires OAuth",
        capability: "Company & member posts",
      },
      {
        key: "x",
        label: "X (Twitter)",
        status: "Requires OAuth",
        capability: "Threads & BYOK support",
      },
      {
        key: "youtube",
        label: "YouTube",
        status: "Requires OAuth",
        capability: "Videos, Shorts & quota",
      },
      {
        key: "pinterest",
        label: "Pinterest",
        status: "Requires OAuth",
        capability: "Boards & visual pins",
      },
      {
        key: "tiktok",
        label: "TikTok",
        status: "Sandbox Verified",
        capability: "Video publishing pipeline",
      },
    ],
  },
  {
    category: "Business Profile Management",
    items: [
      {
        key: "google_business",
        label: "Google Business Profile",
        status: "Requires OAuth",
        capability: "Locations, posts & reviews",
      },
    ],
  },
  {
    category: "Advertising",
    items: [
      {
        key: "google_ads",
        label: "Google Ads",
        status: "Requires OAuth",
        capability: "Campaigns & MCC spend",
      },
    ],
  },
  {
    category: "Messaging",
    items: [
      {
        key: "whatsapp",
        label: "WhatsApp Business",
        status: "Requires OAuth",
        capability: "Approved templates & 24h inbox",
      },
    ],
  },
  {
    category: "Analytics & Reporting",
    items: [
      {
        key: "google_analytics",
        label: "Google Analytics 4 (GA4)",
        status: "Requires OAuth",
        capability: "Traffic, realtime & attribution",
      },
      {
        key: "google_search_console",
        label: "Google Search Console",
        status: "Available",
        capability: "SEO rankings & indexing",
      },
    ],
  },
  {
    category: "AI Providers",
    items: [
      {
        key: "gemini",
        label: "Google Gemini",
        status: "Available",
        capability: "Primary copy & image routing",
      },
      {
        key: "openai",
        label: "OpenAI",
        status: "Available",
        capability: "Automatic failover provider",
      },
      {
        key: "anthropic",
        label: "Anthropic Claude",
        status: "Available",
        capability: "Long-form & review guardrails",
      },
    ],
  },
] as const;

function getPlanAmount(plan: PublicPlanItem): number | null {
  if (typeof plan.price === "number" && Number.isFinite(plan.price)) {
    return plan.price;
  }
  if (typeof plan.price === "string" && plan.price.trim()) {
    const amount = Number(plan.price);
    if (Number.isFinite(amount)) return amount;
  }
  if (
    typeof plan.monthly_price_cents === "number" &&
    Number.isFinite(plan.monthly_price_cents)
  ) {
    return plan.monthly_price_cents / 100;
  }
  return null;
}

function getAnnualBillingMultiplier(cycle?: string | null): number | null {
  switch (cycle?.toUpperCase()) {
    case "MONTHLY":
      return 12;
    case "QUARTERLY":
      return 4;
    case "YEARLY":
      return 1;
    default:
      return null;
  }
}

function formatTotalAnnual(plan: PublicPlanItem): string | null {
  const amount = getPlanAmount(plan);
  const annualMultiplier = getAnnualBillingMultiplier(plan.billing_cycle);
  if (amount === null || amount <= 0 || annualMultiplier === null) return null;
  const annualTotal = amount * annualMultiplier;
  try {
    return new Intl.NumberFormat("en-US", {
      style: "currency",
      currency: plan.currency.toUpperCase(),
      maximumFractionDigits: 2,
      minimumFractionDigits: 0,
    }).format(annualTotal);
  } catch {
    return `$${annualTotal.toFixed(2)}`;
  }
}

function formatPlanPrice(plan: PublicPlanItem): string | null {
  const amount = getPlanAmount(plan);
  if (amount === null) return null;
  try {
    return new Intl.NumberFormat("en-US", {
      style: "currency",
      currency: plan.currency.toUpperCase(),
      maximumFractionDigits: 2,
      minimumFractionDigits: 0,
    }).format(amount);
  } catch {
    return `$${amount.toFixed(2)}`;
  }
}

function readFeatureAllowance(
  plan: PublicPlanItem,
  featureKey: string,
): number | null {
  if (Array.isArray(plan.features)) {
    const found = plan.features.find((f) => f.feature_key === featureKey);
    if (found && typeof found.allowance === "number") return found.allowance;
  } else if (plan.features && typeof plan.features === "object") {
    const val = (plan.features as Record<string, unknown>)[featureKey];
    if (typeof val === "number") return val;
  }
  return null;
}

function extractPlanLimits(plan: PublicPlanItem): string[] {
  const tokensVal =
    readFeatureAllowance(plan, "ai.tokens.monthly") ??
    readFeatureAllowance(plan, "ai_tokens_monthly");
  const usersVal =
    typeof plan.limits_payload?.max_users === "number"
      ? plan.limits_payload.max_users
      : readFeatureAllowance(plan, "max_users");
  const bizVal =
    readFeatureAllowance(plan, "business.count") ??
    readFeatureAllowance(plan, "max_organizations");
  const branchVal = readFeatureAllowance(plan, "branch.count");
  const channelsVal =
    readFeatureAllowance(plan, "integration.connections.max") ??
    readFeatureAllowance(plan, "max_channels");

  return [
    tokensVal === null
      ? null
      : `${tokensVal.toLocaleString("en-US")} AI tokens / mo`,
    usersVal === null ? null : `Up to ${usersVal} team users`,
    bizVal === null ? null : `Up to ${bizVal} businesses`,
    branchVal === null ? null : `Up to ${branchVal} locations`,
    channelsVal === null ? null : `Up to ${channelsVal} integrations`,
  ].filter((limit): limit is string => limit !== null);
}

export function PublicMarketingLanding({
  banner,
  onOpenAuth,
}: PublicMarketingLandingProps): React.ReactElement {
  const { brand } = useBrand();
  const [previewTab, setPreviewTab] = useState<PreviewTab>("overview");
  const [mobilePreviewTab, setMobilePreviewTab] = useState<
    "home" | "studio" | "inbox" | "growth" | "account"
  >("home");
  const [annualBilling, setAnnualBilling] = useState(false);
  const [approvalStatus, setApprovalStatus] = useState<
    "pending" | "approved" | "revision"
  >("pending");

  const plansQuery = useQuery({
    queryKey: ["public-billing-plans"],
    queryFn: async () => {
      const res = await apiRequest<PublicPlanItem[]>("/api/v1/plans");
      return res.data;
    },
    retry: false,
  });

  const plans = (plansQuery.data ?? []).filter(
    (p) =>
      !p.code?.toUpperCase().startsWith("E2E_") &&
      !p.name?.toUpperCase().startsWith("E2E ") &&
      !p.description?.includes("Playwright automated E2E"),
  );
  const partnerUrl =
    process.env.NEXT_PUBLIC_PARTNER_PORTAL_URL ?? "http://localhost:3001";
  return (
    <div
      className="min-h-screen w-full overflow-x-hidden bg-[#F8FAFC] text-[var(--brand-ink)] dark:bg-[#090D16] dark:text-white"
      data-testid="public-marketing-landing"
    >
      <SiteHeader
        banner={banner}
        onLogin={() => onOpenAuth({ mode: "login" })}
        onRegister={() => onOpenAuth({ mode: "register" })}
      />

      <main className="w-full space-y-12 px-4 py-8 sm:px-6 lg:px-10 lg:py-12">
        {/* Hero + Interactive Customer Workspace Preview */}
        <section className="socion-hero-enter grid items-start gap-8 rounded-[16px] border border-[var(--brand-ink)]/10 bg-white p-6 shadow-sm lg:grid-cols-12 lg:p-10 dark:border-white/10 dark:bg-[#090D16]">
          <div className="flex flex-col justify-between lg:col-span-6">
            <div>
              <div className="inline-flex items-center gap-2 rounded-full border border-[var(--brand-primary)]/30 bg-[var(--brand-primary)]/10 px-3 py-1 text-[11px] font-extrabold tracking-wider text-[var(--brand-primary)] uppercase">
                <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                {brand.product_name} • Customer Growth Workspace
              </div>
              <h1 className="mt-4 text-3xl font-black tracking-tight sm:text-5xl sm:leading-[1.1]">
                Create, Publish, and Grow Your Business From One Workspace.
              </h1>
              <p className="mt-4 text-sm leading-relaxed text-[#334155] sm:text-base dark:text-slate-300">
                Generate on-brand posts with AI, schedule campaigns across your
                social channels, respond to Google Business reviews, convert
                leads in a unified inbox, and track results—all in one secure
                customer workspace.
              </p>
              <div className="mt-6 flex flex-wrap gap-3">
                <button
                  type="button"
                  data-testid="hero-subscribe-btn"
                  onClick={() =>
                    onOpenAuth({ mode: "register", postLoginTab: "billing" })
                  }
                  className="inline-flex min-h-11 items-center gap-2 rounded-[6px] bg-[var(--brand-primary)] px-5 py-2.5 text-sm font-bold text-white transition-colors hover:bg-[#134E4A] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)]"
                >
                  Start 15-Day Trial (80% Off)
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </button>
                <button
                  type="button"
                  data-testid="hero-login-btn"
                  onClick={() => onOpenAuth({ mode: "login" })}
                  className="inline-flex min-h-11 items-center gap-2 rounded-[6px] border border-[var(--brand-ink)]/20 bg-[#F8FAFC] px-5 py-2.5 text-sm font-bold hover:border-[var(--brand-primary)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:border-white/20 dark:bg-[#1E293B]"
                >
                  <LogIn className="h-4 w-4" aria-hidden="true" />
                  Sign In to Workspace
                </button>
              </div>
            </div>

            <div className="mt-8 grid grid-cols-2 gap-4 border-t border-[var(--brand-ink)]/10 pt-6 sm:grid-cols-4 dark:border-white/10">
              <div>
                <p className="text-xl font-black text-[var(--brand-primary)]">
                  9+ Channels
                </p>
                <p className="text-xs font-semibold text-[#475569] dark:text-slate-400">
                  Social, Ads &amp; GBP
                </p>
              </div>
              <div>
                <p className="text-xl font-black text-[var(--brand-primary)]">
                  3 AI Models
                </p>
                <p className="text-xs font-semibold text-[#475569] dark:text-slate-400">
                  Auto Failover
                </p>
              </div>
              <div>
                <p className="text-xl font-black text-[var(--brand-primary)]">
                  15-Day
                </p>
                <p className="text-xs font-semibold text-[#475569] dark:text-slate-400">
                  Embedded Trial + 80% Off
                </p>
              </div>
              <div>
                <p className="text-xl font-black text-[var(--brand-primary)]">
                  Web + App
                </p>
                <p className="text-xs font-semibold text-[#475569] dark:text-slate-400">
                  Android &amp; iOS
                </p>
              </div>
            </div>
          </div>

          {/* Interactive Sample Customer Workspace Preview */}
          <div className="self-start rounded-xl border border-[var(--brand-ink)]/10 bg-[#F8FAFC] p-4 shadow-inner lg:col-span-6 dark:border-white/10 dark:bg-[var(--brand-ink)]">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--brand-ink)]/10 pb-3 dark:border-white/10">
              <div className="flex items-center gap-2 text-xs font-bold">
                <span
                  className="h-2.5 w-2.5 rounded-full bg-emerald-500"
                  aria-hidden="true"
                />
                Sample Customer Workspace (Illustrative)
              </div>
              <div
                className="flex flex-wrap gap-1"
                role="tablist"
                aria-label="Workspace Preview Tabs"
              >
                {(
                  [
                    { id: "overview", label: "Overview", icon: "chart" },
                    { id: "creative", label: "AI Studio", icon: "sparkles" },
                    { id: "approvals", label: "Approvals", icon: "check" },
                    { id: "inbox", label: "Inbox & CRM", icon: "inbox" },
                  ] as const
                ).map((t) => (
                  <button
                    key={t.id}
                    type="button"
                    role="tab"
                    aria-selected={previewTab === t.id}
                    onClick={() => setPreviewTab(t.id)}
                    className={`inline-flex min-h-11 items-center gap-1.5 rounded-md px-3 py-1.5 text-[11px] font-bold transition-colors focus-visible:outline-2 focus-visible:outline-[var(--brand-primary)] ${
                      previewTab === t.id
                        ? "bg-[var(--brand-primary)] text-white"
                        : "bg-white text-[var(--brand-ink)]/80 hover:bg-[#F0FDFA] dark:bg-[#1E293B] dark:text-white/85"
                    }`}
                  >
                    <Icon3D name={t.icon} size="h-4 w-4" />
                    {t.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="mt-4 space-y-3 text-xs">
              {previewTab === "overview" && (
                <div className="space-y-3">
                  <div className="grid grid-cols-3 gap-2">
                    <div className="rounded-lg border border-[#CBD5E1] bg-white p-3 dark:border-[#334155] dark:bg-[#1E293B]">
                      <p className="text-[10px] font-bold uppercase opacity-65">
                        Scheduled Posts
                      </p>
                      <p className="mt-1 text-base font-black text-[var(--brand-primary)]">
                        24 This Week
                      </p>
                    </div>
                    <div className="rounded-lg border border-[#CBD5E1] bg-white p-3 dark:border-[#334155] dark:bg-[#1E293B]">
                      <p className="text-[10px] font-bold uppercase opacity-65">
                        Review Rating
                      </p>
                      <p className="mt-1 text-base font-black text-[#0D9488]">
                        4.8 ★ Avg
                      </p>
                    </div>
                    <div className="rounded-lg border border-[#CBD5E1] bg-white p-3 dark:border-[#334155] dark:bg-[#1E293B]">
                      <p className="text-[10px] font-bold uppercase opacity-65">
                        AI Quota
                      </p>
                      <p className="mt-1 text-base font-black">Hard Capped</p>
                    </div>
                  </div>
                  <div className="rounded-lg border border-[#CBD5E1] bg-white p-3 dark:border-[#334155] dark:bg-[#1E293B]">
                    <p className="font-bold">Private Business Workspace</p>
                    <p className="mt-1 opacity-80">
                      Manage multiple business locations, team members, and
                      connected channels in one isolated workspace with
                      role-based access control.
                    </p>
                  </div>
                </div>
              )}
              {previewTab === "creative" && (
                <div className="space-y-2 rounded-lg border border-[var(--brand-ink)]/10 bg-white p-4 dark:border-white/10 dark:bg-[#1E293B]">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold">
                      AI Creative Studio • On-Brand Content
                    </span>
                    <span className="rounded-full bg-[var(--brand-primary)]/10 px-2 py-0.5 text-[10px] font-bold text-[var(--brand-primary)]">
                      Gemini → OpenAI → Claude
                    </span>
                  </div>
                  <p className="opacity-80">
                    Draft social captions, Google Business updates, ad copy, and
                    branded visuals using your saved Brand Kit while tracking
                    exact token usage in real time.
                  </p>
                </div>
              )}
              {previewTab === "approvals" && (
                <div className="space-y-2 rounded-lg border border-[var(--brand-ink)]/10 bg-white p-4 dark:border-white/10 dark:bg-[#1E293B]">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold">
                      Review &amp; Publish Guardrails
                    </span>
                    <span className="rounded-full bg-amber-500/15 px-2 py-0.5 text-[10px] font-bold text-amber-700 dark:text-amber-300">
                      Team Sign-Off
                    </span>
                  </div>
                  <p className="opacity-80">
                    Sensitive replies (such as reviews under 3 stars) and
                    scheduled campaigns wait for your team&apos;s explicit
                    approval before anything goes live.
                  </p>
                </div>
              )}
              {previewTab === "inbox" && (
                <div className="space-y-2 rounded-lg border border-[var(--brand-ink)]/10 bg-white p-4 dark:border-white/10 dark:bg-[#1E293B]">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold">
                      Unified Inbox &amp; Lead Pipeline
                    </span>
                    <span className="rounded-full bg-emerald-500/15 px-2 py-0.5 text-[10px] font-bold text-emerald-700 dark:text-emerald-300">
                      All Channels
                    </span>
                  </div>
                  <p className="opacity-80">
                    Reply to WhatsApp messages, Meta comments, LinkedIn
                    inquiries, and Google Business reviews from one inbox and
                    convert conversations into CRM leads.
                  </p>
                </div>
              )}
              <div className="grid grid-cols-2 gap-2 border-t border-[var(--brand-ink)]/10 pt-3 text-[11px] dark:border-white/10">
                <div className="rounded-lg border border-[var(--brand-ink)]/10 bg-white px-3 py-2 dark:border-white/10 dark:bg-[#1E293B]">
                  <span className="block font-bold text-[#0D9488]">
                    Connected Channels
                  </span>
                  <span className="opacity-75">
                    GBP · Meta · LinkedIn · WhatsApp · GA4
                  </span>
                </div>
                <div className="rounded-lg border border-[var(--brand-ink)]/10 bg-white px-3 py-2 dark:border-white/10 dark:bg-[#1E293B]">
                  <span className="block font-bold text-[var(--brand-primary)]">
                    Data Protection
                  </span>
                  <span className="opacity-75">
                    Isolated Data · Encrypted OAuth · MFA
                  </span>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Core Customer Capabilities */}
        <section id="features" className="space-y-4">
          <div className="flex flex-wrap items-end justify-between gap-2">
            <div>
              <p className="text-xs font-extrabold tracking-wider text-[var(--brand-primary)] uppercase">
                Customer Benefits
              </p>
              <h2 className="text-2xl font-black">
                Everything Your Business Needs to Grow
              </h2>
            </div>
            <a
              href="/features"
              className="text-xs font-bold text-[var(--brand-primary)] hover:underline"
            >
              Explore All Capabilities →
            </a>
          </div>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {[
              {
                icon: <Icon3D name="sparkles" size="h-6 w-6" />,
                title: "Save Hours with AI Studio",
                desc: "Create on-brand social posts, posters, Google Business updates, and ad copy in seconds with predictable token caps.",
              },
              {
                icon: <Icon3D name="pin" size="h-6 w-6" />,
                title: "Win Local Search & Reviews",
                desc: "Keep your Google Business Profile locations accurate, reply faster to customer reviews, and monitor SEO rankings.",
              },
              {
                icon: <Icon3D name="calendar" size="h-6 w-6" />,
                title: "Automate With Confidence",
                desc: "Schedule campaigns across channels while keeping human approval gates on sensitive replies and budgets.",
              },
              {
                icon: <Icon3D name="inbox" size="h-6 w-6" />,
                title: "Never Miss a Lead",
                desc: "Answer WhatsApp, Meta, LinkedIn, and Google reviews in one unified inbox and track every lead in your CRM.",
              },
              {
                icon: <Icon3D name="chartbar" size="h-6 w-6" />,
                title: "Measure Real ROI",
                desc: "Combine GA4 traffic, Search Console visibility, and campaign performance in clear executive reports.",
              },
              {
                icon: <Icon3D name="phone" size="h-6 w-6" />,
                title: "Integrated Business Calling",
                desc: "Place and log customer calls directly from your workspace with call notes and instant lead follow-up.",
              },
            ].map((item) => (
              <PulseCard
                key={item.title}
                title={item.title}
                eyebrow="CAPABILITY"
                icon={item.icon}
              >
                <p className="text-xs leading-relaxed opacity-80">
                  {item.desc}
                </p>
              </PulseCard>
            ))}
          </div>
        </section>

        {/* Compact Categorized Integrations Overview */}
        <section
          id="integrations"
          className="space-y-4 rounded-[12px] border border-[var(--brand-ink)]/10 bg-white p-6 dark:border-white/10 dark:bg-[#090D16]"
        >
          <div className="flex flex-wrap items-end justify-between gap-2">
            <div>
              <p className="text-xs font-extrabold tracking-wider text-[var(--brand-primary)] uppercase">
                Supported Integrations
              </p>
              <h2 className="text-xl font-black">
                Connect Your Channels, Analytics &amp; AI Models
              </h2>
            </div>
            <a
              href="/features"
              className="text-xs font-bold text-[var(--brand-primary)] hover:underline"
            >
              See Full Integration Workflows →
            </a>
          </div>
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {INTEGRATION_CATEGORIES.map((group) => (
              <div
                key={group.category}
                className="rounded-xl border border-[#CBD5E1] bg-[#F8FAFC] p-4 dark:border-[#334155] dark:bg-[#111827]"
              >
                <h3 className="text-xs font-extrabold tracking-wider text-[var(--brand-primary)] uppercase">
                  {group.category}
                </h3>
                <div className="mt-3 space-y-2">
                  {group.items.map((item) => (
                    <div
                      key={item.key}
                      className="flex items-center justify-between gap-2 rounded-lg border border-[#E2E8F0] bg-white px-3 py-2 text-xs dark:border-[#334155] dark:bg-[#090D16]"
                    >
                      <div className="flex min-w-0 items-center gap-2">
                        <CustomerProviderLogo
                          providerKey={item.key}
                          size="sm"
                        />
                        <div className="min-w-0">
                          <p className="truncate font-bold">{item.label}</p>
                          <p className="truncate text-[10px] opacity-70">
                            {item.capability}
                          </p>
                        </div>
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
        </section>

        {/* Customer Workspace Tiers (Customer-only, no Agency/Partner cards) */}
        <section id="solutions" className="space-y-4">
          <div className="flex flex-wrap items-end justify-between gap-2">
            <div>
              <p className="text-xs font-extrabold tracking-wider text-[var(--brand-primary)] uppercase">
                Built For Every Stage
              </p>
              <h2 className="text-2xl font-black">
                Flexible Workspaces for Individuals &amp; Businesses
              </h2>
            </div>
            <a
              href="/solutions"
              className="text-xs font-bold text-[var(--brand-primary)] hover:underline"
            >
              Compare Solutions →
            </a>
          </div>
          <div className="grid gap-4 md:grid-cols-3">
            <PulseCard
              title="Single-Brand & Creators"
              eyebrow="STARTER"
              icon={<Sprout className="h-4 w-4" aria-hidden="true" />}
            >
              <p className="text-xs leading-relaxed opacity-80">
                Ideal for business owners and solo marketers managing social
                publishing, Google Business locations, AI content, and inbound
                leads.
              </p>
            </PulseCard>
            <PulseCard
              title="Multi-Location Businesses"
              eyebrow="GROWTH"
              icon={<Store className="h-4 w-4" aria-hidden="true" />}
            >
              <p className="text-xs leading-relaxed opacity-80">
                Manage multiple brands and store locations with shared team
                approvals, unified messaging, and consolidated performance
                reporting.
              </p>
            </PulseCard>
            <PulseCard
              title="Enterprise Teams"
              eyebrow="CUSTOM CONTRACT"
              icon={<Building2 className="h-4 w-4" aria-hidden="true" />}
            >
              <p className="text-xs leading-relaxed opacity-80">
                Dedicated onboarding, custom contractual AI/workspace quotas,
                and SSO support tailored to larger marketing organizations.
              </p>
            </PulseCard>
          </div>
        </section>

        {/* AI FinOps, Simulated Approval Demo & Workspace Isolation */}
        <section id="architecture" className="grid gap-6 lg:grid-cols-3">
          <PulseCard
            title="Predictable AI Metering"
            eyebrow="NO SURPRISE OVERAGES"
            icon={<Gauge className="h-4 w-4" aria-hidden="true" />}
          >
            <div className="space-y-2 text-xs leading-relaxed opacity-85">
              <p className="flex items-center gap-2 font-bold text-[var(--brand-primary)]">
                <Cpu className="h-4 w-4" aria-hidden="true" />
                Automatic Provider Failover
              </p>
              <p>
                Every AI generation reserves estimated usage upfront and settles
                exact provider token consumption against your plan&apos;s hard
                monthly cap.
              </p>
            </div>
          </PulseCard>

          <PulseCard
            title="Approval Gate (Simulated Demo)"
            eyebrow="SIMULATED PREVIEW"
            icon={<ShieldCheck className="h-4 w-4" aria-hidden="true" />}
          >
            <div className="space-y-3 text-xs">
              <p className="rounded bg-[#F0FDFA] px-2.5 py-1.5 text-[11px] font-semibold text-[var(--brand-primary)] dark:bg-[#1E293B] dark:text-[#2DD4BF]">
                Simulated Demo Only — No live posts, customer data, or external
                APIs are triggered.
              </p>
              <div className="rounded-lg border border-[var(--brand-ink)]/10 bg-[#F8FAFC] p-2.5 dark:border-white/10 dark:bg-[var(--brand-ink)]">
                <p className="flex items-center gap-1.5 font-bold">
                  <UserCheck
                    className="h-3.5 w-3.5 text-[var(--brand-primary)]"
                    aria-hidden="true"
                  />
                  Sample 2-Star Review Reply Draft
                </p>
                <p className="mt-1 opacity-75">
                  &ldquo;We apologize for the wait time and would like to make
                  this right.&rdquo;
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  data-testid="demo-approve-btn"
                  onClick={() => setApprovalStatus("approved")}
                  className="min-h-11 rounded bg-emerald-600 px-3 py-1.5 font-bold text-white transition-colors hover:bg-emerald-700 focus-visible:outline-2 focus-visible:outline-[var(--brand-primary)]"
                >
                  Simulate Approve &amp; Queue
                </button>
                <button
                  type="button"
                  data-testid="demo-revision-btn"
                  onClick={() => setApprovalStatus("revision")}
                  className="min-h-11 rounded border border-[var(--brand-ink)]/20 px-3 py-1.5 font-bold transition-colors hover:bg-[#F1F5F9] focus-visible:outline-2 focus-visible:outline-[var(--brand-primary)] dark:border-white/20 dark:hover:bg-[#1E293B]"
                >
                  Simulate Revision
                </button>
                {approvalStatus !== "pending" ? (
                  <button
                    type="button"
                    data-testid="demo-reset-btn"
                    onClick={() => setApprovalStatus("pending")}
                    className="text-[11px] font-semibold underline opacity-75"
                  >
                    Reset Demo
                  </button>
                ) : null}
              </div>
              <p
                className="font-semibold text-[var(--brand-primary)]"
                data-testid="demo-status-text"
              >
                Demo State:{" "}
                {approvalStatus === "approved"
                  ? "Simulated: Approved & queued (no external dispatch)"
                  : approvalStatus === "revision"
                    ? "Simulated: Returned to draft for team edit"
                    : "Waiting for simulated reviewer action"}
              </p>
            </div>
          </PulseCard>

          <PulseCard
            title="Strict Business Isolation"
            eyebrow="DATA PRIVACY"
            icon={<Lock className="h-4 w-4" aria-hidden="true" />}
          >
            <div className="space-y-2 text-xs leading-relaxed opacity-85">
              <p className="flex items-center gap-2 font-bold text-[var(--brand-primary)]">
                <Database className="h-4 w-4" aria-hidden="true" />
                Tenant-Isolated Data
              </p>
              <p>
                Your business workspaces, connected accounts, and CRM contacts
                are isolated at the database layer with role-based team
                permissions.
              </p>
            </div>
          </PulseCard>
        </section>

        {/* Pricing */}
        <section id="pricing" className="space-y-6">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <p className="text-xs font-extrabold tracking-wider text-[var(--brand-primary)] uppercase">
                Transparent Subscriptions
              </p>
              <h2 className="text-2xl font-black">Choose Your Plan</h2>
            </div>
            <div className="inline-flex items-center gap-2 rounded-lg border border-[var(--brand-ink)]/15 bg-white p-1 text-xs font-bold dark:border-white/15 dark:bg-[#090D16]">
              <button
                type="button"
                data-testid="billing-cycle-monthly"
                onClick={() => setAnnualBilling(false)}
                className={`min-h-11 rounded-md px-3 py-1.5 transition-colors focus-visible:outline-2 focus-visible:outline-[var(--brand-primary)] ${!annualBilling ? "bg-[var(--brand-primary)] text-white" : ""}`}
              >
                Monthly Billing
              </button>
              <button
                type="button"
                data-testid="billing-cycle-yearly"
                onClick={() => setAnnualBilling(true)}
                className={`min-h-11 rounded-md px-3 py-1.5 transition-colors focus-visible:outline-2 focus-visible:outline-[var(--brand-primary)] ${annualBilling ? "bg-[var(--brand-primary)] text-white" : ""}`}
              >
                12-Month Projection
              </button>
            </div>
          </div>

          {plansQuery.isLoading ? (
            <LoadingState message="Loading published subscription plans..." />
          ) : plansQuery.isError ? (
            <ErrorState
              title="Unable to load published plans"
              message="The billing catalog could not be reached. Retry to check for published plans."
              onRetry={() => void plansQuery.refetch()}
            />
          ) : plans.length === 0 ? (
            <EmptyState
              title="No public plans published"
              description="This environment has no public self-service plans in the billing catalog. Plans will appear here after an authorized publication."
            />
          ) : null}

          <div className="grid gap-4 md:grid-cols-3">
            {plans.map((plan) => {
              const limits = extractPlanLimits(plan);
              return (
                <div
                  key={plan.id}
                  className="flex flex-col justify-between rounded-[12px] border border-[var(--brand-ink)]/15 bg-white p-6 shadow-sm dark:border-white/15 dark:bg-[#090D16]"
                >
                  <div>
                    <div className="flex items-center justify-between">
                      <h3 className="text-lg font-black">{plan.name}</h3>
                    </div>
                    <p className="mt-3 text-3xl font-black">
                      {formatPlanPrice(plan) ?? "Price not published"}
                      {plan.billing_cycle ? (
                        <span className="text-xs font-semibold opacity-65">
                          {" "}
                          / {plan.billing_cycle.toLowerCase()}
                        </span>
                      ) : null}
                    </p>
                    {annualBilling && formatTotalAnnual(plan) ? (
                      <p className="mt-1 text-[11px] font-semibold text-[#0D9488]">
                        12-month cost projection: {formatTotalAnnual(plan)}/yr
                      </p>
                    ) : typeof plan.trial_days === "number" &&
                      plan.trial_days > 0 ? (
                      <p className="mt-1 text-[11px] opacity-70">
                        {plan.trial_days}-day embedded trial (80% off Month 1)
                      </p>
                    ) : null}
                    {plan.description ? (
                      <p className="mt-2 text-xs leading-relaxed opacity-75">
                        {plan.description}
                      </p>
                    ) : null}
                    <ul className="mt-4 space-y-2 text-xs">
                      {limits.map((lim) => (
                        <li key={lim} className="flex items-center gap-2">
                          <CheckCircle2
                            className="h-4 w-4 shrink-0 text-[var(--brand-primary)]"
                            aria-hidden="true"
                          />
                          {lim}
                        </li>
                      ))}
                    </ul>
                  </div>
                  <button
                    type="button"
                    data-testid={`subscribe-plan-${plan.code}`}
                    onClick={() =>
                      onOpenAuth({
                        mode: "register",
                        postLoginTab: "billing",
                        planCode: plan.code,
                        billingCycle: plan.billing_cycle?.toUpperCase(),
                      })
                    }
                    className="mt-6 min-h-11 w-full rounded-[6px] bg-[var(--brand-primary)] px-4 py-2 text-xs font-bold tracking-wider text-white uppercase transition-colors hover:bg-[#134E4A] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)]"
                  >
                    {typeof plan.trial_days === "number" &&
                    plan.trial_days > 0
                      ? `Start ${plan.trial_days}-day trial`
                      : "Choose plan"}
                  </button>
                </div>
              );
            })}

            {/* Enterprise Custom Contractual Card */}
            <div className="flex flex-col justify-between rounded-[12px] border border-[var(--brand-ink)]/15 bg-white p-6 shadow-sm dark:border-white/15 dark:bg-[#090D16]">
              <div>
                <div className="flex items-center justify-between">
                  <h3 className="text-lg font-black">Enterprise</h3>
                  <span className="rounded-full bg-[#0D9488]/15 px-2.5 py-0.5 text-[10px] font-bold text-[#0D9488] uppercase">
                    Custom Contract
                  </span>
                </div>
                <p className="mt-3 text-3xl font-black">Custom</p>
                <p className="mt-1 text-[11px] opacity-70">
                  Negotiated contractual terms &amp; invoicing
                </p>
                <p className="mt-2 text-xs leading-relaxed opacity-75">
                  Tailored entitlements, dedicated onboarding, and enterprise
                  governance subject to contract.
                </p>
                <ul className="mt-4 space-y-2 text-xs">
                  {[
                    "Custom AI token allowances, subject to contract",
                    "Custom businesses & locations",
                    "Custom integration & team seats",
                    "Contractual SLA & onboarding",
                  ].map((item) => (
                    <li key={item} className="flex items-center gap-2">
                      <CheckCircle2
                        className="h-4 w-4 shrink-0 text-[#0D9488]"
                        aria-hidden="true"
                      />
                      {item}
                    </li>
                  ))}
                </ul>
              </div>
              <a
                href="/contact"
                className="mt-6 inline-flex min-h-11 w-full items-center justify-center rounded-[6px] border border-[var(--brand-primary)] px-4 py-2 text-xs font-bold tracking-wider text-[var(--brand-primary)] uppercase transition-colors hover:bg-[#F0FDFA] focus-visible:outline-2 focus-visible:outline-[var(--brand-primary)] dark:hover:bg-white/10"
              >
                Contact Sales
              </a>
            </div>
          </div>

          <div className="rounded-xl border border-[var(--brand-ink)]/10 bg-white p-4 text-xs dark:border-white/10 dark:bg-[#090D16]">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="flex items-center gap-2 font-bold">
                <Layers
                  className="h-4 w-4 text-[var(--brand-primary)]"
                  aria-hidden="true"
                />
                Full Plan Comparison &amp; Disclosures:
                <span className="font-normal opacity-80">
                  Monthly billing, 7-day failed-payment read-only grace period,
                  and hard AI caps.
                </span>
              </p>
              <a
                href="/pricing"
                className="font-bold text-[var(--brand-primary)] hover:underline"
              >
                View Full Pricing &amp; Comparison →
              </a>
            </div>
          </div>
        </section>

        {/* Security & Trust (Customer-benefit framing, accurate verified claims) */}
        <section
          id="security"
          className="rounded-[12px] border border-[var(--brand-ink)]/10 bg-white p-6 dark:border-white/10 dark:bg-[#090D16]"
        >
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="space-y-1">
              <p className="flex items-center gap-2 text-xs font-extrabold tracking-wider text-[var(--brand-primary)] uppercase">
                <ShieldCheck className="h-4 w-4" aria-hidden="true" />
                Security &amp; Privacy
              </p>
              <h2 className="text-xl font-black">
                Built to Keep Your Business Data &amp; Social Accounts Protected
              </h2>
              <p className="max-w-2xl text-xs opacity-75">
                Your workspace data is isolated per organization, OAuth tokens
                are encrypted at rest, optional two-factor authentication
                protects logins, and security events are recorded in append-only
                audit logs.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-3 text-xs font-bold">
              <span className="inline-flex items-center gap-1.5 opacity-80">
                <Lock
                  className="h-4 w-4 text-[var(--brand-primary)]"
                  aria-hidden="true"
                />
                <Building2
                  className="h-4 w-4 text-[var(--brand-primary)]"
                  aria-hidden="true"
                />
                Tenant Isolation &amp; Encrypted Credentials
              </span>
              <a
                href="/security"
                className="inline-flex min-h-9 items-center rounded bg-[var(--brand-primary)] px-3 py-1.5 text-white hover:bg-[#134E4A]"
              >
                Security Trust Center
              </a>
            </div>
          </div>
        </section>

        {/* Customer Mobile Apps */}
        <section
          id="mobile-apps"
          className="rounded-[12px] border border-[var(--brand-ink)]/10 bg-white p-6 dark:border-white/10 dark:bg-[#090D16]"
        >
          <div className="grid items-center gap-6 md:grid-cols-12">
            <div className="space-y-2 md:col-span-7">
              <p className="text-xs font-extrabold tracking-wider text-[var(--brand-primary)] uppercase">
                Customer Mobile Applications
              </p>
              <h2 className="text-xl font-black">
                Manage Your Workspace on Android &amp; iOS
              </h2>
              <p className="text-xs leading-relaxed opacity-80">
                Take your SocionAI Customer workspace anywhere with our
                companion Android and iOS apps—featuring encrypted session
                storage, offline draft resilience, AI Studio, unified inbox
                replies, review approvals, and CRM updates synced with the web
                portal.
              </p>
              <p className="text-[11px] font-semibold text-[#475569] dark:text-slate-400">
                Native Expo builds packaged for Customer Android &amp; iOS
                (synchronized via shared SocionAI APIs; store distribution
                configured per release channel).
              </p>
            </div>
            <div className="md:col-span-5">
              <div className="rounded-xl border border-[#CBD5E1] bg-[#F8FAFC] p-4 dark:border-[#334155] dark:bg-[#111827]">
                <p className="text-[11px] font-bold uppercase tracking-wider text-[var(--brand-primary)]">
                  5-Tab Mobile Workspace
                </p>
                <div
                  role="tablist"
                  aria-label="Customer mobile workspace preview"
                  className="mt-3 grid grid-cols-5 gap-1.5 text-center text-[10px] font-bold"
                >
                  {(
                    [
                      ["home", "Home", "compass"],
                      ["studio", "Studio", "sparkles"],
                      ["inbox", "Inbox", "inbox"],
                      ["growth", "Growth", "chart"],
                      ["account", "Account", "gear"],
                    ] as const
                  ).map(([id, label, icon]) => (
                    <button
                      key={id}
                      type="button"
                      role="tab"
                      id={`mobile-preview-tab-${id}`}
                      aria-controls="mobile-preview-panel"
                      aria-selected={mobilePreviewTab === id}
                      tabIndex={mobilePreviewTab === id ? 0 : -1}
                      onClick={() => setMobilePreviewTab(id)}
                      onKeyDown={(event) => {
                        if (
                          event.key !== "ArrowLeft" &&
                          event.key !== "ArrowRight"
                        )
                          return;
                        event.preventDefault();
                        const tabs = [
                          "home",
                          "studio",
                          "inbox",
                          "growth",
                          "account",
                        ] as const;
                        const current = tabs.indexOf(id);
                        const next =
                          event.key === "ArrowRight"
                            ? (current + 1) % tabs.length
                            : (current - 1 + tabs.length) % tabs.length;
                        const nextTab = tabs[next];
                        if (!nextTab) return;
                        setMobilePreviewTab(nextTab);
                        requestAnimationFrame(() => {
                          document
                            .getElementById(`mobile-preview-tab-${nextTab}`)
                            ?.focus();
                        });
                      }}
                      className={`inline-flex min-h-11 flex-col items-center justify-center gap-0.5 rounded px-1 py-1.5 transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] ${
                        mobilePreviewTab === id
                          ? "bg-[var(--brand-primary)] text-white"
                          : "bg-white hover:bg-[#F0FDFA] dark:bg-[#1E293B] dark:hover:bg-white/10"
                      }`}
                    >
                      <Icon3D name={icon} size="h-4 w-4" />
                      <span>{label}</span>
                    </button>
                  ))}
                </div>
                <div
                  id="mobile-preview-panel"
                  role="tabpanel"
                  aria-labelledby={`mobile-preview-tab-${mobilePreviewTab}`}
                  className="mt-3 min-h-14 rounded-lg border border-[var(--brand-ink)]/10 bg-white px-3 py-2 text-[11px] dark:border-white/10 dark:bg-[#1E293B]"
                >
                  {mobilePreviewTab === "home" &&
                    "Sample overview: brand activity, scheduled posts, and workspace status."}
                  {mobilePreviewTab === "studio" &&
                    "Sample studio: draft a campaign in the AI Creative Studio."}
                  {mobilePreviewTab === "inbox" &&
                    "Sample inbox: view a neutral demo conversation without tenant data."}
                  {mobilePreviewTab === "growth" &&
                    "Sample growth: review illustrative channel and pipeline summaries."}
                  {mobilePreviewTab === "account" &&
                    "Sample account: profile, appearance, and secure session settings."}
                </div>
                <p className="mt-3 text-[11px] opacity-75">
                  Shared profile, brand kit, scheduled posts, CRM pipeline, and
                  subscription status.
                </p>
              </div>
            </div>
          </div>
        </section>

        {/* Single Separated Partner Entry Point */}
        <section
          aria-label="Partner Entry Point"
          className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-dashed border-[var(--brand-ink)]/20 bg-white/70 px-5 py-4 text-xs dark:border-white/20 dark:bg-[#090D16]/70"
        >
          <p className="opacity-80">
            <strong className="font-bold">Partner with us:</strong> Looking to
            manage client services or partner offerings on SocionAI for
            Partners?
          </p>
          <a
            href={partnerUrl}
            data-testid="partner-with-us-link"
            className="inline-flex min-h-9 items-center gap-1 rounded-md border border-[var(--brand-primary)]/40 px-3 py-1.5 font-bold text-[var(--brand-primary)] transition-colors hover:bg-[#F0FDFA] dark:hover:bg-white/10"
          >
            Partner with us
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </a>
        </section>
      </main>

      <SiteFooter
        fullWidth={true}
        brandTitle={null}
        description="AI marketing, social publishing, business profiles, CRM, and analytics for growing businesses."
        groups={customerFooterGroups()}
      />
    </div>
  );
}
