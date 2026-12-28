"use client";

import type {
  BrandProfile,
  Business,
  BusinessLocation,
  VerificationHistoryEntry,
} from "@socion/ts-types";
import { ApiClientError, PulseCard, StatusBadge, apiRequest } from "@socion/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
import { useCustomerSessionStore } from "@/store/session";

export interface BusinessesPanelProps {
  onNavigateBilling?: () => void;
}

export function BusinessesPanel({
  onNavigateBilling,
}: BusinessesPanelProps): React.ReactElement {
  const { user, accessToken, activeOrgId } = useCustomerSessionStore();
  const queryClient = useQueryClient();

  const [bizName, setBizName] = useState("");
  const [bizWebsite, setBizWebsite] = useState("https://example.com");
  const [bizTagline, setBizTagline] = useState("Ensuring Customer Growth, Always.");
  const [bizCountry, setBizCountry] = useState("US");
  const [bizTimezone, setBizTimezone] = useState("America/New_York");

  const [selectedBiz, setSelectedBiz] = useState<Business | null>(null);
  const [branchName, setBranchName] = useState("");
  const [branchCity, setBranchCity] = useState("New York");
  const [branchAddress, setBranchAddress] = useState("350 Fifth Avenue");

  const [brandColor, setBrandColor] = useState("#0F766E");
  const [brandVoice, setBrandVoice] = useState("Confident, helpful, enterprise-grade");

  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [needsPlan, setNeedsPlan] = useState(false);

  const businessesQuery = useQuery({
    queryKey: ["customer-businesses", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<Business[]>("/api/v1/businesses", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const locationsQuery = useQuery({
    queryKey: ["customer-business-locations", selectedBiz?.id, activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId && selectedBiz?.id),
    queryFn: async () =>
      (
        await apiRequest<BusinessLocation[]>(
          `/api/v1/businesses/${selectedBiz?.id}/locations`,
          { accessToken, organizationId: activeOrgId }
        )
      ).data,
  });

  const brandQuery = useQuery({
    queryKey: ["customer-business-brand", selectedBiz?.id, activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId && selectedBiz?.id),
    queryFn: async () =>
      (
        await apiRequest<BrandProfile>(`/api/v1/businesses/${selectedBiz?.id}/brand`, {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const verificationHistoryQuery = useQuery({
    queryKey: ["customer-business-verif-history", selectedBiz?.id, activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId && selectedBiz?.id),
    queryFn: async () =>
      (
        await apiRequest<VerificationHistoryEntry[]>(
          `/api/v1/businesses/${selectedBiz?.id}/verification/history`,
          { accessToken, organizationId: activeOrgId }
        )
      ).data,
  });

  const handleCreateBusiness = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    if (!activeOrgId) return;
    setFeedback(null);
    setErrorMsg(null);
    setNeedsPlan(false);
    try {
      const res = await apiRequest<Business>("/api/v1/businesses", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        includeIdempotencyKey: true,
        body: {
          organization_id: activeOrgId,
          name: bizName.trim(),
          website: bizWebsite.trim(),
          brand_tagline: bizTagline.trim(),
          country: bizCountry.trim().toUpperCase(),
          timezone: bizTimezone.trim(),
          currency: "USD",
        },
      });
      setBizName("");
      setSelectedBiz(res.data);
      setFeedback(`Business "${res.data.name}" created cleanly.`);
      await queryClient.invalidateQueries({ queryKey: ["customer-businesses"] });
    } catch (err) {
      if (err instanceof ApiClientError) {
        if (err.code === "SUBSCRIPTION_REQUIRED" || err.code === "QUOTA_EXHAUSTED") {
          setNeedsPlan(true);
        }
        setErrorMsg(err.message);
      } else {
        setErrorMsg("Failed to create business profile.");
      }
    }
  };

  const handleCreateBranch = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    if (!activeOrgId || !selectedBiz) return;
    setFeedback(null);
    setErrorMsg(null);
    try {
      await apiRequest<BusinessLocation>(`/api/v1/businesses/${selectedBiz.id}/locations`, {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        includeIdempotencyKey: true,
        body: {
          name: branchName.trim(),
          city: branchCity.trim(),
          country: bizCountry.trim().toUpperCase(),
          address_line1: branchAddress.trim(),
          timezone: bizTimezone.trim(),
          is_primary: (locationsQuery.data ?? []).length === 0,
        },
      });
      setBranchName("");
      setFeedback("Branch location added.");
      await queryClient.invalidateQueries({ queryKey: ["customer-business-locations"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to create branch.");
    }
  };

  const handleUpdateBrand = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    if (!activeOrgId || !selectedBiz) return;
    setFeedback(null);
    setErrorMsg(null);
    try {
      await apiRequest<BrandProfile>(`/api/v1/businesses/${selectedBiz.id}/brand`, {
        method: "PUT",
        accessToken,
        organizationId: activeOrgId,
        body: {
          primary_color: brandColor,
          brand_voice_description: brandVoice,
          tagline: selectedBiz.brand_tagline ?? bizTagline,
        },
      });
      setFeedback("Customer brand guidelines updated.");
      await queryClient.invalidateQueries({ queryKey: ["customer-business-brand"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to save brand profile.");
    }
  };

  const handleSubmitVerification = async (): Promise<void> => {
    if (!activeOrgId || !selectedBiz) return;
    setFeedback(null);
    setErrorMsg(null);
    try {
      await apiRequest(`/api/v1/businesses/${selectedBiz.id}/verification`, {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          submission_notes: "Submitted via SocionAI Workspace E2E flow.",
          documents: [{ type: "business_registration", reference: "REG-2026-001" }],
        },
      });
      setFeedback("Verification request submitted.");
      await queryClient.invalidateQueries({ queryKey: ["customer-businesses"] });
      await queryClient.invalidateQueries({ queryKey: ["customer-business-verif-history"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to submit verification.");
    }
  };

  return (
    <div className="space-y-6">
      {feedback && (
        <div
          data-testid="business-feedback"
          className="rounded-[6px] bg-[var(--brand-ink)] px-4 py-2.5 text-sm font-bold text-white dark:bg-[#F0FDFA] dark:text-[var(--brand-ink)]"
        >
          {feedback}
        </div>
      )}
      {errorMsg && (
        <div
          data-testid="business-error"
          className="flex flex-wrap items-center justify-between gap-3 rounded-[6px] bg-[var(--brand-primary)] px-4 py-2.5 text-sm font-bold text-white"
        >
          <span>{errorMsg}</span>
          {needsPlan && (
            <button
              type="button"
              onClick={onNavigateBilling}
              className="rounded-[6px] bg-white px-3 py-1 text-xs font-bold uppercase text-[var(--brand-primary)]"
            >
              Subscribe in Billing
            </button>
          )}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <PulseCard eyebrow="NEW BRAND ENTITY" title="Create Business Profile"
        hint={{
          what: "Displays and manages create business profile controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes create business profile governance and day-to-day workflow execution.",
        }}
      >
          <form onSubmit={handleCreateBusiness} className="grid gap-3 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <label className="mb-1 block text-xs font-bold uppercase tracking-wider">
                Business Name
              </label>
              <input
                type="text"
                required
                minLength={2}
                data-testid="business-name-input"
                value={bizName}
                onChange={(e) => setBizName(e.target.value)}
                placeholder="Apex Coffee Roasters"
                className="w-full rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm text-[var(--brand-ink)] dark:border-white/25 dark:bg-[var(--brand-ink)] dark:text-white"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-bold uppercase tracking-wider">
                Website
              </label>
              <input
                type="url"
                value={bizWebsite}
                onChange={(e) => setBizWebsite(e.target.value)}
                className="w-full rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm text-[var(--brand-ink)] dark:border-white/25 dark:bg-[var(--brand-ink)] dark:text-white"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-bold uppercase tracking-wider">
                Country (ISO-2)
              </label>
              <input
                type="text"
                maxLength={2}
                value={bizCountry}
                onChange={(e) => setBizCountry(e.target.value)}
                className="w-full rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm text-[var(--brand-ink)] dark:border-white/25 dark:bg-[var(--brand-ink)] dark:text-white"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-bold uppercase tracking-wider">
                IANA Timezone
              </label>
              <input
                type="text"
                value={bizTimezone}
                onChange={(e) => setBizTimezone(e.target.value)}
                className="w-full rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm text-[var(--brand-ink)] dark:border-white/25 dark:bg-[var(--brand-ink)] dark:text-white"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-bold uppercase tracking-wider">
                Brand Tagline
              </label>
              <input
                type="text"
                value={bizTagline}
                onChange={(e) => setBizTagline(e.target.value)}
                className="w-full rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm text-[var(--brand-ink)] dark:border-white/25 dark:bg-[var(--brand-ink)] dark:text-white"
              />
            </div>
            <div className="sm:col-span-2">
              <button
                type="submit"
                data-testid="business-create-submit"
                className="w-full rounded-[6px] bg-[var(--brand-primary)] px-4 py-2.5 text-sm font-bold uppercase tracking-wider text-white hover:bg-[#134E4A]"
              >
                Create Business Profile
              </button>
            </div>
          </form>
        </PulseCard>

        <PulseCard variant="cream" eyebrow="PORTFOLIO" title="Workspace Businesses"
        hint={{
          what: "Displays and manages workspace businesses controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes workspace businesses governance and day-to-day workflow execution.",
        }}
      >
          <div className="space-y-3" data-testid="customer-businesses-list">
            {(businessesQuery.data ?? []).map((biz) => (
              <div
                key={biz.id}
                data-testid={`business-card-${biz.id}`}
                className="flex flex-wrap items-center justify-between gap-2 rounded-[8px] border border-[var(--brand-ink)]/15 bg-white p-3.5 dark:border-white/15 dark:bg-[var(--brand-ink)]"
              >
                <div>
                  <div className="font-heading text-base font-bold">{biz.name}</div>
                  <div className="text-xs opacity-75">
                    /{biz.slug} &middot; {biz.country} &middot; {biz.timezone}
                  </div>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <StatusBadge status={biz.status} />
                  <StatusBadge status={biz.verification_status} />
                  <button
                    type="button"
                    data-testid={`select-business-${biz.id}`}
                    onClick={() => setSelectedBiz(biz)}
                    className="rounded-[6px] bg-[var(--brand-ink)] px-3 py-1 text-xs font-bold text-white hover:bg-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)]"
                  >
                    Manage
                  </button>
                </div>
              </div>
            ))}
            {!businessesQuery.isLoading && (businessesQuery.data ?? []).length === 0 && (
              <p className="text-sm opacity-75">
                No businesses created in this organization yet. Ensure you have an active plan in
                Billing first!
              </p>
            )}
          </div>
        </PulseCard>
      </div>

      {selectedBiz && (
        <div className="grid gap-6 lg:grid-cols-2">
          <PulseCard
            eyebrow="LOCATIONS & BRANCHES"
            title={`Branches — ${selectedBiz.name}`}
            actions={
              <button
                type="button"
                data-testid="submit-verification-btn"
                onClick={() => void handleSubmitVerification()}
                className="rounded-[6px] bg-[#330033] px-3 py-1.5 text-xs font-bold uppercase text-white hover:bg-[#721562]"
              >
                Submit Verification ({verificationHistoryQuery.data?.length ?? 0})
              </button>
            }
          
        hint={{
          what: "Displays and manages locations & branches controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes locations & branches governance and day-to-day workflow execution.",
        }}
      >
            <form onSubmit={handleCreateBranch} className="mb-4 grid gap-2 sm:grid-cols-3">
              <input
                type="text"
                required
                minLength={2}
                data-testid="branch-name-input"
                value={branchName}
                onChange={(e) => setBranchName(e.target.value)}
                placeholder="Branch Name"
                className="rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm text-[var(--brand-ink)] dark:border-white/25 dark:bg-[var(--brand-ink)] dark:text-white"
              />
              <input
                type="text"
                required
                data-testid="branch-city-input"
                value={branchCity}
                onChange={(e) => setBranchCity(e.target.value)}
                placeholder="City"
                className="rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm text-[var(--brand-ink)] dark:border-white/25 dark:bg-[var(--brand-ink)] dark:text-white"
              />
              <div className="flex gap-2">
                <input
                  type="text"
                  required
                  minLength={3}
                  data-testid="branch-address-input"
                  value={branchAddress}
                  onChange={(e) => setBranchAddress(e.target.value)}
                  placeholder="Address"
                  className="w-full rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm text-[var(--brand-ink)] dark:border-white/25 dark:bg-[var(--brand-ink)] dark:text-white"
                />
                <button
                  type="submit"
                  data-testid="branch-create-submit"
                  className="shrink-0 rounded-[6px] bg-[var(--brand-primary)] px-3 py-2 text-xs font-bold uppercase text-white hover:bg-[#134E4A]"
                >
                  Add
                </button>
              </div>
            </form>

            <ul className="space-y-2 text-sm" data-testid="business-locations-list">
              {(locationsQuery.data ?? []).map((loc) => (
                <li
                  key={loc.id}
                  className="flex items-center justify-between rounded-[6px] border border-[var(--brand-ink)]/15 px-3 py-2 dark:border-white/15"
                >
                  <div>
                    <span className="font-bold">{loc.name}</span>
                    <span className="ml-2 text-xs opacity-75">
                      {loc.address_line1}, {loc.city}
                    </span>
                  </div>
                  <StatusBadge status={loc.is_primary ? "ACTIVE" : loc.status} />
                </li>
              ))}
            </ul>
          </PulseCard>

          <PulseCard variant="cream" eyebrow="CUSTOMER BRAND KIT" title="Brand Guidelines"
        hint={{
          what: "Displays and manages brand guidelines controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes brand guidelines governance and day-to-day workflow execution.",
        }}
      >
            <form onSubmit={handleUpdateBrand} className="space-y-3">
              <div>
                <label className="mb-1 block text-xs font-bold uppercase tracking-wider">
                  Brand Primary Hex
                </label>
                <input
                  type="text"
                  data-testid="brand-primary-color"
                  value={brandColor}
                  onChange={(e) => setBrandColor(e.target.value)}
                  className="w-full rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm font-mono text-[var(--brand-ink)] dark:border-white/25 dark:bg-[var(--brand-ink)] dark:text-white"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-bold uppercase tracking-wider">
                  Brand Voice Guidelines
                </label>
                <textarea
                  rows={2}
                  data-testid="brand-voice-input"
                  value={brandVoice}
                  onChange={(e) => setBrandVoice(e.target.value)}
                  className="w-full rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm text-[var(--brand-ink)] dark:border-white/25 dark:bg-[var(--brand-ink)] dark:text-white"
                />
              </div>
              <button
                type="submit"
                data-testid="brand-save-btn"
                className="rounded-[6px] bg-[var(--brand-ink)] px-4 py-2 text-xs font-bold uppercase text-white hover:bg-[var(--brand-primary)] dark:bg-[var(--brand-primary)]"
              >
                Save Customer Brand
              </button>
            </form>

            {brandQuery.data && (
              <div className="mt-4 rounded-[6px] bg-white p-3 text-xs dark:bg-[var(--brand-ink)]">
                Active Brand Color:{" "}
                <span className="font-mono font-bold">
                  {brandQuery.data.primary_color || "default"}
                </span>{" "}
                &middot; Voice: {brandQuery.data.brand_voice_description || "unconfigured"}
              </div>
            )}
          </PulseCard>
        </div>
      )}
    </div>
  );
}
