"use client";

import {
  ApiClientError,
  ConfirmDialog,
  PulseCard,
  StatusBadge,
  apiRequest,
  useBrand,
} from "@socion/ui";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Eye,
  History,
  Loader2,
  Palette,
  RotateCcw,
  Save,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import React, { useEffect, useState } from "react";
import { useAdminSessionStore } from "@/store/session";

interface BrandVersionDTO {
  id: string;
  version: number;
  status: string;
  product_name: string;
  short_name: string;
  tagline: string;
  description: string;
  logo_light_url?: string | null;
  logo_dark_url?: string | null;
  favicon_url?: string | null;
  app_icon_url?: string | null;
  login_banner_url?: string | null;
  support_email: string;
  palette_tokens: Record<string, string>;
  typography_tokens: Record<string, string>;
  component_styles: Record<string, unknown>;
  navigation_schema: Record<string, unknown>;
  third_party_licenses: Array<{ name: string; license: string; owner: string }>;
  custom_css?: string | null;
  published_at?: string | null;
  change_summary?: string | null;
}

export function AdminBrandStudioPanel(): React.ReactElement {
  const accessToken = useAdminSessionStore((s) => s.accessToken);
  const user = useAdminSessionStore((s) => s.user);
  const queryClient = useQueryClient();
  const { refreshBrand } = useBrand();

  const [activeSubTab, setActiveSubTab] = useState<
    | "identity"
    | "appearance"
    | "navigation"
    | "footer"
    | "versions"
    | "licenses"
  >("identity");
  const [form, setForm] = useState<Partial<BrandVersionDTO>>({});
  const [navJson, setNavJson] = useState("{}");
  const [footerJson, setFooterJson] = useState("{}");
  const [previewMode, setPreviewMode] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [rollbackTarget, setRollbackTarget] = useState<number | null>(null);

  const draftQuery = useQuery({
    queryKey: ["admin-brand-draft", user?.id],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () =>
      (
        await apiRequest<BrandVersionDTO>("/api/v1/platform/branding/draft", {
          accessToken,
        })
      ).data,
  });

  const versionsQuery = useQuery({
    queryKey: ["admin-brand-versions", user?.id],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () =>
      (
        await apiRequest<BrandVersionDTO[]>(
          "/api/v1/platform/branding/versions",
          { accessToken },
        )
      ).data,
  });

  useEffect(() => {
    if (draftQuery.data) {
      setForm(draftQuery.data);
      setNavJson(
        JSON.stringify(draftQuery.data.navigation_schema ?? {}, null, 2),
      );
      const navigation = draftQuery.data.navigation_schema ?? {};
      setFooterJson(
        JSON.stringify(
          (navigation as Record<string, unknown>).footer ?? {},
          null,
          2,
        ),
      );
    }
  }, [draftQuery.data]);

  const saveMutation = useMutation({
    mutationFn: async () => {
      let parsedNav: Record<string, unknown> = {};
      try {
        parsedNav = JSON.parse(navJson || "{}");
      } catch {
        throw new Error("Navigation JSON is invalid.");
      }
      let footerConfig: Record<string, unknown> = {};
      try {
        footerConfig = JSON.parse(footerJson || "{}");
      } catch {
        throw new Error("Footer JSON is invalid.");
      }
      parsedNav = { ...parsedNav, footer: footerConfig };
      return (
        await apiRequest<BrandVersionDTO>("/api/v1/platform/branding/draft", {
          method: "PUT",
          accessToken,
          body: {
            product_name: form.product_name || "SocionAI",
            short_name: form.short_name || "Socion",
            tagline: form.tagline || "",
            description: form.description || "",
            logo_light_url: form.logo_light_url || null,
            logo_dark_url: form.logo_dark_url || null,
            favicon_url: form.favicon_url || null,
            app_icon_url: form.app_icon_url || null,
            login_banner_url: form.login_banner_url || null,
            support_email: form.support_email || "support@socionai.example.com",
            palette_tokens: form.palette_tokens || {},
            typography_tokens: form.typography_tokens || {},
            component_styles: form.component_styles || {},
            navigation_schema: parsedNav,
            third_party_licenses: form.third_party_licenses || [],
            custom_css: form.custom_css || null,
            change_summary: form.change_summary || "Updated from Brand Studio",
          },
        })
      ).data;
    },
    onSuccess: async () => {
      setErrorMsg(null);
      setFeedback("Brand draft saved.");
      await queryClient.invalidateQueries({ queryKey: ["admin-brand-draft"] });
    },
    onError: (err) => {
      setFeedback(null);
      setErrorMsg(
        err instanceof ApiClientError || err instanceof Error
          ? err.message
          : "Save failed.",
      );
    },
  });

  const publishMutation = useMutation({
    mutationFn: async () =>
      (
        await apiRequest<BrandVersionDTO>("/api/v1/platform/branding/publish", {
          method: "POST",
          accessToken,
          includeIdempotencyKey: true,
        })
      ).data,
    onSuccess: async (data) => {
      setErrorMsg(null);
      setFeedback(`Published Brand v${data.version} live across all portals.`);
      await refreshBrand();
      await queryClient.invalidateQueries({ queryKey: ["admin-brand-draft"] });
      await queryClient.invalidateQueries({
        queryKey: ["admin-brand-versions"],
      });
    },
    onError: (err) => {
      setFeedback(null);
      setErrorMsg(
        err instanceof ApiClientError ? err.message : "Publish failed.",
      );
    },
  });

  const rollbackMutation = useMutation({
    mutationFn: async (version: number) =>
      (
        await apiRequest<BrandVersionDTO>(
          `/api/v1/platform/branding/rollback/${version}`,
          {
            method: "POST",
            accessToken,
            includeIdempotencyKey: true,
          },
        )
      ).data,
    onSuccess: async (data) => {
      setRollbackTarget(null);
      setErrorMsg(null);
      setFeedback(`Rolled back and published as v${data.version}.`);
      await refreshBrand();
      await queryClient.invalidateQueries({
        queryKey: ["admin-brand-versions"],
      });
    },
    onError: (err) => {
      setRollbackTarget(null);
      setErrorMsg(
        err instanceof ApiClientError ? err.message : "Rollback failed.",
      );
    },
  });

  const palette = form.palette_tokens || {};
  const typography = form.typography_tokens || {};

  return (
    <div className="space-y-6" data-testid="admin-brand-studio-panel">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Palette className="h-5 w-5 text-teal-700" />
            Brand, Appearance & Navigation Studio
          </h2>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Zero-redeploy control over product identity, logos, theme tokens,
            sidebar navigation, and IP compliance.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setPreviewMode((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
          >
            <Eye className="h-4 w-4" />
            {previewMode ? "Hide Preview" : "Live Preview"}
          </button>
          <button
            type="button"
            onClick={() => saveMutation.mutate()}
            disabled={saveMutation.isPending}
            aria-busy={saveMutation.isPending}
            className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50 dark:bg-slate-700"
          >
            {saveMutation.isPending ? (
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
            ) : (
              <Save className="h-4 w-4" />
            )}
            Save Draft
          </button>
          <button
            type="button"
            onClick={() => publishMutation.mutate()}
            disabled={publishMutation.isPending}
            aria-busy={publishMutation.isPending}
            className="inline-flex items-center gap-1.5 rounded-lg bg-teal-700 px-3.5 py-2 text-xs font-semibold text-white hover:bg-teal-500 disabled:opacity-50"
          >
            {publishMutation.isPending ? (
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
            ) : (
              <Sparkles className="h-4 w-4" />
            )}
            Publish Live
          </button>
        </div>
      </div>

      {feedback && (
        <div className="rounded-lg border border-emerald-300 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-200">
          {feedback}
        </div>
      )}
      {errorMsg && (
        <div className="rounded-lg border border-red-300 bg-red-50 px-4 py-2.5 text-sm text-red-800 dark:border-red-800 dark:bg-red-950/40 dark:text-red-200">
          {errorMsg}
        </div>
      )}

      {previewMode && (
        <PulseCard title="Live Brand Preview">
          <div
            className="rounded-xl border p-5 flex flex-wrap items-center justify-between gap-4"
            style={{
              backgroundColor: palette.canvas_light || "#F8FAFC",
              borderColor: palette.primary || "#0F766E",
            }}
          >
            <div>
              <div
                className="text-xs font-bold uppercase tracking-wider"
                style={{ color: palette.accent || "#0D9488" }}
              >
                {form.short_name || "Socion"}
              </div>
              <div
                className="text-2xl font-bold"
                style={{ color: palette.secondary || "#0F172A" }}
              >
                {form.product_name || "SocionAI"}
              </div>
              <p className="text-sm text-slate-600 mt-1">{form.tagline}</p>
            </div>
            <button
              type="button"
              className="rounded-lg px-4 py-2 text-sm font-semibold text-white"
              style={{ backgroundColor: palette.primary || "#0F766E" }}
            >
              Primary CTA Preview
            </button>
          </div>
        </PulseCard>
      )}

      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-2 dark:border-slate-800">
        {(
          [
            ["identity", "Brand Identity & Logos"],
            ["appearance", "Colors, Typography & CSS"],
            ["navigation", "Navigation Schema"],
            ["footer", "Footer & Social Links"],
            ["versions", "Version History & Rollback"],
            ["licenses", "IP & Third-Party Licenses"],
          ] as const
        ).map(([id, label]) => (
          <button
            key={id}
            type="button"
            onClick={() => setActiveSubTab(id)}
            className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
              activeSubTab === id
                ? "bg-teal-700 text-white"
                : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {activeSubTab === "identity" && (
        <div className="grid gap-4 md:grid-cols-2">
          <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
            Product Name
            <input
              value={form.product_name || ""}
              onChange={(e) =>
                setForm({ ...form, product_name: e.target.value })
              }
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
            />
          </label>
          <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
            Short Name
            <input
              value={form.short_name || ""}
              onChange={(e) => setForm({ ...form, short_name: e.target.value })}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
            />
          </label>
          <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 md:col-span-2">
            Tagline / Slogan
            <input
              value={form.tagline || ""}
              onChange={(e) => setForm({ ...form, tagline: e.target.value })}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
            />
          </label>
          <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
            Light-Mode Logo URL
            <input
              value={form.logo_light_url || ""}
              onChange={(e) =>
                setForm({ ...form, logo_light_url: e.target.value })
              }
              placeholder="https://.../logo-light.svg"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
            />
          </label>
          <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
            Dark-Mode Logo URL
            <input
              value={form.logo_dark_url || ""}
              onChange={(e) =>
                setForm({ ...form, logo_dark_url: e.target.value })
              }
              placeholder="https://.../logo-dark.svg"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
            />
          </label>
          <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
            Favicon URL
            <input
              value={form.favicon_url || ""}
              onChange={(e) =>
                setForm({ ...form, favicon_url: e.target.value })
              }
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
            />
          </label>
          <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
            Support Email
            <input
              value={form.support_email || ""}
              onChange={(e) =>
                setForm({ ...form, support_email: e.target.value })
              }
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
            />
          </label>
        </div>
      )}

      {activeSubTab === "appearance" && (
        <div className="grid gap-4 md:grid-cols-3">
          {(
            [
              "primary",
              "primary_dark",
              "secondary",
              "accent",
              "canvas_light",
              "canvas_dark",
            ] as const
          ).map((tokenKey) => (
            <label
              key={tokenKey}
              className="block text-xs font-semibold text-slate-700 dark:text-slate-300"
            >
              Color: {tokenKey}
              <div className="mt-1 flex items-center gap-2">
                <input
                  type="color"
                  value={palette[tokenKey] || "#0F766E"}
                  onChange={(e) =>
                    setForm({
                      ...form,
                      palette_tokens: {
                        ...palette,
                        [tokenKey]: e.target.value,
                      },
                    })
                  }
                  className="h-9 w-11 rounded border border-slate-300"
                />
                <input
                  value={palette[tokenKey] || ""}
                  onChange={(e) =>
                    setForm({
                      ...form,
                      palette_tokens: {
                        ...palette,
                        [tokenKey]: e.target.value,
                      },
                    })
                  }
                  className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-900"
                />
              </div>
            </label>
          ))}
          <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
            Heading Font
            <input
              value={typography.heading_font || ""}
              onChange={(e) =>
                setForm({
                  ...form,
                  typography_tokens: {
                    ...typography,
                    heading_font: e.target.value,
                  },
                })
              }
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
            />
          </label>
          <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
            Body Font
            <input
              value={typography.body_font || ""}
              onChange={(e) =>
                setForm({
                  ...form,
                  typography_tokens: {
                    ...typography,
                    body_font: e.target.value,
                  },
                })
              }
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
            />
          </label>
          <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 md:col-span-3">
            Custom CSS (Security-Sanitized)
            <textarea
              rows={4}
              value={form.custom_css || ""}
              onChange={(e) => setForm({ ...form, custom_css: e.target.value })}
              placeholder=":root { --socion-radius: 10px; }"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-xs dark:border-slate-700 dark:bg-slate-900"
            />
          </label>
        </div>
      )}

      {activeSubTab === "navigation" && (
        <div className="space-y-2">
          <p className="text-xs text-slate-600 dark:text-slate-400">
            Configure sidebar menu labels, icon keys, grouping, ordering, nested
            items, and role visibility (JSON schema).
          </p>
          <textarea
            rows={12}
            value={navJson}
            onChange={(e) => setNavJson(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-xs dark:border-slate-700 dark:bg-slate-900"
          />
        </div>
      )}

      {activeSubTab === "footer" && (
        <div className="space-y-2">
          <p className="text-xs text-slate-600 dark:text-slate-400">
            Configure portal-scoped footer sections, links, labels, contact
            details, newsletter settings, and ordered social media entries as
            JSON. Every social entry supports label, URL, icon key, enabled, and
            order fields. Footer link icon keys include home, sparkles, info,
            shield, document, mail, phone, globe, and pricing. Use portal keys
            customer, partner, and admin; contact supports email, phone, and
            address.
          </p>
          <textarea
            rows={14}
            value={footerJson}
            onChange={(e) => setFooterJson(e.target.value)}
            placeholder={
              '{\n  "customer": {\n    "groups": [{"title":"Product","links":[{"label":"Features","href":"/features"}]}],\n    "contact": {"email":"support@example.com","phone":"+1 555 0100","address":"Public business address"},\n    "social_links": [{"label":"LinkedIn","href":"https://www.linkedin.com/company/example","icon":"linkedin","enabled":true,"order":1}],\n    "newsletter": {"enabled":true,"title":"Subscribe","description":"Product updates","consent_label":"I agree to receive emails"}\n  }\n}'
            }
            className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-xs dark:border-slate-700 dark:bg-slate-900"
          />
        </div>
      )}

      {activeSubTab === "versions" && (
        <div className="space-y-2">
          {(versionsQuery.data || []).map((v) => (
            <div
              key={v.id}
              className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 p-3 dark:border-slate-800"
            >
              <div className="flex items-center gap-3">
                <History className="h-4 w-4 text-slate-400" />
                <div>
                  <div className="text-sm font-semibold">
                    v{v.version} — {v.product_name}
                  </div>
                  <div className="text-xs text-slate-500">
                    {v.change_summary || "Configuration update"}
                  </div>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <StatusBadge status={v.status} />
                {v.status !== "PUBLISHED" && (
                  <button
                    type="button"
                    onClick={() => setRollbackTarget(v.version)}
                    className="inline-flex items-center gap-1 rounded-md border border-slate-300 px-2.5 py-1 text-xs font-semibold hover:bg-slate-50 dark:border-slate-700"
                  >
                    <RotateCcw className="h-3.5 w-3.5" />
                    Rollback
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {activeSubTab === "licenses" && (
        <div className="space-y-2">
          <div className="flex items-center gap-2 text-xs font-semibold text-emerald-700 dark:text-emerald-300">
            <ShieldCheck className="h-4 w-4" />
            Verified Open-Source & Commercial IP Attribution Registry
          </div>
          <div className="grid gap-2 md:grid-cols-2">
            {(form.third_party_licenses || []).map((lic, idx) => (
              <div
                key={idx}
                className="rounded-lg border border-slate-200 p-3 text-xs dark:border-slate-800"
              >
                <div className="font-bold text-slate-900 dark:text-white">
                  {lic.name}
                </div>
                <div className="text-slate-600 dark:text-slate-400">
                  License: {lic.license} · Owner: {lic.owner}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      <ConfirmDialog
        open={rollbackTarget !== null}
        title="Confirm Brand Rollback"
        description={`Restore and publish brand configuration version v${rollbackTarget}?`}
        confirmLabel="Rollback & Publish"
        onCancel={() => setRollbackTarget(null)}
        onConfirm={() => {
          if (rollbackTarget !== null) rollbackMutation.mutate(rollbackTarget);
        }}
      />
    </div>
  );
}
