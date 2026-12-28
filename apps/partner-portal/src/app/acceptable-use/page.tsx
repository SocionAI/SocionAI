import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function PartnerAcceptableUsePage() {
  return (
    <PublicComplianceLayout title="Partner Acceptable Use Policy" eyebrow="Partner Conduct">
      <p>
        Partners may not use SocionAI for automated spam, fake review generation, non-consented voice recording, or
        bypassing platform rate limits (such as Instagram&apos;s 50 posts/24h cap or WhatsApp template rules).
      </p>
    </PublicComplianceLayout>
  );
}
