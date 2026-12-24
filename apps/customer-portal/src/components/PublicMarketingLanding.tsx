"use client";

import { PublicHeader, PulseCard, apiRequest } from "@damco/ui";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowRight,
  BarChart3,
  Bot,
  Briefcase,
  Building2,
  CheckCircle2,
  Globe,
  Lock,
  LogIn,
  Palette,
  ShieldCheck,
  Sparkles,
  TrendingUp,
} from "lucide-react";
import React from "react";

interface PublicPlanItem {
  id: string;
  code: string;
  name: string;
  description?: string | null;
  monthly_price_cents: number;
  annual_price_cents?: number | null;
  currency: string;
  features?: Record<string, unknown> | null;
}

export interface PublicMarketingLandingProps {
  banner?: React.ReactNode;
  onOpenAuth: (options?: { mode?: "login" | "register"; postLoginTab?: string }) => void;
}

function formatPrice(cents: number, currency = "USD"): string {
  const amount = Math.round(cents / 100);
  try {
    return new Intl.NumberFormat("en-US", {
      style: "currency",
      currency: currency.toUpperCase(),
      maximumFractionDigits: 0,
    }).format(amount);
  } catch {
    return `$${amount}`;
  }
}

const FALLBACK_PLANS: PublicPlanItem[] = [
  {
    id: "starter",
    code: "starter",
    name: "Starter Growth",
    description: "Essential AI publishing, GBP sync, and analytics for single-location brands.",
    monthly_price_cents: 4900,
    currency: "USD",
  },
  {
    id: "pro",
    code: "pro",
    name: "Growth Pro",
    description: "Full omnichannel studio, CRM, marketing automation, and unified inbox.",
    monthly_price_cents: 14900,
    currency: "USD",
  },
  {
    id: "agency",
    code: "agency",
    name: "Agency Enterprise",
    description: "Multi-client portfolio workspace, approvals, BI reports, and priority AI quota.",
    monthly_price_cents: 49900,
    currency: "USD",
  },
];

