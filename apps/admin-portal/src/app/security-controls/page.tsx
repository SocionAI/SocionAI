import { Icon3D, PulseCard } from "@socion/ui";
import Link from "next/link";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function AdminSecurityControlsPage() {
  return (
    <PublicComplianceLayout
      title="Platform Security & Access Controls"
      eyebrow="Governance Controls"
      lastUpdated="December 31, 2026"
    >
      <div className="space-y-8" data-testid="admin-security-controls-page">
        <section className="space-y-3">
          <p className="text-base leading-relaxed">
            Platform Administration enforces defense-in-depth across identity, cryptographic secret
            storage, approval workflows, and tenant boundaries. Unauthenticated visitors see zero
            operational records, tenant names, or secret values.
          </p>
        </section>

        <section className="grid gap-5 md:grid-cols-3">
          <PulseCard eyebrow="IDENTITY & RBAC" title="Approval & Role Assignment State Machine">
            <div className="mb-3">
              <Icon3D name="shield" size="h-9 w-9" />
            </div>
            <p className="text-sm leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Accounts progress through Registered, Verification Pending, Approval Pending,
              Approved, and Role Assigned states with immutable role assignment audit trails.
            </p>
          </PulseCard>

          <PulseCard eyebrow="CRYPTOGRAPHY" title="Write-Only AES-256-GCM Secret Vault">
            <div className="mb-3">
              <Icon3D name="gear" size="h-9 w-9" />
            </div>
            <p className="text-sm leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Provider credentials (Stripe, Razorpay, Twilio SMS, MSG91 SMS) are encrypted per write
              with unique 12-byte IVs and masked in every Admin Web and Mobile response.
            </p>
          </PulseCard>

          <PulseCard eyebrow="MULTI-TENANCY" title="PostgreSQL FORCE Row-Level Security">
            <div className="mb-3">
              <Icon3D name="doc" size="h-9 w-9" />
            </div>
            <p className="text-sm leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Every tenant-scoped table enforces `FORCE ROW LEVEL SECURITY` bound to authenticated
              transaction settings so administrative and tenant traffic cannot cross boundaries.
            </p>
          </PulseCard>
        </section>

        <div className="flex flex-wrap gap-3">
          <Link
            href="/operations-scope"
            className="inline-flex min-h-10 items-center rounded-lg border border-[#CBD5E1] px-4 py-2 text-sm font-semibold hover:border-[#0F766E] dark:border-[#334155]"
          >
            Platform Operations Scope
          </Link>
          <Link
            href="/security"
            className="inline-flex min-h-10 items-center rounded-lg bg-[#0F766E] px-4 py-2 text-sm font-bold text-white hover:bg-[#115E59]"
          >
            Security Architecture
          </Link>
        </div>
      </div>
    </PublicComplianceLayout>
  );
}
