"use client";

import { ApiClientError, PulseCard, StatusBadge, apiRequest } from "@socion/ui";
import React, { useState } from "react";
import { useAdminSessionStore } from "@/store/session";

interface RoleSimEntry {
  permission: string;
  allowed: boolean;
}

interface RoleSimResult {
  scope: string;
  role: string;
  granted_count: number;
  total_evaluated: number;
  results: RoleSimEntry[];
}

const ROLE_OPTIONS: Record<"tenant" | "platform" | "business", string[]> = {
  tenant: ["OWNER", "ADMIN", "MANAGER", "MEMBER", "VIEWER"],
  platform: ["SUPER_ADMIN", "SUPPORT", "AUDITOR", "BILLING_ADMIN"],
  business: ["OWNER", "MANAGER", "EDITOR", "ANALYST", "VIEWER"],
};

export function AdminRoleSimulatorSection(): React.ReactElement {
  const accessToken = useAdminSessionStore((s) => s.accessToken);
  const [scope, setScope] = useState<"tenant" | "platform" | "business">("tenant");
  const [role, setRole] = useState("VIEWER");
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [result, setResult] = useState<RoleSimResult | null>(null);

  const handleSimulate = async (): Promise<void> => {
    setLoading(true);
    setErrorMsg(null);
    try {
      const res = await apiRequest<RoleSimResult>("/api/v1/auth/role-simulator", {
        method: "POST",
        accessToken,
        body: JSON.stringify({ scope, role }),
      });
      setResult(res.data);
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Role simulation failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <PulseCard
      title="RBAC Role & Permission Simulator"
      eyebrow="Access Control Preview"
    >
      <div className="space-y-3 text-xs">
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={scope}
            onChange={(e) => {
              const nextScope = e.target.value as "tenant" | "platform" | "business";
              setScope(nextScope);
              setRole(ROLE_OPTIONS[nextScope][0] ?? "VIEWER");
            }}
            className="rounded border bg-transparent px-2.5 py-1.5"
          >
            <option value="tenant">Tenant Scope</option>
            <option value="platform">Platform Scope</option>
            <option value="business">Business Scope</option>
          </select>

          <select
            value={role}
            onChange={(e) => setRole(e.target.value)}
            className="rounded border bg-transparent px-2.5 py-1.5"
          >
            {ROLE_OPTIONS[scope].map((r) => (
              <option key={r} value={r}>
                {r}
              </option>
            ))}
          </select>

          <button
            type="button"
            disabled={loading}
            onClick={() => void handleSimulate()}
            className="rounded bg-[var(--brand-primary)] px-3 py-1.5 font-bold text-white disabled:opacity-50"
          >
            {loading ? "Simulating..." : "Simulate Permissions"}
          </button>
        </div>

        {errorMsg && <p className="text-rose-500">{errorMsg}</p>}

        {result && (
          <div className="space-y-2">
            <div className="flex items-center gap-2">
              <StatusBadge status={`${result.granted_count} / ${result.total_evaluated} GRANTED`} />
              <span className="opacity-75">
                Scope: {result.scope} · Role: {result.role}
              </span>
            </div>
            <div className="grid max-h-64 gap-1.5 overflow-y-auto sm:grid-cols-2 lg:grid-cols-3">
              {result.results.map((entry) => (
                <div
                  key={entry.permission}
                  className="flex items-center justify-between rounded border px-2 py-1"
                >
                  <span className="truncate font-mono text-[11px]">{entry.permission}</span>
                  <StatusBadge status={entry.allowed ? "ALLOW" : "DENY"} />
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </PulseCard>
  );
}
