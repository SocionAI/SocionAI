"use client";

import { Icon3D, PortalFooter, PulseCard, type Icon3DName } from "@socion/ui";
import { ArrowRight, CheckCircle2, LogIn, Smartphone, UserPlus } from "lucide-react";
import React, { useState } from "react";
import { PartnerPublicHeader } from "./PartnerPublicHeader";

type PartnerMobilePreviewTab = "overview" | "bookings" | "directories" | "security";

const PARTNER_MOBILE_TABS: ReadonlyArray<{
  id: PartnerMobilePreviewTab;
  label: string;
  icon: Icon3DName;
  title: string;
  description: string;
  highlights: readonly string[];
}> = [
  {
    id: "overview",
    label: "Overview",
    icon: "chart",
    title: "Sample partner KPI & payout overview",
    description: "Track KYC status, payout settlements, and active partner accounts on Android and iOS.",
    highlights: ["KYC submission & approval tracking", "Multi-period payout ledger", "Offline-safe status sync"],
  },
  {
    id: "bookings",
    label: "Bookings",
    icon: "calendar",
    title: "Sample staff & availability schedule",
    description: "Configure weekday schedules, time windows, and service coverage directly from mobile.",
    highlights: ["Weekday chip selector", "Staff slot conflict guards", "Instant booking confirmations"],
  },
  {
    id: "directories",
    label: "Directories",
    icon: "pin",
    title: "Sample directory sync manager",
    description: "Queue NAP updates across supported local directories and monitor listing health.",
    highlights: ["Apple Maps & directory queue", "Consistency validation", "Partner success tracking"],
  },
  {
    id: "security",
    label: "Security",
    icon: "shield",
    title: "Sample MFA & session protection",
    description: "Manage TOTP two-factor authentication, active devices, and secure sign-out everywhere.",
    highlights: ["Expo SecureStore session vault", "TOTP MFA enrollment", "Cross-portal session isolation"],
  },
];

export interface PartnerPublicLandingProps {
  banner?: React.ReactNode;
  onOpenAuth: (mode: "login" | "register") => void;
}

/**
 * Dedicated public landing page for SocionAI for Partners (agencies, vendors,
 * restaurants, and service providers). Uses live Admin-configured Partner footer
 * and shared public header with icons and mobile drawer parity.
 */
