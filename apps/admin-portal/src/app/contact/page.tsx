import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function AdminContactPage() {
  return (
    <PublicComplianceLayout title="Platform Operations & Security Contact" eyebrow="Contact">
      <p>
        For SOC escalations, compliance audits, or enterprise release approvals, contact{" "}
        <strong>ops-security@socionai.com</strong>.
      </p>
    </PublicComplianceLayout>
  );
}
