import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function AdminAboutPage() {
  return (
    <PublicComplianceLayout title="About SocionAI Platform Administration" eyebrow="About">
      <p>
        The SocionAI Administration Portal provides centralized multi-tenant governance, release promotion gates, AI
        oversight, SOC security auditing, and white-label configuration.
      </p>
    </PublicComplianceLayout>
  );
}
