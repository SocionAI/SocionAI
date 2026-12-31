"use client";

import {
  AccountAccessStatusBanner,
  AppShell,
  BrandLogo,
  EnvironmentBanner,
  FormErrorBanner,
  PageLoader,
  PortalFooter,
  PulseCard,
  UserMenu,
  logoutCookieSession,
} from "@socion/ui";
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Bot,
  Briefcase,
  Building2,
  Cpu,
  CreditCard,
  FolderTree,
  Gauge,
  Globe,
  HeartPulse,
  LayoutDashboard,
  LifeBuoy,
  Palette,
  Plug,
  Rocket,
  ServerCog,
  ShieldCheck,
} from "lucide-react";
import { useQueryClient } from "@tanstack/react-query";
import dynamic from "next/dynamic";
import React, { useEffect, useState } from "react";
import { AdminAuthGate } from "@/components/AdminAuthGate";
import { AdminPublicLanding } from "@/components/AdminPublicLanding";
import { useAdminSessionStore } from "@/store/session";

const TabLoader = (): React.ReactElement => (
  <PageLoader title="Loading module..." subtitle="Preparing governance workspace" />
);

const AdminApprovalsRbacPanel = dynamic(
  () => import("@/components/AdminApprovalsRbacPanel").then((m) => m.AdminApprovalsRbacPanel),
  { loading: TabLoader },
);
const AdminAutomationMonitorPanel = dynamic(
  () => import("@/components/AdminAutomationMonitorPanel").then((m) => m.AdminAutomationMonitorPanel),
  { loading: TabLoader },
);
const AdminBillingPanel = dynamic(
  () => import("@/components/AdminBillingPanel").then((m) => m.AdminBillingPanel),
  { loading: TabLoader },
);
const AdminBiPanel = dynamic(
  () => import("@/components/AdminBiPanel").then((m) => m.AdminBiPanel),
  { loading: TabLoader },
);
const AdminCrmPanel = dynamic(
  () => import("@/components/AdminCrmPanel").then((m) => m.AdminCrmPanel),
  { loading: TabLoader },
);
const AdminIncidentsAlertsPanel = dynamic(
  () => import("@/components/AdminIncidentsAlertsPanel").then((m) => m.AdminIncidentsAlertsPanel),
  { loading: TabLoader },
);
const AdminJobsIntegrationsPanel = dynamic(
  () => import("@/components/AdminJobsIntegrationsPanel").then((m) => m.AdminJobsIntegrationsPanel),
  { loading: TabLoader },
);
const AdminMonitoringLogsPanel = dynamic(
  () => import("@/components/AdminMonitoringLogsPanel").then((m) => m.AdminMonitoringLogsPanel),
  { loading: TabLoader },
);
const AdminOpsTelemetryPanel = dynamic(
  () => import("@/components/AdminOpsTelemetryPanel").then((m) => m.AdminOpsTelemetryPanel),
  { loading: TabLoader },
);
const AdminOrganizationsPanel = dynamic(
  () => import("@/components/AdminOrganizationsPanel").then((m) => m.AdminOrganizationsPanel),
  { loading: TabLoader },
);
const AdminOverviewPanel = dynamic(
  () => import("@/components/AdminOverviewPanel").then((m) => m.AdminOverviewPanel),
  { loading: TabLoader },
);
const AdminReleaseGovernancePanel = dynamic(
  () => import("@/components/AdminReleaseGovernancePanel").then((m) => m.AdminReleaseGovernancePanel),
  { loading: TabLoader },
);
const AdminSecurityAuditPanel = dynamic(
  () => import("@/components/AdminSecurityAuditPanel").then((m) => m.AdminSecurityAuditPanel),
  { loading: TabLoader },
);
const AdminServiceSetupPanel = dynamic(
  () => import("@/components/AdminServiceSetupPanel").then((m) => m.AdminServiceSetupPanel),
  { loading: TabLoader },
);
const AdminSeoSettingsPanel = dynamic(
  () => import("@/components/AdminSeoSettingsPanel").then((m) => m.AdminSeoSettingsPanel),
  { loading: TabLoader },
);
const AdminSupportDrConfigPanel = dynamic(
  () => import("@/components/AdminSupportDrConfigPanel").then((m) => m.AdminSupportDrConfigPanel),
  { loading: TabLoader },
);
const AdminTaxonomyBusinessPanel = dynamic(
  () => import("@/components/AdminTaxonomyBusinessPanel").then((m) => m.AdminTaxonomyBusinessPanel),
  { loading: TabLoader },
);
const AdminCreativeStudioPanel = dynamic(
  () => import("@/components/AdminCreativeStudioPanel").then((m) => m.AdminCreativeStudioPanel),
  { loading: TabLoader },
);
const AiGovernancePanel = dynamic(
  () => import("@/components/AiGovernancePanel").then((m) => m.AiGovernancePanel),
  { loading: TabLoader },
);
const HealthAndJobsPanel = dynamic(
  () => import("@/components/HealthAndJobsPanel").then((m) => m.HealthAndJobsPanel),
  { loading: TabLoader },
);
const AdminBrandStudioPanel = dynamic(
  () => import("@/components/AdminBrandStudioPanel").then((m) => m.AdminBrandStudioPanel),
  { loading: TabLoader },
);
const AdminCmsPanel = dynamic(
  () => import("@/components/AdminCmsPanel").then((m) => m.AdminCmsPanel),
  { loading: TabLoader },
);
const AdminServiceRegistrySection = dynamic(
  () => import("@/components/AdminServiceRegistrySection").then((m) => m.AdminServiceRegistrySection),
  { loading: TabLoader },
);
const AdminEcosystemGovernancePanel = dynamic(
  () => import("@/components/AdminEcosystemGovernancePanel").then((m) => m.AdminEcosystemGovernancePanel),
  { loading: TabLoader },
);