export function PartnerPublicLanding({
  banner,
  onOpenAuth,
}: PartnerPublicLandingProps): React.ReactElement {
  const [activeTab, setActiveTab] = useState<PartnerMobilePreviewTab>("overview");
  const currentTab =
    PARTNER_MOBILE_TABS.find((tab) => tab.id === activeTab) ?? PARTNER_MOBILE_TABS[0]!;

  const handleTabKeyDown = (event: React.KeyboardEvent<HTMLButtonElement>, index: number): void => {
    if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return;
    event.preventDefault();
    const delta = event.key === "ArrowRight" ? 1 : -1;
    const nextIndex = (index + delta + PARTNER_MOBILE_TABS.length) % PARTNER_MOBILE_TABS.length;
    const nextTab = PARTNER_MOBILE_TABS[nextIndex];
    if (nextTab) setActiveTab(nextTab.id);
  };

  return (
    <div
      data-testid="partner-public-landing"
      className="flex min-h-screen w-full flex-col bg-[#F8FAFC] text-[#0F172A] dark:bg-[#090D16] dark:text-[#F8FAFC]"
    >
      <PartnerPublicHeader
        banner={banner}
        activeHref="/"
        onLogin={() => onOpenAuth("login")}
        onRegister={() => onOpenAuth("register")}
      />

      <main className="w-full flex-1 space-y-12 px-4 py-10 sm:px-6 lg:px-10 lg:py-14">
        <section className="rounded-2xl border border-[#CBD5E1] bg-white p-8 shadow-sm sm:p-10 lg:p-12 dark:border-[#334155] dark:bg-[#111827]">
          <p className="text-xs font-extrabold tracking-wider text-[#0F766E] uppercase dark:text-[#2DD4BF]">
            SocionAI &middot; Partner, Restaurant &amp; Vendor Command Center
          </p>
          <h1 className="mt-3 max-w-4xl text-3xl font-black tracking-tight sm:text-5xl">
            Scale Client Growth, Bookings &amp; White-Label Operations From SocionAI for Partners.
          </h1>
          <p className="mt-4 max-w-3xl text-sm leading-relaxed text-[#475569] sm:text-base dark:text-[#94A3B8]">
            Built for restaurants, local service vendors, marketing agencies, and enterprise
            resellers &mdash; manage multi-client accounts, KYC verification, staff availability,
            directory sync, and partner payouts across Web, Android, and iOS.
          </p>
          <div className="mt-7 flex flex-wrap gap-3">
            <button
              type="button"
              data-testid="partner-landing-register-btn"
              onClick={() => onOpenAuth("register")}
              className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-[#0F766E] px-5 py-2.5 text-sm font-bold text-white transition-colors hover:bg-[#115E59] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0F766E]"
            >
              <UserPlus className="h-4 w-4" aria-hidden="true" />
              Register Partner / Vendor
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </button>
            <button
              type="button"
              data-testid="partner-landing-signin-btn"
              onClick={() => onOpenAuth("login")}
              className="inline-flex min-h-11 items-center gap-2 rounded-lg border border-[#CBD5E1] bg-[#F8FAFC] px-5 py-2.5 text-sm font-bold text-[#0F172A] transition-colors hover:border-[#0F766E] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0F766E] dark:border-[#334155] dark:bg-[#1E293B] dark:text-[#F8FAFC] dark:hover:border-[#2DD4BF]"
            >
              <LogIn className="h-4 w-4" aria-hidden="true" />
              Sign In to SocionAI for Partners
            </button>
          </div>
        </section>

        <section
          id="partner-features"
          aria-labelledby="partner-features-heading"
          className="space-y-4"
        >
          <h2 id="partner-features-heading" className="text-xl font-bold tracking-tight sm:text-2xl">
            Partner Operations Built for Scale
          </h2>
          <div className="grid gap-6 md:grid-cols-3">
            <PulseCard title="Multi-Client & White-Label" eyebrow="Agency & Reseller">
              <div className="mb-3">
                <Icon3D name="users" size="h-9 w-9" />
              </div>
              <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
                Onboard client organizations with custom domains, partner branding, and PostgreSQL
                RLS tenant isolation.
              </p>
            </PulseCard>
            <PulseCard title="Bookings, Staff & Directories" eyebrow="Restaurants & Vendors">
              <div className="mb-3">
                <Icon3D name="calendar" size="h-9 w-9" />
              </div>
              <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
                Configure staff availability rules, appointment slots, consent-gated IVR queues, and
                multi-directory NAP listings.
              </p>
            </PulseCard>
            <PulseCard title="KYC Verification & Payouts" eyebrow="Enterprise FinOps">
              <div className="mb-3">
                <Icon3D name="money" size="h-9 w-9" />
              </div>
              <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
                Submit business verification documents, track settlement ledgers, and manage Partner
                Android &amp; iOS apps.
              </p>
            </PulseCard>
          </div>
        </section>

        <section
          id="partner-mobile"
          aria-labelledby="partner-mobile-heading"
          className="rounded-2xl border border-[#CBD5E1] bg-white p-6 sm:p-8 dark:border-[#334155] dark:bg-[#111827]"
        >
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="space-y-1">
              <div className="inline-flex items-center gap-1.5 text-xs font-bold tracking-wider text-[#0F766E] uppercase dark:text-[#2DD4BF]">
                <Smartphone className="h-4 w-4" aria-hidden="true" />
                Android &amp; iOS Partner Apps
              </div>
              <h2 id="partner-mobile-heading" className="text-lg font-bold sm:text-xl">
                Run Partner Operations Anywhere
              </h2>
            </div>
            <div role="tablist" aria-label="Partner mobile preview" className="flex flex-wrap gap-1.5">
              {PARTNER_MOBILE_TABS.map((tab, index) => {
                const selected = tab.id === activeTab;
                return (
                  <button
                    key={tab.id}
                    type="button"
                    role="tab"
                    id={`partner-mobile-tab-${tab.id}`}
                    aria-selected={selected}
                    aria-controls={`partner-mobile-panel-${tab.id}`}
                    tabIndex={selected ? 0 : -1}
                    onKeyDown={(e) => handleTabKeyDown(e, index)}
                    onClick={() => setActiveTab(tab.id)}
                    className={`inline-flex min-h-10 items-center gap-1.5 rounded-lg px-3.5 text-xs font-bold transition-colors focus-visible:outline-2 focus-visible:outline-[#0F766E] ${
                      selected
                        ? "bg-[#0F766E] text-white"
                        : "border border-[#CBD5E1] bg-[#F8FAFC] text-[#0F172A] hover:border-[#0F766E] dark:border-[#334155] dark:bg-[#1E293B] dark:text-[#F8FAFC]"
                    }`}
                  >
                    <Icon3D name={tab.icon} size="h-4 w-4" />
                    {tab.label}
                  </button>
                );
              })}
            </div>
          </div>

          <div
            role="tabpanel"
            id={`partner-mobile-panel-${currentTab.id}`}
            aria-labelledby={`partner-mobile-tab-${currentTab.id}`}
            className="mt-6 rounded-xl border border-[#CBD5E1]/70 bg-[#F8FAFC] p-5 dark:border-[#334155] dark:bg-[#090D16]"
          >
            <h3 className="text-base font-bold">{currentTab.title}</h3>
            <p className="mt-1.5 text-xs leading-relaxed text-[#475569] sm:text-sm dark:text-[#94A3B8]">
              {currentTab.description}
            </p>
            <ul className="mt-4 grid gap-2 sm:grid-cols-3">
              {currentTab.highlights.map((item) => (
                <li key={item} className="flex items-center gap-2 text-xs font-medium">
                  <CheckCircle2 className="h-4 w-4 shrink-0 text-[#0F766E] dark:text-[#2DD4BF]" aria-hidden="true" />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>
        </section>
      </main>

      <PortalFooter portalScope="partner" brandTitle="SocionAI for Partners" />
    </div>
  );
}
