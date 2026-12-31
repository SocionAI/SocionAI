import { Icon3D, PulseCard } from "@socion/ui";
import Link from "next/link";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function PartnerSecurityPage() {
  return (
    <PublicComplianceLayout
      title="Partner Security & Data Isolation"
      eyebrow="Trust & Security"
      lastUpdated="December 31, 2026"
    >
      <div className="space-y-8">
        <p className="text-base leading-relaxed text-[#475569] dark:text-[#94A3B8]">
          Every partner operation — from KYC document submission to multi-client directory syncing
          and payout reporting — runs inside isolated database and session boundaries. Security
          controls are enforced in backend APIs and PostgreSQL policies, never solely through UI
          visibility.
        </p>

        <section className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
          <PulseCard eyebrow="ISOLATION" title="PostgreSQL Row-Level Security">
            <div className="mb-3">
              <Icon3D name="shield" size="h-9 w-9" />
            </div>
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Tenant-scoped tables enforce PostgreSQL FORCE ROW LEVEL SECURITY keyed to the
              verified organization context on every request, preventing cross-partner or
              cross-client data leakage.
            </p>
          </PulseCard>
          <PulseCard eyebrow="ACCESS CONTROL" title="Cross-Portal Session Guards">
            <div className="mb-3">
              <Icon3D name="key" size="h-9 w-9" />
            </div>
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Partner Web, Android, and iOS validate active AGENCY organization membership on login
              and session hydration. Customer and Admin identities are blocked from entering
              partner workspaces.
            </p>
          </PulseCard>
          <PulseCard eyebrow="IDENTITY" title="MFA, Passwords & CAPTCHA">
            <div className="mb-3">
              <Icon3D name="check" size="h-9 w-9" />
            </div>
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Passwords are stored with Argon2id hashing. Accounts support TOTP two-factor
              authentication, active session management, and CAPTCHA protection on public auth
              endpoints.
            </p>
          </PulseCard>
          <PulseCard eyebrow="ENCRYPTION" title="Protected OAuth & Storage">
            <div className="mb-3">
              <Icon3D name="globe" size="h-9 w-9" />
            </div>
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Connected social and directory OAuth tokens are encrypted using AES-256-GCM with fresh
              unique 12-byte initialization vectors. Mobile tokens reside in Expo SecureStore.
            </p>
          </PulseCard>
          <PulseCard eyebrow="NETWORK DEFENSE" title="SSRF & Replay Protection">
            <div className="mb-3">
              <Icon3D name="search" size="h-9 w-9" />
            </div>
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              External URL handling enforces DNS validation against private and link-local IP
              ranges, while webhook handlers verify HMAC signatures and reject stale replays.
            </p>
          </PulseCard>
          <PulseCard eyebrow="ACCOUNTABILITY" title="Auditability & Cookies">
            <div className="mb-3">
              <Icon3D name="doc" size="h-9 w-9" />
            </div>
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Web sessions use HttpOnly, Secure, SameSite=Strict cookies. Administrative actions on
              brand configs, verification, and subscriber exports record immutable audit events.
            </p>
          </PulseCard>
        </section>

        <section className="rounded-xl border border-[#CBD5E1] bg-white p-6 text-sm dark:border-[#334155] dark:bg-[#111827]">
          <h2 className="text-base font-bold">Reporting a Partner Security Issue</h2>
          <p className="mt-2 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
            If you suspect unauthorized account activity, exposed credentials, or a potential
            vulnerability impacting partner operations, revoke active sessions under{" "}
            <strong>Security &amp; MFA</strong> and notify{" "}
            <a
              href="mailto:security@socionai.com"
              className="font-semibold text-[#0F766E] underline dark:text-[#2DD4BF]"
            >
              security@socionai.com
            </a>{" "}
            immediately. Review live probe health on the{" "}
            <Link href="/status" className="font-semibold text-[#0F766E] underline dark:text-[#2DD4BF]">
              System Status
            </Link>{" "}
            page.
          </p>
        </section>
      </div>
    </PublicComplianceLayout>
  );
}
