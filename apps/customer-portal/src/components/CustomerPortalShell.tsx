"use client";

import { AccountAccessStatusBanner, AppShell, BrandLogo, ConfirmDialog, EnvironmentBanner, ErrorState, FormErrorBanner, PageLoader, PortalFooter, SoftphoneDrawer, UserMenu, apiRequest, logoutCookieSession, resolveApiBaseUrl, useRealtimeStream, type AppShellEntitySearchResult } from "@socion/ui";
import {
  BarChart3,
  Bot,
  Briefcase,
  Building2,
  CalendarDays,
  CheckCircle2,
  CreditCard,
  Headphones,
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
import Link from "next/link";
import React, { useCallback, useEffect, useRef, useState } from "react";
import { CustomerAuthGate } from "@/components/CustomerAuthGate";
import { EmailVerificationBanner } from "@/components/EmailVerificationBanner";
import { PublicMarketingLanding } from "@/components/PublicMarketingLanding";
import { SiteFooter } from "@/components/SiteFooter";
import { SiteHeader } from "@/components/SiteHeader";
import { customerFooterGroups } from "@/lib/site-footer";
import { useCustomerSessionStore } from "@/store/session";
import { readCustomerDestination, readCustomerLocation, readCustomerTab, replaceCustomerPage, type CustomerTab } from "@/utils/session-destination";

export type { CustomerTab } from "@/utils/session-destination";

const CustomerTabLoader = (): React.ReactElement => (
  <PageLoader title="Loading workspace..." subtitle="Preparing your growth studio" />
);

const TelephonyOpsPanel = dynamic(
  () => import("@/components/TelephonyOpsPanel").then((m) => m.TelephonyOpsPanel),
  { loading: CustomerTabLoader },
);
const TenantWhiteLabelPanel = dynamic(
  () => import("@/components/TenantWhiteLabelPanel").then((m) => m.TenantWhiteLabelPanel),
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

const CHANNEL_WORKSPACE_TABS: ReadonlySet<CustomerTab> = new Set([
  "gbp",
  "meta",
  "linkedin",
  "x",
  "youtube",
  "pinterest",
  "whatsapp",
  "google_ads",
  "google_analytics",
]);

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
    restoreFailed,
    hydrateFromStorage,
    setActiveOrgId,
    clearSession,
  } = useCustomerSessionStore();
  const queryClient = useQueryClient();
  const [location, setLocation] = useState<ReturnType<typeof readCustomerLocation> | null>(null);
  const activeTab = location?.activeTab ?? initialTab;
  const [authMode, setAuthMode] = useState<"login" | "register" | null>(null);
  const resumedHref = useRef<string | null>(null);
  const [automationDirty, setAutomationDirty] = useState(false);
  const [automationLeave, setAutomationLeave] = useState<{ tab?: CustomerTab; organizationId?: string } | null>(null);
  const [logoutError, setLogoutError] = useState<string | null>(null);
  const [isSigningOut, setIsSigningOut] = useState(false);
  const signingOut = useRef(false);

  useEffect(() => {
    void hydrateFromStorage();
  }, [hydrateFromStorage]);

  const syncLocation = useCallback(() => {
    setLocation(readCustomerLocation(window.location, initialTab));
  }, [initialTab]);
  useEffect(() => {
    const requestedMode = new URLSearchParams(window.location.search).get("mode");
    if (requestedMode === "register" || requestedMode === "login") {
      setAuthMode(requestedMode);
    }
  }, []);
  useEffect(() => {
    const handlePopState = (): void => {
      const requestedMode = new URLSearchParams(window.location.search).get("mode");
      setAuthMode(requestedMode === "register" || requestedMode === "login" ? requestedMode : null);
      syncLocation();
    };
    syncLocation();
    window.addEventListener("popstate", handlePopState);
    return () => window.removeEventListener("popstate", handlePopState);
  }, [syncLocation]);

  useEffect(() => {
    if (!hydrated || !user) return;
    setAuthMode(null);
    const href = location?.resumeHref;
    if (!href) {
      resumedHref.current = null;
      return;
    }
    if (readCustomerLocation(window.location, initialTab).resumeHref !== href) return;
    if (href.startsWith("/?") || href === "/") {
      window.history.replaceState(null, "", href);
      syncLocation();
    } else if (resumedHref.current !== href) {
      resumedHref.current = href;
      replaceCustomerPage(href);
    }
  }, [hydrated, initialTab, location, syncLocation, user]);

  const returnHome = (): void => {
    setAuthMode(null);
    if (window.location.pathname !== "/") {
      replaceCustomerPage("/");
    } else {
      window.history.replaceState(null, "", "/");
      syncLocation();
    }
  };

  const activeOrg = organizations.find((o) => o.organization_id === activeOrgId);

  const realtimeUrl =
    user && activeOrgId
      ? `${resolveApiBaseUrl()}/api/v1/realtime/events`
      : null;

  useRealtimeStream({
    url: realtimeUrl,
    enabled: Boolean(user && activeOrgId),
    onEvent: (event) => {
      if (event.type === "connected" || event.type === "heartbeat") return;
      void queryClient.invalidateQueries();
    },
  });

  const handleOrgChange = async (orgId: string): Promise<void> => {
    if (activeTab === "automations" && automationDirty) {
      setAutomationLeave({ organizationId: orgId });
      return;
    }
    setActiveOrgId(orgId);
    await queryClient.invalidateQueries();
  };

  const handleLogout = async (): Promise<void> => {
    if (signingOut.current) return;
    signingOut.current = true;
    setLogoutError(null);
    setIsSigningOut(true);
    try {
      await queryClient.cancelQueries();
      await logoutCookieSession();
      queryClient.clear();
      clearSession();
      returnHome();
    } catch {
      setLogoutError("We couldn't confirm sign-out. Select Sign Out to try again.");
    } finally {
      signingOut.current = false;
      setIsSigningOut(false);
    }
  };

  const updateTab = (tab: CustomerTab): void => {
    const url = new URL(window.location.href);
    if (tab === initialTab) url.searchParams.delete("tab");
    else url.searchParams.set("tab", tab);
    if (tab !== "automations") {
      for (const key of ["workflow", "run"]) url.searchParams.delete(key);
    }
    if (tab !== "billing") {
      for (const key of ["plan", "cycle", "checkout"]) url.searchParams.delete(key);
    }
    window.history.replaceState(null, "", url);
    syncLocation();
  };

  const navigateTab = (tabId: string): void => {
    const tab = readCustomerTab(tabId);
    if (!tab || !availableTabs.has(tab)) return;
    if (activeTab === "automations" && automationDirty && tab !== "automations") {
      setAutomationLeave({ tab });
      return;
    }
    updateTab(tab);
  };

  if (!hydrated || !location || (user && location.resumeHref)) {
    return (
      <PageLoader
        fullscreen
        title="Loading Workspace..."
        subtitle="Restoring your session"
      />
    );
  }

  if (!user) {
    const restoreError = restoreFailed ? (
      <ErrorState
        title="Couldn't restore your session"
        message="The session service may be temporarily unavailable. Try again to reconnect."
        onRetry={() => void hydrateFromStorage()}
      />
    ) : null;
    if ((authMode || location.needsSignIn) && restoreError) {
      return (
        <div className="flex min-h-screen w-full flex-col bg-[#F8FAFC] text-[#0F172A] dark:bg-[#090D16] dark:text-[#F8FAFC]">
          <SiteHeader />
          <main className="flex w-full flex-1 items-center justify-center px-4 py-12 sm:px-6 lg:px-10">
            <div className="w-full max-w-xl">
              <h1 className="sr-only">Session temporarily unavailable</h1>
              {restoreError}
            </div>
          </main>
          <SiteFooter
            groups={customerFooterGroups()}
            brandTitle="SocionAI"
            description="SocionAI — Enterprise Business Growth & Marketing Automation Platform"
          />
        </div>
      );
    }
    const nextDestination =
      typeof window !== "undefined"
        ? new URLSearchParams(window.location.search).get("next")
        : null;
    return (
      <>
        <PublicMarketingLanding
          banner={<><EnvironmentBanner />{restoreError}</>}
          onOpenAuth={(options) => {
            const tab = readCustomerTab(options?.postLoginTab ?? null) ?? (options?.planCode ? "billing" : null);
            if (tab) {
              const params = new URLSearchParams({ tab });
              if (options?.planCode) {
                params.set("plan", options.planCode);
                params.set("cycle", options.billingCycle ?? "MONTHLY");
              }
              const destination = readCustomerDestination(`/?${params}`);
              if (destination) window.history.replaceState(null, "", destination.href);
              syncLocation();
            }
            setAuthMode(options?.mode ?? "login");
          }}
        />
        <CustomerAuthGate
          open={Boolean(authMode || location.needsSignIn)}
          initialMode={authMode ?? "login"}
          nextUrl={nextDestination}
          onBackToHome={returnHome}
        />
      </>
    );
  }

  const restrictedStatus = (user.account_status ?? "").toUpperCase();
  const isRestrictedAccount =
    ["APPROVAL_PENDING", "NO_ROLE", "SUSPENDED", "REJECTED", "DEACTIVATED"].includes(
      restrictedStatus,
    ) || organizations.length === 0;

  if (isRestrictedAccount) {
    return (
      <div className="flex min-h-screen flex-col bg-[#F8FAFC] text-[#0F172A] dark:bg-[#090D16] dark:text-[#F8FAFC]">
        <header className="border-b border-[#CBD5E1] bg-white px-4 py-4 dark:border-[#334155] dark:bg-[#111827]">
          <div className="mx-auto flex max-w-4xl items-center justify-between gap-4">
            <Link href="/" className="inline-flex items-center gap-2">
              <BrandLogo size="standard" />
            </Link>
            <button
              type="button"
              data-testid="customer-readonly-logout-btn"
              onClick={() => void handleLogout()}
              className="rounded-lg border border-[#CBD5E1] px-3 py-1.5 text-xs font-semibold hover:bg-[#F1F5F9] dark:border-[#334155] dark:hover:bg-[#1E293B]"
            >
              Sign Out
            </button>
          </div>
        </header>
        <main className="mx-auto w-full max-w-4xl flex-1 space-y-6 px-4 py-8">
          <FormErrorBanner message={logoutError} />
          <AccountAccessStatusBanner
            accountStatus={user.account_status ?? (organizations.length === 0 ? "NO_ROLE" : "APPROVAL_PENDING")}
            emailVerified={user.is_verified}
            mobileVerified={Boolean((user as { phone_verified_at?: string | null }).phone_verified_at)}
          />
          <EmailVerificationBanner />
          <section className="rounded-xl border border-[#CBD5E1] bg-white p-6 text-sm dark:border-[#334155] dark:bg-[#111827]">
            <h1 className="text-lg font-bold">Permitted Read-Only Account Status</h1>
            <p className="mt-2 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Signed in as <strong>{user.email}</strong>. Your account currently does not have an
              active approved workspace role assigned. Campaign publishing, CRM records, billing
              changes, integrations, and AI Studio remain locked until an administrator assigns your role.
            </p>
          </section>
        </main>
        <PortalFooter portalScope="customer" />
      </div>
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

  const role = activeOrg?.role ?? "VIEWER";
  const isAdminOrOwner = role === "OWNER" || role === "ADMIN";
  const isViewer = role === "VIEWER";
  const isCollaborator = role === "COLLABORATOR";

  const tabs: Array<{ id: CustomerTab; label: string; shortLabel?: string; group: string; icon: React.ReactNode }> = [
    { id: "dashboard", label: "Dashboard", shortLabel: "Home", group: "Overview", icon: <LayoutDashboard className="h-4 w-4" /> },
    { id: "integrations", label: "Connected Accounts", shortLabel: "Accts", group: "Overview", icon: <Link2 className="h-4 w-4" /> },
    ...(isAdminOrOwner
      ? [{ id: "setup" as CustomerTab, label: "Setup & Settings", shortLabel: "Setup", group: "Account", icon: <Settings className="h-4 w-4" /> }]
      : []),
    { id: "businesses", label: "Businesses & Brand", group: "Workspace", icon: <Building2 className="h-4 w-4" /> },
    ...(!isViewer
      ? [{ id: "workspace" as CustomerTab, label: "Workspace & Team", group: "Workspace", icon: <Users className="h-4 w-4" /> }]
      : []),
    { id: "ai_studio", label: "AI Creative Studio", group: "Studio & Operations", icon: <Palette className="h-4 w-4" /> },
    { id: "ai_assistant", label: "AI Assistant & RAG", group: "Studio & Operations", icon: <Bot className="h-4 w-4" /> },
    { id: "campaigns", label: "Campaigns", group: "Studio & Operations", icon: <Megaphone className="h-4 w-4" /> },
    { id: "crm", label: "CRM & Leads", group: "Studio & Operations", icon: <Users className="h-4 w-4" /> },
    { id: "business_ops", label: "Bookings, Orders & Calls", group: "Studio & Operations", icon: <Briefcase className="h-4 w-4" /> },
    { id: "telephony", label: "Cloud Telephony & Live Ops", group: "Studio & Operations", icon: <Headphones className="h-4 w-4" /> },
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
    ...(!isCollaborator
      ? [{ id: "billing" as CustomerTab, label: "Subscription & Billing", group: "Account", icon: <CreditCard className="h-4 w-4" /> }]
      : []),
    ...(isAdminOrOwner
      ? [{ id: "white_label" as CustomerTab, label: "White-Label & Domain", group: "Account", icon: <Palette className="h-4 w-4" /> }]
      : []),
    ...(!isViewer
      ? [{ id: "support" as CustomerTab, label: "Support", group: "Account", icon: <LifeBuoy className="h-4 w-4" /> }]
      : []),
  ];

  const availableTabs = new Set<string>(tabs.map(({ id }) => id));
  const activeTabAllowed = availableTabs.has(activeTab);

  return (
    <AppShell
      productEyebrow="Workspace"
      productTitle={activeOrg?.organization_name ?? "Workspace"}
      navAriaLabel="Workspace Navigation"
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
      footer={<PortalFooter portalScope="customer" />}
      leading={
        <>
          <Link
            href="/"
            aria-label="Workspace home"
            className="inline-flex min-w-0 max-w-full items-center overflow-hidden rounded-sm focus-visible:outline-2 focus-visible:outline-[#0F766E]"
          >
            <BrandLogo size="standard" />
          </Link>
          {organizations.length > 1 && (
            <select
              aria-label="Active Organization"
              data-testid="customer-org-switcher"
              value={activeOrgId ?? ""}
              onChange={(e) => void handleOrgChange(e.target.value)}
              className="max-w-[220px] min-h-10 min-w-0 flex-1 rounded-[6px] border border-[var(--brand-ink)]/25 bg-[#F0FDFA] px-3 text-sm font-bold text-[var(--brand-ink)] dark:border-white/25 dark:bg-[#1E293B] dark:text-white"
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
          ].filter(({ id }) => availableTabs.has(id))}
        />
      }
    >
      <FormErrorBanner message={logoutError} />
      <AccountAccessStatusBanner
        accountStatus={user.account_status}
        emailVerified={user.is_verified}
        mobileVerified={Boolean((user as { phone_verified_at?: string | null }).phone_verified_at)}
      />
      <EmailVerificationBanner />
      {!activeTabAllowed ? (
        <ErrorState title="Workspace access unavailable" message="Your current workspace permissions do not include this page." />
      ) : (
        <>
        {isViewer && CHANNEL_WORKSPACE_TABS.has(activeTab) && (
          <div
            role="status"
            data-testid="channel-viewer-notice"
            className="mb-4 rounded-lg border border-slate-300 bg-slate-50 px-4 py-2.5 text-xs font-medium text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
          >
            Read-only Viewer access: you can review channel status and metrics, while connect, sync, and publishing actions require higher workspace permissions.
          </div>
        )}
        {activeTab === "dashboard" && <CustomerDashboardPanel onNavigate={navigateTab} />}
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
        {activeTab === "telephony" && <TelephonyOpsPanel />}
        {activeTab === "automations" && <AutomationWorkspacePanel key={`${activeOrgId}-${user.id}`} onDirtyChange={setAutomationDirty} />}
        {activeTab === "approvals" && <ApprovalsPanel />}
        {activeTab === "inbox" && <UnifiedInboxPanel />}
        {activeTab === "billing" && <BillingUsagePanel />}
        {activeTab === "white_label" && <TenantWhiteLabelPanel />}
        {activeTab === "support" && <CustomerReportsAndSupportPanel />}
        </>
      )}
        <ConfirmDialog open={automationLeave !== null} title="Discard unsaved workflow changes?" description="Your saved draft will remain available. Unsaved changes will be discarded when you leave this workspace." confirmLabel="Discard changes" destructive onCancel={() => setAutomationLeave(null)} onConfirm={() => {
          const destination = automationLeave;
          setAutomationLeave(null); setAutomationDirty(false);
          if (destination?.organizationId) {
            setActiveOrgId(destination.organizationId);
            void queryClient.invalidateQueries();
          } else if (destination?.tab) {
            updateTab(destination.tab);
          }
        }} />
        <SoftphoneDrawer
          accessToken={accessToken}
          onConvertCallToLead={() => navigateTab("crm")}
        />
    </AppShell>
  );
}
