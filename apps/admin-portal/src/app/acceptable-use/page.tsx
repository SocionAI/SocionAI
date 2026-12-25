import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function AdminAcceptableUsePage() {
  return (
    <PublicComplianceLayout title="Operator Acceptable Use & Change Control" eyebrow="Governance">
      <p>
        Operators must enforce DEV/QA/PROD environment isolation, pre-deploy PostgreSQL backups, and Change Impact
        Analysis before promoting any platform release.
      </p>
    </PublicComplianceLayout>
  );
}
