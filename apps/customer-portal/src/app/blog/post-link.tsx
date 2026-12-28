"use client";

import Link, { useLinkStatus } from "next/link";

function PostLinkStatus() {
  const { pending } = useLinkStatus();
  return <span role="status" aria-live="polite" className="block text-sm font-normal">{pending ? "Loading article…" : ""}</span>;
}

export function PostLink({ slug, title }: { slug: string; title: string }) {
  return (
    <Link
      href={`/blog/${encodeURIComponent(slug)}`}
      className="inline-block min-h-11 rounded-sm py-2 text-[var(--brand-primary)] underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 dark:text-[#2DD4BF]"
    >
      {title}
      <PostLinkStatus />
    </Link>
  );
}
