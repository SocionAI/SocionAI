import React from "react";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function AcceptableUsePage(): React.ReactElement {
  return (
    <PublicComplianceLayout
      title="Acceptable Use &amp; Platform Safety Policy"
      eyebrow="API &amp; Channel Protection"
    >
      <section className="space-y-2">
        <h2 className="text-lg font-bold">1. Official APIs Only</h2>
        <p>
          GBS AI operates strictly through official, authorized APIs. Users and partners must never
          use the platform to scrape third-party websites, bypass rate limits, or automate
          unauthorized browser actions.
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="text-lg font-bold">2. Prohibited Automation &amp; Messaging</h2>
        <p>
          Prohibited activities include generating fake or incentivized reviews on Google Business
          Profile, sending unsolicited bulk messages on WhatsApp without documented opt-in consent,
          or running synthetic likes, follows, or comment spam on Meta, YouTube, X, or LinkedIn.
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="text-lg font-bold">3. Human-in-the-Loop Safeguards</h2>
        <p>
          Sensitive customer engagements—including low-rating review replies and outbound campaign
          broadcasts—require explicit approval workflows before publication.
        </p>
      </section>
    </PublicComplianceLayout>
  );
}
