"use client";

import { AppShell, BrandLogo, ConfirmDialog, EnvironmentBanner, FormErrorBanner, PageLoader, UserMenu, apiRequest, logoutCookieSession, type AppShellEntitySearchResult } from "@damco/ui";
import {
  BarChart3,
  Bot,
  Briefcase,
  Building2,
  CalendarDays,
  CheckCircle2,
  CreditCard,
  Inbox,
  LayoutDashboard,
  LifeBuoy,
  LineChart,
  Link2,
  Megaphone,
  MessageSquare,
  Palette,
  Pin,
  Search,
  Settings,
  Share2,
  Store,
  TrendingUp,
  Users,
  Video,
} from "lucide-react";
import { useQueryClient } from "@tanstack/react-query";
import dynamic from "next/dynamic";
import React, { useEffect, useState } from "react";
import { CustomerAuthGate } from "@/components/CustomerAuthGate";
import { EmailVerificationBanner } from "@/components/EmailVerificationBanner";
import { PublicMarketingLanding } from "@/components/PublicMarketingLanding";
import { useCustomerSessionStore } from "@/store/session";

const CustomerTabLoader = (): React.ReactElement => (
  <PageLoader title="Loading workspace..." subtitle="Preparing your growth studio" />
);

const AgencyDashboardPanel = dynamic(
  () => import("@/components/AgencyDashboardPanel").then((m) => m.AgencyDashboardPanel),
  { loading: CustomerTabLoader },
);
const AiCreativeStudioPanel = dynamic(
  () => import("@/components/AiCreativeStudioPanel").then((m) => m.AiCreativeStudioPanel),
  { loading: CustomerTabLoader },
);
const BillingUsagePanel = dynamic(
  () => import("@/components/BillingUsagePanel").then((m) => m.BillingUsagePanel),
  { loading: CustomerTabLoader },
);
const BusinessesPanel = dynamic(
  () => import("@/components/BusinessesPanel").then((m) => m.BusinessesPanel),
  { loading: CustomerTabLoader },
);
const ConnectedAccountsHubPanel = dynamic(
  () => import("@/components/ConnectedAccountsHubPanel").then((m) => m.ConnectedAccountsHubPanel),
  { loading: CustomerTabLoader },
);
const ContentCalendarPanel = dynamic(
  () => import("@/components/ContentCalendarPanel").then((m) => m.ContentCalendarPanel),
  { loading: CustomerTabLoader },
);
const CustomerDashboardPanel = dynamic(
  () => import("@/components/CustomerDashboardPanel").then((m) => m.CustomerDashboardPanel),
  { loading: CustomerTabLoader },
);
const CustomerReportsAndSupportPanel = dynamic(
  () => import("@/components/CustomerReportsAndSupportPanel").then((m) => m.CustomerReportsAndSupportPanel),
  { loading: CustomerTabLoader },
);
const GoogleAdsPanel = dynamic(
  () => import("@/components/GoogleAdsPanel").then((m) => m.GoogleAdsPanel),
  { loading: CustomerTabLoader },
);
const GoogleAnalyticsPanel = dynamic(
  () => import("@/components/GoogleAnalyticsPanel").then((m) => m.GoogleAnalyticsPanel),
  { loading: CustomerTabLoader },
);
const GoogleBusinessPanel = dynamic(
  () => import("@/components/GoogleBusinessPanel").then((m) => m.GoogleBusinessPanel),
  { loading: CustomerTabLoader },
);
const LinkedInSocialPanel = dynamic(
  () => import("@/components/LinkedInSocialPanel").then((m) => m.LinkedInSocialPanel),
  { loading: CustomerTabLoader },
);
const MetaSocialPanel = dynamic(
  () => import("@/components/MetaSocialPanel").then((m) => m.MetaSocialPanel),
  { loading: CustomerTabLoader },
);
const PinterestPanel = dynamic(
  () => import("@/components/PinterestPanel").then((m) => m.PinterestPanel),
  { loading: CustomerTabLoader },
);
const SetupSettingsHubPanel = dynamic(
  () => import("@/components/SetupSettingsHubPanel").then((m) => m.SetupSettingsHubPanel),
  { loading: CustomerTabLoader },
);
const WhatsAppPanel = dynamic(
  () => import("@/components/WhatsAppPanel").then((m) => m.WhatsAppPanel),
  { loading: CustomerTabLoader },
);
const WorkspaceTeamPanel = dynamic(
  () => import("@/components/WorkspaceTeamPanel").then((m) => m.WorkspaceTeamPanel),
  { loading: CustomerTabLoader },
);
const XSocialPanel = dynamic(
  () => import("@/components/XSocialPanel").then((m) => m.XSocialPanel),
  { loading: CustomerTabLoader },
);
const YouTubePanel = dynamic(
  () => import("@/components/YouTubePanel").then((m) => m.YouTubePanel),
  { loading: CustomerTabLoader },
);
const ApprovalsPanel = dynamic(
  () => import("@/components/approvals/ApprovalsPanel").then((m) => m.ApprovalsPanel),
  { loading: CustomerTabLoader },
);
const AnalyticsWorkspacePanel = dynamic(
  () => import("@/components/analytics/AnalyticsWorkspacePanel").then((m) => m.AnalyticsWorkspacePanel),
  { loading: CustomerTabLoader },
);
const CampaignsWorkspacePanel = dynamic(
  () => import("@/components/campaigns/CampaignsWorkspacePanel").then((m) => m.CampaignsWorkspacePanel),
  { loading: CustomerTabLoader },
);
const CrmWorkspacePanel = dynamic(
  () => import("@/components/crm/CrmWorkspacePanel").then((m) => m.CrmWorkspacePanel),
  { loading: CustomerTabLoader },
);
const SeoWorkspacePanel = dynamic(
  () => import("@/components/seo/SeoWorkspacePanel").then((m) => m.SeoWorkspacePanel),
  { loading: CustomerTabLoader },
);
const AutomationWorkspacePanel = dynamic(
  () => import("@/components/automation/AutomationWorkspacePanel").then((m) => m.AutomationWorkspacePanel),
  { loading: CustomerTabLoader },
);
const UnifiedInboxPanel = dynamic(
  () => import("@/components/inbox/UnifiedInboxPanel").then((m) => m.UnifiedInboxPanel),
  { loading: CustomerTabLoader },
);
const MarketingScorePanel = dynamic(
  () => import("@/components/MarketingScorePanel").then((m) => m.MarketingScorePanel),
  { loading: CustomerTabLoader },
);
const AiAssistantStudioPanel = dynamic(
  () => import("@/components/AiAssistantStudioPanel").then((m) => m.AiAssistantStudioPanel),
  { loading: CustomerTabLoader },
);
const BusinessOpsSuitePanel = dynamic(
  () => import("@/components/BusinessOpsSuitePanel").then((m) => m.BusinessOpsSuitePanel),
  { loading: CustomerTabLoader },
);

