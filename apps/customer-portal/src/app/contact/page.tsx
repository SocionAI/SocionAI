import React from "react";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function ContactPage(): React.ReactElement {
  return (
    <PublicComplianceLayout title="Contact &amp; Support" eyebrow="Help &amp; Compliance Desk">
      <section className="grid gap-4 md:grid-cols-2">
        <div className="rounded-xl border border-[#E5E0D8] bg-white p-5 dark:border-[#26221D] dark:bg-[#141210]">
          <h2 className="text-base font-bold">Customer &amp; Partner Support</h2>
          <p className="mt-2 text-xs opacity-80">
            Email: <strong>support@gbs-ai.example.com</strong>
          </p>
          <p className="mt-1 text-xs opacity-80">
            Response SLA: Within 1 business day for standard plans; 4 hours for Partner &amp;
            Enterprise plans.
          </p>
        </div>

        <div className="rounded-xl border border-[#E5E0D8] bg-white p-5 dark:border-[#26221D] dark:bg-[#141210]">
          <h2 className="text-base font-bold">Privacy, Security &amp; Billing Compliance</h2>
          <p className="mt-2 text-xs opacity-80">
            Privacy &amp; Data Deletion: <strong>privacy@gbs-ai.example.com</strong>
          </p>
          <p className="mt-1 text-xs opacity-80">
            Billing &amp; Refunds: <strong>billing@gbs-ai.example.com</strong>
          </p>
        </div>
      </section>
    </PublicComplianceLayout>
  );
}
