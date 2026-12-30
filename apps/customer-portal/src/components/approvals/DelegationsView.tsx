"use client";

import type {
  ApprovalDelegationResponseDTO,
  Business,
  OrganizationMember,
} from "@socion/ts-types";
import { ApiClientError, Button, PulseCard, StatusBadge, apiRequest } from "@socion/ui";
import { UserCheck } from "lucide-react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
import { useCustomerSessionStore } from "@/store/session";

export function DelegationsView() {
  const { user, accessToken, activeOrgId } = useCustomerSessionStore();
  const queryClient = useQueryClient();
  const authOpts = { accessToken, organizationId: activeOrgId };

  const [delegateUserId, setDelegateUserId] = useState("");
  const [businessId, setBusinessId] = useState("");
  const [startsAt, setStartsAt] = useState("");
  const [endsAt, setEndsAt] = useState("");
  const [reason, setReason] = useState("");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const delegationsQuery = useQuery({
    queryKey: ["approval-delegations", activeOrgId],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () => {
      const res = await apiRequest<ApprovalDelegationResponseDTO[]>(
        "/api/v1/approvals/delegations",
        authOpts
      );
      return Array.isArray(res.data) ? res.data : [];
    },
  });

  const membersQuery = useQuery({
    queryKey: ["approval-members", activeOrgId],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () => {
      const res = await apiRequest<OrganizationMember[]>(
        `/api/v1/organizations/${activeOrgId}/members`,
        authOpts
      );
      return Array.isArray(res.data) ? res.data : [];
    },
  });

  const businessesQuery = useQuery({
    queryKey: ["approval-businesses", activeOrgId],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () => {
      const res = await apiRequest<Business[]>("/api/v1/businesses", authOpts);
      return Array.isArray(res.data) ? res.data : [];
    },
  });

  const createMutation = useMutation({
    mutationFn: async () => {
      return apiRequest<ApprovalDelegationResponseDTO>("/api/v1/approvals/delegations", {
        ...authOpts,
        method: "POST",
        body: {
          delegate_user_id: delegateUserId,
          business_id: businessId || null,
          starts_at: new Date(startsAt).toISOString(),
          ends_at: new Date(endsAt).toISOString(),
          reason: reason.trim() || null,
        },
      });
    },
    onSuccess: async () => {
      setErrorMsg(null);
      setReason("");
      await queryClient.invalidateQueries({ queryKey: ["approval-delegations"] });
    },
    onError: (err) => {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to create delegation.");
    },
  });

  const revokeMutation = useMutation({
    mutationFn: async (id: string) => {
      return apiRequest<ApprovalDelegationResponseDTO>(
        `/api/v1/approvals/delegations/${id}/revoke`,
        { ...authOpts, method: "POST" }
      );
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["approval-delegations"] });
    },
  });

  return (
    <div className="space-y-6 text-xs" data-testid="delegations-view">
      {errorMsg && (
        <div className="rounded border border-[var(--brand-primary)]/40 bg-[#FEE2E2] p-3 font-semibold text-[#991B1B]">
          {errorMsg}
        </div>
      )}

      <PulseCard
        title="Delegate Approval Responsibility"
        eyebrow="Explicitly Authorized · Non-Chaining · Preserves Original Approver"
      
        hint={{
          what: "Displays and manages delegate approval responsibility controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes delegate approval responsibility governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
        <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-4">
          <select
            value={delegateUserId}
            onChange={(e) => setDelegateUserId(e.target.value)}
            data-testid="delegation-delegate-select"
            className="rounded border border-[#CBD5E1] px-3 py-2 dark:border-[#334155] dark:bg-[#0F172A]"
          >
            <option value="">Select Delegate User...</option>
            {(membersQuery.data ?? []).map((m) => (
              <option key={m.user_id} value={m.user_id}>
                {m.user_full_name || m.user_email} ({m.role})
              </option>
            ))}
          </select>
          <select
            value={businessId}
            onChange={(e) => setBusinessId(e.target.value)}
            className="rounded border border-[#CBD5E1] px-3 py-2 dark:border-[#334155] dark:bg-[#0F172A]"
          >
            <option value="">All Businesses</option>
            {(businessesQuery.data ?? []).map((b) => (
              <option key={b.id} value={b.id}>
                {b.name}
              </option>
            ))}
          </select>
          <input
            type="datetime-local"
            value={startsAt}
            onChange={(e) => setStartsAt(e.target.value)}
            aria-label="Delegation Start Date"
            className="rounded border border-[#CBD5E1] px-3 py-2 dark:border-[#334155] dark:bg-[#0F172A]"
          />
          <input
            type="datetime-local"
            value={endsAt}
            onChange={(e) => setEndsAt(e.target.value)}
            aria-label="Delegation End Date"
            className="rounded border border-[#CBD5E1] px-3 py-2 dark:border-[#334155] dark:bg-[#0F172A]"
          />
        </div>
        <div className="mt-3 flex flex-wrap gap-2">
          <input
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            placeholder="Reason (e.g. Out of office Q4 Campaign Week)"
            className="flex-1 rounded border border-[#CBD5E1] px-3 py-2 dark:border-[#334155] dark:bg-[#0F172A]"
          />
          <Button
            disabled={!delegateUserId || !startsAt || !endsAt}
            loading={createMutation.isPending}
            loadingLabel="Authorizing"
            data-testid="delegation-create-btn"
            onClick={() => createMutation.mutate()}
            icon={<UserCheck />}
          >
            Authorize Delegation
          </Button>
        </div>
      </PulseCard>

      <PulseCard title="Delegation History & Active Authorizations"
        hint={{
          what: "Displays and manages delegation history & active authorizations controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes delegation history & active authorizations governance and day-to-day workflow execution.",
        }}
      >
        <div className="space-y-2">
          {(delegationsQuery.data ?? []).map((d) => (
            <div
              key={d.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded border border-[#E2E8F0] p-3 dark:border-[#334155]"
            >
              <div>
                <p className="font-bold">
                  {d.delegator_name || d.delegator_user_id} -&gt;{" "}
                  {d.delegate_name || d.delegate_user_id}
                </p>
                <p className="text-[11px] text-[#6B6257]">
                  Window: {new Date(d.starts_at).toLocaleString()} to{" "}
                  {new Date(d.ends_at).toLocaleString()}
                  {d.reason ? ` · ${d.reason}` : ""}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <StatusBadge status={d.status} />
                {d.status === "ACTIVE" && (
                  <button
                    type="button"
                    onClick={() => revokeMutation.mutate(d.id)}
                    className="rounded border border-[var(--brand-primary)] px-2.5 py-1 font-bold text-[var(--brand-primary)]"
                  >
                    Revoke
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      </PulseCard>
    </div>
  );
}
