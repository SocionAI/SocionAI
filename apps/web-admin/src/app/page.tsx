"use client";

import {
  AppShell,
  BrandLogo,
  EnvironmentBanner,
  FormErrorBanner,
  PageLoader,
  StatusBadge,
  ThemeToggle,
  logoutCookieSession,
} from "@damco/ui";
import { useQueryClient } from "@tanstack/react-query";
import React, { useEffect, useState } from "react";
import { AdminAuthGate } from "@/components/AdminAuthGate";
import { AdminAutomationMonitorPanel } from "@/components/AdminAutomationMonitorPanel";
import { AdminBillingPanel } from "@/components/AdminBillingPanel";
import { AdminBiPanel } from "@/components/AdminBiPanel";
import { AdminOpsTelemetryPanel } from "@/components/AdminOpsTelemetryPanel";
import { AdminOrganizationsPanel } from "@/components/AdminOrganizationsPanel";
import { AdminOverviewPanel } from "@/components/AdminOverviewPanel";
import { AdminReleaseGovernancePanel } from "@/components/AdminReleaseGovernancePanel";
import { AdminTaxonomyBusinessPanel } from "@/components/AdminTaxonomyBusinessPanel";
import { AiGovernancePanel } from "@/components/AiGovernancePanel";
import { HealthAndJobsPanel } from "@/components/HealthAndJobsPanel";
import { useAdminSessionStore } from "@/store/session";

type AdminTab =
  | "overview"
  | "health"
  | "releases"
  | "ops"
  | "automations"
  | "bi"
  | "organizations"
  | "billing"
  | "taxonomy"
  | "ai_governance";

export default function AdminDashboardPage(): React.ReactElement {
  const { user, hydrated, hydrateFromStorage, clearSession } =
    useAdminSessionStore();
  const queryClient = useQueryClient();
  const [activeTab, setActiveTab] = useState<AdminTab>("overview");
  const [logoutError, setLogoutError] = useState<string | null>(null);
  const [loggingOut, setLoggingOut] = useState(false);

  useEffect(() => {
    hydrateFromStorage();
  }, [hydrateFromStorage]);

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

  if (!user?.is_platform_admin) {
    return (
      <>
        <EnvironmentBanner />
        <AdminAuthGate />
      </>
    );
  }

  const tabs: Array<{ id: AdminTab; label: string }> = [
    { id: "overview", label: "Platform Overview" },
    { id: "health", label: "Health & Celery Jobs" },
    { id: "releases", label: "Releases, Approvals & Deploy" },
    { id: "ops", label: "Monitoring, Tests & Users" },
    { id: "automations", label: "Automation Monitoring" },
    { id: "bi", label: "Platform BI & Reporting" },
    { id: "ai_governance", label: "AI Providers & Models" },
    { id: "organizations", label: "Organizations" },
    { id: "billing", label: "Plans & Coupons" },
    { id: "taxonomy", label: "Taxonomy & Businesses" },
  ];

  const navigateTab = (id: string): void => {
    setActiveTab(id as AdminTab);
  };

  return (
    <AppShell
      productEyebrow="Platform Administration"
      productTitle={`Control Center (${user.platform_role || "SUPER_ADMIN"})`}
      navAriaLabel="Admin Console Navigation"
      navTestIdPrefix="admin-nav"
      items={tabs}
      activeId={activeTab}
      onNavigate={navigateTab}
      banner={<EnvironmentBanner />}
      leading={<BrandLogo size="standard" />}
      trailing={
        <>
          <div className="flex min-h-10 items-center gap-2 rounded-[6px] bg-[#FBEEDB] px-3 text-xs font-bold text-[#100D08] dark:bg-[#26201A] dark:text-white">
            <span data-testid="admin-user-email" className="hidden sm:inline">
              {user.email}
            </span>
            <StatusBadge status="ACTIVE" />
          </div>
          <ThemeToggle />
          <button
            type="button"
            data-testid="admin-logout-btn"
            disabled={loggingOut}
            aria-busy={loggingOut}
            onClick={() => void handleLogout()}
            className="min-h-10 rounded-[6px] bg-[#100D08] px-3.5 text-xs font-bold tracking-wider text-white uppercase hover:bg-[#E32200] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#E32200] dark:bg-white dark:text-[#100D08] dark:hover:bg-[#E32200] dark:hover:text-white"
          >
            {loggingOut ? "Signing out..." : "Sign Out"}
          </button>
        </>
      }
    >
        <FormErrorBanner message={logoutError} />
        {activeTab === "overview" && <AdminOverviewPanel onNavigate={navigateTab} />}
        {activeTab === "health" && <HealthAndJobsPanel />}
        {activeTab === "releases" && <AdminReleaseGovernancePanel />}
        {activeTab === "ops" && <AdminOpsTelemetryPanel />}
        {activeTab === "automations" && <AdminAutomationMonitorPanel />}
        {activeTab === "bi" && <AdminBiPanel />}
        {activeTab === "organizations" && <AdminOrganizationsPanel />}
        {activeTab === "billing" && <AdminBillingPanel />}
        {activeTab === "taxonomy" && <AdminTaxonomyBusinessPanel />}
        {activeTab === "ai_governance" && <AiGovernancePanel />}
    </AppShell>
  );
}
