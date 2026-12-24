"use client";

import { PulseCard, apiRequest } from "@damco/ui";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Code2, FileArchive, KeyRound, Palette, ShieldAlert, Webhook } from "lucide-react";
import React, { useState } from "react";
import { useAdminSessionStore } from "@/store/session";
import { AdminEngagementOpsSection } from "./AdminEngagementOpsSection";

interface RoleSimDTO {
  role: string;
  found: boolean;
  permissions: string[];
  permission_count?: number;
}

interface ApiKeyDTO {
  id: string;
  name: string;
  key_prefix: string;
  scopes: string[];
  status: string;
}

interface WebhookDTO {
  id: string;
  name: string;
  target_url: string;
  events: string[];
  is_active: boolean;
}

interface RetentionPolicyDTO {
  id: string;
  resource_type: string;
  retention_days: number;
  archive_enabled: boolean;
  status: string;
}

interface ComplianceExportDTO {
  id: string;
  export_type: string;
  status: string;
  record_count: number;
  created_at: string;
}

export function AdminEcosystemGovernancePanel(): React.ReactElement {
  const accessToken = useAdminSessionStore((s) => s.accessToken);
  const queryClient = useQueryClient();

  const [subTab, setSubTab] = useState<"simulator" | "developer" | "whitelabel" | "compliance">("simulator");
  const [simRole, setSimRole] = useState("ORG_ADMIN");

  const [keyName, setKeyName] = useState("");
  const [createdSecret, setCreatedSecret] = useState<string | null>(null);
  const [hookName, setHookName] = useState("");
  const [hookUrl, setHookUrl] = useState("");

  const [brandName, setBrandName] = useState("");
  const [customDomain, setCustomDomain] = useState("");
  const [primaryColor, setPrimaryColor] = useState("#E32200");

  const [resType, setResType] = useState("AUDIT_LOGS");
  const [retDays, setRetDays] = useState("365");

  const simQuery = useQuery({
    queryKey: ["admin-role-sim", simRole],
    enabled: Boolean(accessToken),
    queryFn: async () =>
      (await apiRequest<RoleSimDTO>(`/api/v1/platform/admin/role-simulator?role=${encodeURIComponent(simRole)}`, { accessToken })).data,
    retry: false,
  });

  const keysQuery = useQuery({
    queryKey: ["admin-dev-keys"],
    enabled: Boolean(accessToken),
    queryFn: async () => (await apiRequest<ApiKeyDTO[]>("/api/v1/platform/developer/api-keys", { accessToken })).data,
    retry: false,
  });

  const hooksQuery = useQuery({
    queryKey: ["admin-dev-hooks"],
    enabled: Boolean(accessToken),
    queryFn: async () => (await apiRequest<WebhookDTO[]>("/api/v1/platform/developer/webhooks", { accessToken })).data,
    retry: false,
  });

  const retentionQuery = useQuery({
    queryKey: ["admin-compliance-retention"],
    enabled: Boolean(accessToken),
    queryFn: async () => (await apiRequest<RetentionPolicyDTO[]>("/api/v1/platform/compliance/retention", { accessToken })).data,
    retry: false,
  });

  const exportsQuery = useQuery({
    queryKey: ["admin-compliance-exports"],
    enabled: Boolean(accessToken),
    queryFn: async () => (await apiRequest<ComplianceExportDTO[]>("/api/v1/platform/compliance/exports", { accessToken })).data,
    retry: false,
  });

  const createKeyMutation = useMutation({
    mutationFn: async () =>
      (
        await apiRequest<{ plain_secret_once: string }>("/api/v1/platform/developer/api-keys", {
          method: "POST",
          accessToken,
          body: { name: keyName },
        })
      ).data,
    onSuccess: (res) => {
      setKeyName("");
      setCreatedSecret(res.plain_secret_once);
      void queryClient.invalidateQueries({ queryKey: ["admin-dev-keys"] });
    },
  });

  const createHookMutation = useMutation({
    mutationFn: async () =>
      apiRequest("/api/v1/platform/developer/webhooks", {
        method: "POST",
        accessToken,
        body: { name: hookName, target_url: hookUrl },
      }),
    onSuccess: () => {
      setHookName("");
      setHookUrl("");
      void queryClient.invalidateQueries({ queryKey: ["admin-dev-hooks"] });
    },
  });

  const saveWhitelabelMutation = useMutation({
    mutationFn: async () =>
      apiRequest("/api/v1/platform/whitelabel", {
        method: "PUT",
        accessToken,
        body: { brand_name: brandName, custom_domain: customDomain || null, primary_color: primaryColor },
      }),
  });

  const createRetentionMutation = useMutation({
    mutationFn: async () =>
      apiRequest("/api/v1/platform/compliance/retention", {
        method: "POST",
        accessToken,
        body: { resource_type: resType, retention_days: Number(retDays || 365), archive_enabled: true },
      }),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["admin-compliance-retention"] }),
  });

  const triggerExportMutation = useMutation({
    mutationFn: async () =>
      apiRequest("/api/v1/platform/compliance/exports", {
        method: "POST",
        accessToken,
        body: { export_type: "GDPR_FULL" },
      }),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["admin-compliance-exports"] }),
  });

  return (
    <div className="space-y-6" data-testid="admin-ecosystem-governance-panel">
      <PulseCard
        variant="hero"
        eyebrow="ENTERPRISE ECOSYSTEM & COMPLIANCE"
        title="Role Simulator, Developer Portal, White-Label & Retention"
      >
        <div className="flex flex-wrap gap-2">
          {[
            { id: "simulator" as const, label: "Role Simulator", icon: <ShieldAlert className="h-3.5 w-3.5" /> },
            { id: "developer" as const, label: "Developer API & Webhooks", icon: <Code2 className="h-3.5 w-3.5" /> },
            { id: "whitelabel" as const, label: "White-Label Config", icon: <Palette className="h-3.5 w-3.5" /> },
            { id: "compliance" as const, label: "Retention & Exports", icon: <FileArchive className="h-3.5 w-3.5" /> },
          ].map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => setSubTab(t.id)}
              className={`inline-flex items-center gap-1.5 rounded-[6px] px-3 py-1.5 text-xs font-bold uppercase tracking-wider transition-colors ${
                subTab === t.id
                  ? "bg-[#E32200] text-white"
                  : "bg-[#FBEEDB] text-[#100D08] hover:bg-[#100D08] hover:text-white dark:bg-[#26201A] dark:text-white"
              }`}
            >
              {t.icon}
              {t.label}
            </button>
          ))}
        </div>
      </PulseCard>

      {subTab === "simulator" && (
        <PulseCard title="RBAC Permission Simulator" eyebrow="READ-ONLY PREVIEW">
          <div className="space-y-4">
            <select
              aria-label="Simulate Role"
              value={simRole}
              onChange={(e) => setSimRole(e.target.value)}
              className="rounded-[6px] border border-[#100D08]/20 px-3 py-2 text-xs font-bold dark:border-white/20 dark:bg-[#181410]"
            >
              <option value="ORG_OWNER">ORG_OWNER</option>
              <option value="ORG_ADMIN">ORG_ADMIN</option>
              <option value="MARKETING_MANAGER">MARKETING_MANAGER</option>
              <option value="CONTENT_CREATOR">CONTENT_CREATOR</option>
              <option value="ANALYST">ANALYST</option>
              <option value="VIEWER">VIEWER</option>
            </select>
            {simQuery.data ? (
              <div className="space-y-2">
                <p className="text-xs font-bold">
                  Effective Permissions for <span className="text-[#E32200]">{simQuery.data.role}</span> (
                  {simQuery.data.permissions.length})
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {simQuery.data.permissions.map((perm) => (
                    <span
                      key={perm}
                      className="rounded border border-[#100D08]/15 bg-[#FAF8F5] px-2 py-1 text-[11px] font-semibold dark:border-white/15 dark:bg-[#26201A]"
                    >
                      {perm}
                    </span>
                  ))}
                </div>
              </div>
            ) : null}
          </div>
        </PulseCard>
      )}

      {subTab === "developer" && (
        <div className="grid gap-6 lg:grid-cols-2">
          <PulseCard title="Scoped API Keys" eyebrow="SHA-256 HASHED">
            <div className="space-y-3">
              <div className="flex gap-2">
                <input type="text" value={keyName} onChange={(e) => setKeyName(e.target.value)} placeholder="Key Name (e.g., CI Pipeline)" className="flex-1 rounded-[6px] border border-[#100D08]/20 px-3 py-2 text-xs dark:border-white/20 dark:bg-[#181410]" />
                <button type="button" disabled={keyName.trim().length < 2} onClick={() => createKeyMutation.mutate()} className="inline-flex items-center gap-1 rounded-[6px] bg-[#E32200] px-3 py-2 text-xs font-bold text-white disabled:opacity-50">
                  <KeyRound className="h-3.5 w-3.5" /> Issue Key
                </button>
              </div>
              {createdSecret ? (
                <div className="rounded border border-amber-500 bg-amber-50 p-2 text-xs font-mono text-amber-900 dark:bg-amber-950/50 dark:text-amber-200">
                  Copy now (shown once): {createdSecret}
                </div>
              ) : null}
              <div className="space-y-1.5">
                {(keysQuery.data ?? []).map((k) => (
                  <div key={k.id} className="flex items-center justify-between rounded border border-[#100D08]/10 px-3 py-2 text-xs dark:border-white/10">
                    <span className="font-bold">{k.name}</span>
                    <span className="font-mono opacity-70">{k.key_prefix}…</span>
                  </div>
                ))}
              </div>
            </div>
          </PulseCard>
          <PulseCard title="Webhook Subscriptions" eyebrow="SSRF-GUARDED">
            <div className="space-y-3">
              <input type="text" value={hookName} onChange={(e) => setHookName(e.target.value)} placeholder="Webhook Name" className="w-full rounded-[6px] border border-[#100D08]/20 px-3 py-2 text-xs dark:border-white/20 dark:bg-[#181410]" />
              <input type="url" value={hookUrl} onChange={(e) => setHookUrl(e.target.value)} placeholder="https://example.com/webhooks/gbs" className="w-full rounded-[6px] border border-[#100D08]/20 px-3 py-2 text-xs dark:border-white/20 dark:bg-[#181410]" />
              <button type="button" disabled={hookName.trim().length < 2 || !hookUrl.trim()} onClick={() => createHookMutation.mutate()} className="inline-flex items-center gap-1 rounded-[6px] bg-[#100D08] px-3 py-2 text-xs font-bold text-white hover:bg-[#E32200] dark:bg-white dark:text-[#100D08]">
                <Webhook className="h-3.5 w-3.5" /> Add Webhook
              </button>
              <div className="space-y-1.5">
                {(hooksQuery.data ?? []).map((h) => (
                  <div key={h.id} className="rounded border border-[#100D08]/10 px-3 py-2 text-xs dark:border-white/10">
                    <p className="font-bold">{h.name}</p>
                    <p className="truncate opacity-70">{h.target_url}</p>
                  </div>
                ))}
              </div>
            </div>
          </PulseCard>
        </div>
      )}

      {subTab === "whitelabel" && (
        <PulseCard title="Tenant White-Label Configuration" eyebrow="BRANDING">
          <div className="grid gap-3 sm:grid-cols-3">
            <input type="text" value={brandName} onChange={(e) => setBrandName(e.target.value)} placeholder="Brand Name" className="rounded-[6px] border border-[#100D08]/20 px-3 py-2 text-xs dark:border-white/20 dark:bg-[#181410]" />
            <input type="text" value={customDomain} onChange={(e) => setCustomDomain(e.target.value)} placeholder="portal.clientdomain.com" className="rounded-[6px] border border-[#100D08]/20 px-3 py-2 text-xs dark:border-white/20 dark:bg-[#181410]" />
            <input type="text" value={primaryColor} onChange={(e) => setPrimaryColor(e.target.value)} placeholder="#E32200" className="rounded-[6px] border border-[#100D08]/20 px-3 py-2 text-xs dark:border-white/20 dark:bg-[#181410]" />
          </div>
          <button type="button" disabled={brandName.trim().length < 2} onClick={() => saveWhitelabelMutation.mutate()} className="mt-3 rounded-[6px] bg-[#E32200] px-4 py-2 text-xs font-bold text-white disabled:opacity-50">
            Save White-Label Config
          </button>
        </PulseCard>
      )}

      {subTab === "compliance" && (
        <div className="grid gap-6 lg:grid-cols-2">
          <PulseCard title="Data Retention Policies" eyebrow="AUTOMATED ARCHIVAL">
            <div className="space-y-3">
              <div className="flex gap-2">
                <input type="text" value={resType} onChange={(e) => setResType(e.target.value)} placeholder="Resource Type" className="flex-1 rounded-[6px] border border-[#100D08]/20 px-3 py-2 text-xs dark:border-white/20 dark:bg-[#181410]" />
                <input type="number" value={retDays} onChange={(e) => setRetDays(e.target.value)} placeholder="Days" className="w-24 rounded-[6px] border border-[#100D08]/20 px-3 py-2 text-xs dark:border-white/20 dark:bg-[#181410]" />
                <button type="button" onClick={() => createRetentionMutation.mutate()} className="rounded-[6px] bg-[#E32200] px-3 py-2 text-xs font-bold text-white">
                  Add Policy
                </button>
              </div>
              <div className="space-y-1.5">
                {(retentionQuery.data ?? []).map((p) => (
                  <div key={p.id} className="flex items-center justify-between rounded border border-[#100D08]/10 px-3 py-2 text-xs dark:border-white/10">
                    <span className="font-bold">{p.resource_type}</span>
                    <span>{p.retention_days} days • {p.status}</span>
                  </div>
                ))}
              </div>
            </div>
          </PulseCard>
          <PulseCard title="Compliance Export Jobs" eyebrow="GDPR / AUDIT">
            <div className="space-y-3">
              <button type="button" onClick={() => triggerExportMutation.mutate()} className="rounded-[6px] bg-[#100D08] px-4 py-2 text-xs font-bold text-white hover:bg-[#E32200] dark:bg-white dark:text-[#100D08]">
                Generate GDPR Compliance Export
              </button>
              <div className="space-y-1.5">
                {(exportsQuery.data ?? []).map((e) => (
                  <div key={e.id} className="flex items-center justify-between rounded border border-[#100D08]/10 px-3 py-2 text-xs dark:border-white/10">
                    <span className="font-bold">{e.export_type}</span>
                    <span>{e.status}</span>
                  </div>
                ))}
              </div>
            </div>
          </PulseCard>
        </div>
      )}

      <AdminEngagementOpsSection />
    </div>
  );
}