export type CustomerTab =
  | "dashboard"
  | "agency"
  | "integrations"
  | "setup"
  | "workspace"
  | "businesses"
  | "ai_studio"
  | "ai_assistant"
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
  | "marketing_score"
  | "analytics"
  | "billing"
  | "campaigns"
  | "crm"
  | "business_ops"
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

export function CustomerPortalShell({
  initialTab = "dashboard",
}: {
  initialTab?: CustomerTab;
}): React.ReactElement {
  const {
    user,
    accessToken,
    organizations,
    activeOrgId,
    hydrated,
    hydrateFromStorage,
    setActiveOrgId,
    clearSession,
  } = useCustomerSessionStore();
  const queryClient = useQueryClient();
  const [activeTab, setActiveTab] = useState<CustomerTab>(initialTab);
  const [authDialog, setAuthDialog] = useState<{ open: boolean; mode: "login" | "register" }>({
    open: false,
    mode: "login",
  });
  const [postLoginTab, setPostLoginTab] = useState<CustomerTab | null>(null);
  const [automationDirty, setAutomationDirty] = useState(false);
  const [automationLeave, setAutomationLeave] = useState<{ tab?: CustomerTab; organizationId?: string } | null>(null);
  const [logoutError, setLogoutError] = useState<string | null>(null);
  const [isSigningOut, setIsSigningOut] = useState(false);

  useEffect(() => {
    hydrateFromStorage();
  }, [hydrateFromStorage]);

  useEffect(() => {
    const restoreTabFromUrl = (): void => {
      const tabParam = new URL(window.location.href).searchParams.get("tab");
      if (tabParam) setActiveTab(tabParam as CustomerTab);
    };
    restoreTabFromUrl();
    window.addEventListener("popstate", restoreTabFromUrl);
    return () => window.removeEventListener("popstate", restoreTabFromUrl);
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
    if (tabId === "dashboard") {
      url.searchParams.delete("tab");
    } else {
      url.searchParams.set("tab", tabId);
    }
    if (tabId !== "automations") {
      for (const key of ["workflow", "run"]) url.searchParams.delete(key);
    }
    window.history.replaceState(null, "", url);
    setActiveTab(tabId as CustomerTab);
  };

  useEffect(() => {
    if (user && postLoginTab) {
      setActiveTab(postLoginTab);
      setPostLoginTab(null);
      setAuthDialog({ open: false, mode: "login" });
    }
  }, [user, postLoginTab]);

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
    if (authDialog.open) {
      return (
        <>
          <EnvironmentBanner />
          <CustomerAuthGate
            initialMode={authDialog.mode}
            onBackToHome={() => setAuthDialog({ open: false, mode: "login" })}
          />
        </>
      );
    }
    return (
      <PublicMarketingLanding
        banner={<EnvironmentBanner />}
        onOpenAuth={(options) => {
          if (options?.postLoginTab) {
            setPostLoginTab(options.postLoginTab as CustomerTab);
          }
          setAuthDialog({ open: true, mode: options?.mode ?? "login" });
        }}
      />
    );
  }

  const groupIcons: Record<string, React.ReactNode> = {
    Overview: <LayoutDashboard className="h-3.5 w-3.5" />,
    Account: <Settings className="h-3.5 w-3.5" />,
    Workspace: <Building2 className="h-3.5 w-3.5" />,
    "Studio & Operations": <Bot className="h-3.5 w-3.5" />,
    Channels: <Share2 className="h-3.5 w-3.5" />,
    "Analytics & Growth": <TrendingUp className="h-3.5 w-3.5" />,
  };

  const tabs: Array<{ id: CustomerTab; label: string; shortLabel?: string; group: string; icon: React.ReactNode }> = [
    { id: "dashboard", label: "Dashboard", shortLabel: "Dash", group: "Overview", icon: <LayoutDashboard className="h-4 w-4" /> },
    ...(activeOrg?.org_type === "AGENCY"
      ? [{ id: "agency" as CustomerTab, label: "Agency Portfolio", shortLabel: "Agency", group: "Overview", icon: <Briefcase className="h-4 w-4" /> }]
      : [{ id: "agency" as CustomerTab, label: "Agency View", shortLabel: "Agency", group: "Overview", icon: <Briefcase className="h-4 w-4" /> }]),
    { id: "integrations", label: "Connected Accounts", shortLabel: "Accts", group: "Overview", icon: <Link2 className="h-4 w-4" /> },
    { id: "setup", label: "Setup & Settings", shortLabel: "Setup", group: "Account", icon: <Settings className="h-4 w-4" /> },
    { id: "businesses", label: "Businesses & Brand", group: "Workspace", icon: <Building2 className="h-4 w-4" /> },
    { id: "workspace", label: "Workspace & Team", group: "Workspace", icon: <Users className="h-4 w-4" /> },
    { id: "ai_studio", label: "AI Creative Studio", group: "Studio & Operations", icon: <Palette className="h-4 w-4" /> },
    { id: "ai_assistant", label: "AI Assistant & RAG", group: "Studio & Operations", icon: <Bot className="h-4 w-4" /> },
    { id: "campaigns", label: "Campaigns", group: "Studio & Operations", icon: <Megaphone className="h-4 w-4" /> },
    { id: "crm", label: "CRM & Leads", group: "Studio & Operations", icon: <Users className="h-4 w-4" /> },
    { id: "business_ops", label: "Bookings, Orders & Calls", group: "Studio & Operations", icon: <Briefcase className="h-4 w-4" /> },
    { id: "automations", label: "Marketing Automation", group: "Studio & Operations", icon: <Bot className="h-4 w-4" /> },
    { id: "calendar", label: "Content Calendar", group: "Studio & Operations", icon: <CalendarDays className="h-4 w-4" /> },
    { id: "approvals", label: "Content Approvals", group: "Studio & Operations", icon: <CheckCircle2 className="h-4 w-4" /> },
    { id: "inbox", label: "Unified Inbox", group: "Studio & Operations", icon: <Inbox className="h-4 w-4" /> },
    { id: "gbp", label: "Google Business", group: "Channels", icon: <Store className="h-4 w-4" /> },
    { id: "meta", label: "Meta Social", group: "Channels", icon: <Share2 className="h-4 w-4" /> },
    { id: "linkedin", label: "LinkedIn", group: "Channels", icon: <Briefcase className="h-4 w-4" /> },
    { id: "x", label: "X (Twitter)", group: "Channels", icon: <MessageSquare className="h-4 w-4" /> },
    { id: "youtube", label: "YouTube", group: "Channels", icon: <Video className="h-4 w-4" /> },
    { id: "pinterest", label: "Pinterest", group: "Channels", icon: <Pin className="h-4 w-4" /> },
    { id: "whatsapp", label: "WhatsApp", group: "Channels", icon: <MessageSquare className="h-4 w-4" /> },
    { id: "analytics", label: "Analytics & BI", group: "Analytics & Growth", icon: <BarChart3 className="h-4 w-4" /> },
    { id: "marketing_score", label: "Marketing Score", group: "Analytics & Growth", icon: <TrendingUp className="h-4 w-4" /> },
    { id: "seo", label: "SEO & SMO", group: "Analytics & Growth", icon: <Search className="h-4 w-4" /> },
    { id: "google_ads", label: "Google Ads", group: "Analytics & Growth", icon: <TrendingUp className="h-4 w-4" /> },
    { id: "google_analytics", label: "Google Analytics (GA4)", group: "Analytics & Growth", icon: <LineChart className="h-4 w-4" /> },
    { id: "billing", label: "Subscription & Billing", group: "Account", icon: <CreditCard className="h-4 w-4" /> },
    { id: "support", label: "Support", group: "Account", icon: <LifeBuoy className="h-4 w-4" /> },
  ];

  return (
    <AppShell
      productEyebrow="Customer Portal"
      productTitle={activeOrg?.organization_name ?? "Workspace"}
      navAriaLabel="Customer Portal Navigation"
      navTestIdPrefix="customer-nav"
      items={tabs}
      groupIcons={groupIcons}
      activeId={activeTab}
      onNavigate={navigateTab}
      onEntitySearch={async (q) => {
        const res = await apiRequest<{ results: AppShellEntitySearchResult[] }>(
          `/api/v1/platform/search?q=${encodeURIComponent(q)}`,
          { accessToken, organizationId: activeOrgId },
        );
        return res.data.results ?? [];
      }}
      banner={<EnvironmentBanner />}
      leading={
        <>
          <BrandLogo size="standard" />
          {organizations.length > 1 && (
            <select
              aria-label="Active Organization"
              data-testid="customer-org-switcher"
              value={activeOrgId ?? ""}
              onChange={(e) => void handleOrgChange(e.target.value)}
              className="max-w-[220px] min-h-10 min-w-0 flex-1 rounded-[6px] border border-[#100D08]/25 bg-[#FBEEDB] px-3 text-sm font-bold text-[#100D08] dark:border-white/25 dark:bg-[#26201A] dark:text-white"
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
        <UserMenu
          email={user.email}
          displayName={user.full_name}
          organizationLabel={activeOrg?.organization_name}
          roleLabel={activeOrg?.role ?? "Workspace Member"}
          statusLabel={user.is_verified ? "Verified" : undefined}
          statusTone="success"
          statusTestId="email-verified-badge"
          triggerTestId="customer-user-menu-trigger"
          emailTestId="customer-user-email"
          logoutTestId="customer-logout-btn"
          signingOut={isSigningOut}
          onSignOut={() => void handleLogout()}
          quickLinks={[
            {
              id: "setup",
              label: "Setup & Settings",
              icon: <Settings className="h-3.5 w-3.5" />,
              onSelect: () => navigateTab("setup"),
            },
            {
              id: "billing",
              label: "Subscription & Billing",
              icon: <CreditCard className="h-3.5 w-3.5" />,
              onSelect: () => navigateTab("billing"),
            },
            {
              id: "support",
              label: "Reports & Support",
              icon: <LifeBuoy className="h-3.5 w-3.5" />,
              onSelect: () => navigateTab("support"),
            },
          ]}
        />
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
        {activeTab === "marketing_score" && <MarketingScorePanel onNavigate={navigateTab} />}
        {activeTab === "seo" && <SeoWorkspacePanel />}
        {activeTab === "ai_studio" && <AiCreativeStudioPanel />}
        {activeTab === "ai_assistant" && <AiAssistantStudioPanel />}
        {activeTab === "campaigns" && <CampaignsWorkspacePanel />}
        {activeTab === "crm" && <CrmWorkspacePanel onOpenSetup={() => navigateTab("setup")} />}
        {activeTab === "business_ops" && <BusinessOpsSuitePanel />}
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
