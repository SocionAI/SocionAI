import React from "react";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function AboutPage(): React.ReactElement {
  return (
    <PublicComplianceLayout title="About GBS AI" eyebrow="Company &amp; Platform">
      <section className="space-y-2">
        <h2 className="text-lg font-bold">Our Mission</h2>
        <p>
          GBS AI unifies social publishing, Google Business Profile management, local SEO, CRM,
          unified messaging, and policy-safe AI automation for businesses, partners, and enterprise
          teams across web, Android, and iOS.
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="text-lg font-bold">Registered Business Identity</h2>
        <p>
          Operated by GBS AI Platform Operations. For partnership, billing, or compliance
          verification inquiries, reach out through our Contact page.
        </p>
      </section>
    </PublicComplianceLayout>
  );
}
