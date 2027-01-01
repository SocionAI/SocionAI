"use client";

import type { AutomationWorkflowDTO, Business } from "@socion/ts-types";
import { apiRequest } from "@socion/ui";
import { useQuery } from "@tanstack/react-query";
import React, { useEffect, useState } from "react";
import { useCustomerSessionStore } from "@/store/session";
import { automationErrorMessage } from "./automationGraph";
import { automationStyles as styles } from "./automationStyles";

interface LandingPageCroPresetModalProps {
  open: boolean;
  onClose: () => void;
  onCreated: (workflow: AutomationWorkflowDTO) => void;
}

export function LandingPageCroPresetModal({
  open,
  onClose,
  onCreated,
}: LandingPageCroPresetModalProps): React.ReactElement | null {
  const { user, accessToken, activeOrgId } = useCustomerSessionStore();

  const [name, setName] = useState("Landing Page CRO Analyzer (OpenAI)");
  const [businessId, setBusinessId] = useState("");
  const [url, setUrl] = useState("");
  const [targetAudience, setTargetAudience] = useState("");
  const [conversionGoal, setConversionGoal] = useState("");
  const [cadence, setCadence] = useState<"once" | "daily" | "weekly">("once");
  const [saveRecommendations, setSaveRecommendations] = useState(true);
  const [activateImmediately, setActivateImmediately] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const businessesQuery = useQuery({
    queryKey: ["customer-businesses", activeOrgId, user?.id],
    enabled: open && Boolean(user && activeOrgId),
    queryFn: async () =>
      (await apiRequest<Business[]>("/api/v1/businesses", { accessToken })).data,
  });

  const businesses = businessesQuery.data ?? [];

  useEffect(() => {
    if (!businessId && businesses[0]) {
      setBusinessId(businesses[0].id);
    }
  }, [businesses, businessId]);

  if (!open) return null;

  const handleSubmit = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    if (!businessId || !url.trim()) return;
    setSubmitting(true);
    setErrorMsg(null);
    try {
      const res = await apiRequest<AutomationWorkflowDTO>(
        "/api/v1/automations/presets/landing-page-cro",
        {
          method: "POST",
          accessToken,
          headers: { "Idempotency-Key": crypto.randomUUID() },
          body: {
            business_id: businessId,
            url: url.trim(),
            name: name.trim() || "Landing Page CRO Analyzer (OpenAI)",
            target_audience: targetAudience.trim() || null,
            conversion_goal: conversionGoal.trim() || null,
            provider_key: "openai",
            model_key: "gpt-4o",
            save_recommendations: saveRecommendations,
            cadence,
            timezone: Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC",
            hour: 9,
            minute: 0,
            days_of_week: [0],
            activate_immediately: activateImmediately,
          },
        },
      );
      onCreated(res.data);
      onClose();
    } catch (err) {
      setErrorMsg(automationErrorMessage(err, "Unable to create Landing Page CRO workflow."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="cro-preset-modal-title"
    >
      <div className="max-h-[90vh] w-full max-w-xl overflow-y-auto rounded-xl border border-slate-200 bg-white p-6 shadow-xl dark:border-slate-800 dark:bg-slate-900">
        <div className="mb-4 flex items-start justify-between gap-3">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-teal-700 dark:text-teal-400">
              Workflow Preset · OpenAI CRO
            </p>
            <h2
              id="cro-preset-modal-title"
              className="text-lg font-semibold text-slate-900 dark:text-slate-100"
            >
              Analyze Landing Page &amp; Get Optimization Tips
            </h2>
          </div>
          <button type="button" onClick={onClose} className={styles.button}>
            Close
          </button>
        </div>

        {errorMsg && (
          <div className="mb-4 rounded-lg border border-rose-300 bg-rose-50 px-3 py-2 text-xs text-rose-800 dark:border-rose-800 dark:bg-rose-950/50 dark:text-rose-200">
            {errorMsg}
          </div>
        )}

        <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">
              Workflow Name
            </label>
            <input
              type="text"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">
              Business
            </label>
            <select
              value={businessId}
              onChange={(e) => setBusinessId(e.target.value)}
              disabled={businessesQuery.isLoading || businesses.length === 0}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm disabled:opacity-60 dark:border-slate-700 dark:bg-slate-950"
            >
              {businesses.length === 0 && (
                <option value="">
                  {businessesQuery.isLoading
                    ? "Loading businesses..."
                    : businessesQuery.isError
                      ? "Unable to load businesses"
                      : "No businesses configured yet"}
                </option>
              )}
              {businesses.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name}
                </option>
              ))}
            </select>
            {!businessesQuery.isLoading && businesses.length === 0 && (
              <p className="mt-1 text-xs text-amber-700 dark:text-amber-300">
                {businessesQuery.isError
                  ? "Failed to load workspace businesses. Close and retry."
                  : "Create a business profile under Businesses & Brand before creating a CRO workflow."}
              </p>
            )}
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">
              Landing Page URL
            </label>
            <input
              type="url"
              required
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              placeholder="https://example.com/landing"
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">
                Target Audience (optional)
              </label>
              <input
                type="text"
                value={targetAudience}
                onChange={(e) => setTargetAudience(e.target.value)}
                placeholder="B2B founders, marketers..."
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">
                Schedule Cadence
              </label>
              <select
                value={cadence}
                onChange={(e) => setCadence(e.target.value as "once" | "daily" | "weekly")}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              >
                <option value="once">On-Demand (Manual Run)</option>
                <option value="daily">Daily</option>
                <option value="weekly">Weekly</option>
              </select>
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700 dark:text-slate-300">
              Conversion Goal (optional)
            </label>
            <input
              type="text"
              value={conversionGoal}
              onChange={(e) => setConversionGoal(e.target.value)}
              placeholder="Book demo / capture qualified leads"
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
          </div>

          <div className="space-y-2 text-xs text-slate-700 dark:text-slate-300">
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={saveRecommendations}
                onChange={(e) => setSaveRecommendations(e.target.checked)}
              />
              <span>Save 10 optimization tips into SEO Recommendations</span>
            </label>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={activateImmediately}
                onChange={(e) => setActivateImmediately(e.target.checked)}
              />
              <span>Activate workflow immediately</span>
            </label>
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={onClose} className={styles.button}>
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting || !businessId || !url.trim()}
              className={styles.primary}
            >
              {submitting ? "Creating Workflow..." : "Create CRO Workflow"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
