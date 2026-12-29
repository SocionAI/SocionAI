"use client";

import React from "react";

export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}): React.ReactElement {
  return (
    <html lang="en">
      <body className="flex min-h-screen items-center justify-center bg-[#F8FAFC] p-6 font-sans text-[#0F172A]">
        <main className="w-full max-w-md rounded-xl border border-[#CBD5E1] bg-white p-8 text-center shadow-sm">
          <p className="text-xs font-extrabold uppercase tracking-wider text-[#0F766E]">
            SocionAI for Partners
          </p>
          <h1 className="mt-2 text-xl font-bold">Application Error</h1>
          <p className="mt-2 text-sm text-[#475569]">
            We hit an unexpected issue while loading the partner portal. Please try again.
          </p>
          {error.digest ? (
            <p className="mt-3 text-xs text-[#64748B]">
              Reference ID: <code>{error.digest}</code>
            </p>
          ) : null}
          <button
            type="button"
            onClick={reset}
            className="mt-5 rounded-[6px] bg-[#0F766E] px-4 py-2 text-xs font-bold uppercase tracking-wider text-white hover:bg-[#134E4A]"
          >
            Reload Portal
          </button>
        </main>
      </body>
    </html>
  );
}
