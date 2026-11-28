"use client";

import { BrandLogo, EnvironmentBanner, StatusBadge, ThemeToggle, apiRequest } from "@damco/ui";
import React, { useEffect, useState } from "react";
import { AdminAuthGate } from "@/components/AdminAuthGate";
import { AdminBillingPanel } from "@/components/AdminBillingPanel";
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
  | "organizations"
  | "billing"
  | "taxonomy"
  | "ai_governance";

export default function AdminDashboardPage(): React.ReactElement {
  const { accessToken, user, hydrated, hydrateFromStorage, clearSession } =
    useAdminSessionStore();
  const [activeTab, setActiveTab] = useState<AdminTab>("overview");
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  useEffect(() => {
    hydrateFromStorage();
  }, [hydrateFromStorage]);

  const handleLogout = async (): Promise<void> => {
    try {
      await apiRequest("/api/v1/auth/logout", { method: "POST", accessToken });
    } catch {
      // Clear local session regardless of remote response
    }
    clearSession();
  };

  if (!hydrated) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-[#FBEEDB] text-[#100D08] dark:bg-[#100D08] dark:text-white">
        <p className="text-base font-bold">Loading Platform Console...</p>
      </main>
    );
  }

  if (!accessToken || !user) {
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
    { id: "ai_governance", label: "AI Providers & Models" },
    { id: "organizations", label: "Organizations" },
    { id: "billing", label: "Plans & Coupons" },
    { id: "taxonomy", label: "Taxonomy & Businesses" },
  ];

  const navigateTab = (id: string): void => {
    setActiveTab(id as AdminTab);
    setMobileMenuOpen(false);
  };

  return (
    <div className="min-h-screen bg-[#FBEEDB]/50 pb-14 text-[#100D08] md:pb-0 dark:bg-[#100D08] dark:text-white">
      <EnvironmentBanner />

      <header className="border-b-2 border-[#E32200] bg-white px-4 py-3 md:px-6 md:py-4 dark:bg-[#181410]">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <button
              type="button"
              aria-label="Toggle Menu"
              onClick={() => setMobileMenuOpen((v) => !v)}
              className="rounded-[6px] border border-[#100D08]/20 px-2.5 py-1.5 text-xs font-bold md:hidden dark:border-white/20"
            >
              {mobileMenuOpen ? "Close" : "Menu"}
            </button>
            <BrandLogo size="standard" />
            <div className="hidden border-l border-[#100D08]/20 pl-4 sm:block dark:border-white/20">
              <p className="text-xs font-bold uppercase tracking-widest text-[#E32200]">
                Platform Administration
              </p>
              <p className="font-heading text-sm font-bold">
                Control Center ({user.platform_role || "SUPER_ADMIN"})
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 md:gap-3">
            <div className="flex items-center gap-2 rounded-[6px] bg-[#FBEEDB] px-3 py-1.5 text-xs font-bold text-[#100D08] dark:bg-[#26201A] dark:text-white">
              <span data-testid="admin-user-email" className="hidden sm:inline">
                {user.email}
              </span>
              <StatusBadge status="ACTIVE" />
            </div>
            <ThemeToggle />
            <button
              type="button"
              data-testid="admin-logout-btn"
              onClick={() => void handleLogout()}
              className="rounded-[6px] bg-[#100D08] px-3.5 py-1.5 text-xs font-bold uppercase tracking-wider text-white hover:bg-[#E32200] dark:bg-white dark:text-[#100D08] dark:hover:bg-[#E32200] dark:hover:text-white"
            >
              Sign Out
            </button>
          </div>
        </div>
      </header>

      <nav
        aria-label="Admin Console Navigation"
        className={`${
          mobileMenuOpen ? "block" : "hidden md:block"
        } border-b border-[#100D08]/10 bg-white px-4 md:px-6 dark:border-white/10 dark:bg-[#14100C]`}
      >
        <div className="mx-auto flex max-w-7xl flex-wrap gap-2 py-2.5">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              type="button"
              data-testid={`admin-nav-${tab.id}`}
              onClick={() => navigateTab(tab.id)}
              className={`rounded-[6px] px-3.5 py-2 text-xs font-bold uppercase tracking-wider transition-colors ${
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

      <main className="mx-auto max-w-7xl px-4 py-6 md:px-6 md:py-8">
        {activeTab === "overview" && <AdminOverviewPanel onNavigate={navigateTab} />}
        {activeTab === "health" && <HealthAndJobsPanel />}
        {activeTab === "releases" && <AdminReleaseGovernancePanel />}
        {activeTab === "ops" && <AdminOpsTelemetryPanel />}
        {activeTab === "organizations" && <AdminOrganizationsPanel />}
        {activeTab === "billing" && <AdminBillingPanel />}
        {activeTab === "taxonomy" && <AdminTaxonomyBusinessPanel />}
        {activeTab === "ai_governance" && <AiGovernancePanel />}
      </main>
    </div>
  );
}
