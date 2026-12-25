import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function PartnerStatusPage() {
  return (
    <PublicComplianceLayout title="Partner Portal Service Status" eyebrow="Operations">
      <p>
        All GBS AI Partner Portal services (KYC Verification, Directory NAP Sync, Bookings, Payout Ledger, and OAuth
        Vault) are operational.
      </p>
    </PublicComplianceLayout>
  );
}
