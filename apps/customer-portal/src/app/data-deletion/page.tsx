"use client";

import { AlertCircle, CheckCircle2, ShieldCheck, Trash2, Unlink } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import React, { Suspense } from "react";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

const VALID_CONFIRMATION_CODE_RE = /^del_[a-f0-9]{16}$/;

function DataDeletionContent(): React.ReactElement {
  const searchParams = useSearchParams();
  const rawCode = searchParams.get("code");
  const hasCodeParam = rawCode !== null && rawCode.trim().length > 0;
  const trimmedCode = rawCode ? rawCode.trim() : "";
  const isValidCode = hasCodeParam && VALID_CONFIRMATION_CODE_RE.test(trimmedCode);

  return (
    <div className="socion-hero-enter space-y-4">
      {isValidCode ? (
        <div
          role="status"
          data-testid="data-deletion-code-banner"
          className="flex items-start gap-3 rounded-xl border border-[var(--brand-primary)]/30 bg-[#F0FDFA] p-4 text-xs text-[var(--brand-ink)] dark:border-[#2DD4BF]/40 dark:bg-[#111827] dark:text-[#F8FAFC]"
        >
          <CheckCircle2
            className="mt-0.5 h-4 w-4 shrink-0 text-[var(--brand-primary)] dark:text-[#2DD4BF]"
            aria-hidden="true"
          />
          <div>
            <p className="font-bold">
              Meta Data Deletion Reference: <code>{trimmedCode}</code>
            </p>
            <p className="mt-1 leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Meta&apos;s signed-request callback generated this confirmation reference. This
              reference alone does not confirm that all workspace records have been erased. To
              ensure stored Facebook or Instagram OAuth credentials and workspace data are removed,
              disconnect the channel in Connected Accounts or submit a verified deletion request
              below.
            </p>
          </div>
        </div>
      ) : hasCodeParam ? (
        <div
          role="status"
          data-testid="data-deletion-invalid-code"
          className="flex items-start gap-3 rounded-xl border border-amber-500/40 bg-amber-50 p-4 text-xs text-[var(--brand-ink)] dark:border-amber-400/40 dark:bg-[#111827] dark:text-[#F8FAFC]"
        >
          <AlertCircle
            className="mt-0.5 h-4 w-4 shrink-0 text-amber-700 dark:text-amber-300"
            aria-hidden="true"
          />
          <div>
            <p className="font-bold">Unrecognized deletion reference format</p>
            <p className="mt-1 leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              The provided confirmation parameter could not be validated. Please disconnect your
              account in Connected Accounts or submit a verified deletion request via our Contact
              desk.
            </p>
          </div>
        </div>
      ) : null}

      <section className="rounded-xl border border-[#CBD5E1] bg-white p-5 dark:border-[#334155] dark:bg-[#111827]">
        <h2 className="flex items-center gap-2 text-base font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
          <Unlink className="h-4 w-4 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />
          1. Self-Service OAuth Disconnection
        </h2>
        <p className="mt-2 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
          You can disconnect any linked social or business account (Facebook, Instagram, WhatsApp,
          Google Business Profile, Google Search Console, Google Analytics, Google Ads, YouTube,
          LinkedIn, X, Pinterest, and TikTok) directly from{" "}
          <strong className="text-[var(--brand-ink)] dark:text-[#F8FAFC]">
            Connected Accounts &amp; Security
          </strong>{" "}
          inside your Workspace (sign-in required). Disconnecting immediately deletes locally
          stored encrypted OAuth credentials and marks the connection revoked, and attempts upstream
          token revocation where supported by the provider.
        </p>
      </section>

      <section className="rounded-xl border border-[#CBD5E1] bg-white p-5 dark:border-[#334155] dark:bg-[#111827]">
        <h2 className="flex items-center gap-2 text-base font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
          <Trash2 className="h-4 w-4 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />
          2. Account &amp; Workspace Removal
        </h2>
        <p className="mt-2 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
          In-app workspace removal performs soft-delete archival rather than immediate physical
          erasure. To request permanent deletion of your user profile, database records, and stored
          S3/MinIO media assets, submit a verified request via our Contact desk or email{" "}
          <strong className="text-[var(--brand-ink)] dark:text-[#F8FAFC]">privacy@socionai.com</strong> from
          your registered email address. Verified permanent deletion requests are processed within{" "}
          <strong className="text-[var(--brand-ink)] dark:text-[#F8FAFC]">30 calendar days</strong>,
          excluding records retained for statutory tax and billing compliance and append-only
          security audit logs retained under our security retention policy.
        </p>
      </section>

      <section className="rounded-xl border border-[#CBD5E1] bg-white p-5 dark:border-[#334155] dark:bg-[#111827]">
        <h2 className="flex items-center gap-2 text-base font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
          <ShieldCheck
            className="h-4 w-4 text-[var(--brand-primary)] dark:text-[#2DD4BF]"
            aria-hidden="true"
          />
          3. Meta Platform Callback Support
        </h2>
        <p className="mt-2 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
          When you remove the SocionAI app from your Facebook or Instagram Settings &amp; Privacy
          dashboard, Meta&apos;s signed-request callback verifies the request signature and returns
          a deletion confirmation reference alongside this status URL. Because the callback alone
          does not purge workspace database records, please also disconnect your channel in
          Connected Accounts or submit a verified deletion request if you want all associated
          workspace data permanently removed.
        </p>

        <div className="mt-4 flex flex-wrap gap-2">
          <Link
            href="/settings/security"
            aria-label="Open Connected Accounts and Security (sign-in required)"
            className="inline-flex min-h-11 items-center rounded-lg px-3 py-2 text-xs font-bold text-[var(--brand-primary)] underline underline-offset-4 transition-colors hover:bg-[var(--brand-primary)]/10 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:text-[#2DD4BF] dark:hover:bg-[#2DD4BF]/10 dark:focus-visible:outline-[#2DD4BF]"
          >
            Connected Accounts &amp; Security (Sign-In Required)
          </Link>
          <Link
            href="/privacy"
            aria-label="Read Privacy Policy"
            className="inline-flex min-h-11 items-center rounded-lg px-3 py-2 text-xs font-bold text-[var(--brand-primary)] underline underline-offset-4 transition-colors hover:bg-[var(--brand-primary)]/10 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:text-[#2DD4BF] dark:hover:bg-[#2DD4BF]/10 dark:focus-visible:outline-[#2DD4BF]"
          >
            Privacy Policy
          </Link>
          <Link
            href="/security"
            aria-label="Visit Security Trust Center"
            className="inline-flex min-h-11 items-center rounded-lg px-3 py-2 text-xs font-bold text-[var(--brand-primary)] underline underline-offset-4 transition-colors hover:bg-[var(--brand-primary)]/10 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:text-[#2DD4BF] dark:hover:bg-[#2DD4BF]/10 dark:focus-visible:outline-[#2DD4BF]"
          >
            Security Trust Center
          </Link>
          <Link
            href="/contact?topic=security"
            aria-label="Submit a Verified Data Deletion Request"
            className="inline-flex min-h-11 items-center rounded-lg bg-[var(--brand-primary)] px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-[#115E59] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:hover:bg-[#14B8A6] dark:focus-visible:outline-[#2DD4BF]"
          >
            Submit Deletion Request
          </Link>
        </div>
      </section>
    </div>
  );
}

export default function DataDeletionPage(): React.ReactElement {
  return (
    <PublicComplianceLayout
      title="User Data Deletion Instructions"
      eyebrow="Meta, Google &amp; Privacy Compliance"
    >
      <Suspense fallback={<div className="h-48" aria-hidden="true" />}>
        <DataDeletionContent />
      </Suspense>
    </PublicComplianceLayout>
  );
}
