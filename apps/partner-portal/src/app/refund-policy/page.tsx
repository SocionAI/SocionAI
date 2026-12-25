import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function PartnerRefundPolicyPage() {
  return (
    <PublicComplianceLayout title="Partner Payout, Settlement & Refund Policy" eyebrow="Partner Finance">
      <section className="space-y-2">
        <h2 className="text-lg font-bold">1. Settlement Cadence</h2>
        <p>
          Verified partner payouts are recorded in the Partner Payout Ledger and settled according to your active
          vendor agreement after dispute and refund windows clear.
        </p>
      </section>
      <section className="space-y-2">
        <h2 className="text-lg font-bold">2. Customer Refunds &amp; Charge-backs</h2>
        <p>
          Approved booking or service refunds are reconciled against upcoming partner settlements with full audit
          traceability in the billing ledger.
        </p>
      </section>
    </PublicComplianceLayout>
  );
}
