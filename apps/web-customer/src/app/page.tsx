"use client";

import { AppShell, BrandLogo, ConfirmDialog, EnvironmentBanner, FormErrorBanner, PageLoader, ThemeToggle, logoutCookieSession } from "@damco/ui";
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
import { SetupSettingsHubPanel } from "@/components/SetupSettingsHubPanel";
import { WhatsAppPanel } from "@/components/WhatsAppPanel";
import { WorkspaceTeamPanel } from "@/components/WorkspaceTeamPanel";
import { XSocialPanel } from "@/components/XSocialPanel";
import { YouTubePanel } from "@/components/YouTubePanel";
import { ApprovalsPanel } from "@/components/approvals/ApprovalsPanel";
import { AnalyticsWorkspacePanel } from "@/components/analytics/AnalyticsWorkspacePanel";
import { CampaignsWorkspacePanel } from "@/components/campaigns/CampaignsWorkspacePanel";
import { CrmWorkspacePanel } from "@/components/crm/CrmWorkspacePanel";
import { SeoWorkspacePanel } from "@/components/seo/SeoWorkspacePanel";
import { AutomationWorkspacePanel } from "@/components/automation/AutomationWorkspacePanel";
import { EmailVerificationBanner } from "@/components/EmailVerificationBanner";
import { UnifiedInboxPanel } from "@/components/inbox/UnifiedInboxPanel";
import { useCustomerSessionStore } from "@/store/session";

type CustomerTab =
  | "dashboard"
  | "agency"
  | "integrations"
  | "setup"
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
  | "seo"
  | "analytics"
  | "billing"
  | "campaigns"
  | "crm"
  | "automations"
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
  google_search_console: "seo",
};

