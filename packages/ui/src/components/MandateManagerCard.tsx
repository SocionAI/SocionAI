"use client";

import React, { useState } from "react";
import type { PaymentMandate } from "@socion/ts-types";
import { apiRequest, ApiClientError } from "../api-client";
import { PulseCard } from "./PulseCard";
import { StatusBadge } from "./StatusBadge";
import { Button } from "./Button";

export function MandateManagerCard({
  mandates,
  accessToken,
  organizationId,
  canManage,
  onChanged,
}: {
  mandates: PaymentMandate[];
  accessToken: string | null;
  organizationId: string | null;
  canManage: boolean;
  onChanged: () => void;
}): React.ReactElement {
  const [busyId, setBusyId] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleRevoke = async (mandateId: string): Promise<void> => {
    setBusyId(mandateId);
    setErrorMsg(null);
    try {
      await apiRequest(`/api/v1/billing/mandates/${mandateId}/revoke`, {
        method: "POST",
        accessToken,
        organizationId,
        body: { reason: "Revoked by customer from Billing Settings" },
      });
      onChanged();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to revoke mandate.");
    } finally {
      setBusyId(null);
    }
  };

  const safeMandates = Array.isArray(mandates) ? mandates : [];

  return (
    <PulseCard title="Recurring Payment Mandates" eyebrow="Authorized Card, UPI AutoPay & Bank e-Mandates">
      {errorMsg && (
        <p role="alert" className="mb-3 text-xs font-medium text-[#DC2626]">
          {errorMsg}
        </p>
      )}
      {safeMandates.length === 0 ? (
        <p className="text-xs text-[#64748B]">
          No recurring payment mandates registered. Renewals use manual invoice payment unless authorized during checkout.
        </p>
      ) : (
        <div className="space-y-3">
          {safeMandates.map((m) => (
            <div
              key={m.id}
              className="flex flex-col justify-between gap-2 rounded-xl border border-[#CBD5E1] p-3 text-xs dark:border-[#334155] sm:flex-row sm:items-center"
            >
              <div>
                <div className="flex items-center gap-2 font-bold">
                  <span>{m.method_type} · {m.payment_provider.toUpperCase()}</span>
                  <StatusBadge status={m.status} />
                </div>
                <p className="mt-0.5 text-[#475569] dark:text-[#94A3B8]">
                  Limit: {m.currency} {m.authorized_max_amount} / {m.frequency}
                  {m.masked_instrument ? ` · ${m.masked_instrument}` : ""}
                  {m.next_debit_date ? ` · Next debit: ${new Date(m.next_debit_date).toLocaleDateString()}` : ""}
                </p>
              </div>
              {canManage && (m.status === "ACTIVE" || m.status === "PENDING") && (
                <Button
                  type="button"
                  variant="secondary"
                  loading={busyId === m.id}
                  onClick={() => void handleRevoke(m.id)}
                >
                  Revoke Authorization
                </Button>
              )}
            </div>
          ))}
        </div>
      )}
    </PulseCard>
  );
}
