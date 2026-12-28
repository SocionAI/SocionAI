"use client";

import { ApiClientError, apiRequest } from "@socion/ui";
import React, { useState } from "react";
import { useAdminSessionStore } from "@/store/session";

interface Draft {
  title: string;
  summary: string;
  paragraphs: string[];
  version: number;
}

const fieldClass = "min-h-11 w-full rounded-md border border-slate-400 bg-transparent px-3 py-2";
const buttonClass = "min-h-11 rounded-md border border-slate-400 px-4 py-2 font-semibold disabled:opacity-50";
const slugPattern = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;

export function AdminBlogEditor(): React.ReactElement | null {
  const user = useAdminSessionStore((state) => state.user);
  const accessToken = useAdminSessionStore((state) => state.accessToken);
  const [slug, setSlug] = useState("");
  const [title, setTitle] = useState("");
  const [summary, setSummary] = useState("");
  const [body, setBody] = useState("");
  const [savedVersion, setSavedVersion] = useState<number | null>(null);
  const [confirmPublish, setConfirmPublish] = useState(false);
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  if (!user?.is_platform_admin || user.platform_role !== "SUPER_ADMIN") return null;

  const validSlug = slug.length <= 80 && slugPattern.test(slug);
  const paragraphs = body.split(/\n\s*\n/).map((value) => value.trim()).filter(Boolean);
  const validDraft = validSlug && Boolean(title.trim() && summary.trim()) &&
    paragraphs.length > 0 && paragraphs.length <= 50 && paragraphs.every((value) => value.length <= 5000);

  function invalidateDraft(): void {
    setSavedVersion(null);
    setConfirmPublish(false);
    setError("");
    setStatus("");
  }

  async function submit(action: "load" | "save" | "publish"): Promise<void> {
    if (busy || !validSlug || (action === "save" && !validDraft) ||
      (action === "publish" && (savedVersion === null || !confirmPublish))) return;
    setBusy(true);
    setStatus("");
    setError("");
    const path = `/api/v1/platform/blog/posts/${encodeURIComponent(slug)}`;
    try {
      if (action === "load") {
        const { data } = await apiRequest<Draft>(path, { accessToken });
        setTitle(data.title);
        setSummary(data.summary);
        setBody(data.paragraphs.join("\n\n"));
        setSavedVersion(data.version);
      } else if (action === "save") {
        const { data } = await apiRequest<Draft>(path, { method: "PUT", accessToken, body: { title: title.trim(), summary: summary.trim(), paragraphs } });
        setSavedVersion(data.version);
      } else {
        await apiRequest(`${path}/publish?version=${savedVersion}`, { method: "POST", accessToken, includeIdempotencyKey: true });
      }
      setConfirmPublish(false);
      setStatus(action === "publish" ? "Article published." : action === "save" ? "Draft saved. The public article is unchanged." : "Draft loaded.");
    } catch (caught) {
      setConfirmPublish(false);
      if (caught instanceof ApiClientError && caught.status === 409) {
        setSavedVersion(null);
        setError("This draft changed since you opened it. Load it again before publishing.");
      } else {
        setError(caught instanceof ApiClientError && caught.status === 404
          ? "No draft found for this article address."
          : "Could not complete the blog request. Try again.");
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="space-y-4 rounded-xl border border-slate-300 p-4 dark:border-slate-700" aria-labelledby="admin-blog-heading">
      <h2 id="admin-blog-heading" className="text-xl font-bold">Customer blog</h2>
      <p className="text-sm">Save plain-text drafts without changing the live article. Publishing makes the saved draft public.</p>
      <fieldset disabled={busy} className="grid gap-3">
        <label className="grid gap-1">Article address
          <input className={fieldClass} value={slug} maxLength={80} autoCapitalize="none" autoComplete="off" onChange={(event) => {
            invalidateDraft();
            setSlug(event.target.value);
            setTitle("");
            setSummary("");
            setBody("");
          }} />
        </label>
        <p className="text-sm">Use lowercase letters, numbers, and hyphens.</p>
        <button type="button" className={`${buttonClass} justify-self-start`} disabled={!validSlug} onClick={() => void submit("load")}>Load draft</button>
        <label className="grid gap-1">Title
          <input className={fieldClass} value={title} maxLength={200} onChange={(event) => { invalidateDraft(); setTitle(event.target.value); }} />
        </label>
        <label className="grid gap-1">Summary
          <textarea className={fieldClass} rows={3} value={summary} maxLength={500} onChange={(event) => { invalidateDraft(); setSummary(event.target.value); }} />
        </label>
        <label className="grid gap-1">Article text (separate paragraphs with a blank line)
          <textarea className={fieldClass} rows={8} value={body} maxLength={250_100} onChange={(event) => { invalidateDraft(); setBody(event.target.value); }} />
        </label>
        <div className="flex flex-wrap gap-2">
          <button type="button" className={buttonClass} disabled={!validDraft} onClick={() => void submit("save")}>Save blog draft</button>
          {confirmPublish ? (
            <>
              <button type="button" className={buttonClass} onClick={() => void submit("publish")}>Confirm public publish</button>
              <button type="button" className={buttonClass} onClick={() => setConfirmPublish(false)}>Cancel</button>
            </>
          ) : <button type="button" className={buttonClass} disabled={savedVersion === null} onClick={() => setConfirmPublish(true)}>Publish article</button>}
        </div>
      </fieldset>
      <p role="status">{busy ? "Working…" : status}</p>
      {error && <p role="alert">{error}</p>}
    </section>
  );
}
