"use client";

import React, { useEffect } from "react";
import Link from "next/link";
import { ErrorState } from "@socion/ui";

export default function RootError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}): React.ReactElement {
  useEffect(() => {
    console.error("Admin portal route error:", error);
  }, [error]);

  return (
    <main className="mx-auto flex min-h-[70vh] max-w-2xl flex-col items-center justify-center gap-4 px-4 py-12">
      <ErrorState
        title="Something went wrong"
        message="An unexpected error interrupted this admin console view. Please retry or return to the overview."
        onRetry={reset}
      />
      {error.digest ? (
        <p className="text-xs text-[#475569] dark:text-[#94A3B8]">
          Reference ID: <code>{error.digest}</code>
        </p>
      ) : null}
      <Link
        href="/"
        className="rounded-[6px] border border-[#CBD5E1] px-4 py-2 text-xs font-bold uppercase tracking-wider text-[#0F172A] transition-colors hover:bg-[#F0FDFA] focus-visible:outline-2 focus-visible:outline-[#0F766E] dark:border-[#334155] dark:text-white dark:hover:bg-[#1E293B]"
      >
        Back to Admin Overview
      </Link>
    </main>
  );
}