export function PublicMarketingLanding({
  banner,
  onOpenAuth,
}: PublicMarketingLandingProps): React.ReactElement {
  const plansQuery = useQuery({
    queryKey: ["public-billing-plans"],
    queryFn: async () => {
      const res = await apiRequest<PublicPlanItem[]>("/api/v1/plans");
      return res.data;
    },
    retry: false,
  });

  const plans = plansQuery.data && plansQuery.data.length > 0 ? plansQuery.data : FALLBACK_PLANS;

  return (
    <div
      className="min-h-screen w-full bg-[#FBEEDB]/40 text-[#100D08] dark:bg-[#100D08] dark:text-white"
      data-testid="public-marketing-landing"
    >
      <PublicHeader
        eyebrow="GBS AI"
        title="Global Business Suite"
        banner={banner}
        trailing={
          <div className="flex flex-wrap items-center gap-2 sm:gap-3">
            <nav aria-label="Public Navigation" className="hidden items-center gap-4 text-xs font-bold md:flex">
              <a href="#features" className="hover:text-[#E32200]">
                Features
              </a>
              <a href="#solutions" className="hover:text-[#E32200]">
                Solutions
              </a>
              <a href="#pricing" className="hover:text-[#E32200]">
                Pricing
              </a>
              <a href="#security" className="hover:text-[#E32200]">
                Security
              </a>
            </nav>
            <button
              type="button"
              data-testid="public-header-login-btn"
              onClick={() => onOpenAuth({ mode: "login" })}
              className="inline-flex min-h-10 items-center gap-1.5 rounded-[6px] bg-[#E32200] px-4 py-2 text-xs font-bold tracking-wider text-white uppercase transition-colors hover:bg-[#94122C]"
            >
              <LogIn className="h-3.5 w-3.5" aria-hidden="true" />
              Login
            </button>
          </div>
        }
      />

      <main className="mx-auto w-full max-w-screen-2xl space-y-12 px-4 py-10 sm:px-8">
        {/* Hero */}
        <section className="rounded-[12px] border border-[#100D08]/10 bg-white p-6 shadow-sm sm:p-10 dark:border-white/10 dark:bg-[#181410]">
          <div className="inline-flex items-center gap-2 rounded-full border border-[#E32200]/30 bg-[#E32200]/10 px-3 py-1 text-[11px] font-extrabold tracking-wider text-[#E32200] uppercase">
            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            GBS AI • Enterprise Growth & Marketing Automation
          </div>
          <h1 className="mt-4 max-w-3xl text-3xl font-black tracking-tight sm:text-5xl">
            One Platform. Every Business. Unlimited Enterprise Growth.
          </h1>
          <p className="mt-4 max-w-2xl text-sm leading-relaxed opacity-80 sm:text-base">
            Unify multi-provider AI orchestration, Google Business Profile automation, omnichannel
            social publishing, unified inbox, CRM, and enterprise BI into a single tenant-isolated
            workspace.
          </p>
          <div className="mt-6 flex flex-wrap gap-3">
            <button
              type="button"
              data-testid="hero-subscribe-btn"
              onClick={() => onOpenAuth({ mode: "register", postLoginTab: "billing" })}
              className="inline-flex min-h-11 items-center gap-2 rounded-[6px] bg-[#E32200] px-5 py-2.5 text-sm font-bold text-white transition-colors hover:bg-[#94122C]"
            >
              Get Started & Subscribe
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </button>
            <button
              type="button"
              data-testid="hero-login-btn"
              onClick={() => onOpenAuth({ mode: "login" })}
              className="inline-flex min-h-11 items-center gap-2 rounded-[6px] border border-[#100D08]/20 bg-[#FAF8F5] px-5 py-2.5 text-sm font-bold hover:border-[#E32200] dark:border-white/20 dark:bg-[#26201A]"
            >
              Sign In to Workspace
            </button>
          </div>
          <div className="mt-8 grid grid-cols-2 gap-4 border-t border-[#100D08]/10 pt-6 sm:grid-cols-4 dark:border-white/10">
            <div>
              <p className="text-2xl font-black text-[#E32200]">8+</p>
              <p className="text-xs font-bold uppercase opacity-70">Social & Ad Channels</p>
            </div>
            <div>
              <p className="text-2xl font-black text-[#E32200]">100%</p>
              <p className="text-xs font-bold uppercase opacity-70">PostgreSQL RLS Isolation</p>
            </div>
            <div>
              <p className="text-2xl font-black text-[#E32200]">Multi-AI</p>
              <p className="text-xs font-bold uppercase opacity-70">Gemini, OpenAI & Claude</p>
            </div>
            <div>
              <p className="text-2xl font-black text-[#E32200]">PWA + Mobile</p>
              <p className="text-xs font-bold uppercase opacity-70">Web & Expo Apps</p>
            </div>
          </div>
        </section>

        {/* Features */}
        <section id="features" className="space-y-4">
          <div>
            <p className="text-xs font-extrabold tracking-wider text-[#E32200] uppercase">
              Platform Capabilities
            </p>
            <h2 className="text-2xl font-black">Everything Required to Scale Digital Operations</h2>
          </div>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {[
              {
                icon: <Palette className="h-5 w-5 text-[#E32200]" />,
                title: "AI Creative Studio",
                desc: "Generate branded posters, social captions, GBP posts, blogs, ad copy, and video scripts with live token FinOps.",
              },
              {
                icon: <Globe className="h-5 w-5 text-[#E32200]" />,
                title: "Google Business & SEO",
                desc: "Sync verified locations, reply to customer reviews, and track Search Console & GA4 marketing scores.",
              },
              {
                icon: <Bot className="h-5 w-5 text-[#E32200]" />,
                title: "Marketing Automation",
                desc: "Orchestrate multi-stage AI agents with human-in-the-loop approval gates and scheduled publishing.",
              },
              {
                icon: <Briefcase className="h-5 w-5 text-[#E32200]" />,
                title: "CRM & Unified Inbox",
                desc: "Capture leads, score pipelines, and respond across WhatsApp, Meta, LinkedIn, and GBP from one inbox.",
              },
              {
                icon: <BarChart3 className="h-5 w-5 text-[#E32200]" />,
                title: "Executive BI & Reports",
                desc: "Real-time cross-channel attribution, scheduled PDF/CSV exports, and Marketing Score action plans.",
              },
              {
                icon: <TrendingUp className="h-5 w-5 text-[#E32200]" />,
                title: "Agency Portfolio Mode",
                desc: "Switch seamlessly across client organizations with role-based permissions inside one workspace.",
              },
            ].map((item) => (
              <PulseCard key={item.title} title={item.title} eyebrow="CAPABILITY">
                <div className="flex items-start gap-3">
                  <div className="rounded-[8px] bg-[#E32200]/10 p-2">{item.icon}</div>
                  <p className="text-xs leading-relaxed opacity-80">{item.desc}</p>
                </div>
              </PulseCard>
            ))}
          </div>
        </section>

        {/* Solutions */}
        <section id="solutions" className="space-y-4">
          <div>
            <p className="text-xs font-extrabold tracking-wider text-[#E32200] uppercase">
              Solutions by Persona
            </p>
            <h2 className="text-2xl font-black">Built for Businesses, Agencies & Enterprises</h2>
          </div>
          <div className="grid gap-4 md:grid-cols-2">
            <PulseCard title="Businesses & Growth Teams" eyebrow="STANDARD WORKSPACE">
              <p className="text-xs leading-relaxed opacity-80">
                Manage your brand voice, schedule social posts, monitor Marketing Score, and convert
                CRM leads without juggling disconnected tools.
              </p>
            </PulseCard>
            <PulseCard title="Agencies & Multi-Location Partners" eyebrow="AGENCY WORKSPACE">
              <p className="text-xs leading-relaxed opacity-80">
                Operate dozens of client organizations from the same GBS AI Workspace using
                organization switching, client approvals, and portfolio analytics.
              </p>
            </PulseCard>
          </div>
        </section>

        {/* Pricing */}
        <section id="pricing" className="space-y-4">
          <div>
            <p className="text-xs font-extrabold tracking-wider text-[#E32200] uppercase">
              Transparent Subscriptions
            </p>
            <h2 className="text-2xl font-black">Choose Your Plan</h2>
          </div>
          <div className="grid gap-4 md:grid-cols-3">
            {plans.slice(0, 3).map((plan, idx) => (
              <div
                key={plan.id}
                className={`flex flex-col justify-between rounded-[12px] border p-6 shadow-sm ${
                  idx === 1
                    ? "border-[#E32200] bg-white dark:bg-[#181410]"
                    : "border-[#100D08]/15 bg-white dark:border-white/15 dark:bg-[#181410]"
                }`}
              >
                <div>
                  <div className="flex items-center justify-between">
                    <h3 className="text-lg font-black">{plan.name}</h3>
                    {idx === 1 ? (
                      <span className="rounded-full bg-[#E32200] px-2.5 py-0.5 text-[10px] font-bold text-white uppercase">
                        Popular
                      </span>
                    ) : null}
                  </div>
                  <p className="mt-3 text-3xl font-black">
                    {formatPrice(plan.monthly_price_cents, plan.currency)}
                    <span className="text-xs font-semibold opacity-65"> / month</span>
                  </p>
                  <p className="mt-2 text-xs leading-relaxed opacity-75">
                    {plan.description ?? "Full multi-tenant workspace access with AI quota."}
                  </p>
                  <ul className="mt-4 space-y-2 text-xs">
                    <li className="flex items-center gap-2">
                      <CheckCircle2 className="h-4 w-4 text-[#E32200]" aria-hidden="true" />
                      PostgreSQL RLS Tenant Isolation
                    </li>
                    <li className="flex items-center gap-2">
                      <CheckCircle2 className="h-4 w-4 text-[#E32200]" aria-hidden="true" />
                      AI Creative Studio & FinOps Metering
                    </li>
                  </ul>
                </div>
                <button
                  type="button"
                  data-testid={`subscribe-plan-${plan.code}`}
                  onClick={() => onOpenAuth({ mode: "register", postLoginTab: "billing" })}
                  className="mt-6 min-h-10 w-full rounded-[6px] bg-[#E32200] px-4 py-2 text-xs font-bold tracking-wider text-white uppercase transition-colors hover:bg-[#94122C]"
                >
                  Login & Subscribe
                </button>
              </div>
            ))}
          </div>
        </section>

        {/* Security */}
        <section
          id="security"
          className="rounded-[12px] border border-[#100D08]/10 bg-white p-6 dark:border-white/10 dark:bg-[#181410]"
        >
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="space-y-1">
              <p className="flex items-center gap-2 text-xs font-extrabold tracking-wider text-[#E32200] uppercase">
                <ShieldCheck className="h-4 w-4" aria-hidden="true" />
                Enterprise Security & Governance
              </p>
              <h2 className="text-xl font-black">
                Zero-Trust Multi-Tenancy & AES-256-GCM Token Vault
              </h2>
              <p className="max-w-2xl text-xs opacity-75">
                Every tenant table enforces PostgreSQL Row-Level Security, OAuth credentials are
                encrypted with unique 12-byte IVs, and outbound webhooks are protected against SSRF.
              </p>
            </div>
            <div className="flex items-center gap-2 text-xs font-bold opacity-80">
              <Lock className="h-4 w-4 text-[#E32200]" aria-hidden="true" />
              <Building2 className="h-4 w-4 text-[#E32200]" aria-hidden="true" />
              SOC2-Ready Audit Trail
            </div>
          </div>
        </section>

        {/* Partner Ecosystem & 6 Mobile Apps */}
        <section className="grid gap-6 md:grid-cols-2">
          <PulseCard title="Partner, Restaurant & Vendor Portal" eyebrow="B2B2C & Agency Suite">
            <p className="text-xs leading-relaxed opacity-85">
              Onboard restaurants, service providers, and agency clients with white-label custom
              domains, staff availability schedules, directory NAP sync, and automated partner
              payouts.
            </p>
            <div className="mt-4 flex flex-wrap gap-2 text-xs">
              <a
                href="http://localhost:3002"
                className="rounded bg-[#E32200] px-3 py-1.5 font-bold text-white"
              >
                Open Partner Portal
              </a>
              <button
                type="button"
                onClick={() => onOpenAuth({ mode: "register" })}
                className="rounded border border-[#100D08]/20 px-3 py-1.5 font-bold dark:border-white/20"
              >
                Become a Partner
              </button>
            </div>
          </PulseCard>

          <PulseCard title="6 Native Android & iOS Apps" eyebrow="Mobile Command Centers">
            <p className="text-xs leading-relaxed opacity-85">
              Dedicated Android (APK/AAB) and iOS (IPA) applications for Customers, Partners, and
              Platform Administrators—with MFA, SVG/Audio CAPTCHA, OTP recovery, and real-time sync.
            </p>
            <div className="mt-3 flex flex-wrap gap-2 text-[11px] font-semibold">
              <span className="rounded border px-2 py-1">Customer Android &amp; iOS</span>
              <span className="rounded border px-2 py-1">Partner Android &amp; iOS</span>
              <span className="rounded border px-2 py-1">Admin Android &amp; iOS</span>
            </div>
          </PulseCard>
        </section>
      </main>
      <footer className="border-t border-[#100D08]/10 py-6 text-xs dark:border-white/10">
        <div className="mx-auto flex w-full max-w-screen-2xl flex-wrap items-center justify-between gap-4 px-4 sm:px-8">
          <span className="opacity-70">GBS AI — Business Growth &amp; Marketing Automation</span>
          <nav className="flex flex-wrap gap-3 font-medium">
            <a href="/privacy" className="hover:text-[#E32200]">Privacy</a>
            <a href="/terms" className="hover:text-[#E32200]">Terms</a>
            <a href="/refund-policy" className="hover:text-[#E32200]">Refund Policy</a>
            <a href="/data-deletion" className="hover:text-[#E32200]">Data Deletion</a>
            <a href="/acceptable-use" className="hover:text-[#E32200]">Acceptable Use</a>
            <a href="/cookies" className="hover:text-[#E32200]">Cookies</a>
            <a href="/security" className="hover:text-[#E32200]">Security</a>
            <a href="/pricing" className="hover:text-[#E32200]">Pricing</a>
            <a href="/about" className="hover:text-[#E32200]">About</a>
            <a href="/contact" className="hover:text-[#E32200]">Contact</a>
          </nav>
        </div>
      </footer>
    </div>
  );
}
