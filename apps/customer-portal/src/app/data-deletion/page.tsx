import React from "react";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function DataDeletionPage(): React.ReactElement {
  return (
    <PublicComplianceLayout
      title="User Data Deletion Instructions"
      eyebrow="Meta, Google &amp; Privacy Compliance"
    >
      <section className="space-y-2">
        <h2 className="text-lg font-bold">1. Self-Service Disconnection &amp; Deletion</h2>
        <p>
          You can disconnect any linked social or business account (Facebook, Instagram, WhatsApp,
          Google Business Profile, YouTube, LinkedIn, X) directly from{" "}
          <strong>Settings &amp; Connected Accounts</strong> inside your portal. Disconnecting
          immediately revokes and purges stored OAuth tokens.
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="text-lg font-bold">2. Full Account &amp; Workspace Removal</h2>
        <p>
          To request permanent deletion of your user profile and all associated workspace records,
          submit a request via our Contact page or email{" "}
          <strong>privacy@gbs-ai.example.com</strong> from your registered email address. Verified
          deletion requests are completed within 30 calendar days, excluding records retained for
          statutory tax/billing compliance.
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="text-lg font-bold">3. Meta Platform Callback Support</h2>
        <p>
          When you remove the GBS AI app from your Facebook or Instagram Settings &amp; Privacy
          dashboard, our automated callback records your deletion confirmation code and purges
          associated platform tokens.
        </p>
      </section>
    </PublicComplianceLayout>
  );
}
