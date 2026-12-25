import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function AdminDataDeletionPage() {
  return (
    <PublicComplianceLayout title="Tenant Data Retention, Export & Deletion" eyebrow="GDPR / Meta Compliance">
      <p>
        Platform administrators manage tenant data retention policies, GDPR compliance export jobs, and Meta Data
        Deletion callbacks (<code>POST /api/v1/integrations/meta/data-deletion</code>).
      </p>
    </PublicComplianceLayout>
  );
}
