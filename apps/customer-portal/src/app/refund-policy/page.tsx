import React from "react";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function RefundPolicyPage(): React.ReactElement {
  return (
    <PublicComplianceLayout
      title="Refund &amp; Cancellation Policy"
      eyebrow="Billing &amp; Payment Compliance"
    >
      <section className="space-y-2">
        <h2 className="text-lg font-bold">1. Subscription Cancellations</h2>
        <p>
          You may cancel your monthly or annual subscription at any time from Billing &amp; Usage in
          your portal. Cancellations stop future renewals while preserving access through the end of
          the current paid billing period.
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="text-lg font-bold">2. Refund Eligibility</h2>
        <p>
          New annual subscriptions are eligible for a full refund within 14 calendar days of initial
          purchase if minimal platform quota has been consumed. Duplicate charges or verified billing
          errors are refunded in full within 5–7 business days to the original payment method.
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="text-lg font-bold">3. Usage-Based &amp; Messaging Credits</h2>
        <p>
          Prepaid AI token packs and WhatsApp messaging credits that have already been consumed are
          non-refundable. Unconsumed credit balances from erroneous charges will be refunded upon
          support review.
        </p>
      </section>
    </PublicComplianceLayout>
  );
}
