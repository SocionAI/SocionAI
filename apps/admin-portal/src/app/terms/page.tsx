import { PulseCard } from "@socion/ui";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function AdminTermsPage() {
  return (
    <PublicComplianceLayout
      title="Platform Administration Terms of Use"
      eyebrow="Legal & Governance"
      lastUpdated="December 31, 2026"
    >
      <div className="space-y-6">
        <p className="text-base leading-relaxed text-[#475569] dark:text-[#94A3B8]">
          Use of the SocionAI Platform Administration Portal is strictly limited to authorized
          administrators and operations personnel bound by organizational security policies and
          confidentiality obligations.
        </p>

        <section className="grid gap-5 md:grid-cols-2">
          <PulseCard eyebrow="ACCESS" title="Explicit Authorization">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Unauthorized sign-in attempts, credential sharing, or attempts to bootstrap or
              escalate privileges without approval are prohibited and subject to security logging.
            </p>
          </PulseCard>
          <PulseCard eyebrow="GOVERNANCE" title="Change Management">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Updates to global branding, footers, commercial plans, AI routing, and feature flags
              must follow preview, validation, and rollback discipline so active Customer and
              Partner experiences are not disrupted.
            </p>
          </PulseCard>
          <PulseCard eyebrow="DATA PROTECTION" title="Confidentiality & Exports">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Exported subscriber lists, audit records, and compliance reports remain confidential
              and must be stored and disposed of according to retention requirements.
            </p>
          </PulseCard>
          <PulseCard eyebrow="INCIDENTS" title="Prompt Reporting">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Suspected breaches, lost devices, or misconfigurations must be reported promptly to{" "}
              <strong className="text-[#0F172A] dark:text-[#F8FAFC]">security@socionai.com</strong>{" "}
              so active sessions can be revoked and investigated.
            </p>
          </PulseCard>
        </section>
      </div>
    </PublicComplianceLayout>
  );
}
