"use client";

import type { WhatsAppContact } from "@socion/ts-types";
import { ApiClientError, PulseCard, StatusBadge, apiRequest, resolveApiBaseUrl } from "@socion/ui";
import React, { useMemo, useState } from "react";

interface WhatsAppOptOutManagerProps {
  accessToken: string | null;
  activeOrgId: string | null;
  contacts: WhatsAppContact[];
  onRefresh: () => Promise<void>;
  onFeedback: (msg: string | null) => void;
  onError: (msg: string | null) => void;
}

export function WhatsAppOptOutManager({
  accessToken,
  activeOrgId,
  contacts,
  onRefresh,
  onFeedback,
  onError,
}: WhatsAppOptOutManagerProps): React.ReactElement {
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<"ALL" | "OPTED_OUT" | "OPTED_IN" | "PENDING">(
    "OPTED_OUT"
  );
  const [auditReason, setAuditReason] = useState("Verified customer preference update");
  const [busyId, setBusyId] = useState<string | null>(null);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return contacts.filter((c) => {
      if (statusFilter !== "ALL" && c.opt_in_status !== statusFilter) return false;
      if (!q) return true;
      return (
        c.phone_e164.toLowerCase().includes(q) ||
        (c.profile_name ?? "").toLowerCase().includes(q) ||
        (c.opt_out_reason ?? "").toLowerCase().includes(q)
      );
    });
  }, [contacts, search, statusFilter]);

  const handleToggleOpt = async (
    contact: WhatsAppContact,
    nextStatus: "OPTED_IN" | "OPTED_OUT"
  ): Promise<void> => {
    setBusyId(contact.id);
    onError(null);
    try {
      await apiRequest(`/api/v1/integrations/whatsapp/contacts/${contact.id}/opt-status`, {
        method: "PATCH",
        accessToken,
        organizationId: activeOrgId,
        body: { opt_in_status: nextStatus, reason: auditReason.trim() || "MANUAL_OPERATOR_UPDATE" },
      });
      onFeedback(`${contact.phone_e164} updated to ${nextStatus}.`);
      await onRefresh();
    } catch (err) {
      onError(err instanceof ApiClientError ? err.message : "Failed to update opt-in status.");
    } finally {
      setBusyId(null);
    }
  };

  const handleExport = async (): Promise<void> => {
    try {
      const resp = await fetch(
        `${resolveApiBaseUrl()}/api/v1/integrations/whatsapp/opt-outs/export`,
        {
          credentials: "include",
          headers: {
            ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
            ...(activeOrgId ? { "X-Organization-Id": activeOrgId } : {}),
          },
        }
      );
      if (!resp.ok) throw new Error("Export failed");
      const blob = await resp.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "whatsapp_opt_outs.csv";
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      onError("Failed to export opt-out list CSV.");
    }
  };

  return (
    <PulseCard
      eyebrow="Compliance & Blacklist"
      title="Unsubscribe / Opt-Out Manager"
      actions={
        <button
          type="button"
          data-testid="wa-optout-export-btn"
          onClick={() => void handleExport()}
          className="rounded-[6px] bg-[var(--brand-ink)] px-3 py-1.5 text-xs font-bold text-white hover:bg-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)]"
        >
          Export Opt-Outs CSV
        </button>
      }
      hint={{
        what: "Manages STOP/UNSUBSCRIBE opt-outs, manual blacklist entries, and audited re-opt-in requests.",
        when: "Auto-updates whenever inbound STOP/START keywords arrive via webhook.",
        why: "Prevents unsolicited marketing sends and protects WhatsApp Business quality ratings.",
      }}
    >
      <div className="mb-3 grid grid-cols-1 gap-2 sm:grid-cols-3">
        <input
          type="text"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search phone, name, or reason..."
          className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-1.5 text-xs dark:border-white/20 dark:bg-[#1E293B]"
        />
        <select
          value={statusFilter}
          onChange={(e) =>
            setStatusFilter(e.target.value as "ALL" | "OPTED_OUT" | "OPTED_IN" | "PENDING")
          }
          className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-1.5 text-xs dark:border-white/20 dark:bg-[#1E293B]"
        >
          <option value="OPTED_OUT">Opted-Out (Blacklist)</option>
          <option value="OPTED_IN">Opted-In</option>
          <option value="PENDING">Pending Consent</option>
          <option value="ALL">All Contacts</option>
        </select>
        <input
          type="text"
          value={auditReason}
          onChange={(e) => setAuditReason(e.target.value)}
          placeholder="Audit reason for status change"
          className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-1.5 text-xs dark:border-white/20 dark:bg-[#1E293B]"
        />
      </div>

      <div className="max-h-60 space-y-1.5 overflow-y-auto">
        {filtered.length === 0 ? (
          <p className="rounded border border-dashed border-[var(--brand-ink)]/20 p-3 text-center text-xs opacity-70">
            No contacts match the selected consent filter.
          </p>
        ) : (
          filtered.map((c) => (
            <div
              key={c.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-[6px] border border-[var(--brand-ink)]/10 px-3 py-2 text-xs dark:border-white/10"
            >
              <div>
                <p className="font-bold">
                  {c.profile_name || "Unnamed"} <span className="font-mono opacity-75">{c.phone_e164}</span>
                </p>
                {c.opt_out_reason && (
                  <p className="text-[10px] text-red-600 dark:text-red-400">
                    Reason: {c.opt_out_reason}
                  </p>
                )}
              </div>
              <div className="flex items-center gap-2">
                <StatusBadge status={c.opt_in_status} />
                {c.opt_in_status === "OPTED_OUT" ? (
                  <button
                    type="button"
                    disabled={busyId === c.id}
                    onClick={() => void handleToggleOpt(c, "OPTED_IN")}
                    className="rounded bg-emerald-600 px-2 py-1 text-[10px] font-bold text-white disabled:opacity-50"
                  >
                    Re-Opt-In
                  </button>
                ) : (
                  <button
                    type="button"
                    disabled={busyId === c.id}
                    onClick={() => void handleToggleOpt(c, "OPTED_OUT")}
                    className="rounded bg-red-600 px-2 py-1 text-[10px] font-bold text-white disabled:opacity-50"
                  >
                    Unsubscribe
                  </button>
                )}
              </div>
            </div>
          ))
        )}
      </div>
    </PulseCard>
  );
}
