"use client";

import type { AiGeneratedContentDTO } from "@socion/ts-types";
import { Button, PulseCard } from "@socion/ui";
import { FileText } from "lucide-react";
import React from "react";

export interface StudioBlogTabProps {
  topic: string;
  setTopic: (value: string) => void;
  seoKeywordsInput: string;
  setSeoKeywordsInput: (value: string) => void;
  busy: boolean;
  latestGenerated: AiGeneratedContentDTO[];
  onGenerateBlog: () => void;
}

export function StudioBlogTab({
  topic,
  setTopic,
  seoKeywordsInput,
  setSeoKeywordsInput,
  busy,
  latestGenerated,
  onGenerateBlog,
}: StudioBlogTabProps): React.ReactElement {
  return (
    <PulseCard
      title="Long-Form Blog & Article Studio"
      eyebrow="Structured H1/H2/H3 Markdown · Outline · Meta Tags · FAQs"
      data-testid="ai-blog-studio-card"
      hint={{
        what: "Displays and manages long-form blog & article studio controls, records, and operational status.",
        when: "Updates automatically on load and after mutations or background syncs.",
        why: "Centralizes long-form blog & article studio governance and day-to-day workflow execution.",
      }}
    >
      <div className="grid gap-4 md:grid-cols-2">
        <div>
          <label className="mb-1 block text-xs font-bold uppercase">Article Topic</label>
          <input
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            data-testid="ai-blog-topic-input"
            className="w-full rounded-[6px] border border-[#D4C8BE] px-3 py-2 text-sm dark:border-[#334155] dark:bg-[var(--brand-ink)] dark:text-white"
          />
        </div>
        <div>
          <label className="mb-1 block text-xs font-bold uppercase">Target SEO Keywords (comma-separated)</label>
          <input
            value={seoKeywordsInput}
            onChange={(e) => setSeoKeywordsInput(e.target.value)}
            className="w-full rounded-[6px] border border-[#D4C8BE] px-3 py-2 text-sm dark:border-[#334155] dark:bg-[var(--brand-ink)] dark:text-white"
          />
        </div>
      </div>
      <div className="mt-4">
        <Button
          loading={busy}
          loadingLabel="Generating blog draft"
          onClick={onGenerateBlog}
          data-testid="ai-generate-blog-btn"
          icon={<FileText />}
        >
          Generate Structured Blog Draft
        </Button>
      </div>
      {latestGenerated.some((x) => x.content_type === "BLOG_ARTICLE") && (
        <div className="mt-4 space-y-3 rounded border border-[#CBD5E1] p-4 dark:border-[#334155]">
          {latestGenerated
            .filter((x) => x.content_type === "BLOG_ARTICLE")
            .map((b) => (
              <div key={b.id}>
                <h4 className="font-bold text-base text-[var(--brand-ink)] dark:text-white">{b.title}</h4>
                {b.seo_meta_title && (
                  <p className="text-xs text-[#756D65]">
                    Meta Title: {b.seo_meta_title} | Meta Desc: {b.seo_meta_description}
                  </p>
                )}
                <pre className="mt-2 whitespace-pre-wrap font-sans text-sm text-[#3A332D] dark:text-[#CBD5E1]">
                  {b.body_text}
                </pre>
              </div>
            ))}
        </div>
      )}
    </PulseCard>
  );
}
