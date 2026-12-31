"use client";

import { Icon3D, PortalFooter, PulseCard } from "@socion/ui";
import { ArrowRight, KeyRound, Lock, ShieldCheck } from "lucide-react";
import Link from "next/link";
import React from "react";
import { AdminPublicHeader } from "./AdminPublicHeader";

export interface AdminPublicLandingProps {
  banner?: React.ReactNode;
  onOpenAuth: (mode: "login" | "bootstrap") => void;
}

/**
 * Security-first public entry landing page for SocionAI Platform Administration.
 * Exposes zero tenant records, user accounts, operational counts, or private API data.
 */
export function AdminPublicLanding({
  banner,
  onOpenAuth,
}: AdminPublicLandingProps): React.ReactElement {
  return (
    <div
      data-testid="admin-public-landing"
      className="flex min-h-screen w-full flex-col bg-[#F8FAFC] text-[#0F172A] dark:bg-[#090D16] dark:text-[#F8FAFC]"
    >
      <AdminPublicHeader
        banner={banner}
        activeHref="/"
        onSignIn={() => onOpenAuth("login")}
        onBootstrap={() => onOpenAuth("bootstrap")}
      />

      <main className="mx-auto w-full max-w-7xl flex-1 space-y-12 px-4 py-10 sm:px-6 lg:px-10 lg:py-14">
        <section className="rounded-2xl border border-[#CBD5E1] bg-white p-8 shadow-sm sm:p-10 lg:p-12 dark:border-[#334155] dark:bg-[#111827]">
          <div className="inline-flex items-center gap-2 rounded-full border border-[#0F766E]/25 bg-[#F0FDFA] px-3 py-1 text-xs font-bold tracking-wider text-[#0F766E] uppercase dark:border-[#2DD4BF]/30 dark:bg-[#042F2E] dark:text-[#2DD4BF]">
            <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
            Restricted Operations Entry
          </div>
          <h1 className="mt-4 max-w-4xl text-3xl font-black tracking-tight sm:text-5xl">
            SocionAI Platform Administration &amp; Governance Console
          </h1>
          <p className="mt-4 max-w-3xl text-sm leading-relaxed text-[#475569] sm:text-base dark:text-[#94A3B8]">
            Authorized entry point for platform reliability, multi-tenant governance,
            brand and footer configuration, AI provider policies, release approvals,
            and immutable security auditing. Administrative metrics, tenant details,
            and operational records are only available after authenticated MFA sign-in.
          </p>
          <div className="mt-7 flex flex-wrap items-center gap-3">
            <button
              type="button"
              data-testid="admin-landing-signin-btn"
              onClick={() => onOpenAuth("login")}
              className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-[#0F766E] px-5 py-2.5 text-sm font-bold text-white transition-colors hover:bg-[#115E59] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0F766E]"
            >
              <Lock className="h-4 w-4" aria-hidden="true" />
              Administrator Sign In
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </button>
            <button
              type="button"
              data-testid="admin-landing-bootstrap-btn"
              onClick={() => onOpenAuth("bootstrap")}
              className="inline-flex min-h-11 items-center gap-2 rounded-lg border border-[#CBD5E1] bg-[#F8FAFC] px-5 py-2.5 text-sm font-bold text-[#0F172A] transition-colors hover:border-[#0F766E] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0F766E] dark:border-[#334155] dark:bg-[#1E293B] dark:text-[#F8FAFC] dark:hover:border-[#2DD4BF]"
            >
              <KeyRound className="h-4 w-4" aria-hidden="true" />
              Initial Platform Bootstrap
            </button>
          </div>
        </section>

        <section
          id="operations-scope"
          aria-labelledby="admin-scope-heading"
          className="space-y-4"
        >
          <h2 id="admin-scope-heading" className="text-xl font-bold tracking-tight sm:text-2xl">
            Platform Governance Scope
          </h2>
          <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-4">
            <PulseCard title="Multi-Tenant Governance" eyebrow="RBAC & RLS">
              <div className="mb-3">
                <Icon3D name="shield" size="h-9 w-9" />
              </div>
              <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
                Manage organization lifecycle, entitlements, and policy enforcement with
                strict tenant isolation boundaries.
              </p>
            </PulseCard>
            <PulseCard title="Brand & Footer CMS" eyebrow="Configuration">
              <div className="mb-3">
                <Icon3D name="palette" size="h-9 w-9" />
              </div>
              <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
                Draft, preview, publish, and roll back portal branding, footers, social
                profiles, and newsletter preferences across portals and mobile apps.
              </p>
            </PulseCard>
            <PulseCard title="AI & Provider Policies" eyebrow="FinOps & Safety">
              <div className="mb-3">
                <Icon3D name="robot" size="h-9 w-9" />
              </div>
              <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
                Govern AI routing, quotas, fallback policies, and third-party channel
                integrations from one audited control plane.
              </p>
            </PulseCard>
            <PulseCard title="Release & Audit Oversight" eyebrow="Compliance">
              <div className="mb-3">
                <Icon3D name="rocket" size="h-9 w-9" />
              </div>
              <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
                Track deployments, incidents, SLA posture, and immutable security audit
                trails with environment separation.
              </p>
            </PulseCard>
          </div>
        </section>

        <section
          id="security-posture"
          aria-labelledby="admin-security-heading"
          className="rounded-2xl border border-[#CBD5E1] bg-white p-6 sm:p-8 dark:border-[#334155] dark:bg-[#111827]"
        >
          <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
            <div className="space-y-1.5">
              <h2 id="admin-security-heading" className="text-lg font-bold">
                Zero Public Disclosure of Administrative Data
              </h2>
              <p className="max-w-2xl text-xs leading-relaxed text-[#475569] sm:text-sm dark:text-[#94A3B8]">
                Protected by role-based access control, multi-factor authentication,
                CAPTCHA verification, encrypted session cookies, and backend authorization
                checks on every administrative endpoint.
              </p>
            </div>
            <div className="flex shrink-0 flex-wrap gap-2">
              <Link
                href="/security"
                className="inline-flex min-h-10 items-center rounded-lg border border-[#CBD5E1] px-4 text-xs font-bold hover:border-[#0F766E] dark:border-[#334155] dark:hover:border-[#2DD4BF]"
              >
                Security Overview
              </Link>
              <Link
                href="/status"
                className="inline-flex min-h-10 items-center rounded-lg border border-[#CBD5E1] px-4 text-xs font-bold hover:border-[#0F766E] dark:border-[#334155] dark:hover:border-[#2DD4BF]"
              >
                System Status
              </Link>
            </div>
          </div>
        </section>
      </main>

      <PortalFooter
        portalScope="admin"
        brandTitle="SocionAI Platform Administration"
      />
    </div>
  );
}
