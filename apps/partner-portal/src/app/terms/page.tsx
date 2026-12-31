import { PulseCard } from "@socion/ui";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function PartnerTermsPage() {
  return (
    <PublicComplianceLayout
      title="Partner & Agency Terms of Service"
      eyebrow="Legal & Compliance"
      lastUpdated="December 31, 2026"
    >
      <div className="space-y-6">
        <p className="text-base leading-relaxed text-[#475569] dark:text-[#94A3B8]">
          These terms govern access to SocionAI for Partners across web, Android, and iOS. By
          registering an agency, restaurant, vendor, or reseller organization, you agree to operate
          within authorized client permissions and applicable platform policies.
        </p>

        <section className="grid gap-5 md:grid-cols-2">
          <PulseCard eyebrow="ELIGIBILITY" title="Verification & Account Authority">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Partner accounts must represent legitimate businesses authorized to act on behalf of
              any linked client organization. You are responsible for keeping KYC submissions,
              contact records, and staff role assignments accurate.
            </p>
          </PulseCard>
          <PulseCard eyebrow="CLIENT BOUNDARIES" title="Authorized Access Only">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Agencies and vendors may only access client data where an active organization
              membership and explicit authorization exist. Cross-portal access to Customer or
              Platform Administration consoles requires separate authorized credentials.
            </p>
          </PulseCard>
          <PulseCard eyebrow="WHITE-LABEL RULES" title="Brand & Domain Ownership">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Custom branding and domains apply strictly to your approved tenant scope. Partners
              must not misrepresent ownership of SocionAI trademarks or imply endorsement by
              third-party networks such as Google or Meta.
            </p>
          </PulseCard>
          <PulseCard eyebrow="SECURITY & MFA" title="Credential Stewardship">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Protect accounts with strong unique passwords and enable TOTP two-factor
              authentication. Active sessions must be revoked promptly when staff members leave or
              devices are lost.
            </p>
          </PulseCard>
        </section>

        <section className="rounded-xl border border-[#CBD5E1] bg-white p-6 text-xs leading-relaxed text-[#475569] dark:border-[#334155] dark:bg-[#111827] dark:text-[#94A3B8]">
          <h2 className="text-sm font-bold text-[#0F172A] dark:text-[#F8FAFC]">
            Suspension, Termination &amp; Questions
          </h2>
          <p className="mt-2">
            SocionAI may pause partner capabilities if verification expires, unlawful content is
            distributed, or security risks are detected. Questions regarding these terms may be sent
            to <strong className="text-[#0F172A] dark:text-[#F8FAFC]">partners@socionai.com</strong>.
          </p>
        </section>
      </div>
    </PublicComplianceLayout>
  );
}
