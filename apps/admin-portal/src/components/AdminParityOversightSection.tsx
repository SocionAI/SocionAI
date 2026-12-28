"use client";

import { PulseCard, StatusBadge, apiRequest } from "@socion/ui";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Key, ShieldCheck, Wallet } from "lucide-react";
import React, { useState } from "react";
import { useAdminSessionStore } from "@/store/session";

export function AdminParityOversightSection(): React.ReactElement {
  const accessToken = useAdminSessionStore((s) => s.accessToken);
  const user = useAdminSessionStore((s) => s.user);
  const queryClient = useQueryClient();
  const [seatLimit, setSeatLimit] = useState("25");
  const [taxName, setTaxName] = useState("");
  const [notice, setNotice] = useState<string | null>(null);

  const licensesQ = useQuery({
    queryKey: ["admin-licenses", accessToken],
    enabled: Boolean(user),
    queryFn: async () => (await apiRequest<Array<{ id: string; seat_limit: number; status: string }>>("/api/v1/ecosystem/billing/licenses", { accessToken })).data,
  });

  const upgradesQ = useQuery({
    queryKey: ["admin-upgrades", accessToken],
    enabled: Boolean(user),
    queryFn: async () => (await apiRequest<Array<{ id: string; requested_tier: string; status: string }>>("/api/v1/ecosystem/billing/upgrade-requests", { accessToken })).data,
  });

  const taxRulesQ = useQuery({
    queryKey: ["admin-tax-rules", accessToken],
    enabled: Boolean(user),
    queryFn: async () => (await apiRequest<Array<{ id: string; name: string; country_code: string; is_active: boolean }>>("/api/v1/ecosystem/billing/tax-rules", { accessToken })).data,
  });

  const createLicense = useMutation({
    mutationFn: async () =>
      (await apiRequest("/api/v1/ecosystem/billing/licenses", {
        method: "POST",
        accessToken,
        body: { seat_limit: Number(seatLimit) || 25 },
      })).data,
    onSuccess: () => {
      setNotice("Enterprise license issued.");
      void queryClient.invalidateQueries({ queryKey: ["admin-licenses"] });
    },
  });

  const createTaxRule = useMutation({
    mutationFn: async () =>
      (await apiRequest("/api/v1/ecosystem/billing/tax-rules", {
        method: "POST",
        accessToken,
        body: { name: taxName.trim(), country_code: "US", priority: 1 },
      })).data,
    onSuccess: () => {
      setTaxName("");
      setNotice("Tax rule created.");
      void queryClient.invalidateQueries({ queryKey: ["admin-tax-rules"] });
    },
  });

  return (
    <div className="space-y-4 pt-2">
      {notice && (
        <div className="rounded-[6px] border border-[var(--brand-primary)]/30 bg-[var(--brand-primary)]/5 px-3 py-2 text-xs font-medium text-[var(--brand-ink)] dark:text-white">
          {notice}
        </div>
      )}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <PulseCard title="Enterprise Licenses" eyebrow="LICENSING">
          <div className="space-y-3">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                createLicense.mutate();
              }}
              className="flex gap-2"
            >
              <input
                type="number"
                min={1}
                value={seatLimit}
                onChange={(e) => setSeatLimit(e.target.value)}
                className="w-24 rounded-[6px] border border-[var(--brand-ink)]/15 bg-transparent px-2.5 py-1.5 text-xs outline-none focus:border-[var(--brand-primary)] dark:border-white/15"
              />
              <button
                type="submit"
                disabled={createLicense.isPending}
                className="inline-flex items-center gap-1 rounded-[6px] bg-[var(--brand-ink)] px-3 py-1.5 text-xs font-bold text-white hover:bg-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)]"
              >
                <Key className="h-3.5 w-3.5" />
                Issue License
              </button>
            </form>
            <div className="max-h-36 space-y-1.5 overflow-y-auto text-xs">
              {(licensesQ.data ?? []).map((l) => (
                <div key={l.id} className="flex items-center justify-between rounded border border-[var(--brand-ink)]/10 px-2.5 py-1.5 dark:border-white/10">
                  <span className="font-semibold">{l.seat_limit} seats</span>
                  <StatusBadge status={l.status} />
                </div>
              ))}
            </div>
          </div>
        </PulseCard>

        <PulseCard title="Upgrade Requests" eyebrow="SUBSCRIPTIONS">
          <div className="max-h-44 space-y-1.5 overflow-y-auto text-xs">
            {(upgradesQ.data ?? []).length === 0 ? (
              <p className="text-[#475569]">
                <Wallet className="mr-1.5 inline h-3.5 w-3.5 text-[var(--brand-primary)]" />
                No pending upgrade requests.
              </p>
            ) : (
              (upgradesQ.data ?? []).map((u) => (
                <div key={u.id} className="flex items-center justify-between rounded border border-[var(--brand-ink)]/10 px-2.5 py-1.5 dark:border-white/10">
                  <span className="font-semibold">{u.requested_tier}</span>
                  <StatusBadge status={u.status} />
                </div>
              ))
            )}
          </div>
        </PulseCard>

        <PulseCard title="Tax Rules & Compliance" eyebrow="FINANCE OPS">
          <div className="space-y-3">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (!taxName.trim()) return;
                createTaxRule.mutate();
              }}
              className="flex gap-2"
            >
              <input
                type="text"
                value={taxName}
                onChange={(e) => setTaxName(e.target.value)}
                placeholder="Tax rule name..."
                className="flex-1 rounded-[6px] border border-[var(--brand-ink)]/15 bg-transparent px-2.5 py-1.5 text-xs outline-none focus:border-[var(--brand-primary)] dark:border-white/15"
              />
              <button
                type="submit"
                disabled={!taxName.trim() || createTaxRule.isPending}
                className="inline-flex items-center gap-1 rounded-[6px] bg-[var(--brand-ink)] px-3 py-1.5 text-xs font-bold text-white hover:bg-[var(--brand-primary)] disabled:opacity-50 dark:bg-white dark:text-[var(--brand-ink)]"
              >
                <ShieldCheck className="h-3.5 w-3.5" />
                Add
              </button>
            </form>
            <div className="max-h-36 space-y-1.5 overflow-y-auto text-xs">
              {(taxRulesQ.data ?? []).map((r) => (
                <div key={r.id} className="flex items-center justify-between rounded border border-[var(--brand-ink)]/10 px-2.5 py-1.5 dark:border-white/10">
                  <span className="font-semibold">{r.name} ({r.country_code})</span>
                  <StatusBadge status={r.is_active ? "ACTIVE" : "PAUSED"} />
                </div>
              ))}
            </div>
          </div>
        </PulseCard>
      </div>
    </div>
  );
}
