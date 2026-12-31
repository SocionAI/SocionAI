import { PulseCard } from "@socion/ui";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function AdminAcceptableUsePage() {
  return (
    <PublicComplianceLayout
      title="Administrator Acceptable Use Policy"
      eyebrow="Operator Governance"
      lastUpdated="December 31, 2026"
    >
      <div className="space-y-6">
        <p className="text-base leading-relaxed text-[#475569] dark:text-[#94A3B8]">
          Access to the SocionAI Platform Administration Console is restricted to explicitly
          authorized personnel acting strictly in support of platform reliability, customer safety,
          legal compliance, and approved operational tasks.
        </p>

        <section className="grid gap-5 md:grid-cols-2">
          <PulseCard eyebrow="LEAST PRIVILEGE" title="Role-Scoped Actions">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Operators must use only accounts provisioned for their role, never share credentials,
              and enable multi-factor authentication on every administrative identity across web,
              Android, and iOS.
            </p>
          </PulseCard>
          <PulseCard eyebrow="RELEASE SAFETY" title="Environment Separation">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Never test experimental scripts or unverified migrations directly in PROD. Promotions
              follow DEV → QA → PROD governance gates with verified backups and change impact
              analysis.
            </p>
          </PulseCard>
          <PulseCard eyebrow="SUBSCRIBER & PII CARE" title="Lawful Data Handling">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Newsletter subscriber exports, tenant records, and compliance reports may be accessed
              only for documented business or legal obligations. All sensitive actions emit audit
              events.
            </p>
          </PulseCard>
          <PulseCard eyebrow="PROHIBITED CONDUCT" title="No Unauthorized Disclosure">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Exposing tenant identifiers, secret tokens, private keys, or operational logs in
              public landing pages, tickets, commits, or external channels is strictly forbidden.
            </p>
          </PulseCard>
        </section>
      </div>
    </PublicComplianceLayout>
  );
}
