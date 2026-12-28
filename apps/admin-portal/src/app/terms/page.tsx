import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function AdminTermsPage() {
  return (
    <PublicComplianceLayout title="Platform Administration Terms & Governance" eyebrow="Admin Legal">
      <p>
        Use of the SocionAI Administration Portal is restricted to authorized platform operators governing tenant
        provisioning, SOC/URL threat monitoring, release governance, and compliance exports.
      </p>
    </PublicComplianceLayout>
  );
}
