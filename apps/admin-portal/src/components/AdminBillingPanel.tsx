"use client";

import type { Coupon, FeatureCatalogueItem, SubscriptionPlan } from "@socion/ts-types";
import {
  apiRequest,
  ApiClientError,
  DataTable,
  FilterBar,
  Pagination,
  PulseCard,
  SearchInput,
  StatusBadge,
} from "@socion/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
import { useAdminSessionStore } from "@/store/session";

export function AdminBillingPanel(): React.ReactElement {
  const accessToken = useAdminSessionStore((s) => s.accessToken);
  const user = useAdminSessionStore((s) => s.user);
  const activeOrgId = useAdminSessionStore((s) => s.activeOrgId);
  const queryClient = useQueryClient();

  const [planSearch, setPlanSearch] = useState("");
  const [planSortBy, setPlanSortBy] = useState<"code" | "name" | "price">("code");
  const [planSortOrder, setPlanSortOrder] = useState<"asc" | "desc">("asc");
  const [planPage, setPlanPage] = useState(1);
  const [planPageSize, setPlanPageSize] = useState(10);

  const [planCode, setPlanCode] = useState("PRO_GROWTH");
  const [planName, setPlanName] = useState("Pro Growth");
  const [planPrice, setPlanPrice] = useState("99.00");
  const [planType, setPlanType] = useState("STANDARD");
  const [billingCycle, setBillingCycle] = useState("MONTHLY");
  const [businessQuota, setBusinessQuota] = useState("10");
  const [branchQuota, setBranchQuota] = useState("25");

  const [featureKey, setFeatureKey] = useState("ai.copy.generate");
  const [featureName, setFeatureName] = useState("AI Marketing Copy Generation");
  const [featureCategory, setFeatureCategory] = useState("AI");
  const [featureUnit, setFeatureUnit] = useState("generations");

  const [couponCode, setCouponCode] = useState("SOCION25");
  const [discountType, setDiscountType] = useState("PERCENTAGE");
  const [discountValue, setDiscountValue] = useState("25");

  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const plansQuery = useQuery({
    queryKey: ["admin-plans", user?.id, activeOrgId],
    enabled: Boolean(user?.is_platform_admin && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<SubscriptionPlan[]>("/api/v1/admin/plans", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const featuresQuery = useQuery({
    queryKey: ["admin-feature-catalogue", user?.id, activeOrgId],
    enabled: Boolean(user?.is_platform_admin && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<FeatureCatalogueItem[]>("/api/v1/admin/feature-catalogue", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const couponsQuery = useQuery({
    queryKey: ["admin-coupons", user?.id, activeOrgId],
    enabled: Boolean(user?.is_platform_admin && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<Coupon[]>("/api/v1/admin/coupons", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const handleCreatePlan = async (e: React.FormEvent<HTMLFormElement>): Promise<void> => {
    e.preventDefault();
    if (!user?.is_platform_admin || !activeOrgId) return;
    setFeedback(null);
    setErrorMsg(null);
    try {
      await apiRequest<SubscriptionPlan>("/api/v1/admin/plans", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        includeIdempotencyKey: true,
        body: {
          code: planCode.trim().toUpperCase(),
          name: planName.trim(),
          description: `${planName.trim()} enterprise tier`,
          plan_type: planType,
          billing_cycle: billingCycle,
          price: Number(planPrice),
          currency: "USD",
          trial_days: 14,
          tier_level: planType === "ENTERPRISE" ? 3 : planType === "AGENCY" ? 2 : 1,
          is_public: true,
          features: [
            {
              feature_key: "business.count",
              is_enabled: true,
              allowance: Number(businessQuota),
              period: "MONTHLY",
              is_unlimited: false,
            },
            {
              feature_key: "branch.count",
              is_enabled: true,
              allowance: Number(branchQuota),
              period: "MONTHLY",
              is_unlimited: false,
            },
            {
              feature_key: "ai.copy.generate",
              is_enabled: true,
              allowance: 500,
              period: "MONTHLY",
              is_unlimited: false,
            },
          ],
          limits: { max_users: 25 },
          metadata: { source: "admin-console" },
        },
      });
      setFeedback(`Plan "${planCode.toUpperCase()}" created and published.`);
      await queryClient.invalidateQueries({ queryKey: ["admin-plans"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to create plan");
    }
  };

  const handleTogglePlan = async (plan: SubscriptionPlan): Promise<void> => {
    if (!user?.is_platform_admin || !activeOrgId) return;
    setFeedback(null);
    setErrorMsg(null);
    try {
      await apiRequest<SubscriptionPlan>(`/api/v1/admin/plans/${plan.id}`, {
        method: "PATCH",
        accessToken,
        organizationId: activeOrgId,
        body: { is_active: !plan.is_active },
      });
      setFeedback(`Updated "${plan.code}" active status.`);
      await queryClient.invalidateQueries({ queryKey: ["admin-plans"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to update plan");
    }
  };

  const handleCreateFeature = async (e: React.FormEvent<HTMLFormElement>): Promise<void> => {
    e.preventDefault();
    if (!user?.is_platform_admin || !activeOrgId) return;
    setFeedback(null);
    setErrorMsg(null);
    try {
      await apiRequest<FeatureCatalogueItem>("/api/v1/admin/feature-catalogue", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          feature_key: featureKey.trim(),
          name: featureName.trim(),
          description: featureName.trim(),
          category: featureCategory,
          default_unit: featureUnit,
        },
      });
      setFeedback(`Registered feature "${featureKey}".`);
      await queryClient.invalidateQueries({ queryKey: ["admin-feature-catalogue"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to add feature");
    }
  };

  const handleCreateCoupon = async (e: React.FormEvent<HTMLFormElement>): Promise<void> => {
    e.preventDefault();
    if (!user?.is_platform_admin || !activeOrgId) return;
    setFeedback(null);
    setErrorMsg(null);
    try {
      await apiRequest<Coupon>("/api/v1/admin/coupons", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          code: couponCode.trim().toUpperCase(),
          discount_type: discountType,
          discount_value: Number(discountValue),
          currency: "USD",
          max_redemptions: 100,
        },
      });
      setFeedback(`Coupon "${couponCode.toUpperCase()}" created.`);
      await queryClient.invalidateQueries({ queryKey: ["admin-coupons"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to create coupon");
    }
  };

  return (
    <div className="space-y-6">
      {feedback && (
        <div
          data-testid="admin-billing-feedback"
          className="rounded-[6px] bg-[var(--brand-ink)] px-4 py-2.5 text-sm font-bold text-white dark:bg-[#F0FDFA] dark:text-[var(--brand-ink)]"
        >
          {feedback}
        </div>
      )}
      {errorMsg && (
        <div
          data-testid="admin-billing-error"
          className="rounded-[6px] bg-[var(--brand-primary)] px-4 py-2.5 text-sm font-bold text-white"
        >
          {errorMsg}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <PulseCard eyebrow="MONETIZATION ENGINE" title="Create Subscription Plan"
        hint={{
          what: "Displays and manages create subscription plan controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes create subscription plan governance and day-to-day workflow execution.",
        }}
      >
          <form onSubmit={handleCreatePlan} className="space-y-3">
            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-bold uppercase tracking-wider">
                  Plan Code
                </label>
                <input
                  type="text"
                  required
                  data-testid="plan-code-input"
                  value={planCode}
                  onChange={(e) => setPlanCode(e.target.value)}
                  className="w-full rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm dark:border-white/25 dark:bg-[var(--brand-ink)]"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-bold uppercase tracking-wider">
                  Plan Name
                </label>
                <input
                  type="text"
                  required
                  data-testid="plan-name-input"
                  value={planName}
                  onChange={(e) => setPlanName(e.target.value)}
                  className="w-full rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm dark:border-white/25 dark:bg-[var(--brand-ink)]"
                />
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-3">
              <div>
                <label className="mb-1 block text-xs font-bold uppercase tracking-wider">
                  Price (USD)
                </label>
                <input
                  type="number"
                  step="0.01"
                  required
                  data-testid="plan-price-input"
                  value={planPrice}
                  onChange={(e) => setPlanPrice(e.target.value)}
                  className="w-full rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm dark:border-white/25 dark:bg-[var(--brand-ink)]"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-bold uppercase tracking-wider">
                  Tier Type
                </label>
                <select
                  value={planType}
                  onChange={(e) => setPlanType(e.target.value)}
                  className="w-full rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm dark:border-white/25 dark:bg-[var(--brand-ink)]"
                >
                  <option value="STANDARD">STANDARD</option>
                  <option value="AGENCY">AGENCY</option>
                  <option value="ENTERPRISE">ENTERPRISE</option>
                  <option value="CUSTOM">CUSTOM</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-bold uppercase tracking-wider">
                  Cycle
                </label>
                <select
                  value={billingCycle}
                  onChange={(e) => setBillingCycle(e.target.value)}
                  className="w-full rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm dark:border-white/25 dark:bg-[var(--brand-ink)]"
                >
                  <option value="MONTHLY">MONTHLY</option>
                  <option value="YEARLY">YEARLY</option>
                  <option value="QUARTERLY">QUARTERLY</option>
                </select>
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-bold uppercase tracking-wider">
                  Business Quota
                </label>
                <input
                  type="number"
                  min={1}
                  value={businessQuota}
                  onChange={(e) => setBusinessQuota(e.target.value)}
                  className="w-full rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm dark:border-white/25 dark:bg-[var(--brand-ink)]"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-bold uppercase tracking-wider">
                  Branch Quota
                </label>
                <input
                  type="number"
                  min={1}
                  value={branchQuota}
                  onChange={(e) => setBranchQuota(e.target.value)}
                  className="w-full rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm dark:border-white/25 dark:bg-[var(--brand-ink)]"
                />
              </div>
            </div>

            <button
              type="submit"
              data-testid="create-plan-submit"
              className="rounded-[6px] bg-[var(--brand-primary)] px-4 py-2 text-xs font-bold uppercase tracking-wider text-white hover:bg-[#134E4A]"
            >
              Publish Plan
            </button>
          </form>
        </PulseCard>

        <PulseCard variant="cream" eyebrow="PROMOTIONS" title="Create Promo Coupon"
        hint={{
          what: "Displays and manages create promo coupon controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes create promo coupon governance and day-to-day workflow execution.",
        }}
      >
          <form onSubmit={handleCreateCoupon} className="space-y-3">
            <div className="grid gap-3 sm:grid-cols-3">
              <div>
                <label className="mb-1 block text-xs font-bold uppercase tracking-wider">
                  Code
                </label>
                <input
                  type="text"
                  required
                  data-testid="coupon-code-input"
                  value={couponCode}
                  onChange={(e) => setCouponCode(e.target.value)}
                  className="w-full rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm dark:border-white/25 dark:bg-[var(--brand-ink)]"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-bold uppercase tracking-wider">
                  Discount Type
                </label>
                <select
                  value={discountType}
                  onChange={(e) => setDiscountType(e.target.value)}
                  className="w-full rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm dark:border-white/25 dark:bg-[var(--brand-ink)]"
                >
                  <option value="PERCENTAGE">PERCENTAGE</option>
                  <option value="FIXED_AMOUNT">FIXED_AMOUNT</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-bold uppercase tracking-wider">
                  Value
                </label>
                <input
                  type="number"
                  required
                  data-testid="coupon-value-input"
                  value={discountValue}
                  onChange={(e) => setDiscountValue(e.target.value)}
                  className="w-full rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm dark:border-white/25 dark:bg-[var(--brand-ink)]"
                />
              </div>
            </div>
            <button
              type="submit"
              data-testid="create-coupon-submit"
              className="rounded-[6px] bg-[var(--brand-ink)] px-4 py-2 text-xs font-bold uppercase tracking-wider text-white hover:bg-[var(--brand-primary)] dark:bg-[var(--brand-primary)]"
            >
              Create Coupon
            </button>
          </form>

          <div className="mt-5 border-t border-[var(--brand-ink)]/15 pt-4 dark:border-white/15">
            <h3 className="mb-2 text-xs font-bold uppercase tracking-wider">Active Coupons</h3>
            <ul className="space-y-1.5 text-sm" data-testid="admin-coupons-list">
              {(couponsQuery.data ?? []).map((c) => (
                <li key={c.id} className="flex items-center justify-between">
                  <span className="font-mono font-bold">{c.code}</span>
                  <span>
                    {c.discount_value} {c.discount_type}
                  </span>
                </li>
              ))}
              {(couponsQuery.data ?? []).length === 0 && (
                <li className="opacity-70">No coupons configured.</li>
              )}
            </ul>
          </div>
        </PulseCard>
      </div>

      <PulseCard eyebrow="CATALOGUE" title="Published Subscription Plans"
        hint={{
          what: "Displays and manages published subscription plans controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes published subscription plans governance and day-to-day workflow execution.",
        }}
      >
        <div className="space-y-4">
          <FilterBar>
            <SearchInput
              value={planSearch}
              onChange={(v) => {
                setPlanSearch(v);
                setPlanPage(1);
              }}
              placeholder="Search plans by code or name..."
              testId="admin-plans-search"
              className="min-w-[220px] flex-1"
            />
          </FilterBar>
          {(() => {
            const q = planSearch.trim().toLowerCase();
            const filtered = (plansQuery.data ?? []).filter((plan) =>
              !q
                ? true
                : plan.code.toLowerCase().includes(q) ||
                  plan.name.toLowerCase().includes(q),
            );
            const sorted = [...filtered].sort((a, b) => {
              if (planSortBy === "price") {
                return planSortOrder === "asc"
                  ? Number(a.price) - Number(b.price)
                  : Number(b.price) - Number(a.price);
              }
              const av = String(a[planSortBy] ?? "").toLowerCase();
              const bv = String(b[planSortBy] ?? "").toLowerCase();
              return planSortOrder === "asc" ? av.localeCompare(bv) : bv.localeCompare(av);
            });
            const totalItems = sorted.length;
            const totalPages = Math.max(1, Math.ceil(totalItems / planPageSize));
            const safePage = Math.min(planPage, totalPages);
            const pagedRows = sorted.slice(
              (safePage - 1) * planPageSize,
              safePage * planPageSize,
            );
            return (
              <>
                <DataTable
                  testId="admin-plans-table"
                  exportFilename="subscription-plans"
                  isLoading={plansQuery.isLoading}
                  rows={pagedRows}
                  rowKey={(plan) => plan.id}
                  sortBy={planSortBy}
                  sortOrder={planSortOrder}
                  onSort={(col) => {
                    const key = col as typeof planSortBy;
                    if (planSortBy === key) {
                      setPlanSortOrder((prev) => (prev === "asc" ? "desc" : "asc"));
                    } else {
                      setPlanSortBy(key);
                      setPlanSortOrder("asc");
                    }
                  }}
                  emptyTitle="No subscription plans found"
                  columns={[
                    {
                      key: "code",
                      header: "Code",
                      sortable: true,
                      exportValue: (plan) => plan.code,
                      render: (plan) => <span className="font-mono font-bold">{plan.code}</span>,
                    },
                    {
                      key: "name",
                      header: "Name",
                      sortable: true,
                      exportValue: (plan) => plan.name,
                      render: (plan) => plan.name,
                    },
                    {
                      key: "price",
                      header: "Price",
                      sortable: true,
                      exportValue: (plan) => `${plan.currency} ${plan.price} / ${plan.billing_cycle}`,
                      render: (plan) => `${plan.currency} ${plan.price} / ${plan.billing_cycle}`,
                    },
                    {
                      key: "status",
                      header: "Status",
                      exportValue: (plan) => (plan.is_active ? "ACTIVE" : "ARCHIVED"),
                      render: (plan) => (
                        <StatusBadge status={plan.is_active ? "ACTIVE" : "ARCHIVED"} />
                      ),
                    },
                    {
                      key: "action",
                      header: "Action",
                      align: "right",
                      exportValue: () => "",
                      render: (plan) => (
                        <div className="text-right">
                          <button
                            type="button"
                            onClick={() => void handleTogglePlan(plan)}
                            className="rounded-[6px] border border-[var(--brand-ink)]/30 px-3 py-1 text-xs font-bold uppercase hover:bg-[#F0FDFA] dark:border-white/30 dark:hover:bg-[#1E293B]"
                          >
                            {plan.is_active ? "Deactivate" : "Activate"}
                          </button>
                        </div>
                      ),
                    },
                  ]}
                />
                <Pagination
                  page={safePage}
                  pageSize={planPageSize}
                  totalItems={totalItems}
                  totalPages={totalPages}
                  hasNext={safePage < totalPages}
                  hasPrevious={safePage > 1}
                  onPageChange={setPlanPage}
                  onPageSizeChange={(next) => {
                    setPlanPageSize(next);
                    setPlanPage(1);
                  }}
                />
              </>
            );
          })()}
        </div>
      </PulseCard>

      <PulseCard eyebrow="ENTITLEMENT DEFINITIONS" title="Feature Catalogue"
        hint={{
          what: "Displays and manages feature catalogue controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes feature catalogue governance and day-to-day workflow execution.",
        }}
      >
        <form onSubmit={handleCreateFeature} className="mb-4 grid gap-3 sm:grid-cols-4">
          <input
            type="text"
            required
            placeholder="feature.key"
            value={featureKey}
            onChange={(e) => setFeatureKey(e.target.value)}
            className="rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm dark:border-white/25 dark:bg-[var(--brand-ink)]"
          />
          <input
            type="text"
            required
            placeholder="Display name"
            value={featureName}
            onChange={(e) => setFeatureName(e.target.value)}
            className="rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm dark:border-white/25 dark:bg-[var(--brand-ink)]"
          />
          <input
            type="text"
            required
            placeholder="Category (AI, SOCIAL)"
            value={featureCategory}
            onChange={(e) => setFeatureCategory(e.target.value)}
            className="rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm dark:border-white/25 dark:bg-[var(--brand-ink)]"
          />
          <div className="flex gap-2">
            <input
              type="text"
              required
              placeholder="Unit"
              value={featureUnit}
              onChange={(e) => setFeatureUnit(e.target.value)}
              className="w-full rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm dark:border-white/25 dark:bg-[var(--brand-ink)]"
            />
            <button
              type="submit"
              className="shrink-0 rounded-[6px] bg-[var(--brand-primary)] px-4 py-2 text-xs font-bold uppercase text-white hover:bg-[#134E4A]"
            >
              Add
            </button>
          </div>
        </form>

        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {(featuresQuery.data ?? []).map((f) => (
            <div
              key={f.id}
              className="rounded-[6px] border border-[var(--brand-ink)]/15 p-3 text-sm dark:border-white/15"
            >
              <div className="font-mono font-bold text-[var(--brand-primary)]">{f.feature_key}</div>
              <div className="font-bold">{f.name}</div>
              <div className="text-xs opacity-75">
                {f.category} &middot; Unit: {f.default_unit}
              </div>
            </div>
          ))}
        </div>
      </PulseCard>
    </div>
  );
}
