import { Database, KeyRound, Lock, Mail, Settings2, ShieldCheck } from "lucide-react";
import Link from "next/link";
import React from "react";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function SecurityPage(): React.ReactElement {
  return (
    <PublicComplianceLayout title="Security &amp; Compliance Trust Center" eyebrow="Trust Center">
      <section className="socion-hero-enter space-y-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="text-lg font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
              Security Architecture Overview
            </h2>
            <p className="mt-1 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              SocionAI is engineered on a 4-layer zero-trust architecture designed to isolate every
              customer organization, protect third-party OAuth credentials, and enforce verifiable
              human-in-the-loop governance.
            </p>
          </div>
          <div className="flex flex-wrap gap-2.5 shrink-0">
            <Link
              href="/settings/security"
              className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-[var(--brand-primary)] px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-[#0D9488] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:bg-[var(--brand-primary)] dark:hover:bg-[#14B8A6] dark:focus-visible:outline-[#2DD4BF]"
            >
              <Settings2 className="h-4 w-4" aria-hidden="true" />
              Manage Workspace Security
            </Link>
            <Link
              href="/contact"
              className="inline-flex min-h-11 items-center gap-2 rounded-lg border border-[#CBD5E1] bg-white px-4 py-2 text-xs font-semibold text-[var(--brand-ink)] transition-colors hover:border-[var(--brand-primary)] hover:text-[var(--brand-primary)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:border-[#334155] dark:bg-[#111827] dark:text-[#F8FAFC] dark:hover:border-[#2DD4BF] dark:hover:text-[#2DD4BF] dark:focus-visible:outline-[#2DD4BF]"
            >
              <Mail className="h-4 w-4" aria-hidden="true" />
              Report a Security Issue
            </Link>
          </div>
        </div>

        <div className="grid gap-4 md:grid-cols-2">
          <div className="rounded-xl border border-[#CBD5E1] bg-white p-4 transition-all duration-200 hover:-translate-y-0.5 hover:shadow-md dark:border-[#334155] dark:bg-[#111827]">
            <h3 className="flex items-center gap-2 text-sm font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
              <Lock className="h-4 w-4 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />
              1. AES-256-GCM Credential Vault
            </h3>
            <p className="mt-1.5 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              All OAuth access and refresh tokens are encrypted at rest using AES-256-GCM with a
              fresh 12-byte CSPRNG IV per write and organization/connection-bound authenticated
              additional data (AAD). Passwords are hashed with salted Argon2id.
            </p>
          </div>
          <div className="rounded-xl border border-[#CBD5E1] bg-white p-4 transition-all duration-200 hover:-translate-y-0.5 hover:shadow-md dark:border-[#334155] dark:bg-[#111827]">
            <h3 className="flex items-center gap-2 text-sm font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
              <Database className="h-4 w-4 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />
              2. PostgreSQL FORCE ROW LEVEL SECURITY
            </h3>
            <p className="mt-1.5 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Every tenant-scoped table enforces PostgreSQL RLS bound to{" "}
              <code>app.current_tenant_id</code> from the verified session. Runtime connections are
              verified on startup and pool checkout to use a non-superuser, <code>NOBYPASSRLS</code>{" "}
              application role.
            </p>
          </div>
          <div className="rounded-xl border border-[#CBD5E1] bg-white p-4 transition-all duration-200 hover:-translate-y-0.5 hover:shadow-md dark:border-[#334155] dark:bg-[#111827]">
            <h3 className="flex items-center gap-2 text-sm font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
              <KeyRound className="h-4 w-4 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />
              3. Identity, MFA &amp; Session Controls
            </h3>
            <p className="mt-1.5 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              HttpOnly, Secure, SameSite=Strict session cookies, TOTP MFA with 8 hashed recovery
              codes, SVG + audio CAPTCHA bot defense, and per-device session revocation.
            </p>
          </div>
          <div className="rounded-xl border border-[#CBD5E1] bg-white p-4 transition-all duration-200 hover:-translate-y-0.5 hover:shadow-md dark:border-[#334155] dark:bg-[#111827]">
            <h3 className="flex items-center gap-2 text-sm font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
              <ShieldCheck className="h-4 w-4 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />
              4. SSRF &amp; Webhook Replay Defense
            </h3>
            <p className="mt-1.5 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Outbound URLs and crawler redirects enforce HTTPS, verify X.509 certificates, and
              validate DNS resolution against RFC 1918/3927 and metadata IPs (
              <code>169.254.169.254</code>). Inbound webhooks verify HMAC signatures with 5-minute
              replay rejection.
            </p>
          </div>
        </div>
      </section>

      <section className="rounded-xl border border-[#CBD5E1] bg-white p-5 dark:border-[#334155] dark:bg-[#111827]">
        <h2 className="text-base font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
          Verified Infrastructure &amp; Operational Disclosures
        </h2>
        <div className="mt-3 grid gap-3 text-xs md:grid-cols-2">
          <div className="rounded-lg border border-[#E2E8F0] p-3.5 dark:border-[#1E293B]">
            <h3 className="font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
              Encryption in Transit (TLS)
            </h3>
            <p className="mt-1 leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Outbound provider integrations enforce HTTPS with strict X.509 certificate hostname
              verification. Inbound customer web and API traffic TLS termination is handled at the
              deployment edge/reverse-proxy layer in staged and production environments.
            </p>
          </div>
          <div className="rounded-lg border border-[#E2E8F0] p-3.5 dark:border-[#1E293B]">
            <h3 className="font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
              Key Management &amp; Environment Guards
            </h3>
            <p className="mt-1 leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Encryption and signing secrets are injected via environment configuration with startup
              validators that reject default development keys, wildcard hosts, or cross-environment
              database/bucket references in QA and Production. Token envelopes carry key-version
              metadata to support key-ring rotation.
            </p>
          </div>
          <div className="rounded-lg border border-[#E2E8F0] p-3.5 dark:border-[#1E293B]">
            <h3 className="font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
              Database Isolation &amp; Audit Append-Only Controls
            </h3>
            <p className="mt-1 leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              The application runtime role has <code>UPDATE</code>, <code>DELETE</code>, and{" "}
              <code>TRUNCATE</code> revoked on audit log tables, which are guarded by database
              triggers and a dedicated retention service principal. Database superuser and
              table-owner roles remain outside the application-role restriction boundary.
            </p>
          </div>
          <div className="rounded-lg border border-[#E2E8F0] p-3.5 dark:border-[#1E293B]">
            <h3 className="font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
              Disconnection, Soft Deletion &amp; Media Erasure
            </h3>
            <p className="mt-1 leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Disconnecting a social or business integration immediately clears encrypted OAuth
              tokens, marks credentials revoked, and triggers upstream token revocation where
              supported. Workspace archival uses soft deletion; permanent database and S3/MinIO
              media erasure is processed through verified data-deletion requests within 30 days.
            </p>
          </div>
        </div>
      </section>

      <section className="rounded-xl border border-[#CBD5E1] bg-white p-5 dark:border-[#334155] dark:bg-[#111827]">
        <h2 className="text-base font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
          Data Retention, Encryption &amp; Compliance Workflows
        </h2>
        <div className="mt-3 space-y-2.5 text-xs md:hidden">
          <div className="rounded-lg border border-[#CBD5E1] p-3 dark:border-[#26221D]">
            <p className="font-bold">OAuth Tokens &amp; API Keys</p>
            <p className="mt-1 opacity-80">AES-256-GCM (unique 12-byte IV) · Revoked immediately on disconnect or offboarding</p>
          </div>
          <div className="rounded-lg border border-[#CBD5E1] p-3 dark:border-[#26221D]">
            <p className="font-bold">Tenant CRM, Posts &amp; Media</p>
            <p className="mt-1 opacity-80">PostgreSQL RLS + S3 private buckets · Soft-delete + GDPR export &amp; deletion workflow</p>
          </div>
          <div className="rounded-lg border border-[#CBD5E1] p-3 dark:border-[#26221D]">
            <p className="font-bold">Security &amp; Audit Logs</p>
            <p className="mt-1 opacity-80">Application-enforced append-only audit records · Configurable retention (default 365 days)</p>
          </div>
        </div>
        <div className="mt-3 hidden overflow-x-auto md:block">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-[#CBD5E1] dark:border-[#26221D]">
                <th className="py-2 pr-4 font-bold">Data Category</th>
                <th className="py-2 pr-4 font-bold">Encryption / Isolation</th>
                <th className="py-2 font-bold">Retention &amp; Deletion</th>
              </tr>
            </thead>
            <tbody>
              <tr className="border-b border-[#CBD5E1]/60 dark:border-[#26221D]/60">
                <td className="py-2 pr-4 font-semibold">OAuth Tokens &amp; API Keys</td>
                <td className="py-2 pr-4">AES-256-GCM (unique 12-byte IV)</td>
                <td className="py-2">Revoked immediately on disconnect or offboarding</td>
              </tr>
              <tr className="border-b border-[#CBD5E1]/60 dark:border-[#26221D]/60">
                <td className="py-2 pr-4 font-semibold">Tenant CRM, Posts &amp; Media</td>
                <td className="py-2 pr-4">PostgreSQL RLS + S3 private buckets</td>
                <td className="py-2">Soft-delete + GDPR export &amp; deletion workflow</td>
              </tr>
              <tr>
                <td className="py-2 pr-4 font-semibold">Security &amp; Audit Logs</td>
                <td className="py-2 pr-4">Application-enforced append-only audit records</td>
                <td className="py-2">Configurable retention (default 365 days)</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div className="mt-4 flex flex-wrap gap-2">
          <Link
            href="/privacy"
            className="inline-flex min-h-11 items-center rounded-lg px-3 py-2 text-xs font-bold text-[var(--brand-primary)] underline underline-offset-4 transition-colors hover:bg-[var(--brand-primary)]/10 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:text-[#2DD4BF] dark:hover:bg-[#2DD4BF]/10 dark:focus-visible:outline-[#2DD4BF]"
          >
            Privacy Policy
          </Link>
          <Link
            href="/terms"
            className="inline-flex min-h-11 items-center rounded-lg px-3 py-2 text-xs font-bold text-[var(--brand-primary)] underline underline-offset-4 transition-colors hover:bg-[var(--brand-primary)]/10 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:text-[#2DD4BF] dark:hover:bg-[#2DD4BF]/10 dark:focus-visible:outline-[#2DD4BF]"
          >
            Terms of Service
          </Link>
          <Link
            href="/refund-policy"
            className="inline-flex min-h-11 items-center rounded-lg px-3 py-2 text-xs font-bold text-[var(--brand-primary)] underline underline-offset-4 transition-colors hover:bg-[var(--brand-primary)]/10 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:text-[#2DD4BF] dark:hover:bg-[#2DD4BF]/10 dark:focus-visible:outline-[#2DD4BF]"
          >
            Refund &amp; Cancellation
          </Link>
          <Link
            href="/data-deletion"
            className="inline-flex min-h-11 items-center rounded-lg px-3 py-2 text-xs font-bold text-[var(--brand-primary)] underline underline-offset-4 transition-colors hover:bg-[var(--brand-primary)]/10 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--brand-primary)] dark:text-[#2DD4BF] dark:hover:bg-[#2DD4BF]/10 dark:focus-visible:outline-[#2DD4BF]"
          >
            Data Deletion Instructions
          </Link>
        </div>
      </section>
    </PublicComplianceLayout>
  );
}
