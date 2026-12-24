import React from "react";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function TermsOfServicePage(): React.ReactElement {
  return (
    <PublicComplianceLayout title="Terms of Service" eyebrow="Legal Agreements">
      <section className="space-y-2">
        <h2 className="text-lg font-bold">1. Scope of Service</h2>
        <p>
          These Terms govern access to the GBS AI Customer Portal, Partner Portal, Admin Portal,
          and companion Android/iOS mobile applications. By creating an account, you represent that
          you are authorized to act on behalf of your business or organization.
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="text-lg font-bold">2. Authorized Third-Party Integrations</h2>
        <p>
          When connecting external platforms (Google, Meta, YouTube, WhatsApp, LinkedIn, X,
          Pinterest), you must comply with each provider&apos;s platform terms and rate limits.
          Automated or AI-assisted actions remain under your workspace&apos;s approval and
          compliance controls.
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="text-lg font-bold">3. Subscriptions, Renewals &amp; Cancellation</h2>
        <p>
          Paid plans renew automatically at the end of each billing cycle unless cancelled prior to
          the renewal date. Applicable taxes are calculated at checkout. Refer to our Refund Policy
          for cancellation and refund eligibility.
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="text-lg font-bold">4. Partner &amp; Vendor Obligations</h2>
        <p>
          Partners and agencies managing client workspaces must obtain explicit client
          authorization before connecting external accounts or publishing content on a client&apos;s
          behalf.
        </p>
      </section>
    </PublicComplianceLayout>
  );
}
