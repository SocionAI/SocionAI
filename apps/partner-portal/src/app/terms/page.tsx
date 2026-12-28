import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function PartnerTermsPage() {
  return (
    <PublicComplianceLayout title="SocionAI for Partners Terms of Service" eyebrow="Partner Legal">
      <section className="space-y-2">
        <h2 className="text-lg font-bold">1. Partner Onboarding &amp; KYC</h2>
        <p>
          Approved vendors, restaurants, and service agencies must submit accurate KYC verification documents and
          maintain truthful business Name, Address, and Phone (NAP) directory listings.
        </p>
      </section>
      <section className="space-y-2">
        <h2 className="text-lg font-bold">2. Third-Party Platform Policy Compliance</h2>
        <p>
          Partners must comply with Google Business Profile, Meta, LinkedIn, X, YouTube, and WhatsApp platform rules,
          including manual approval for review replies under 3 stars and explicit opt-in for messaging.
        </p>
      </section>
    </PublicComplianceLayout>
  );
}
