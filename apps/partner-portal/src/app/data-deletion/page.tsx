import { PulseCard } from "@socion/ui";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function PartnerDataDeletionPage() {
  return (
    <PublicComplianceLayout
      title="Partner Data Deletion & Offboarding"
      eyebrow="Privacy & Erasure"
      lastUpdated="December 31, 2026"
    >
      <div className="space-y-6">
        <p className="text-base leading-relaxed text-[#475569] dark:text-[#94A3B8]">
          Partners and authorized client administrators can revoke connected integrations, remove
          staff access, and request deletion of partner-managed records in accordance with privacy
          obligations and retention laws.
        </p>

        <section className="grid gap-5 md:grid-cols-3">
          <PulseCard eyebrow="STEP 1" title="Revoke Tokens & Sessions">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Disconnect linked third-party OAuth accounts and revoke active web and mobile
              sessions from <strong>Security &amp; MFA</strong> to immediately stop background sync.
            </p>
          </PulseCard>
          <PulseCard eyebrow="STEP 2" title="Submit Deletion Request">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Email{" "}
              <strong className="text-[#0F172A] dark:text-[#F8FAFC]">privacy@socionai.com</strong>{" "}
              from the verified organization owner address specifying the partner organization ID
              and records to erase.
            </p>
          </PulseCard>
          <PulseCard eyebrow="STEP 3" title="Verification & Audit Trail">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Tenant-scoped operational data is deleted or anonymized while immutable security and
              financial ledger summaries required by law are retained in minimal non-sensitive form.
            </p>
          </PulseCard>
        </section>

        <section className="rounded-xl border border-[#CBD5E1] bg-white p-6 text-xs leading-relaxed text-[#475569] dark:border-[#334155] dark:bg-[#111827] dark:text-[#94A3B8]">
          <h2 className="text-sm font-bold text-[#0F172A] dark:text-[#F8FAFC]">
            Meta &amp; Newsletter Erasure Requests
          </h2>
          <p className="mt-2">
            Automated Meta data-deletion callbacks are supported via the platform integration
            endpoint. Newsletter subscribers can remove themselves instantly using the single-use
            unsubscribe link sent in their confirmation email.
          </p>
        </section>
      </div>
    </PublicComplianceLayout>
  );
}
