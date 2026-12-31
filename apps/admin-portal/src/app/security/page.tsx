import { Icon3D, PulseCard } from "@socion/ui";
import Link from "next/link";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function AdminSecurityPage() {
  return (
    <PublicComplianceLayout
      title="Platform Administration Security Architecture"
      eyebrow="Security & Governance"
      lastUpdated="December 31, 2026"
    >
      <div className="space-y-8">
        <p className="text-base leading-relaxed text-[#475569] dark:text-[#94A3B8]">
          Because Platform Administration governs multi-tenant configuration, brand publishing,
          newsletter subscriber data, and operational monitoring, it enforces defense-in-depth
          controls on both web and mobile clients as well as every backend API route.
        </p>

        <section className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
          <PulseCard eyebrow="AUTHENTICATION" title="Strict Platform Admin Gate">
            <div className="mb-3">
              <Icon3D name="key" size="h-9 w-9" />
            </div>
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Every administrative route checks verified platform-admin identity and RBAC role in
              FastAPI dependencies. Customer and Partner tokens receive HTTP 401/403 rejections.
            </p>
          </PulseCard>
          <PulseCard eyebrow="CREDENTIAL DEFENSE" title="Argon2id, MFA & CAPTCHA">
            <div className="mb-3">
              <Icon3D name="shield" size="h-9 w-9" />
            </div>
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Accounts use Argon2id password hashing, TOTP multi-factor authentication, dynamic
              CAPTCHA verification, and rate-limited authentication endpoints.
            </p>
          </PulseCard>
          <PulseCard eyebrow="AUDIT TRAIL" title="Immutable Security Events">
            <div className="mb-3">
              <Icon3D name="doc" size="h-9 w-9" />
            </div>
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Brand/footer draft updates, publishes, rollbacks, newsletter subscriber removals, and
              CSV exports emit structured audit events with automatic secret redaction.
            </p>
          </PulseCard>
          <PulseCard eyebrow="TENANT ISOLATION" title="PostgreSQL FORCE RLS">
            <div className="mb-3">
              <Icon3D name="globe" size="h-9 w-9" />
            </div>
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Tenant-scoped tables enforce Row-Level Security keyed to verified transaction context.
              DEV, QA, and PROD run strictly separated databases, keys, queues, and credentials.
            </p>
          </PulseCard>
          <PulseCard eyebrow="CSV & URL SAFETY" title="Injection & SSRF Controls">
            <div className="mb-3">
              <Icon3D name="search" size="h-9 w-9" />
            </div>
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Admin footer URLs allow only safe http(s) or relative paths; CSV subscriber exports
              neutralize spreadsheet formula characters; outbound requests reject private IPs.
            </p>
          </PulseCard>
          <PulseCard eyebrow="SESSIONS" title="Encrypted Cookies & SecureStore">
            <div className="mb-3">
              <Icon3D name="check" size="h-9 w-9" />
            </div>
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Web sessions rely on HttpOnly, Secure, SameSite=Strict cookies; Admin Android and iOS
              apps disable public self-registration and store tokens in Expo SecureStore.
            </p>
          </PulseCard>
        </section>

        <section className="rounded-xl border border-[#CBD5E1] bg-white p-6 text-xs leading-relaxed text-[#475569] dark:border-[#334155] dark:bg-[#111827] dark:text-[#94A3B8]">
          <h2 className="text-sm font-bold text-[#0F172A] dark:text-[#F8FAFC]">
            Security Escalation
          </h2>
          <p className="mt-2">
            Report vulnerabilities or suspected unauthorized administrative activity to{" "}
            <strong className="text-[#0F172A] dark:text-[#F8FAFC]">security@socionai.com</strong>.
            Check live probe availability via{" "}
            <Link href="/status" className="font-semibold text-[#0F766E] underline dark:text-[#2DD4BF]">
              System Status
            </Link>
            .
          </p>
        </section>
      </div>
    </PublicComplianceLayout>
  );
}
