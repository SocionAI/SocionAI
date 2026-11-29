"use client";

import { BrandLogo, EnvironmentBanner, ThemeToggle, apiRequest } from "@damco/ui";
import { useQueryClient } from "@tanstack/react-query";
import React, { useEffect, useState } from "react";
import { AgencyDashboardPanel } from "@/components/AgencyDashboardPanel";
import { AiCreativeStudioPanel } from "@/components/AiCreativeStudioPanel";
import { BillingUsagePanel } from "@/components/BillingUsagePanel";
import { BusinessesPanel } from "@/components/BusinessesPanel";
import { ConnectedAccountsHubPanel } from "@/components/ConnectedAccountsHubPanel";
import { ContentCalendarPanel } from "@/components/ContentCalendarPanel";
import { CustomerAuthGate } from "@/components/CustomerAuthGate";
import { CustomerDashboardPanel } from "@/components/CustomerDashboardPanel";
import { CustomerReportsAndSupportPanel } from "@/components/CustomerReportsAndSupportPanel";
import { GoogleAdsPanel } from "@/components/GoogleAdsPanel";
import { GoogleAnalyticsPanel } from "@/components/GoogleAnalyticsPanel";
import { GoogleBusinessPanel } from "@/components/GoogleBusinessPanel";
import { LinkedInSocialPanel } from "@/components/LinkedInSocialPanel";
import { MetaSocialPanel } from "@/components/MetaSocialPanel";
import { PinterestPanel } from "@/components/PinterestPanel";
import { WhatsAppPanel } from "@/components/WhatsAppPanel";
import { WorkspaceTeamPanel } from "@/components/WorkspaceTeamPanel";
import { XSocialPanel } from "@/components/XSocialPanel";
import { YouTubePanel } from "@/components/YouTubePanel";
import { ApprovalsPanel } from "@/components/approvals/ApprovalsPanel";
import { CampaignsWorkspacePanel } from "@/components/campaigns/CampaignsWorkspacePanel";
import { EmailVerificationBanner } from "@/components/EmailVerificationBanner";
import { UnifiedInboxPanel } from "@/components/inbox/UnifiedInboxPanel";
import { useCustomerSessionStore } from "@/store/session";

type CustomerTab =
  | "dashboard"
  | "agency"
  | "integrations"
  | "workspace"
  | "businesses"
  | "ai_studio"
  | "calendar"
  | "approvals"
  | "inbox"
  | "gbp"
  | "meta"
  | "linkedin"
  | "x"
  | "youtube"
  | "pinterest"
  | "whatsapp"
  | "google_ads"
  | "google_analytics"
  | "billing"
  | "campaigns"
  | "support";

const PROVIDER_TO_TAB: Record<string, CustomerTab> = {
  google_business_profile: "gbp",
  facebook: "meta",
  instagram: "meta",
  meta: "meta",
  linkedin: "linkedin",
  x: "x",
  youtube: "youtube",
  pinterest: "pinterest",
  whatsapp_business: "whatsapp",
  google_ads: "google_ads",
  google_analytics: "google_analytics",
};

