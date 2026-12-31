import { PulseCard } from "@socion/ui";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function AdminPrivacyPage() {
  return (
    <PublicComplianceLayout
      title="Platform Administration Privacy Notice"
      eyebrow="Legal & Privacy"
      lastUpdated="December 31, 2026"
    >
      <div className="space-y-6">
        <p className="text-base leading-relaxed text-[#475569] dark:text-[#94A3B8]">
          This notice explains how SocionAI processes administrator account metadata, governance
          audit trails, and operational newsletter subscriptions associated with the Administration
          Portal across web, Android, and iOS.
        </p>

        <section className="grid gap-5 md:grid-cols-2">
          <PulseCard eyebrow="OPERATOR DATA" title="Administrative Identity Records">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              We maintain operator emails, assigned platform roles, MFA enrollment status, active
              session metadata, and timestamps required to authenticate and audit privileged
              actions.
            </p>
          </PulseCard>
          <PulseCard eyebrow="AUDIT LOGS" title="Redacted Security Events">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Security and governance audit logs automatically redact secrets and record only the
              actor identifier, event category, scope, and outcome required for accountability.
            </p>
          </PulseCard>
          <PulseCard eyebrow="SUBSCRIBER PROTECTION" title="Portal-Scoped Newsletters">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Newsletter subscribers are isolated per portal scope (customer, partner, admin). Admin
              subscriptions capture explicit consent and deliver single-use, expiring unsubscribe
              links with SHA-256 token hashing at rest.
            </p>
          </PulseCard>
          <PulseCard eyebrow="COMPLIANCE" title="Limited Use & Separation">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              SocionAI adheres to Google API Services User Data Policy Limited Use requirements.
              Operational access to tenant records is audited and strictly bounded by RBAC.
            </p>
          </PulseCard>
        </section>

        <section className="rounded-xl border border-[#CBD5E1] bg-white p-6 text-xs leading-relaxed text-[#475569] dark:border-[#334155] dark:bg-[#111827] dark:text-[#94A3B8]">
          <h2 className="text-sm font-bold text-[#0F172A] dark:text-[#F8FAFC]">Privacy Contact</h2>
          <p className="mt-2">
            Direct privacy inquiries or operator offboarding requests to{" "}
            <strong className="text-[#0F172A] dark:text-[#F8FAFC]">privacy@socionai.com</strong>.
          </p>
        </section>
      </div>
    </PublicComplianceLayout>
  );
}