export default function CustomerPortalPage(): React.ReactElement {
  const {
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
  const [automationDirty, setAutomationDirty] = useState(false);
  const [automationLeave, setAutomationLeave] = useState<{ tab?: CustomerTab; organizationId?: string } | null>(null);
  const [logoutError, setLogoutError] = useState<string | null>(null);
  const [isSigningOut, setIsSigningOut] = useState(false);

  useEffect(() => {
    hydrateFromStorage();
  }, [hydrateFromStorage]);

  useEffect(() => {
    const restoreAutomationTab = (): void => {
      if (new URL(window.location.href).searchParams.get("tab") === "automations") setActiveTab("automations");
    };
    restoreAutomationTab();
    window.addEventListener("popstate", restoreAutomationTab);
    return () => window.removeEventListener("popstate", restoreAutomationTab);
  }, []);

  const activeOrg = organizations.find((o) => o.organization_id === activeOrgId);

  const handleOrgChange = async (orgId: string): Promise<void> => {
    if (activeTab === "automations" && automationDirty) {
      setAutomationLeave({ organizationId: orgId });
      return;
    }
    setActiveOrgId(orgId);
    await queryClient.invalidateQueries();
  };

  const handleLogout = async (): Promise<void> => {
    if (isSigningOut) return;
    setLogoutError(null);
    setIsSigningOut(true);
    try {
      await queryClient.cancelQueries();
      await logoutCookieSession();
    } catch {
      setLogoutError("We couldn't confirm sign-out. Select Sign Out to try again.");
      return;
    } finally {
      setIsSigningOut(false);
    }
    queryClient.clear();
    clearSession();
  };

  const navigateTab = (tabId: string): void => {
    if (activeTab === "automations" && automationDirty && tabId !== "automations") {
      setAutomationLeave({ tab: tabId as CustomerTab });
      return;
    }
    const url = new URL(window.location.href);
    if (tabId === "automations") url.searchParams.set("tab", "automations");
    else if (url.searchParams.get("tab") === "automations") {
      for (const key of ["tab", "workflow", "run"]) url.searchParams.delete(key);
    }
    window.history.replaceState(null, "", url);
    setActiveTab(tabId as CustomerTab);
  };

  if (!hydrated) {
    return (
      <PageLoader
        fullscreen
        title="Loading Customer Portal..."
        subtitle="Restoring your session"
      />
    );
  }

  if (!user) {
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
    { id: "setup", label: "Setup & Settings", group: "Account" },
    { id: "businesses", label: "Businesses & Brand", group: "Workspace" },
    { id: "workspace", label: "Workspace & Team", group: "Workspace" },
    { id: "ai_studio", label: "AI Creative Studio", group: "Studio & Operations" },
    { id: "campaigns", label: "Campaigns", group: "Studio & Operations" },
    { id: "crm", label: "CRM & Leads", group: "Studio & Operations" },
    { id: "automations", label: "Marketing Automation", group: "Studio & Operations" },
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
    { id: "analytics", label: "Analytics & BI", group: "Analytics & Growth" },
    { id: "seo", label: "SEO & SMO", group: "Analytics & Growth" },
    { id: "google_ads", label: "Google Ads", group: "Analytics & Growth" },
    { id: "google_analytics", label: "Google Analytics (GA4)", group: "Analytics & Growth" },
    { id: "billing", label: "Subscription & Billing", group: "Account" },
    { id: "support", label: "Support", group: "Account" },
  ];

  return (
    <AppShell
      productEyebrow="Customer Portal"
      productTitle={activeOrg?.organization_name ?? "Workspace"}
      navAriaLabel="Customer Portal Navigation"
      navTestIdPrefix="customer-nav"
      items={tabs}
      activeId={activeTab}
      onNavigate={navigateTab}
      banner={<EnvironmentBanner />}
      leading={
        <>
          <BrandLogo size="standard" />
          {organizations.length > 0 && (
            <select
              aria-label="Active Organization"
              data-testid="customer-org-switcher"
              value={activeOrgId ?? ""}
              onChange={(e) => void handleOrgChange(e.target.value)}
              className="max-w-[240px] min-h-10 min-w-0 flex-1 rounded-[6px] border border-[#100D08]/25 bg-[#FBEEDB] px-3 text-sm font-bold text-[#100D08] dark:border-white/25 dark:bg-[#26201A] dark:text-white"
            >
              {organizations.map((org) => (
                <option key={org.organization_id} value={org.organization_id}>
                  {org.organization_name} ({org.role})
                </option>
              ))}
            </select>
          )}
        </>
      }
      trailing={
        <>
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
            disabled={isSigningOut}
            aria-busy={isSigningOut}
            onClick={() => void handleLogout()}
            className="min-h-10 rounded-[6px] bg-[#100D08] px-3.5 text-xs font-bold tracking-wider text-white uppercase hover:bg-[#E32200] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#E32200] dark:bg-white dark:text-[#100D08] dark:hover:bg-[#E32200] dark:hover:text-white"
          >
            {isSigningOut ? "Signing out..." : "Sign Out"}
          </button>
        </>
      }
    >
      <FormErrorBanner message={logoutError} />
      <EmailVerificationBanner />
        {activeTab === "dashboard" && <CustomerDashboardPanel onNavigate={navigateTab} />}
        {activeTab === "agency" && <AgencyDashboardPanel onNavigate={navigateTab} />}
        {activeTab === "integrations" && (
          <ConnectedAccountsHubPanel
            onOpenProviderWorkspace={(pk) => navigateTab(PROVIDER_TO_TAB[pk] ?? "integrations")}
          />
        )}
        {activeTab === "setup" && <SetupSettingsHubPanel onNavigateTab={navigateTab} />}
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
        {activeTab === "analytics" && <AnalyticsWorkspacePanel />}
        {activeTab === "seo" && <SeoWorkspacePanel />}
        {activeTab === "ai_studio" && <AiCreativeStudioPanel />}
        {activeTab === "campaigns" && <CampaignsWorkspacePanel />}
        {activeTab === "crm" && <CrmWorkspacePanel onOpenSetup={() => navigateTab("setup")} />}
        {activeTab === "automations" && <AutomationWorkspacePanel key={`${activeOrgId}-${user.id}`} onDirtyChange={setAutomationDirty} />}
        {activeTab === "approvals" && <ApprovalsPanel />}
        {activeTab === "inbox" && <UnifiedInboxPanel />}
        {activeTab === "billing" && <BillingUsagePanel />}
        {activeTab === "support" && <CustomerReportsAndSupportPanel />}
        <ConfirmDialog open={automationLeave !== null} title="Discard unsaved workflow changes?" description="Your saved draft will remain available. Unsaved changes will be discarded when you leave this workspace." confirmLabel="Discard changes" destructive onCancel={() => setAutomationLeave(null)} onConfirm={() => {
          const destination = automationLeave;
          setAutomationLeave(null); setAutomationDirty(false);
          if (destination?.organizationId) {
            setActiveOrgId(destination.organizationId);
            void queryClient.invalidateQueries();
          } else if (destination?.tab) {
            const url = new URL(window.location.href);
            for (const key of ["tab", "workflow", "run"]) url.searchParams.delete(key);
            window.history.replaceState(null, "", url);
            setActiveTab(destination.tab);
          }
        }} />
    </AppShell>
  );
}