export default function CustomerPortalPage(): React.ReactElement {
  const {
    accessToken,
    user,
    organizations,
    activeOrgId,
    hydrated,
    hydrateFromStorage,
    setActiveOrgId,
    clearSession,
  } = useCustomerSessionStore();
  const queryClient = useQueryClient();
  const [activeTab, setActiveTab] = useState<CustomerTab>("dashboard");
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  useEffect(() => {
    hydrateFromStorage();
  }, [hydrateFromStorage]);

  const activeOrg = organizations.find((o) => o.organization_id === activeOrgId);

  const handleOrgChange = async (orgId: string): Promise<void> => {
    setActiveOrgId(orgId);
    await queryClient.invalidateQueries();
  };

  const handleLogout = async (): Promise<void> => {
    try {
      await apiRequest("/api/v1/auth/logout", { method: "POST", accessToken });
    } catch {
      // Clear local session regardless of remote response
    }
    clearSession();
  };

  const navigateTab = (tabId: string): void => {
    setActiveTab(tabId as CustomerTab);
    setMobileMenuOpen(false);
  };

  if (!hydrated) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-[#FBEEDB] text-[#100D08] dark:bg-[#100D08] dark:text-white">
        <p className="text-base font-bold">Loading Customer Portal...</p>
      </main>
    );
  }

  if (!accessToken || !user) {
    return (
      <>
        <EnvironmentBanner />
        <CustomerAuthGate />
      </>
    );
  }

  const tabs: Array<{ id: CustomerTab; label: string; group: string }> = [
    { id: "dashboard", label: "Dashboard", group: "Overview" },
    ...(activeOrg?.org_type === "AGENCY"
      ? [{ id: "agency" as CustomerTab, label: "Agency Portfolio", group: "Overview" }]
      : [{ id: "agency" as CustomerTab, label: "Agency View", group: "Overview" }]),
    { id: "integrations", label: "Connected Accounts", group: "Overview" },
    { id: "businesses", label: "Businesses & Brand", group: "Workspace" },
    { id: "workspace", label: "Workspace & Team", group: "Workspace" },
    { id: "ai_studio", label: "AI Creative Studio", group: "Studio & Operations" },
    { id: "campaigns", label: "Campaigns", group: "Studio & Operations" },
    { id: "calendar", label: "Content Calendar", group: "Studio & Operations" },
    { id: "approvals", label: "Content Approvals", group: "Studio & Operations" },
    { id: "inbox", label: "Unified Inbox", group: "Studio & Operations" },
    { id: "gbp", label: "Google Business", group: "Channels" },
    { id: "meta", label: "Meta Social", group: "Channels" },
    { id: "linkedin", label: "LinkedIn", group: "Channels" },
    { id: "x", label: "X (Twitter)", group: "Channels" },
    { id: "youtube", label: "YouTube", group: "Channels" },
    { id: "pinterest", label: "Pinterest", group: "Channels" },
    { id: "whatsapp", label: "WhatsApp", group: "Channels" },
    { id: "google_ads", label: "Google Ads", group: "Analytics & Growth" },
    { id: "google_analytics", label: "Google Analytics (GA4)", group: "Analytics & Growth" },
    { id: "billing", label: "Subscription & Billing", group: "Account" },
    { id: "support", label: "Support", group: "Account" },
  ];

  const mobileBottomTabs: Array<{ id: CustomerTab; label: string }> = [
    { id: "dashboard", label: "Home" },
    { id: "campaigns", label: "Campaigns" },
    { id: "calendar", label: "Calendar" },
    { id: "approvals", label: "Approvals" },
    { id: "inbox", label: "Inbox" },
  ];

  return (
    <div className="min-h-screen bg-[#FBEEDB]/40 pb-16 text-[#100D08] md:pb-0 dark:bg-[#100D08] dark:text-white">
      <EnvironmentBanner />

      <header className="border-b-2 border-[#E32200] bg-white px-4 py-3 md:px-6 md:py-4 dark:bg-[#181410]">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <button
              type="button"
              aria-label="Toggle Menu"
              data-testid="customer-mobile-menu-toggle"
              onClick={() => setMobileMenuOpen((v) => !v)}
              className="rounded-[6px] border border-[#100D08]/20 px-2.5 py-1.5 text-xs font-bold md:hidden dark:border-white/20"
            >
              {mobileMenuOpen ? "Close" : "Menu"}
            </button>
            <BrandLogo size="standard" />
            {organizations.length > 0 && (
              <select
                aria-label="Active Organization"
                data-testid="customer-org-switcher"
                value={activeOrgId ?? ""}
                onChange={(e) => void handleOrgChange(e.target.value)}
                className="max-w-[240px] rounded-[6px] border border-[#100D08]/25 bg-[#FBEEDB] px-3 py-1.5 text-sm font-bold text-[#100D08] dark:border-white/25 dark:bg-[#26201A] dark:text-white"
              >
                {organizations.map((org) => (
                  <option key={org.organization_id} value={org.organization_id}>
                    {org.organization_name} ({org.role})
                  </option>
                ))}
              </select>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2 md:gap-3">
            {user.is_verified ? (
              <span
                data-testid="email-verified-badge"
                className="hidden rounded-[6px] bg-emerald-100 px-2 py-0.5 text-[11px] font-bold text-emerald-900 sm:inline dark:bg-emerald-900/50 dark:text-emerald-200"
              >
                Verified
              </span>
            ) : null}
            <span data-testid="customer-user-email" className="hidden text-xs font-bold opacity-80 sm:inline">
              {user.email}
            </span>
            <ThemeToggle />
            <button
              type="button"
              data-testid="customer-logout-btn"
              onClick={() => void handleLogout()}
              className="rounded-[6px] bg-[#100D08] px-3.5 py-1.5 text-xs font-bold uppercase tracking-wider text-white hover:bg-[#E32200] dark:bg-white dark:text-[#100D08] dark:hover:bg-[#E32200] dark:hover:text-white"
            >
              Sign Out
            </button>
          </div>
        </div>
      </header>

      <nav
        aria-label="Customer Portal Navigation"
        className={`${
          mobileMenuOpen ? "block" : "hidden md:block"
        } border-b border-[#100D08]/10 bg-white px-4 md:px-6 dark:border-white/10 dark:bg-[#14100C]`}
      >
        <div className="mx-auto flex max-w-7xl flex-wrap gap-1.5 py-2.5">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              type="button"
              data-testid={`customer-nav-${tab.id}`}
              onClick={() => navigateTab(tab.id)}
              className={`rounded-[6px] px-3.5 py-1.5 text-xs font-bold uppercase tracking-wider transition-colors ${
                activeTab === tab.id
                  ? "bg-[#E32200] text-white"
                  : "bg-[#FBEEDB] text-[#100D08] hover:bg-[#100D08] hover:text-white dark:bg-[#26201A] dark:text-white dark:hover:bg-[#E32200]"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </nav>

      <EmailVerificationBanner />

      <main className="mx-auto max-w-7xl px-4 py-6 md:px-6 md:py-8">
        {activeTab === "dashboard" && <CustomerDashboardPanel onNavigate={navigateTab} />}
        {activeTab === "agency" && <AgencyDashboardPanel onNavigate={navigateTab} />}
        {activeTab === "integrations" && (
          <ConnectedAccountsHubPanel
            onOpenProviderWorkspace={(pk) => navigateTab(PROVIDER_TO_TAB[pk] ?? "integrations")}
          />
        )}
        {activeTab === "workspace" && <WorkspaceTeamPanel />}
        {activeTab === "businesses" && (
          <BusinessesPanel onNavigateBilling={() => navigateTab("billing")} />
        )}
        {activeTab === "gbp" && <GoogleBusinessPanel />}
        {activeTab === "calendar" && (
          <ContentCalendarPanel
            onSelectProvider={(pk) => navigateTab(PROVIDER_TO_TAB[pk] ?? "meta")}
          />
        )}
        {activeTab === "meta" && <MetaSocialPanel />}
        {activeTab === "linkedin" && <LinkedInSocialPanel />}
        {activeTab === "x" && <XSocialPanel />}
        {activeTab === "youtube" && <YouTubePanel />}
        {activeTab === "pinterest" && <PinterestPanel />}
        {activeTab === "whatsapp" && <WhatsAppPanel />}
        {activeTab === "google_ads" && <GoogleAdsPanel />}
        {activeTab === "google_analytics" && <GoogleAnalyticsPanel />}
        {activeTab === "ai_studio" && <AiCreativeStudioPanel />}
        {activeTab === "campaigns" && <CampaignsWorkspacePanel />}
        {activeTab === "approvals" && <ApprovalsPanel />}
        {activeTab === "inbox" && <UnifiedInboxPanel />}
        {activeTab === "billing" && <BillingUsagePanel />}
        {activeTab === "support" && <CustomerReportsAndSupportPanel />}
      </main>

      <nav
        aria-label="Mobile Quick Navigation"
        className="fixed right-0 bottom-0 left-0 z-40 flex justify-around border-t border-[#E5DDD2] bg-white px-2 py-2 md:hidden dark:border-[#3A322C] dark:bg-[#181410]"
      >
        {mobileBottomTabs.map((item) => (
          <button
            key={item.id}
            type="button"
            onClick={() => navigateTab(item.id)}
            className={`rounded px-2 py-1 text-[11px] font-bold uppercase ${
              activeTab === item.id ? "bg-[#E32200] text-white" : "opacity-80"
            }`}
          >
            {item.label}
          </button>
        ))}
      </nav>
    </div>
  );
}
