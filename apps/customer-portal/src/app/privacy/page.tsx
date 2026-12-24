import React from "react";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function PrivacyPolicyPage(): React.ReactElement {
  return (
    <PublicComplianceLayout title="Privacy Policy" eyebrow="Legal &amp; API Compliance">
      <section className="space-y-2">
        <h2 className="text-lg font-bold">1. Information We Collect</h2>
        <p>
          GBS AI collects account details (name, business email, organization profile), billing
          identifiers processed via certified payment processors, and authorized OAuth tokens for
          connected channels you explicitly link (such as Google Business Profile, Google Analytics,
          Google Ads, YouTube, Meta/Facebook/Instagram, WhatsApp Business, LinkedIn, X, and
          Pinterest).
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="text-lg font-bold">
          2. Google API Services User Data Policy (Limited Use Disclosure)
        </h2>
        <p>
          GBS AI&apos;s use and transfer to any other app of information received from Google APIs
          adheres to the Google API Services User Data Policy, including the Limited Use
          requirements. Data retrieved from Google Business Profile, YouTube, Google Analytics, and
          Google Ads is used solely to provide and improve user-facing analytics, publishing, and
          review-management features within your authorized workspace, and is never sold or used for
          third-party advertising or generalized model training.
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="text-lg font-bold">3. Security &amp; Tenant Isolation</h2>
        <p>
          OAuth credentials are encrypted at rest using AES-256-GCM with unique initialization
          vectors. Organization data is isolated using PostgreSQL Row-Level Security (RLS) so
          tenants cannot access another organization&apos;s records.
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="text-lg font-bold">4. Your Rights &amp; Data Deletion</h2>
        <p>
          You may export, correct, revoke OAuth connections, or request permanent deletion of your
          account and workspace data at any time via your workspace settings or our Data Deletion
          page.
        </p>
      </section>
    </PublicComplianceLayout>
  );
}
