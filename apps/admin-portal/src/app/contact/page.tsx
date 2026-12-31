import { Icon3D, PulseCard } from "@socion/ui";
import Link from "next/link";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function AdminContactPage() {
  return (
    <PublicComplianceLayout
      title="Platform Operations & Security Contact"
      eyebrow="Operations Support"
      lastUpdated="December 31, 2026"
    >
      <div className="space-y-8">
        <p className="text-base leading-relaxed text-[#475569] dark:text-[#94A3B8]">
          Use the escalation channels below for platform administration access, incident response,
          security disclosures, or privacy compliance requests. Never share passwords, MFA seeds, or
          API keys in email messages.
        </p>

        <section className="grid gap-5 md:grid-cols-3">
          <PulseCard eyebrow="INCIDENTS & ACCESS" title="Platform Operations">
            <div className="mb-3">
              <Icon3D name="bell" size="h-9 w-9" />
            </div>
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Role provisioning requests, environment access reviews, release approvals, and
              platform reliability escalations.
            </p>
            <a
              href="mailto:ops@socionai.com"
              className="mt-4 inline-flex min-h-10 items-center rounded-lg border border-[#CBD5E1] px-3.5 text-xs font-bold text-[#0F766E] hover:border-[#0F766E] dark:border-[#334155] dark:text-[#2DD4BF]"
            >
              ops@socionai.com
            </a>
          </PulseCard>
          <PulseCard eyebrow="VULNERABILITIES" title="Security Response">
            <div className="mb-3">
              <Icon3D name="shield" size="h-9 w-9" />
            </div>
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Report suspected unauthorized access, credential exposure, or security defects
              affecting SocionAI services or infrastructure.
            </p>
            <a
              href="mailto:security@socionai.com"
              className="mt-4 inline-flex min-h-10 items-center rounded-lg border border-[#CBD5E1] px-3.5 text-xs font-bold text-[#0F766E] hover:border-[#0F766E] dark:border-[#334155] dark:text-[#2DD4BF]"
            >
              security@socionai.com
            </a>
          </PulseCard>
          <PulseCard eyebrow="DATA PROTECTION" title="Privacy & Compliance">
            <div className="mb-3">
              <Icon3D name="doc" size="h-9 w-9" />
            </div>
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Coordinate GDPR/data-deletion verification, subscriber export audits, and regulatory
              documentation inquiries.
            </p>
            <a
              href="mailto:privacy@socionai.com"
              className="mt-4 inline-flex min-h-10 items-center rounded-lg border border-[#CBD5E1] px-3.5 text-xs font-bold text-[#0F766E] hover:border-[#0F766E] dark:border-[#334155] dark:text-[#2DD4BF]"
            >
              privacy@socionai.com
            </a>
          </PulseCard>
        </section>

        <section className="rounded-xl border border-[#CBD5E1] bg-white p-6 text-xs dark:border-[#334155] dark:bg-[#111827]">
          <p className="font-bold">Quick Links</p>
          <div className="mt-3 flex flex-wrap gap-3">
            <Link href="/status" className="text-[#0F766E] underline dark:text-[#2DD4BF]">
              System Status
            </Link>
            <Link href="/security" className="text-[#0F766E] underline dark:text-[#2DD4BF]">
              Security Architecture
            </Link>
            <Link href="/acceptable-use" className="text-[#0F766E] underline dark:text-[#2DD4BF]">
              Operator Acceptable Use
            </Link>
          </div>
        </section>
      </div>
    </PublicComplianceLayout>
  );
}
