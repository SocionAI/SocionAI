import { PulseCard } from "@socion/ui";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function PartnerAcceptableUsePage() {
  return (
    <PublicComplianceLayout
      title="Partner Acceptable Use Policy"
      eyebrow="Partner Governance"
      lastUpdated="December 31, 2026"
    >
      <div className="space-y-6">
        <p className="text-base leading-relaxed text-[#475569] dark:text-[#94A3B8]">
          Partners, agencies, restaurants, and vendors using SocionAI agree to act responsibly on
          behalf of their own businesses and authorized client organizations. Violation of these
          standards may result in feature throttling, suspension of partner verification, or account
          termination.
        </p>

        <section className="grid gap-5 md:grid-cols-2">
          <PulseCard eyebrow="HONEST REPRESENTATION" title="Accurate KYC & Directory Data">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Submitted business licenses, ownership records, tax identifiers, addresses, phone
              numbers, and directory NAP listings must be truthful, current, and authorized by the
              represented business.
            </p>
          </PulseCard>
          <PulseCard eyebrow="CHANNEL COMPLIANCE" title="No Spam or Platform Abuse">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Automated spam, unsolicited bulk messaging, fabricated reviews, review gating, or
              attempts to bypass third-party rate limits (such as Instagram publishing caps) are
              strictly prohibited.
            </p>
          </PulseCard>
          <PulseCard eyebrow="CONSENT & RECORDING" title="Messaging & Voice Compliance">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              WhatsApp outreach requires verified opt-in and approved templates. Cloud telephony or
              AI-assisted call workflows must capture legally required consent prior to recording or
              automated follow-up.
            </p>
          </PulseCard>
          <PulseCard eyebrow="SECURITY BOUNDARIES" title="Respect Tenant Isolation">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Partners must never probe other tenants, share administrative credentials across
              unrelated client teams, or attempt to access Customer or Platform Administration APIs
              outside their authorized scope.
            </p>
          </PulseCard>
        </section>

        <section className="rounded-xl border border-[#CBD5E1] bg-white p-6 text-xs leading-relaxed text-[#475569] dark:border-[#334155] dark:bg-[#111827] dark:text-[#94A3B8]">
          <h2 className="text-sm font-bold text-[#0F172A] dark:text-[#F8FAFC]">
            Enforcement &amp; Appeals
          </h2>
          <p className="mt-2">
            Suspected misuse may be reviewed by Platform Administration with supporting audit logs.
            To report abuse or appeal an enforcement action, contact{" "}
            <strong className="text-[#0F172A] dark:text-[#F8FAFC]">partners@socionai.com</strong>{" "}
            with your partner organization identifier and incident details.
          </p>
        </section>
      </div>
    </PublicComplianceLayout>
  );
}
