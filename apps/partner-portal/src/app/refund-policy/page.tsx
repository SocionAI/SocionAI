import { PulseCard } from "@socion/ui";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function PartnerRefundPolicyPage() {
  return (
    <PublicComplianceLayout
      title="Partner Payout & Refund Policy"
      eyebrow="Finance & Billing"
      lastUpdated="December 31, 2026"
    >
      <div className="space-y-6">
        <p className="text-base leading-relaxed text-[#475569] dark:text-[#94A3B8]">
          SocionAI maintains transparent settlement and billing adjustment policies for registered
          partners, agencies, and vendors. Every payout entry and adjustment is recorded with period
          labels and audit history.
        </p>

        <section className="grid gap-5 md:grid-cols-2">
          <PulseCard eyebrow="SETTLEMENTS" title="Payout Cycles & Eligibility">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Approved partner payouts appear under the Payouts workspace once KYC verification is
              complete and applicable settlement thresholds or billing periods close without open
              disputes.
            </p>
          </PulseCard>
          <PulseCard eyebrow="REFUNDS & CREDITS" title="Disputed Charges & Adjustments">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Duplicate charges or verified billing errors are eligible for refund or account
              credit following review. Refunded client transactions may result in corresponding
              adjustments to pending partner settlements.
            </p>
          </PulseCard>
          <PulseCard eyebrow="CANCELLATION" title="Partner Plan Changes">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Partners may downgrade or cancel optional add-on tiers before the next renewal cycle.
              Active services remain accessible through the end of the paid billing period unless
              terminated for policy violations.
            </p>
          </PulseCard>
          <PulseCard eyebrow="DOCUMENTATION" title="How to Request Review">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Email{" "}
              <strong className="text-[#0F172A] dark:text-[#F8FAFC]">billing@socionai.com</strong>{" "}
              with your partner organization name, settlement period label, and invoice reference.
            </p>
          </PulseCard>
        </section>
      </div>
    </PublicComplianceLayout>
  );
}
