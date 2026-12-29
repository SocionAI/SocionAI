import { SiteFooter } from "@/components/SiteFooter";
import { SiteHeader } from "@/components/SiteHeader";
import { customerFooterGroups } from "@/lib/site-footer";
import type { ReactNode } from "react";

export default function BlogLayout({ children }: { children: ReactNode }) {
  return (
    <div className="flex min-h-screen flex-col bg-[#F8FAFC] text-[var(--brand-ink)] dark:bg-[#090D16] dark:text-[#F8FAFC]">
      <SiteHeader />
      <main className="mx-auto w-full max-w-3xl flex-1 px-4 py-10 sm:px-6 sm:py-14">
        {children}
      </main>
      <SiteFooter
        brandTitle="SocionAI Workspace"
        description="AI marketing, social publishing, business profiles, CRM, and analytics for growing businesses."
        groups={customerFooterGroups()}
      />
    </div>
  );
}