"use client";

import { ApiClientError, Button, PulseCard, StatusBadge, apiRequest, useBrand } from "@socion/ui";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Globe, Palette, Save } from "lucide-react";
import React, { useEffect, useState } from "react";
import { useCustomerSessionStore } from "@/store/session";

interface TenantBrandOverrideDTO {
  is_enabled: boolean;
  custom_domain?: string | null;
  domain_verified: boolean;
  product_name?: string | null;
  short_name?: string | null;
  tagline?: string | null;
  logo_light_url?: string | null;
  logo_dark_url?: string | null;
  favicon_url?: string | null;
  palette_tokens: Record<string, string>;
}

export function TenantWhiteLabelPanel(): React.ReactElement {
  const accessToken = useCustomerSessionStore((s) => s.accessToken);
  const activeOrgId = useCustomerSessionStore((s) => s.activeOrgId);
  const user = useCustomerSessionStore((s) => s.user);
  const queryClient = useQueryClient();
  const { refreshBrand } = useBrand();

  const [form, setForm] = useState<TenantBrandOverrideDTO>({
    is_enabled: false,
    domain_verified: false,
    palette_tokens: {},
  });
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const overrideQuery = useQuery({
    queryKey: ["tenant-brand-override", activeOrgId],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<TenantBrandOverrideDTO>("/api/v1/branding/tenant", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  useEffect(() => {
    if (overrideQuery.data) {
      setForm(overrideQuery.data);
    }
  }, [overrideQuery.data]);

  const saveMutation = useMutation({
    mutationFn: async () =>
      (
        await apiRequest<TenantBrandOverrideDTO>("/api/v1/branding/tenant", {
          method: "PUT",
          accessToken,
          organizationId: activeOrgId,
          body: form,
        })
      ).data,
    onSuccess: async () => {
      setErrorMsg(null);
      setFeedback("Organization white-label settings saved.");
      await refreshBrand();
      await queryClient.invalidateQueries({ queryKey: ["tenant-brand-override"] });
    },
    onError: (err) => {
      setFeedback(null);
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to save white-label settings.");
    },
  });

  return (
    <div className="space-y-5" data-testid="tenant-white-label-panel">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Palette className="h-5 w-5 text-teal-700" />
            Organization White-Label &amp; Custom Domain
          </h2>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Configure tenant-specific branding, custom domain, logos, and color overrides isolated via RLS.
          </p>
        </div>
        <Button
          onClick={() => saveMutation.mutate()}
          loading={saveMutation.isPending}
          loadingLabel="Saving"
          icon={<Save />}
          size="sm"
        >
          Save White-Label
        </Button>
      </div>

      {feedback && (
        <div className="rounded-lg border border-emerald-300 bg-emerald-50 px-4 py-2 text-xs font-semibold text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-200">
          {feedback}
        </div>
      )}
      {errorMsg && (
        <div className="rounded-lg border border-red-300 bg-red-50 px-4 py-2 text-xs font-semibold text-red-800 dark:border-red-800 dark:bg-red-950/40 dark:text-red-200">
          {errorMsg}
        </div>
      )}

      <PulseCard title="Tenant Brand &amp; Custom Domain">
        <div className="grid gap-4 md:grid-cols-2 text-xs">
          <label className="flex items-center gap-2 font-semibold md:col-span-2">
            <input
              type="checkbox"
              checked={form.is_enabled}
              onChange={(e) => setForm({ ...form, is_enabled: e.target.checked })}
            />
            Enable White-Label Override for this Organization
          </label>
          <label className="block font-semibold">
            Custom Domain / Subdomain
            <div className="mt-1 flex items-center gap-2">
              <Globe className="h-4 w-4 text-slate-400" />
              <input
                value={form.custom_domain || ""}
                onChange={(e) => setForm({ ...form, custom_domain: e.target.value })}
                placeholder="app.your-agency.com"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
              />
              <StatusBadge status={form.domain_verified ? "VERIFIED" : "PENDING_DNS"} />
            </div>
          </label>
          <label className="block font-semibold">
            Custom Product Name
            <input
              value={form.product_name || ""}
              onChange={(e) => setForm({ ...form, product_name: e.target.value })}
              placeholder="Your Brand AI"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
            />
          </label>
          <label className="block font-semibold">
            Light Logo URL
            <input
              value={form.logo_light_url || ""}
              onChange={(e) => setForm({ ...form, logo_light_url: e.target.value })}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
            />
          </label>
          <label className="block font-semibold">
            Primary Brand Color
            <input
              type="color"
              value={form.palette_tokens?.primary || "#0F766E"}
              onChange={(e) =>
                setForm({
                  ...form,
                  palette_tokens: { ...form.palette_tokens, primary: e.target.value },
                })
              }
              className="mt-1 h-9 w-16 rounded border border-slate-300"
            />
          </label>
        </div>
      </PulseCard>
    </div>
  );
}
