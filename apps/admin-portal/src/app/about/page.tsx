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
          <PulseCard eyebrow="TENANCY" title="Multi-Tenant Oversight">
            <div className="mb-3">
              <Icon3D name="shield" size="h-9 w-9" />
            </div>
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Supervise organization lifecycle, commercial plans, coupons, and taxonomy governance
              with strict PostgreSQL Row-Level Security boundaries.
            </p>
          </PulseCard>
          <PulseCard eyebrow="CONFIGURATION" title="Brand Studio & CMS">
            <div className="mb-3">
              <Icon3D name="palette" size="h-9 w-9" />
            </div>
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Draft, validate, publish, and roll back portal branding, navigation footers, social
              profiles, newsletter controls, and CMS pages across web and mobile.
            </p>
          </PulseCard>
          <PulseCard eyebrow="AI SAFETY" title="Provider & Quota Governance">
            <div className="mb-3">
              <Icon3D name="robot" size="h-9 w-9" />
            </div>
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Configure model routing, fallback hierarchies, token metering rules, and creative
              studio governance from a single audited interface.
            </p>
          </PulseCard>
          <PulseCard eyebrow="RELIABILITY" title="Release & Audit Control">
            <div className="mb-3">
              <Icon3D name="rocket" size="h-9 w-9" />
            </div>
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Coordinate environment separation across DEV, QA, and PROD, track incidents, review
              health probes, and audit sensitive administrative mutations.
            </p>
          </PulseCard>
        </section>

        <section className="rounded-xl border border-[#CBD5E1] bg-white p-6 text-xs leading-relaxed text-[#475569] dark:border-[#334155] dark:bg-[#111827] dark:text-[#94A3B8]">
          <h2 className="text-sm font-bold text-[#0F172A] dark:text-[#F8FAFC]">
            Zero Public Disclosure Principle
          </h2>
          <p className="mt-2">
            Public informational pages under this portal deliberately omit tenant names, user
            counts, subscriber lists, internal endpoints, and operational metrics. Authenticate via{" "}
            <Link href="/" className="font-semibold text-[#0F766E] underline dark:text-[#2DD4BF]">
              Administrator Sign In
            </Link>{" "}
            with MFA to access governance modules permitted by your assigned platform role.
          </p>
        </section>
      </div>
    </PublicComplianceLayout>
  );
}
