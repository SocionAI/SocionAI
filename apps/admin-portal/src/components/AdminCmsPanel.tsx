"use client";

import { ApiClientError, PulseCard, StatusBadge, apiRequest } from "@socion/ui";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FileText, Save, Sparkles } from "lucide-react";
import React, { useEffect, useState } from "react";
import { useAdminSessionStore } from "@/store/session";
import { AdminBlogEditor } from "./AdminBlogEditor";

interface CmsPageDTO {
  id: string;
  slug: string;
  title: string;
  page_type: string;
  status: string;
  seo_title?: string | null;
  seo_description?: string | null;
  published_version: number;
  sections: Array<Record<string, unknown>>;
}

interface NewsletterSubscriberDTO {
  email: string;
  consented: boolean;
  subscribed: boolean;
  consented_at: string;
  unsubscribed_at?: string | null;
  created_at: string;
  source: string;
}

export function AdminCmsPanel(): React.ReactElement {
  const accessToken = useAdminSessionStore((s) => s.accessToken);
  const user = useAdminSessionStore((s) => s.user);
  const queryClient = useQueryClient();

  const [selectedSlug, setSelectedSlug] = useState("landing");
  const [newsletterScope, setNewsletterScope] = useState<
    "customer" | "partner" | "admin"
  >("customer");
  const [title, setTitle] = useState("");
  const [seoTitle, setSeoTitle] = useState("");
  const [seoDesc, setSeoDesc] = useState("");
  const [sectionsJson, setSectionsJson] = useState("[]");
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const pagesQuery = useQuery({
    queryKey: ["admin-cms-pages", user?.id],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () =>
      (
        await apiRequest<CmsPageDTO[]>("/api/v1/platform/cms/pages", {
          accessToken,
        })
      ).data,
  });

  const subscribersQuery = useQuery({
    queryKey: ["admin-newsletter-subscribers", user?.id, newsletterScope],
    enabled: Boolean(user?.is_platform_admin),
    queryFn: async () =>
      (
        await apiRequest<NewsletterSubscriberDTO[]>(
          `/api/v1/platform/newsletter/subscribers?portal_scope=${newsletterScope}`,
          { accessToken },
        )
      ).data,
  });

  const activePage = (pagesQuery.data || []).find(
    (p) => p.slug === selectedSlug,
  );

  useEffect(() => {
    if (activePage) {
      setTitle(activePage.title);
      setSeoTitle(activePage.seo_title || "");
      setSeoDesc(activePage.seo_description || "");
      setSectionsJson(JSON.stringify(activePage.sections || [], null, 2));
    }
  }, [activePage]);

  const saveDraftMutation = useMutation({
    mutationFn: async () => {
      const parsedSections = JSON.parse(sectionsJson || "[]");
      return (
        await apiRequest<CmsPageDTO>(
          `/api/v1/platform/cms/pages/${selectedSlug}`,
          {
            method: "PUT",
            accessToken,
            body: {
              title,
              page_type: activePage?.page_type || "MARKETING",
              seo_title: seoTitle || null,
              seo_description: seoDesc || null,
              sections: parsedSections,
            },
          },
        )
      ).data;
    },
    onSuccess: async () => {
      setErrorMsg(null);
      setFeedback(`Saved draft for /${selectedSlug}.`);
      await queryClient.invalidateQueries({ queryKey: ["admin-cms-pages"] });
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
        await apiRequest<CmsPageDTO>(
          `/api/v1/platform/cms/pages/${selectedSlug}/publish`,
          {
            method: "POST",
            accessToken,
            includeIdempotencyKey: true,
          },
        )
      ).data,
    onSuccess: async (data) => {
      setErrorMsg(null);
      setFeedback(`Published /${data.slug} (v${data.published_version}) live.`);
      await queryClient.invalidateQueries({ queryKey: ["admin-cms-pages"] });
    },
    onError: (err) => {
      setFeedback(null);
      setErrorMsg(
        err instanceof ApiClientError ? err.message : "Publish failed.",
      );
    },
  });

  return (
    <div className="space-y-6" data-testid="admin-cms-panel">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <FileText className="h-5 w-5 text-teal-700" />
            Dynamic Page & Content Management (CMS)
          </h2>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Configure landing, pricing, features, FAQs, legal policies,
            onboarding, and maintenance notices live.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => saveDraftMutation.mutate()}
            disabled={saveDraftMutation.isPending}
            className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800 dark:bg-slate-700"
          >
            <Save className="h-4 w-4" />
            Save Draft
          </button>
          <button
            type="button"
            onClick={() => publishMutation.mutate()}
            disabled={publishMutation.isPending}
            className="inline-flex items-center gap-1.5 rounded-lg bg-teal-700 px-3.5 py-2 text-xs font-semibold text-white hover:bg-teal-500"
          >
            <Sparkles className="h-4 w-4" />
            Publish Page
          </button>
        </div>
      </div>

      {feedback && (
        <div className="rounded-lg border border-emerald-300 bg-emerald-50 px-4 py-2 text-sm text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-200">
          {feedback}
        </div>
      )}
      {errorMsg && (
        <div className="rounded-lg border border-red-300 bg-red-50 px-4 py-2 text-sm text-red-800 dark:border-red-800 dark:bg-red-950/40 dark:text-red-200">
          {errorMsg}
        </div>
      )}

      <PulseCard title="Newsletter Subscribers" eyebrow="PUBLIC CMS">
        <label className="mb-3 flex max-w-xs flex-col gap-1 text-xs font-semibold text-slate-700 dark:text-slate-300">
          Subscriber list
          <select
            value={newsletterScope}
            onChange={(event) => {
              const value = event.target.value;
              if (
                value === "customer" ||
                value === "partner" ||
                value === "admin"
              ) {
                setNewsletterScope(value);
              }
            }}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
          >
            <option value="customer">Customer portal</option>
            <option value="partner">Partner portal</option>
            <option value="admin">Admin portal</option>
          </select>
        </label>
        {subscribersQuery.isLoading ? (
          <p className="text-xs text-slate-500">Loading subscribers...</p>
        ) : subscribersQuery.isError ? (
          <p role="alert" className="text-xs text-red-600">
            Unable to load newsletter subscribers.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500 dark:border-slate-800">
                  <th className="py-2 pr-4">Email</th>
                  <th className="py-2 pr-4">Status</th>
                  <th className="py-2 pr-4">Consent</th>
                  <th className="py-2">Source</th>
                </tr>
              </thead>
              <tbody>
                {(subscribersQuery.data || []).map((subscriber) => (
                  <tr
                    key={`${newsletterScope}:${subscriber.email}`}
                    className="border-b border-slate-100 dark:border-slate-800"
                  >
                    <td className="py-2 pr-4 font-medium">
                      {subscriber.email}
                    </td>
                    <td className="py-2 pr-4">
                      <StatusBadge
                        status={
                          subscriber.subscribed ? "SUBSCRIBED" : "UNSUBSCRIBED"
                        }
                      />
                    </td>
                    <td className="py-2 pr-4">
                      {subscriber.consented ? "Recorded" : "Missing"}
                    </td>
                    <td className="py-2">{subscriber.source}</td>
                  </tr>
                ))}
                {(subscribersQuery.data || []).length === 0 ? (
                  <tr>
                    <td colSpan={4} className="py-4 text-slate-500">
                      No newsletter subscribers.
                    </td>
                  </tr>
                ) : null}
              </tbody>
            </table>
          </div>
        )}
      </PulseCard>

      <div className="grid gap-6 lg:grid-cols-[240px_1fr]">
        <div className="space-y-1 rounded-xl border border-slate-200 bg-white p-2 dark:border-slate-800 dark:bg-slate-900">
          {(pagesQuery.data || []).map((p) => (
            <button
              key={p.slug}
              type="button"
              onClick={() => setSelectedSlug(p.slug)}
              className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-xs font-semibold ${
                selectedSlug === p.slug
                  ? "bg-teal-700 text-white"
                  : "text-slate-700 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
              }`}
            >
              <span className="truncate">/{p.slug}</span>
              <StatusBadge status={p.status} />
            </button>
          ))}
        </div>

        <PulseCard title={`Editing /${selectedSlug}`}>
          <div className="space-y-4">
            <div className="grid gap-4 md:grid-cols-2">
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                Page Title
                <input
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
                />
              </label>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
                SEO Title
                <input
                  value={seoTitle}
                  onChange={(e) => setSeoTitle(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
                />
              </label>
            </div>
            <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
              SEO Meta Description
              <input
                value={seoDesc}
                onChange={(e) => setSeoDesc(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
              />
            </label>
            <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300">
              Ordered Content Sections (JSON)
              <textarea
                rows={12}
                value={sectionsJson}
                onChange={(e) => setSectionsJson(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-xs dark:border-slate-700 dark:bg-slate-900"
              />
            </label>
          </div>
        </PulseCard>
      </div>
      <AdminBlogEditor />
    </div>
  );
}
