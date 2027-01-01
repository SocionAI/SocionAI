import { Icon3D, PulseCard } from "@socion/ui";
import Link from "next/link";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function AdminAboutPage() {
  return (
    <PublicComplianceLayout
      title="About SocionAI Platform Administration"
      eyebrow="Platform Governance"
      lastUpdated="December 31, 2026"
    >
      <div className="space-y-8">
        <p className="text-base leading-relaxed text-[#475569] dark:text-[#94A3B8]">
          The <strong>SocionAI Platform Administration Portal</strong> is the isolated control
          plane used by authorized platform operators and governance teams. It coordinates
          multi-tenant lifecycle management, brand and footer configuration, AI provider policies,
          release readiness, and immutable security auditing without exposing operational records
          to public visitors, Customer workspaces, or Partner accounts.
        </p>

        <section className="grid gap-5 md:grid-cols-2 lg:grid-cols-4">
          <PulseCard
            eyebrow="TENANCY"
            title="Multi-Tenant Oversight"
            icon={<Icon3D name="shield" size="h-9 w-9" />}
          >
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Supervise organization lifecycle, commercial plans, coupons, and taxonomy governance
              with strict PostgreSQL Row-Level Security boundaries.
            </p>
          </PulseCard>
          <PulseCard
            eyebrow="CONFIGURATION"
            title="Brand Studio & CMS"
            icon={<Icon3D name="palette" size="h-9 w-9" />}
          >
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Draft, validate, publish, and roll back portal branding, navigation footers, social
              profiles, newsletter controls, and CMS pages across web and mobile.
            </p>
          </PulseCard>
          <PulseCard
            eyebrow="AI SAFETY"
            title="Provider & Quota Governance"
            icon={<Icon3D name="robot" size="h-9 w-9" />}
          >
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Configure model routing, fallback hierarchies, token metering rules, and creative
              studio governance from a single audited interface.
            </p>
          </PulseCard>
          <PulseCard
            eyebrow="RELIABILITY"
            title="Release & Audit Control"
            icon={<Icon3D name="rocket" size="h-9 w-9" />}
          >
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Coordinate environment separation across DEV, QA, and PROD, track incidents, review
              health probes, and audit sensitive administrative mutations.
            </p>
          </PulseCard>
        </section>

        <PulseCard
          eyebrow="SECURITY POSTURE"
          title="Zero Public Disclosure Principle"
          icon={<Icon3D name="shield" size="h-9 w-9" />}
          compact
        >
          <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
            Public informational pages under this portal deliberately omit tenant names, user
            counts, subscriber lists, internal endpoints, and operational metrics. Authenticate via{" "}
            <Link href="/" className="font-semibold text-[#0F766E] underline dark:text-[#2DD4BF]">
              Administrator Sign In
            </Link>{" "}
            with MFA to access governance modules permitted by your assigned platform role.
          </p>
        </PulseCard>
      </div>
    </PublicComplianceLayout>
  );
}
