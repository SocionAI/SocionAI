"use client";

import { BrandLogo, StatusBadge, ThemeToggle, apiRequest } from "@damco/ui";
import React, { useEffect, useState } from "react";
import { AdminAuthGate } from "@/components/AdminAuthGate";
import { AdminBillingPanel } from "@/components/AdminBillingPanel";
import { AdminOrganizationsPanel } from "@/components/AdminOrganizationsPanel";
import { AdminTaxonomyBusinessPanel } from "@/components/AdminTaxonomyBusinessPanel";
import { HealthAndJobsPanel } from "@/components/HealthAndJobsPanel";
import { useAdminSessionStore } from "@/store/session";

type AdminTab = "health" | "organizations" | "billing" | "taxonomy";

export default function AdminDashboardPage(): React.ReactElement {
  const { accessToken, user, hydrated, hydrateFromStorage, clearSession } =
    useAdminSessionStore();
  const [activeTab, setActiveTab] = useState<AdminTab>("health");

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
    return <AdminAuthGate />;
  }

  const tabs: Array<{ id: AdminTab; label: string }> = [
    { id: "health", label: "Health & Celery Jobs" },
    { id: "organizations", label: "Organizations" },
    { id: "billing", label: "Plans & Coupons" },
    { id: "taxonomy", label: "Taxonomy & Businesses" },
  ];

  return (
    <div className="min-h-screen bg-[#FBEEDB]/50 text-[#100D08] dark:bg-[#100D08] dark:text-white">
      <header className="border-b-2 border-[#E32200] bg-white px-6 py-4 dark:bg-[#181410]">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-4">
            <BrandLogo size="standard" />
            <div className="hidden border-l border-[#100D08]/20 pl-4 sm:block dark:border-white/20">
              <p className="text-xs font-bold uppercase tracking-widest text-[#E32200]">
                Platform Administration
              </p>
              <p className="font-heading text-sm font-bold">Option C Control Plane</p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <div className="flex items-center gap-2 rounded-[6px] bg-[#FBEEDB] px-3 py-1.5 text-xs font-bold text-[#100D08] dark:bg-[#26201A] dark:text-white">
              <span data-testid="admin-user-email">{user.email}</span>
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

      <nav className="border-b border-[#100D08]/10 bg-white px-6 dark:border-white/10 dark:bg-[#14100C]">
        <div className="mx-auto flex max-w-7xl flex-wrap gap-2 py-2.5">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              type="button"
              data-testid={`admin-nav-${tab.id}`}
              onClick={() => setActiveTab(tab.id)}
              className={`rounded-[6px] px-4 py-2 text-xs font-bold uppercase tracking-wider transition-colors ${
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

      <main className="mx-auto max-w-7xl px-6 py-8">
        {activeTab === "health" && <HealthAndJobsPanel />}
        {activeTab === "organizations" && <AdminOrganizationsPanel />}
        {activeTab === "billing" && <AdminBillingPanel />}
        {activeTab === "taxonomy" && <AdminTaxonomyBusinessPanel />}
      </main>
    </div>
  );
}
