import React from "react";
import Link from "next/link";

export default function NotFound(): React.ReactElement {
  return (
    <main className="mx-auto flex min-h-[70vh] max-w-xl flex-col items-center justify-center gap-4 px-4 py-12 text-center">
      <p className="text-xs font-extrabold uppercase tracking-wider text-[#0F766E] dark:text-[#2DD4BF]">
        404 — Page Not Found
      </p>
      <h1 className="text-3xl font-bold tracking-tight text-[#0F172A] dark:text-white">
        Admin route not found
      </h1>
      <p className="text-sm text-[#475569] dark:text-[#94A3B8]">
        The requested governance view does not exist or has moved.
      </p>
      <Link
        href="/"
        className="mt-2 rounded-[6px] bg-[#0F766E] px-4 py-2 text-xs font-bold uppercase tracking-wider text-white transition-colors hover:bg-[#134E4A]"
      >
        Return to Overview
      </Link>
    </main>
  );
}
