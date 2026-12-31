import { Icon3D, PulseCard } from "@socion/ui";
import Link from "next/link";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function AdminPricingPage() {
  return (
    <PublicComplianceLayout
      title="Enterprise Licensing & Plan Governance"
      eyebrow="Commercial Governance"
      lastUpdated="December 31, 2026"
    >
      <div className="space-y-8">
        <p className="text-base leading-relaxed text-[#475569] dark:text-[#94A3B8]">
          Platform Administration manages the commercial catalog powering Customer SaaS plans,
          Partner/Agency programs, Enterprise contracts, and Sandbox evaluation workspaces. No
          customer pricing figures or tenant contract details are exposed on this public page.
        </p>

        <section className="grid gap-5 md:grid-cols-3">
          <PulseCard eyebrow="CATALOG" title="Plans, Entitlements & Coupons">
            <div className="mb-3">
              <Icon3D name="money" size="h-9 w-9" />
            </div>
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Define subscription tiers, feature flags, seat allowances, promotional coupons, and
              billing cycles with audited change tracking.
            </p>
          </PulseCard>
          <PulseCard eyebrow="AI FINOPS" title="Two-Phase Token Accounting">
            <div className="mb-3">
              <Icon3D name="chart" size="h-9 w-9" />
            </div>
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Every AI generation reserves estimated tokens before execution and settles against
              exact provider usage, supporting budget caps and predictable invoicing.
            </p>
          </PulseCard>
          <PulseCard eyebrow="TENANT MODELS" title="Multi-Tier Architecture">
            <div className="mb-3">
              <Icon3D name="globe" size="h-9 w-9" />
            </div>
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Supports Enterprise internal SSO tenants, Commercial Multi-Tenant SaaS workspaces,
              Partner agency structures, and isolated Sandbox evaluation environments.
            </p>
          </PulseCard>
        </section>

        <section className="rounded-xl border border-[#CBD5E1] bg-white p-6 text-xs leading-relaxed text-[#475569] dark:border-[#334155] dark:bg-[#111827] dark:text-[#94A3B8]">
          <h2 className="text-sm font-bold text-[#0F172A] dark:text-[#F8FAFC]">
            Authorized Management
          </h2>
          <p className="mt-2">
            Commercial catalog changes require authenticated platform administrator privileges and
            are restricted by role. Review platform service health on{" "}
            <Link href="/status" className="font-semibold text-[#0F766E] underline dark:text-[#2DD4BF]">
              System Status
            </Link>{" "}
            or return to the{" "}
            <Link href="/" className="font-semibold text-[#0F766E] underline dark:text-[#2DD4BF]">
              Admin Entry Page
            </Link>
            .
          </p>
        </section>
      </div>
    </PublicComplianceLayout>
  );
}
