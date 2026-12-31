"use client";

import type { AiProviderDTO } from "@socion/ts-types";
import { PulseCard, StatusBadge } from "@socion/ui";
import React from "react";

export interface StudioAiSettingsTabProps {
  canManageProviders: boolean;
  providers: AiProviderDTO[];
  providerKeyToEdit: string;
  setProviderKeyToEdit: (value: string) => void;
  providerSecretInput: string;
  setProviderSecretInput: (value: string) => void;
  providerTimeoutInput: number;
  setProviderTimeoutInput: (value: number) => void;
  providerRetriesInput: number;
  setProviderRetriesInput: (value: number) => void;
  providerBaseUrlInput: string;
  setProviderBaseUrlInput: (value: string) => void;
  busy: boolean;
  onSaveProviderConfig: (e: React.FormEvent) => void;
  onTestProvider: (providerKey: string) => void;
}

export function StudioAiSettingsTab({
  canManageProviders,
  providers,
  providerKeyToEdit,
  setProviderKeyToEdit,
  providerSecretInput,
  setProviderSecretInput,
  providerTimeoutInput,
  setProviderTimeoutInput,
  providerRetriesInput,
  setProviderRetriesInput,
  providerBaseUrlInput,
  setProviderBaseUrlInput,
  busy,
  onSaveProviderConfig,
  onTestProvider,
}: StudioAiSettingsTabProps): React.ReactElement {
  return (
    <PulseCard
      title="Organization AI Provider Keys & Fallback Settings"
      eyebrow="AES-256-GCM Encrypted Secrets · Owner & Admin Access Only"
      data-testid="ai-settings-card"
      hint={{
        what: "Displays and manages organization ai provider keys & fallback settings controls, records, and operational status.",
        when: "Updates automatically on load and after mutations or background syncs.",
        why: "Centralizes organization ai provider keys & fallback settings governance and day-to-day workflow execution.",
      }}
    >
      {!canManageProviders ? (
        <p
          className="rounded bg-[#FFF4E5] px-4 py-3 text-sm font-medium text-[#B25E09]"
          data-testid="ai-settings-rbac-restricted"
        >
          Restricted: Only organization Owners and Administrators can manage external AI provider keys, fallback ordering, and vendor connectivity checks.
        </p>
      ) : (
        <div className="grid gap-6 lg:grid-cols-2">
          <form onSubmit={onSaveProviderConfig} className="space-y-3">
            <div>
              <label className="mb-1 block text-xs font-bold uppercase">Target Provider</label>
              <select
                value={providerKeyToEdit}
                onChange={(e) => setProviderKeyToEdit(e.target.value)}
                data-testid="ai-settings-provider-select"
                className="w-full rounded-[6px] border border-[#D4C8BE] px-3 py-2 text-sm dark:border-[#334155] dark:bg-[var(--brand-ink)]"
              >
                {providers.map((p) => (
                  <option key={p.provider_key} value={p.provider_key}>
                    {p.display_name} ({p.provider_key})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-bold uppercase">
                API Key (Stored Encrypted via AES-256-GCM; Leave Blank to Keep Existing)
              </label>
              <input
                type="password"
                value={providerSecretInput}
                onChange={(e) => setProviderSecretInput(e.target.value)}
                placeholder="sk-... / AIza..."
                data-testid="ai-settings-apikey-input"
                className="w-full rounded-[6px] border border-[#D4C8BE] px-3 py-2 text-sm dark:border-[#334155] dark:bg-[var(--brand-ink)]"
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="mb-1 block text-xs font-bold uppercase">Timeout (sec)</label>
                <input
                  type="number"
                  min={2}
                  max={120}
                  value={providerTimeoutInput}
                  onChange={(e) => setProviderTimeoutInput(Number(e.target.value) || 20)}
                  className="w-full rounded-[6px] border border-[#D4C8BE] px-3 py-2 text-sm dark:border-[#334155] dark:bg-[var(--brand-ink)]"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-bold uppercase">Max Retries</label>
                <input
                  type="number"
                  min={0}
                  max={5}
                  value={providerRetriesInput}
                  onChange={(e) => setProviderRetriesInput(Number(e.target.value) || 2)}
                  className="w-full rounded-[6px] border border-[#D4C8BE] px-3 py-2 text-sm dark:border-[#334155] dark:bg-[var(--brand-ink)]"
                />
              </div>
            </div>
            <input
              value={providerBaseUrlInput}
              onChange={(e) => setProviderBaseUrlInput(e.target.value)}
              placeholder="Optional HTTPS custom gateway base URL..."
              className="w-full rounded-[6px] border border-[#D4C8BE] px-3 py-2 text-sm dark:border-[#334155] dark:bg-[var(--brand-ink)]"
            />
            <button
              type="submit"
              disabled={busy}
              data-testid="ai-settings-save-btn"
              className="rounded-[6px] bg-[var(--brand-primary)] px-4 py-2 text-sm font-bold text-white"
            >
              Save Encrypted Provider Settings
            </button>
          </form>

          <div className="space-y-2">
            {providers.map((p) => (
              <div
                key={p.provider_key}
                className="flex items-center justify-between gap-2 rounded border border-[#CBD5E1] p-3 text-xs dark:border-[#334155]"
              >
                <div>
                  <p className="font-bold">
                    {p.display_name}{" "}
                    {p.api_key_masked && (
                      <span className="font-mono text-[#756D65]">({p.api_key_masked})</span>
                    )}
                  </p>
                  <p className="text-[#756D65]">
                    Timeout {p.timeout_seconds}s · Retries {p.max_retries} ·{" "}
                    {p.is_configured
                      ? "Key Configured"
                      : p.is_sandbox_fallback_active
                        ? "Deterministic Sandbox Fallback"
                        : "Unconfigured"}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={p.health_status} />
                  <button
                    type="button"
                    onClick={() => onTestProvider(p.provider_key)}
                    data-testid={`ai-test-provider-${p.provider_key}`}
                    className="rounded bg-[var(--brand-ink)] px-2.5 py-1 font-semibold text-white"
                  >
                    Test
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </PulseCard>
  );
}
