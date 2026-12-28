"use client";

import type { AiAdminOverviewDTO } from "@socion/ts-types";
import { ApiClientError, DataTable, PulseCard, StatusBadge, apiRequest } from "@socion/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
import { useAdminSessionStore } from "@/store/session";

export function AiGovernancePanel(): React.ReactElement {
  const accessToken = useAdminSessionStore((s) => s.accessToken);
  const user = useAdminSessionStore((s) => s.user);
  const activeOrgId = useAdminSessionStore((s) => s.activeOrgId);
  const queryClient = useQueryClient();

  const [editingProvider, setEditingProvider] = useState<string | null>(null);
  const [apiKeyInput, setApiKeyInput] = useState("");
  const [priorityInput, setPriorityInput] = useState("10");
  const [timeoutInput, setTimeoutInput] = useState("20");
  const [rpmInput, setRpmInput] = useState("60");
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [testingKey, setTestingKey] = useState<string | null>(null);

  const overviewQuery = useQuery({
    queryKey: ["admin-ai-governance-overview", user?.id],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () =>
      (
        await apiRequest<AiAdminOverviewDTO>("/api/v1/ai/admin/overview", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const data = overviewQuery.data;

  const handleToggleProvider = async (providerKey: string, currentActive: boolean): Promise<void> => {
    setFeedback(null);
    setErrorMsg(null);
    try {
      await apiRequest(`/api/v1/ai/admin/providers/${providerKey}`, {
        method: "PUT",
        accessToken,
        includeIdempotencyKey: true,
        body: { is_active: !currentActive },
      });
      setFeedback(`Updated '${providerKey}' enabled=${String(!currentActive)}.`);
      await queryClient.invalidateQueries({ queryKey: ["admin-ai-governance-overview"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed updating provider.");
    }
  };

  const handleSaveProviderConfig = async (e: React.FormEvent<HTMLFormElement>): Promise<void> => {
    e.preventDefault();
    if (!editingProvider) return;
    setFeedback(null);
    setErrorMsg(null);
    try {
      await apiRequest(`/api/v1/ai/admin/providers/${editingProvider}`, {
        method: "PUT",
        accessToken,
        includeIdempotencyKey: true,
        body: {
          default_priority: Number(priorityInput),
          default_timeout_seconds: Number(timeoutInput),
          default_rate_limit_rpm: Number(rpmInput),
          platform_api_key: apiKeyInput.trim() || null,
        },
      });
      setFeedback(`Saved platform configuration for '${editingProvider}'.`);
      setEditingProvider(null);
      setApiKeyInput("");
      await queryClient.invalidateQueries({ queryKey: ["admin-ai-governance-overview"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed saving configuration.");
    }
  };

  const handleClearVaultKey = async (providerKey: string): Promise<void> => {
    setFeedback(null);
    setErrorMsg(null);
    try {
      await apiRequest(`/api/v1/ai/admin/providers/${providerKey}`, {
        method: "PUT",
        accessToken,
        includeIdempotencyKey: true,
        body: { clear_platform_api_key: true },
      });
      setFeedback(`Cleared admin vault key for '${providerKey}'.`);
      await queryClient.invalidateQueries({ queryKey: ["admin-ai-governance-overview"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed clearing key.");
    }
  };

  const handleTestProvider = async (providerKey: string): Promise<void> => {
    setTestingKey(providerKey);
    setFeedback(null);
    setErrorMsg(null);
    try {
      const res = await apiRequest<{
        provider_key: string;
        healthy: boolean;
        status: string;
        sanitized_message: string;
      }>(`/api/v1/ai/admin/providers/${providerKey}/test`, {
        method: "POST",
        accessToken,
        includeIdempotencyKey: true,
      });
      setFeedback(
        `${providerKey} probe: ${res.data.status} — ${res.data.sanitized_message}`
      );
      await queryClient.invalidateQueries({ queryKey: ["admin-ai-governance-overview"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Provider health probe failed.");
    } finally {
      setTestingKey(null);
    }
  };

  const handleSetDefaultModel = async (
    modelId: string,
    isActive: boolean,
    makeDefault: boolean
  ): Promise<void> => {
    setFeedback(null);
    setErrorMsg(null);
    try {
      await apiRequest(`/api/v1/ai/admin/models/${modelId}`, {
        method: "PUT",
        accessToken,
        includeIdempotencyKey: true,
        body: {
          is_active: isActive,
          is_default_for_modality: makeDefault,
        },
      });
      setFeedback("Updated model registry settings.");
      await queryClient.invalidateQueries({ queryKey: ["admin-ai-governance-overview"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed updating model.");
    }
  };

  return (
    <div className="space-y-6" data-testid="admin-ai-governance-panel">
      <PulseCard
        title="Platform AI Gateway, Provider Configuration & Governance"
        eyebrow="Multi-Vendor Model Registry · AES-256-GCM Encrypted Platform Keys"
        variant="hero"
        data-testid="admin-ai-summary-card"
        actions={<StatusBadge status={data?.sandbox_mode ? "DRAFT" : "ACTIVE"} />}
      
        hint={{
          what: "Displays and manages platform ai gateway, provider configuration & governance controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes platform ai gateway, provider configuration & governance governance and day-to-day workflow execution.",
        }}
      >
        {feedback && (
          <p className="mb-4 rounded bg-[#E6F4EA] px-3 py-2 text-xs font-bold text-[#137333]">
            {feedback}
          </p>
        )}
        {errorMsg && (
          <p className="mb-4 rounded bg-[var(--brand-primary)] px-3 py-2 text-xs font-bold text-white">
            {errorMsg}
          </p>
        )}

        {overviewQuery.isLoading ? (
          <p className="text-sm text-[#4A433D] dark:text-[#A39B93]">
            Loading global AI provider registry and model capabilities...
          </p>
        ) : overviewQuery.isError ? (
          <p className="text-sm text-[var(--brand-primary)]">
            Failed to load platform AI overview. Ensure administrator privileges are active.
          </p>
        ) : data ? (
          <div className="space-y-6">
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
              <div className="rounded-[6px] border border-[#CBD5E1] bg-white p-4 dark:border-[#334155] dark:bg-[var(--brand-ink)]">
                <p className="text-xs font-semibold uppercase text-[#756D65]">Total Requests</p>
                <p
                  className="mt-1 text-2xl font-bold text-[var(--brand-ink)] dark:text-white"
                  data-testid="admin-ai-total-requests"
                >
                  {data.platform_usage_totals.total_requests}
                </p>
              </div>
              <div className="rounded-[6px] border border-[#CBD5E1] bg-white p-4 dark:border-[#334155] dark:bg-[var(--brand-ink)]">
                <p className="text-xs font-semibold uppercase text-[#756D65]">
                  Total Settled Tokens
                </p>
                <p className="mt-1 text-2xl font-bold text-[var(--brand-ink)] dark:text-white">
                  {data.platform_usage_totals.total_tokens.toLocaleString()}
                </p>
              </div>
              <div className="rounded-[6px] border border-[#CBD5E1] bg-white p-4 dark:border-[#334155] dark:bg-[var(--brand-ink)]">
                <p className="text-xs font-semibold uppercase text-[#756D65]">Images Generated</p>
                <p className="mt-1 text-2xl font-bold text-[var(--brand-ink)] dark:text-white">
                  {data.platform_usage_totals.total_images}
                </p>
              </div>
              <div className="rounded-[6px] border border-[#CBD5E1] bg-white p-4 dark:border-[#334155] dark:bg-[var(--brand-ink)]">
                <p className="text-xs font-semibold uppercase text-[#756D65]">
                  Environment & Routing
                </p>
                <p className="mt-1 text-sm font-bold text-[var(--brand-ink)] dark:text-white">
                  {data.environment_tier ?? "DEV"} ·{" "}
                  {data.sandbox_mode
                    ? "Deterministic Sandbox Fallback Active"
                    : "Production Vendor Keys Enforced"}
                </p>
              </div>
            </div>

            {editingProvider && (
              <form
                onSubmit={(e) => void handleSaveProviderConfig(e)}
                className="rounded-[8px] border border-[var(--brand-primary)] bg-white p-4 text-xs dark:bg-[var(--brand-ink)]"
              >
                <h4 className="font-bold uppercase">
                  Configure Platform Provider: {editingProvider}
                </h4>
                <div className="mt-3 grid gap-3 sm:grid-cols-4">
                  <div className="sm:col-span-2">
                    <label className="mb-1 block font-bold">
                      Platform API Key (Encrypted at rest; never displayed after save)
                    </label>
                    <input
                      type="password"
                      value={apiKeyInput}
                      onChange={(e) => setApiKeyInput(e.target.value)}
                      placeholder="Leave blank to keep existing key"
                      className="w-full rounded border px-2.5 py-1.5"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block font-bold">Priority</label>
                    <input
                      type="number"
                      min={1}
                      max={1000}
                      value={priorityInput}
                      onChange={(e) => setPriorityInput(e.target.value)}
                      className="w-full rounded border px-2.5 py-1.5"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block font-bold">Timeout (s) / RPM</label>
                    <div className="flex gap-2">
                      <input
                        type="number"
                        min={2}
                        max={120}
                        value={timeoutInput}
                        onChange={(e) => setTimeoutInput(e.target.value)}
                        className="w-1/2 rounded border px-2 py-1.5"
                      />
                      <input
                        type="number"
                        min={1}
                        max={60000}
                        value={rpmInput}
                        onChange={(e) => setRpmInput(e.target.value)}
                        className="w-1/2 rounded border px-2 py-1.5"
                      />
                    </div>
                  </div>
                </div>
                <div className="mt-3 flex gap-2">
                  <button
                    type="submit"
                    className="rounded bg-[var(--brand-primary)] px-3 py-1.5 font-bold text-white"
                  >
                    Save Encrypted Config
                  </button>
                  <button
                    type="button"
                    onClick={() => setEditingProvider(null)}
                    className="rounded border px-3 py-1.5 font-bold"
                  >
                    Cancel
                  </button>
                </div>
              </form>
            )}

            <div>
              <h3 className="mb-3 text-sm font-bold uppercase tracking-wider text-[var(--brand-ink)] dark:text-white">
                Registered AI Vendor Adapters
              </h3>
              <div
                className="grid gap-3 md:grid-cols-2 lg:grid-cols-3"
                data-testid="admin-ai-providers-list"
              >
                {data.providers.map((p) => {
                  const isActive = p.is_active ?? true;
                  return (
                    <div
                      key={p.provider_key}
                      className="rounded-[6px] border border-[#CBD5E1] bg-white p-4 dark:border-[#334155] dark:bg-[var(--brand-ink)]"
                      data-testid={`admin-ai-provider-${p.provider_key}`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <div>
                          <p className="font-bold text-[var(--brand-ink)] dark:text-white">
                            {p.display_name}
                          </p>
                          <p className="text-xs text-[#756D65]">
                            {p.vendor_name} · Priority {p.default_priority} ·{" "}
                            {p.default_timeout_seconds}s
                          </p>
                        </div>
                        <StatusBadge
                          status={!isActive ? "PAUSED" : p.env_key_present ? "HEALTHY" : p.health_status}
                        />
                      </div>
                      <div className="mt-3 flex flex-wrap gap-1.5 text-[11px] font-medium">
                        {p.supports_text && (
                          <span className="rounded bg-[#F0FDFA] px-2 py-0.5 text-[var(--brand-ink)]">
                            Text
                          </span>
                        )}
                        {p.supports_structured_json && (
                          <span className="rounded bg-[#F0FDFA] px-2 py-0.5 text-[var(--brand-ink)]">
                            JSON
                          </span>
                        )}
                        {p.supports_image && (
                          <span className="rounded bg-[#E6F4EA] px-2 py-0.5 text-[#137333]">
                            Image
                          </span>
                        )}
                        <span
                          className={`rounded px-2 py-0.5 ${
                            p.supports_video
                              ? "bg-[#E6F4EA] text-[#137333]"
                              : "bg-[#F3EFEA] text-[#756D65]"
                          }`}
                        >
                          {p.supports_video ? "Video Enabled" : "Video: Scripts Only"}
                        </span>
                      </div>
                      <p className="mt-2 text-xs text-[#4A433D] dark:text-[#A39B93]">
                        Key Source: {p.platform_key_source ?? (p.env_key_present ? "ENV" : "UNCONFIGURED")}
                        {p.platform_api_key_masked ? ` (${p.platform_api_key_masked})` : ""}
                      </p>
                      <div className="mt-3 flex flex-wrap gap-1.5 border-t pt-2.5 text-[11px]">
                        <button
                          type="button"
                          onClick={() => {
                            setEditingProvider(p.provider_key);
                            setPriorityInput(String(p.default_priority));
                            setTimeoutInput(String(p.default_timeout_seconds));
                            setRpmInput(String(p.default_rate_limit_rpm ?? 60));
                          }}
                          className="rounded border px-2 py-1 font-bold hover:border-[var(--brand-primary)]"
                        >
                          Configure
                        </button>
                        <button
                          type="button"
                          disabled={testingKey === p.provider_key}
                          onClick={() => void handleTestProvider(p.provider_key)}
                          className="rounded bg-[var(--brand-ink)] px-2 py-1 font-bold text-white"
                        >
                          {testingKey === p.provider_key ? "Testing..." : "Test Key"}
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleToggleProvider(p.provider_key, isActive)}
                          className="rounded border px-2 py-1 font-bold"
                        >
                          {isActive ? "Disable" : "Enable"}
                        </button>
                        {p.platform_api_key_masked && (
                          <button
                            type="button"
                            onClick={() => void handleClearVaultKey(p.provider_key)}
                            className="rounded border border-[var(--brand-primary)]/50 px-2 py-1 font-bold text-[var(--brand-primary)]"
                          >
                            Clear Key
                          </button>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            <div>
              <h3 className="mb-3 text-sm font-bold uppercase tracking-wider text-[var(--brand-ink)] dark:text-white">
                Model Capability & Pricing Verification Matrix
              </h3>
              <DataTable
                testId="admin-ai-models-table"
                exportFilename="ai-models-matrix"
                rows={data.models}
                rowKey={(m) => `${m.provider_key}-${m.model_key}`}
                columns={[
                  {
                    key: "model",
                    header: "Provider / Model",
                    exportValue: (m) => `${m.display_name} (${m.provider_key}/${m.model_key})`,
                    render: (m) => (
                      <div>
                        <div className="font-semibold text-[var(--brand-ink)] dark:text-white">
                          {m.display_name}
                        </div>
                        <div className="font-mono text-[11px] text-[#756D65]">
                          {m.provider_key} / {m.model_key}
                        </div>
                      </div>
                    ),
                  },
                  {
                    key: "modality",
                    header: "Modality",
                    exportValue: (m) => m.modality,
                    render: (m) => m.modality,
                  },
                  {
                    key: "max_context_tokens",
                    header: "Context Limit",
                    exportValue: (m) => m.max_context_tokens,
                    render: (m) => m.max_context_tokens.toLocaleString(),
                  },
                  {
                    key: "pricing_verified",
                    header: "Pricing Status",
                    exportValue: (m) =>
                      m.pricing_verified ? "Verified Rate Table" : "Unconfigured",
                    render: (m) =>
                      m.pricing_verified ? (
                        <span className="text-[#137333]">Verified Rate Table</span>
                      ) : (
                        <span className="text-[#756D65]">
                          Unconfigured (Tokens metered accurately; USD omitted)
                        </span>
                      ),
                  },
                  {
                    key: "capabilities",
                    header: "Verified Capabilities",
                    exportValue: (m) => m.capabilities.join(", ") || "—",
                    render: (m) => m.capabilities.join(", ") || "—",
                  },
                  {
                    key: "controls",
                    header: "Admin Controls",
                    exportValue: () => "",
                    render: (m) =>
                      m.id ? (
                        <div className="flex flex-wrap gap-1">
                          <button
                            type="button"
                            onClick={() =>
                              void handleSetDefaultModel(m.id!, !(m.is_active ?? true), false)
                            }
                            className="rounded border px-2 py-0.5 text-[10px] font-bold"
                          >
                            {m.is_active === false ? "Enable" : "Disable"}
                          </button>
                          <button
                            type="button"
                            onClick={() => void handleSetDefaultModel(m.id!, true, true)}
                            className={`rounded px-2 py-0.5 text-[10px] font-bold ${
                              m.is_default_for_modality
                                ? "bg-[var(--brand-primary)] text-white"
                                : "border"
                            }`}
                          >
                            {m.is_default_for_modality ? "Default" : "Set Default"}
                          </button>
                        </div>
                      ) : null,
                  },
                ]}
              />
            </div>
          </div>
        ) : null}
      </PulseCard>
    </div>
  );
}
