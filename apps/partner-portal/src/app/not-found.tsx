import React from "react";
import Link from "next/link";

export default function NotFound(): React.ReactElement {
  return (
    <main className="mx-auto flex min-h-[70vh] max-w-xl flex-col items-center justify-center gap-4 px-4 py-12 text-center">
      <p className="text-xs font-extrabold uppercase tracking-wider text-[#0F766E] dark:text-[#2DD4BF]">
        404 — Page Not Found
      </p>
      <h1 className="text-3xl font-bold tracking-tight text-[#0F172A] dark:text-white">
        We couldn&apos;t find that page
      </h1>
      <p className="text-sm text-[#475569] dark:text-[#94A3B8]">
        The partner page you requested may have moved or is unavailable.
      </p>
      <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
        <Link
          href="/"
          className="rounded-[6px] bg-[#0F766E] px-4 py-2 text-xs font-bold uppercase tracking-wider text-white transition-colors hover:bg-[#134E4A]"
        >
          Partner Home
        </Link>
        <Link
          href="/customers"
          className="rounded-[6px] border border-[#CBD5E1] px-4 py-2 text-xs font-bold uppercase tracking-wider text-[#0F172A] transition-colors hover:bg-[#F0FDFA] dark:border-[#334155] dark:text-white dark:hover:bg-[#1E293B]"
        >
          View Customers
        </Link>
      </div>
    </main>
  );
}
