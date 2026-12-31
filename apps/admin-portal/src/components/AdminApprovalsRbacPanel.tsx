"use client";

import type {
  AccountApprovalRequestItem,
  BillingPolicyConfig,
  PaymentMandate,
  VerificationPolicyConfig,
} from "@socion/ts-types";
import { apiRequest, ApiClientError, Button, PulseCard, StatusBadge } from "@socion/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useEffect, useState } from "react";
import { useAdminSessionStore } from "@/store/session";

export function AdminApprovalsRbacPanel(): React.ReactElement {
  const accessToken = useAdminSessionStore((s) => s.accessToken);
  const user = useAdminSessionStore((s) => s.user);
  const activeOrgId = useAdminSessionStore((s) => s.activeOrgId);
  const queryClient = useQueryClient();

  const [notice, setNotice] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [trialDays, setTrialDays] = useState("15");
  const [discountPct, setDiscountPct] = useState("80");
  const [promoEnabled, setPromoEnabled] = useState(true);
  const [emiEnabled, setEmiEnabled] = useState(true);
  const [graceDays, setGraceDays] = useState("7");

  const approvalsQuery = useQuery({
    queryKey: ["admin-approvals", user?.id],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () =>
      (await apiRequest<AccountApprovalRequestItem[]>("/api/v1/admin/approvals", { accessToken })).data,
  });

  const verificationPoliciesQuery = useQuery({
    queryKey: ["admin-verification-policies", user?.id],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () =>
      (
        await apiRequest<VerificationPolicyConfig[]>("/api/v1/admin/verification-policies", {
          accessToken,
        })
      ).data,
  });

  const billingPolicyQuery = useQuery({
    queryKey: ["admin-billing-policy", user?.id],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () =>
      (await apiRequest<BillingPolicyConfig>("/api/v1/admin/billing/policy", { accessToken })).data,
  });

  const mandatesQuery = useQuery({
    queryKey: ["admin-billing-mandates", user?.id],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () =>
      (await apiRequest<PaymentMandate[]>("/api/v1/admin/billing/mandates", { accessToken })).data,
  });

  const promoRedemptionsQuery = useQuery({
    queryKey: ["admin-promo-redemptions", user?.id],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () =>
      (
        await apiRequest<Array<{ id: string; organization_id: string; promo_code: string; discount_percent: string; discount_amount: string; currency: string; redeemed_at: string }>>(
          "/api/v1/admin/billing/promo-redemptions",
          { accessToken },
        )
      ).data,
  });

  useEffect(() => {
    if (!billingPolicyQuery.data) return;
    setTrialDays(String(billingPolicyQuery.data.trial_duration_days));
    setDiscountPct(String(billingPolicyQuery.data.intro_discount_percent));
    setPromoEnabled(Boolean(billingPolicyQuery.data.intro_promo_enabled));
    setEmiEnabled(Boolean(billingPolicyQuery.data.emi_enabled));
    setGraceDays(String(billingPolicyQuery.data.grace_period_days));
  }, [billingPolicyQuery.data]);

  const handleDecision = async (
    requestId: string,
    decision: "approve" | "reject",
    approvedRole?: string,
  ): Promise<void> => {
    setNotice(null);
    setErrorMsg(null);
    try {
      await apiRequest(`/api/v1/admin/approvals/${requestId}/${decision}`, {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          approved_role: decision === "approve" ? approvedRole : undefined,
          review_notes: `Processed by ${user?.email}`,
        },
      });
      setNotice(`Approval request ${decision}d successfully.`);
      await queryClient.invalidateQueries({ queryKey: ["admin-approvals"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Action failed.");
    }
  };

  const handleSaveBillingPolicy = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    setNotice(null);
    setErrorMsg(null);
    try {
      await apiRequest("/api/v1/admin/billing/policy", {
        method: "PUT",
        accessToken,
        body: {
          trial_duration_days: Number(trialDays),
          intro_discount_percent: Number(discountPct),
          intro_promo_enabled: promoEnabled,
          emi_enabled: emiEnabled,
          grace_period_days: Number(graceDays),
        },
      });
      setNotice("Billing, trial, and promotional policy updated.");
      await queryClient.invalidateQueries({ queryKey: ["admin-billing-policy"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to save billing policy.");
    }
  };

  return (
    <div className="space-y-6">
      {notice && <div className="rounded-lg border border-[#10B981]/40 bg-[#ECFDF5] p-3 text-xs font-medium text-[#065F46]">{notice}</div>}
      {errorMsg && <div className="rounded-lg border border-[#EF4444]/40 bg-[#FEF2F2] p-3 text-xs font-medium text-[#991B1B]">{errorMsg}</div>}

      <PulseCard
        title="Account & Role Approval Queue"
        eyebrow="Partner onboarding and privileged access requests (self-approval blocked server-side)"
      >
        {(approvalsQuery.data ?? []).length === 0 ? (
          <p className="text-xs text-[#64748B]">No approval requests pending.</p>
        ) : (
          <div className="space-y-2.5">
            {(approvalsQuery.data ?? []).map((req) => (
              <div
                key={req.id}
                className="flex flex-col justify-between gap-2 rounded-xl border border-[#CBD5E1] p-3 text-xs dark:border-[#334155] sm:flex-row sm:items-center"
              >
                <div>
                  <div className="flex flex-wrap items-center gap-2 font-bold">
                    <span>{req.user_full_name} ({req.user_email})</span>
                    <StatusBadge status={req.status} />
                  </div>
                  <p className="mt-0.5 text-[#475569] dark:text-[#94A3B8]">
                    Persona: {req.requested_persona} · Requested role: {req.requested_role} · Email: {req.email_verified ? "Verified" : "Pending"} · Mobile: {req.mobile_verified ? "Verified" : "Pending"}
                  </p>
                </div>
                {req.status === "PENDING" && (
                  <div className="flex gap-2">
                    <Button type="button" onClick={() => void handleDecision(req.id, "approve", req.requested_role)}>
                      Approve
                    </Button>
                    <Button type="button" variant="secondary" onClick={() => void handleDecision(req.id, "reject")}>
                      Reject
                    </Button>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </PulseCard>

      <PulseCard
        title="Trial, 80% Introductory Offer & Payment Policy"
        eyebrow="Changes propagate immediately to Checkout Preview API (zero payment secrets exposed)"
      >
        <form onSubmit={(e) => void handleSaveBillingPolicy(e)} className="grid grid-cols-1 gap-3 text-xs sm:grid-cols-3">
          <label className="space-y-1">
            <span className="font-semibold">Trial Duration (Days)</span>
            <input type="number" min={0} max={90} value={trialDays} onChange={(e) => setTrialDays(e.target.value)} className="w-full rounded-lg border border-[#CBD5E1] bg-white px-3 py-2 dark:border-[#334155] dark:bg-[#1E293B]" />
          </label>
          <label className="space-y-1">
            <span className="font-semibold">Month 1 Intro Discount (%)</span>
            <input type="number" min={0} max={100} value={discountPct} onChange={(e) => setDiscountPct(e.target.value)} className="w-full rounded-lg border border-[#CBD5E1] bg-white px-3 py-2 dark:border-[#334155] dark:bg-[#1E293B]" />
          </label>
          <label className="space-y-1">
            <span className="font-semibold">Dunning Grace Period (Days)</span>
            <input type="number" min={0} max={30} value={graceDays} onChange={(e) => setGraceDays(e.target.value)} className="w-full rounded-lg border border-[#CBD5E1] bg-white px-3 py-2 dark:border-[#334155] dark:bg-[#1E293B]" />
          </label>
          <label className="flex items-center gap-2 font-semibold">
            <input type="checkbox" checked={promoEnabled} onChange={(e) => setPromoEnabled(e.target.checked)} />
            Enable First-Time 80% Promo
          </label>
          <label className="flex items-center gap-2 font-semibold">
            <input type="checkbox" checked={emiEnabled} onChange={(e) => setEmiEnabled(e.target.checked)} />
            Enable Provider-Confirmed EMI
          </label>
          <div className="flex items-end justify-end">
            <Button type="submit">Save Billing Policy</Button>
          </div>
        </form>
      </PulseCard>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <PulseCard title="Verification & OTP Policies" eyebrow="Per-persona mandatory security controls">
          <div className="space-y-2 text-xs">
            {(verificationPoliciesQuery.data ?? []).map((p) => (
              <div key={p.persona} className="rounded-lg border border-[#CBD5E1] p-3 dark:border-[#334155]">
                <p className="font-bold">{p.persona}</p>
                <p className="mt-0.5 text-[#475569] dark:text-[#94A3B8]">
                  Email: {p.require_email_verification ? "Mandatory" : "Optional"} · Mobile: {p.require_mobile_verification ? "Mandatory" : "Optional"} · MFA: {p.require_mfa ? "Mandatory" : "Optional"} · Approval: {p.require_admin_approval ? "Required" : "Auto"}
                </p>
                <p className="text-[#64748B]">
                  OTP Expiry: {p.otp_expiry_minutes}m · Cooldown: {p.otp_resend_cooldown_seconds}s · Max Attempts: {p.otp_max_attempts}
                </p>
              </div>
            ))}
          </div>
        </PulseCard>

        <PulseCard title="Mandates & Promo Usage Audit" eyebrow="Masked instrument references only">
          <div className="space-y-2 text-xs">
            <p className="font-semibold">Mandates: {(mandatesQuery.data ?? []).length} · Promo Redemptions: {(promoRedemptionsQuery.data ?? []).length}</p>
            {(mandatesQuery.data ?? []).slice(0, 5).map((m) => (
              <div key={m.id} className="flex items-center justify-between rounded-lg border border-[#CBD5E1] px-3 py-2 dark:border-[#334155]">
                <span>{m.method_type} · {m.currency} {m.authorized_max_amount}</span>
                <StatusBadge status={m.status} />
              </div>
            ))}
          </div>
        </PulseCard>
      </div>
    </div>
  );
}
