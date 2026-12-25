import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function PartnerDataDeletionPage() {
  return (
    <PublicComplianceLayout title="Partner Data Deletion & Offboarding" eyebrow="GDPR / Meta Compliance">
      <section className="space-y-2">
        <h2 className="text-lg font-bold">1. Revoking OAuth &amp; Deleting KYC Records</h2>
        <p>
          Partners may disconnect external social/directory integrations at any time from Security &amp; Integrations or
          request full tenant data deletion via GDPR Compliance Export / Offboarding.
        </p>
      </section>
      <section className="space-y-2">
        <h2 className="text-lg font-bold">2. Meta Data Deletion Callback</h2>
        <p>
          Signed Meta deletion requests are handled automatically at{" "}
          <code>POST /api/v1/integrations/meta/data-deletion</code> with confirmation code tracking.
        </p>
      </section>
    </PublicComplianceLayout>
  );
}