export type AdminTab =
  | "overview"
  | "brand_studio"
  | "cms_pages"
  | "service_registry"
  | "health"
  | "monitoring_logs"
  | "incidents_alerts"
  | "jobs_integrations"
  | "security_audit"
  | "approvals_rbac"
  | "ecosystem_governance"
  | "support_dr"
  | "releases"
  | "ops"
  | "automations"
  | "crm_governance"
  | "bi"
  | "seo_settings"
  | "organizations"
  | "billing"
  | "taxonomy"
  | "ai_governance"
  | "service_setup"
  | "creative_governance";

export function AdminPortalShell({
  initialTab = "overview",
}: {
  initialTab?: AdminTab;
}): React.ReactElement {
  const { user, hydrated, hydrateFromStorage, clearSession } =
    useAdminSessionStore();
  const queryClient = useQueryClient();
  const [activeTab, setActiveTab] = useState<AdminTab>(initialTab);
  const [authMode, setAuthMode] = useState<"login" | null>(null);
  const [logoutError, setLogoutError] = useState<string | null>(null);
  const [loggingOut, setLoggingOut] = useState(false);

  useEffect(() => {
    hydrateFromStorage();
  }, [hydrateFromStorage]);

  useEffect(() => {
    const syncFromUrl = (): void => {
      const params = new URL(window.location.href).searchParams;
      const tabParam = params.get("tab");
      if (tabParam) {
        setActiveTab(tabParam as AdminTab);
      }
      const modeParam = params.get("mode");
      if (modeParam === "login") {
        setAuthMode("login");
      }
    };
    syncFromUrl();
    window.addEventListener("popstate", syncFromUrl);
    return () => window.removeEventListener("popstate", syncFromUrl);
  }, []);

  const handleLogout = async (): Promise<void> => {
    if (loggingOut) return;
    setLoggingOut(true);
    setLogoutError(null);
    try {
      await logoutCookieSession();
      queryClient.clear();
      clearSession();
    } catch {
      setLogoutError("We couldn't confirm sign-out. Select Sign Out to try again.");
    } finally {
      setLoggingOut(false);
    }
  };

  if (!hydrated) {
    return (
      <PageLoader
        fullscreen
        title="Loading Platform Console..."
        subtitle="Restoring your session"
      />
    );
  }

  if (
    user &&
    (!user.is_platform_admin ||
      ["APPROVAL_PENDING", "NO_ROLE", "SUSPENDED", "REJECTED", "DEACTIVATED"].includes(
        (user.account_status ?? "").toUpperCase(),
      ))
  ) {
    return (
      <div className="flex min-h-screen flex-col bg-[#F8FAFC] text-[#0F172A] dark:bg-[#090D16] dark:text-[#F8FAFC]">
        <div className="mx-auto w-full max-w-2xl flex-1 space-y-6 p-6">
          <div className="flex items-center justify-between">
            <BrandLogo size="standard" />
            <button
              type="button"
              data-testid="admin-readonly-logout-btn"
              onClick={() => void handleLogout()}
              className="rounded-lg border border-[#CBD5E1] px-3 py-1.5 text-xs font-semibold hover:bg-white dark:border-[#334155] dark:hover:bg-[#1E293B]"
            >
              Sign Out
            </button>
          </div>
          <AccountAccessStatusBanner
            accountStatus={user.account_status ?? (user.is_platform_admin ? "ACTIVE" : "NO_ROLE")}
            emailVerified={Boolean(user.is_verified)}
            mobileVerified={Boolean((user as { phone_verified_at?: string | null }).phone_verified_at)}
          />
          <PulseCard
            title="Restricted Administrative Access (Read-Only)"
            eyebrow="Zero privileged control plane exposure without approved platform role"
          >
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Signed in as <strong>{user.email}</strong>. This account does not currently hold an
              active Platform Administrator role assignment. All tenant lists, billing settings,
              vault credentials, and operations remain inaccessible.
            </p>
          </PulseCard>
        </div>
        <PortalFooter portalScope="admin" />
      </div>
    );
  }

  if (!user?.is_platform_admin) {
    const nextDestination =
      typeof window !== "undefined"
        ? new URLSearchParams(window.location.search).get("next")
        : null;
    const authRequired =
      typeof window !== "undefined" &&
      new URLSearchParams(window.location.search).get("auth") === "required";
    return (
      <>
        <AdminPublicLanding
          banner={<EnvironmentBanner />}
          onOpenAuth={(mode) => setAuthMode(mode)}
        />
        <AdminAuthGate
          open={Boolean(authMode || authRequired)}
          initialMode={authMode ?? "login"}
          nextUrl={nextDestination}
          onBackToHome={() => setAuthMode(null)}
        />
      </>
    );
  }

  const groupIcons: Record<string, React.ReactNode> = {
    Overview: <LayoutDashboard className="h-3.5 w-3.5" />,
    Operations: <Activity className="h-3.5 w-3.5" />,
    Governance: <ShieldCheck className="h-3.5 w-3.5" />,
    "AI & Creative": <Cpu className="h-3.5 w-3.5" />,
    "Tenants & Billing": <Building2 className="h-3.5 w-3.5" />,
  };

  const tabs: Array<{ id: AdminTab; label: string; shortLabel?: string; group: string; icon: React.ReactNode }> = [
    { id: "overview", label: "Platform Overview", shortLabel: "Overview", group: "Overview", icon: <LayoutDashboard className="h-4 w-4" /> },
    { id: "brand_studio", label: "Brand, Theme & Navigation", shortLabel: "Brand Studio", group: "Governance", icon: <Palette className="h-4 w-4" /> },
    { id: "cms_pages", label: "Dynamic Pages & CMS", shortLabel: "CMS", group: "Governance", icon: <Globe className="h-4 w-4" /> },
    { id: "bi", label: "Platform BI & Reporting", shortLabel: "BI", group: "Overview", icon: <BarChart3 className="h-4 w-4" /> },
    { id: "health", label: "Health & Celery Jobs", shortLabel: "Health", group: "Operations", icon: <HeartPulse className="h-4 w-4" /> },
    { id: "monitoring_logs", label: "Services, APM & Logs", shortLabel: "APM", group: "Operations", icon: <Activity className="h-4 w-4" /> },
    { id: "incidents_alerts", label: "Incidents & Status", group: "Operations", icon: <AlertTriangle className="h-4 w-4" /> },
    { id: "jobs_integrations", label: "Jobs, Integrations & Usage", group: "Operations", icon: <ServerCog className="h-4 w-4" /> },
    { id: "automations", label: "Automation Monitoring", group: "Operations", icon: <Bot className="h-4 w-4" /> },
    { id: "ops", label: "Monitoring, Tests & Users", group: "Operations", icon: <Gauge className="h-4 w-4" /> },
    { id: "security_audit", label: "Security & Audit", group: "Governance", icon: <ShieldCheck className="h-4 w-4" /> },
    { id: "approvals_rbac", label: "Approvals, RBAC & Billing Policy", shortLabel: "Approvals", group: "Governance", icon: <ShieldCheck className="h-4 w-4" /> },
    { id: "ecosystem_governance", label: "White-Label, APIs & Compliance", shortLabel: "Compliance", group: "Governance", icon: <ShieldCheck className="h-4 w-4" /> },
    { id: "releases", label: "Releases, Approvals & Deploy", group: "Governance", icon: <Rocket className="h-4 w-4" /> },
    { id: "support_dr", label: "Support, SLA, DR & Config", group: "Governance", icon: <LifeBuoy className="h-4 w-4" /> },
    { id: "crm_governance", label: "CRM Governance", group: "Governance", icon: <Briefcase className="h-4 w-4" /> },
    { id: "seo_settings", label: "SEO & Crawler Governance", group: "Governance", icon: <Globe className="h-4 w-4" /> },
    { id: "ai_governance", label: "AI Providers & Models", group: "AI & Creative", icon: <Cpu className="h-4 w-4" /> },
    { id: "creative_governance", label: "Creative Studio & Templates", group: "AI & Creative", icon: <Palette className="h-4 w-4" /> },
    { id: "service_setup", label: "Setup & Service Connections", group: "AI & Creative", icon: <Plug className="h-4 w-4" /> },
    { id: "service_registry", label: "Pluggable Service Registry", shortLabel: "Services", group: "AI & Creative", icon: <Plug className="h-4 w-4" /> },
    { id: "organizations", label: "Organizations", group: "Tenants & Billing", icon: <Building2 className="h-4 w-4" /> },
    { id: "billing", label: "Plans & Coupons", group: "Tenants & Billing", icon: <CreditCard className="h-4 w-4" /> },
    { id: "taxonomy", label: "Taxonomy & Businesses", group: "Tenants & Billing", icon: <FolderTree className="h-4 w-4" /> },
  ];

  const navigateTab = (id: string): void => {
    const url = new URL(window.location.href);
    if (id === "overview") url.searchParams.delete("tab");
    else url.searchParams.set("tab", id);
    if (url.toString() !== window.location.href) {
      window.history.pushState(null, "", url);
    }
    setActiveTab(id as AdminTab);
  };

  return (
    <AppShell
      productEyebrow="Platform Administration"
      productTitle={`Control Center (${user.platform_role || "SUPER_ADMIN"})`}
      navAriaLabel="Admin Console Navigation"
      navTestIdPrefix="admin-nav"
      items={tabs}
      groupIcons={groupIcons}
      activeId={activeTab}
      onNavigate={navigateTab}
      banner={<EnvironmentBanner />}
      footer={<PortalFooter portalScope="admin" />}
      leading={
        <a
          href="/"
          aria-label="SocionAI Admin home"
          onClick={(e) => {
            e.preventDefault();
            navigateTab("overview");
          }}
          className="inline-flex min-w-0 max-w-full items-center overflow-hidden rounded-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0F766E]"
        >
          <BrandLogo size="standard" />
        </a>
      }
      trailing={
        <UserMenu
          email={user.email}
          displayName={user.full_name}
          organizationLabel="Platform Control Center"
          roleLabel={user.platform_role || "SUPER_ADMIN"}
          statusLabel="ACTIVE"
          statusTone="brand"
          triggerTestId="admin-user-menu-trigger"
          emailTestId="admin-user-email"
          logoutTestId="admin-logout-btn"
          signingOut={loggingOut}
          onSignOut={() => void handleLogout()}
          quickLinks={[
            {
              id: "setup",
              label: "Setup & Service Connections",
              icon: <Plug className="h-3.5 w-3.5" />,
              onSelect: () => navigateTab("service_setup"),
            },
            {
              id: "security",
              label: "Security & Audit",
              icon: <ShieldCheck className="h-3.5 w-3.5" />,
              onSelect: () => navigateTab("security_audit"),
            },
            {
              id: "support",
              label: "Support, SLA, DR & Config",
              icon: <LifeBuoy className="h-3.5 w-3.5" />,
              onSelect: () => navigateTab("support_dr"),
            },
          ]}
        />
      }
    >
        <FormErrorBanner message={logoutError} />
        {activeTab === "overview" && <AdminOverviewPanel onNavigate={navigateTab} />}
        {activeTab === "brand_studio" && <AdminBrandStudioPanel />}
        {activeTab === "cms_pages" && <AdminCmsPanel />}
        {activeTab === "health" && <HealthAndJobsPanel />}
        {activeTab === "monitoring_logs" && <AdminMonitoringLogsPanel />}
        {activeTab === "incidents_alerts" && <AdminIncidentsAlertsPanel />}
        {activeTab === "jobs_integrations" && <AdminJobsIntegrationsPanel />}
        {activeTab === "security_audit" && <AdminSecurityAuditPanel />}
        {activeTab === "approvals_rbac" && <AdminApprovalsRbacPanel />}
        {activeTab === "ecosystem_governance" && <AdminEcosystemGovernancePanel />}
        {activeTab === "support_dr" && <AdminSupportDrConfigPanel />}
        {activeTab === "releases" && <AdminReleaseGovernancePanel />}
        {activeTab === "ops" && <AdminOpsTelemetryPanel />}
        {activeTab === "automations" && <AdminAutomationMonitorPanel />}
        {activeTab === "crm_governance" && <AdminCrmPanel />}
        {activeTab === "bi" && <AdminBiPanel />}
        {activeTab === "seo_settings" && <AdminSeoSettingsPanel />}
        {activeTab === "organizations" && <AdminOrganizationsPanel />}
        {activeTab === "billing" && <AdminBillingPanel />}
        {activeTab === "taxonomy" && <AdminTaxonomyBusinessPanel />}
        {activeTab === "ai_governance" && <AiGovernancePanel />}
        {activeTab === "service_setup" && (
          <AdminServiceSetupPanel onNavigateAiGovernance={() => navigateTab("ai_governance")} />
        )}
        {activeTab === "service_registry" && <AdminServiceRegistrySection />}
        {activeTab === "creative_governance" && <AdminCreativeStudioPanel />}
    </AppShell>
  );
}
