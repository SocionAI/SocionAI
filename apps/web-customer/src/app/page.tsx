"use client";

import { BrandLogo, ThemeToggle, apiRequest } from "@damco/ui";
import { useQueryClient } from "@tanstack/react-query";
import React, { useEffect, useState } from "react";
import { BillingUsagePanel } from "@/components/BillingUsagePanel";
import { BusinessesPanel } from "@/components/BusinessesPanel";
import { CustomerAuthGate } from "@/components/CustomerAuthGate";
import { GoogleBusinessPanel } from "@/components/GoogleBusinessPanel";
import { LinkedInSocialPanel } from "@/components/LinkedInSocialPanel";
import { MetaSocialPanel } from "@/components/MetaSocialPanel";
import { WorkspaceTeamPanel } from "@/components/WorkspaceTeamPanel";
import { XSocialPanel } from "@/components/XSocialPanel";
import { useCustomerSessionStore } from "@/store/session";

type CustomerTab = "workspace" | "businesses" | "gbp" | "meta" | "linkedin" | "x" | "billing";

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
  const [activeTab, setActiveTab] = useState<CustomerTab>("workspace");

  useEffect(() => {
    hydrateFromStorage();
  }, [hydrateFromStorage]);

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

  if (!hydrated) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-[#FBEEDB] text-[#100D08] dark:bg-[#100D08] dark:text-white">
        <p className="text-base font-bold">Loading Customer Portal...</p>
      </main>
    );
  }

  if (!accessToken || !user) {
    return <CustomerAuthGate />;
  }

  const tabs: Array<{ id: CustomerTab; label: string }> = [
    { id: "workspace", label: "Workspace & Team" },
    { id: "businesses", label: "Businesses & Brand" },
    { id: "gbp", label: "Google Business" },
    { id: "meta", label: "Meta Social" },
    { id: "linkedin", label: "LinkedIn" },
    { id: "x", label: "X (Twitter)" },
    { id: "billing", label: "Subscription & Billing" },
  ];

  return (
    <div className="min-h-screen bg-[#FBEEDB]/40 text-[#100D08] dark:bg-[#100D08] dark:text-white">
      <header className="border-b-2 border-[#E32200] bg-white px-6 py-4 dark:bg-[#181410]">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-4">
            <BrandLogo size="standard" />
            {organizations.length > 0 && (
              <select
                aria-label="Active Organization"
                data-testid="customer-org-switcher"
                value={activeOrgId ?? ""}
                onChange={(e) => void handleOrgChange(e.target.value)}
                className="rounded-[6px] border border-[#100D08]/25 bg-[#FBEEDB] px-3 py-1.5 text-sm font-bold text-[#100D08] dark:border-white/25 dark:bg-[#26201A] dark:text-white"
              >
                {organizations.map((org) => (
                  <option key={org.organization_id} value={org.organization_id}>
                    {org.organization_name} ({org.role})
                  </option>
                ))}
              </select>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <span data-testid="customer-user-email" className="text-xs font-bold opacity-80">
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

      <nav className="border-b border-[#100D08]/10 bg-white px-6 dark:border-white/10 dark:bg-[#14100C]">
        <div className="mx-auto flex max-w-7xl flex-wrap gap-2 py-2.5">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              type="button"
              data-testid={`customer-nav-${tab.id}`}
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
        {activeTab === "workspace" && <WorkspaceTeamPanel />}
        {activeTab === "businesses" && (
          <BusinessesPanel onNavigateBilling={() => setActiveTab("billing")} />
        )}
        {activeTab === "gbp" && <GoogleBusinessPanel />}
        {activeTab === "meta" && <MetaSocialPanel />}
        {activeTab === "linkedin" && <LinkedInSocialPanel />}
        {activeTab === "x" && <XSocialPanel />}
        {activeTab === "billing" && <BillingUsagePanel />}
      </main>
    </div>
  );
}
