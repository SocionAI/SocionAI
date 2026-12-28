"use client";

import { PublicHeader } from "@socion/ui";
import Link from "next/link";
import React from "react";

import { PARTNER_ACCESS_DENIED_MESSAGE } from "@/lib/partner-access";

const CUSTOMER_PORTAL_URL =
  process.env.NEXT_PUBLIC_CUSTOMER_PORTAL_URL ?? "http://localhost:3000";
const ADMIN_PORTAL_URL = process.env.NEXT_PUBLIC_ADMIN_URL ?? "http://localhost:3002";

/**
 * Refusal screen for identities that are authenticated but not partners.
 *
 * Rendered instead of the Partner workspace whenever the resolved session holds no
 * active partner (agency) membership, including for direct deep links into partner
 * routes, so partner data is never reachable through URL entry.
 */
export function PartnerAccessDenied({
  onSignInAsPartner,
}: {
  onSignInAsPartner: () => void;
}): React.ReactElement {
  return (
    <div className="min-h-screen w-full bg-[#F8FAFC] text-[var(--brand-ink)] dark:bg-[var(--brand-ink)] dark:text-white">
      <PublicHeader
        eyebrow="SocionAI Partner Network"
        title="SocionAI for Partners"
        navItems={[{ href: CUSTOMER_PORTAL_URL, label: "SocionAI Workspace" }]}
      />

      <main className="w-full px-4 py-10 sm:px-6 lg:px-10">
        <section
          data-testid="partner-access-denied"
          role="alert"
          aria-live="polite"
          className="max-w-3xl rounded-[14px] border border-[var(--brand-ink)]/10 bg-white p-8 shadow-sm lg:p-12 dark:border-white/10 dark:bg-[#090D16]"
        >
          <p className="text-xs font-extrabold uppercase tracking-wider text-[var(--brand-primary)]">
            Partner access required
          </p>
          <h1 className="mt-3 text-2xl font-black tracking-tight sm:text-3xl">
            This workspace is reserved for partners.
          </h1>
          <p data-testid="partner-access-denied-message" className="mt-4 text-sm leading-relaxed opacity-80">
            {PARTNER_ACCESS_DENIED_MESSAGE}
          </p>
          <div className="mt-6 flex flex-wrap gap-3">
            <button
              type="button"
              data-testid="partner-access-denied-signin"
              onClick={onSignInAsPartner}
              className="rounded-[6px] bg-[var(--brand-primary)] px-5 py-2.5 text-sm font-bold text-white hover:bg-[#134E4A]"
            >
              Sign in with a partner account
            </button>
            <Link
              href={CUSTOMER_PORTAL_URL}
              className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-[#F8FAFC] px-5 py-2.5 text-sm font-bold hover:border-[var(--brand-primary)] dark:border-white/20 dark:bg-[#1E293B]"
            >
              Go to SocionAI Workspace
            </Link>
            <Link
              href={ADMIN_PORTAL_URL}
              className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-[#F8FAFC] px-5 py-2.5 text-sm font-bold hover:border-[var(--brand-primary)] dark:border-white/20 dark:bg-[#1E293B]"
            >
              Administrator sign in
            </Link>
          </div>
        </section>
      </main>
    </div>
  );
}
