import { PulseCard } from "@socion/ui";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function PartnerPrivacyPage() {
  return (
    <PublicComplianceLayout
      title="Partner & Vendor Privacy Policy"
      eyebrow="Legal & Compliance"
      lastUpdated="December 31, 2026"
    >
      <div className="space-y-6">
        <p className="text-base leading-relaxed text-[#475569] dark:text-[#94A3B8]">
          This policy explains how SocionAI collects, protects, and processes personal and business
          data for registered partners, agencies, restaurants, local vendors, and service providers
          using Partner Web, Android, and iOS.
        </p>

        <section className="grid gap-5 md:grid-cols-2">
          <PulseCard eyebrow="DATA COLLECTED" title="Partner Account & KYC Records">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              We store partner contact emails, organization details, role memberships, staff
              availability schedules, business verification documents, directory sync metadata, and
              payout ledger entries strictly needed to deliver partner operations.
            </p>
          </PulseCard>
          <PulseCard eyebrow="LIMITED USE" title="Third-Party API Data Standards">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              SocionAI follows the Google API Services User Data Policy (including Limited Use) and
              equivalent Meta, LinkedIn, X, YouTube, and WhatsApp rules. Authorized client OAuth
              data is never sold or shared with unrelated advertising networks.
            </p>
          </PulseCard>
          <PulseCard eyebrow="SAFEGUARDS" title="Encryption & Isolation">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Partner and client records are separated using PostgreSQL FORCE ROW LEVEL SECURITY.
              OAuth credentials are encrypted with AES-256-GCM using fresh unique 12-byte IVs per
              encryption call, and mobile sessions are stored in Expo SecureStore.
            </p>
          </PulseCard>
          <PulseCard eyebrow="YOUR CHOICES" title="Newsletter & Communication Consent">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Partner newsletter subscriptions require explicit opt-in consent, are scoped solely to
              the Partner portal, and include single-use, expiring unsubscribe links. Duplicate
              requests are handled cleanly without exposing subscriber status.
            </p>
          </PulseCard>
        </section>

        <section className="rounded-xl border border-[#CBD5E1] bg-white p-6 text-xs leading-relaxed text-[#475569] dark:border-[#334155] dark:bg-[#111827] dark:text-[#94A3B8]">
          <h2 className="text-sm font-bold text-[#0F172A] dark:text-[#F8FAFC]">
            Data Retention &amp; Inquiries
          </h2>
          <p className="mt-2">
            Records are retained while a partner account remains active or as required for financial
            settlement auditing and legal compliance. To submit a privacy request or request export
            assistance, email{" "}
            <strong className="text-[#0F172A] dark:text-[#F8FAFC]">privacy@socionai.com</strong>.
          </p>
        </section>
      </div>
    </PublicComplianceLayout>
  );
}
