"use client";

import { apiRequest, BrandLogo, ThemeToggle } from "@damco/ui";
import React, { useEffect, useState } from "react";
import { BillingUsagePanel } from "@/components/BillingUsagePanel";
import { BusinessesPanel } from "@/components/BusinessesPanel";
import { CustomerAuthGate } from "@/components/CustomerAuthGate";
import { WorkspaceTeamPanel } from "@/components/WorkspaceTeamPanel";
import { useCustomerSessionStore } from "@/store/session";

type CustomerTab = "workspace" | "businesses" | "billing";

const CUSTOMER_TABS: { id: CustomerTab; label: string }[] = [
  { id: "workspace", label: "Workspace & Teams" },
  { id: "businesses", label: "Businesses & Brands" },
  { id: "billing", label: "Subscription & Usage" },
];

export function CustomerDashboard(): React.ReactElement {
  const {
    user,
    accessToken,
    organizations,
    activeOrgId,
    hydrated,
    setActiveOrgId,
    hydrateFromStorage,
    clearSession,
  } = useCustomerSessionStore();

  const [activeTab, setActiveTab] = useState<CustomerTab>("workspace");

  useEffect(() => {
    hydrateFromStorage();
  }, [hydrateFromStorage]);

  const handleLogout = async (): Promise<void> => {
    try {
      await apiRequest("/api/v1/auth/logout", { method: "POST", accessToken });
    } catch {
      // Clear local session regardless
    }
    clearSession();
  };

  if (!hydrated) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-white text-[#100D08] dark:bg-[#100D08] dark:text-white">
        Loading DAMCO Customer Portal...
      </div>
    );
  }

  if (!user || !accessToken) {
    return <CustomerAuthGate />;
  }

  return (
    <div className="min-h-screen bg-white text-[#100D08] dark:bg-[#100D08] dark:text-white">
      <header className="border-b-2 border-[#E32200] bg-[#FBEEDB] px-6 py-3 dark:bg-[#181410]">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-4">
            <BrandLogo size="standard" />
            <div className="border-l border-[#100D08]/20 pl-4 dark:border-white/20">
              <div className="text-[11px] font-bold uppercase tracking-widest text-[#E32200]">
                CUSTOMER & AGENCY PORTAL
              </div>
              <div className="font-heading text-sm font-bold">{user.full_name}</div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            {organizations.length > 0 && (
              <select
                aria-label="Active Organization"
                data-testid="customer-org-switcher"
                value={activeOrgId ?? ""}
                onChange={(e) => setActiveOrgId(e.target.value)}
                className="rounded-[6px] border border-[#100D08]/25 bg-white px-3 py-1.5 text-xs font-bold text-[#100D08] dark:border-white/25 dark:bg-[#100D08] dark:text-white"
              >
                {organizations.map((o) => (
                  <option key={o.organization_id} value={o.organization_id}>
                    {o.organization_name} ({o.role})
                  </option>
                ))}
              </select>
            )}
            <ThemeToggle />
            <button
              type="button"
              data-testid="customer-logout-btn"
              onClick={() => void handleLogout()}
              className="rounded-[6px] bg-[#100D08] px-3.5 py-1.5 text-xs font-bold uppercase tracking-wider text-white hover:bg-[#E32200] dark:bg-white dark:text-[#100D08]"
            >
              Sign Out
            </button>
          </div>
        </div>

        <nav
          className="mx-auto mt-3 flex max-w-7xl flex-wrap gap-2"
          aria-label="Customer sections"
        >
          {CUSTOMER_TABS.map((tab) => (
            <button
              key={tab.id}
              type="button"
              data-testid={`customer-nav-${tab.id}`}
              onClick={() => setActiveTab(tab.id)}
              className={`rounded-[6px] px-4 py-2 text-xs font-bold uppercase tracking-wider transition-colors ${
                activeTab === tab.id
                  ? "bg-[#E32200] text-white"
                  : "bg-white text-[#100D08] hover:bg-[#100D08]/10 dark:bg-[#100D08] dark:text-white dark:hover:bg-white/10"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </nav>
      </header>

      <main className="mx-auto max-w-7xl px-6 py-8">
        {activeTab === "workspace" && <WorkspaceTeamPanel />}
        {activeTab === "businesses" && <BusinessesPanel />}
        {activeTab === "billing" && <BillingUsagePanel />}
      </main>
    </div>
  );
}
