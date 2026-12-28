import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function PartnerPrivacyPage() {
  return (
    <PublicComplianceLayout title="Partner Privacy Policy & API Data Disclosure" eyebrow="Partner Compliance">
      <section className="space-y-2">
        <h2 className="text-lg font-bold">1. Partner &amp; Managed Client Data</h2>
        <p>
          SocionAI processes partner KYC verification documents, directory NAP listings, staff availability schedules,
          and authorized client channel tokens strictly under PostgreSQL Row-Level Security (RLS) tenant isolation.
        </p>
      </section>
      <section className="space-y-2">
        <h2 className="text-lg font-bold">2. Google API Services User Data Policy (Limited Use)</h2>
        <p>
          SocionAI&apos;s use and transfer to any other app of information received from Google APIs adheres to the Google
          API Services User Data Policy, including the Limited Use requirements. Partner-managed OAuth tokens are
          encrypted with AES-256-GCM and used solely to perform partner-authorized publishing, directory sync, and
          analytics operations.
        </p>
      </section>
    </PublicComplianceLayout>
  );
}
