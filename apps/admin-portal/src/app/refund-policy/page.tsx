import { PulseCard } from "@socion/ui";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function AdminRefundPolicyPage() {
  return (
    <PublicComplianceLayout
      title="Billing, Credit & Refund Governance Policy"
      eyebrow="Finance Governance"
      lastUpdated="December 31, 2026"
    >
      <div className="space-y-6">
        <p className="text-base leading-relaxed text-[#475569] dark:text-[#94A3B8]">
          Platform Administration oversees subscription billing disputes, promotional credits,
          prepaid messaging wallet adjustments, and partner payout reversals under documented
          financial controls and audit traceability.
        </p>

        <section className="grid gap-5 md:grid-cols-3">
          <PulseCard eyebrow="VERIFICATION" title="Evidence Before Adjustment">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Refunds and credits require verified billing records, invoice references, or confirmed
              service disruption documentation before approval.
            </p>
          </PulseCard>
          <PulseCard eyebrow="AI & WALLET METERING" title="Exact Settlement Ledger">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Adjustments to AI token allowances or prepaid WhatsApp wallet balances preserve
              append-only accounting history rather than mutating prior ledger entries.
            </p>
          </PulseCard>
          <PulseCard eyebrow="APPROVALS" title="Audited Execution">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              All administrative billing overrides are restricted to authorized billing roles and
              logged for financial reconciliation. Escalations:{" "}
              <strong className="text-[#0F172A] dark:text-[#F8FAFC]">billing@socionai.com</strong>.
            </p>
          </PulseCard>
        </section>
      </div>
    </PublicComplianceLayout>
  );
}
