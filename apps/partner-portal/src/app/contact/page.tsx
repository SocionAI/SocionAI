import { Icon3D, PulseCard } from "@socion/ui";
import Link from "next/link";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function PartnerContactPage() {
  const channels = [
    {
      eyebrow: "ONBOARDING & KYC",
      title: "Partner Registration & Verification",
      icon: "users" as const,
      email: "partners@socionai.com",
      desc: "Questions about registering an agency, restaurant, or local vendor organization, submitting business license documents, or checking KYC review progress.",
    },
    {
      eyebrow: "FINANCE & PAYOUTS",
      title: "Settlement & Billing Support",
      icon: "money" as const,
      email: "billing@socionai.com",
      desc: "Clarifications on payout ledger periods, invoice reconciliation, white-label tier adjustments, or refund requests.",
    },
    {
      eyebrow: "SECURITY & PRIVACY",
      title: "Security & Data Requests",
      icon: "shield" as const,
      email: "security@socionai.com",
      desc: "Report suspected unauthorized access, request client data erasure verification, or coordinate privacy/compliance reviews.",
    },
  ];

  return (
    <PublicComplianceLayout
      title="Partner Support & Onboarding Contact"
      eyebrow="Partner Support"
      lastUpdated="December 31, 2026"
    >
      <div className="space-y-8">
        <p className="text-base leading-relaxed text-[#475569] dark:text-[#94A3B8]">
          Reach the SocionAI partner operations team using the dedicated channel matching your
          request. Include your partner organization name and any relevant reference ID (never send
          passwords, TOTP secrets, or API keys by email).
        </p>

        <section className="grid gap-5 md:grid-cols-3">
          {channels.map((ch) => (
            <PulseCard key={ch.title} eyebrow={ch.eyebrow} title={ch.title}>
              <div className="mb-3">
                <Icon3D name={ch.icon} size="h-9 w-9" />
              </div>
              <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
                {ch.desc}
              </p>
              <a
                href={`mailto:${ch.email}`}
                className="mt-4 inline-flex min-h-10 items-center rounded-lg border border-[#CBD5E1] px-3.5 text-xs font-bold text-[#0F766E] hover:border-[#0F766E] dark:border-[#334155] dark:text-[#2DD4BF]"
              >
                {ch.email}
              </a>
            </PulseCard>
          ))}
        </section>

        <section className="rounded-xl border border-[#CBD5E1] bg-white p-6 dark:border-[#334155] dark:bg-[#111827]">
          <h2 className="text-lg font-bold">Helpful Self-Service Resources</h2>
          <div className="mt-4 grid gap-3 text-xs sm:grid-cols-2 lg:grid-cols-4">
            <Link
              href="/status"
              className="rounded-lg border border-[#CBD5E1] p-3.5 font-semibold hover:border-[#0F766E] dark:border-[#334155]"
            >
              Live System Status →
            </Link>
            <Link
              href="/security"
              className="rounded-lg border border-[#CBD5E1] p-3.5 font-semibold hover:border-[#0F766E] dark:border-[#334155]"
            >
              Partner Security Guide →
            </Link>
            <Link
              href="/data-deletion"
              className="rounded-lg border border-[#CBD5E1] p-3.5 font-semibold hover:border-[#0F766E] dark:border-[#334155]"
            >
              Data Deletion Workflow →
            </Link>
            <Link
              href="/pricing"
              className="rounded-lg border border-[#CBD5E1] p-3.5 font-semibold hover:border-[#0F766E] dark:border-[#334155]"
            >
              Partner Tiers &amp; Capabilities →
            </Link>
          </div>
        </section>
      </div>
    </PublicComplianceLayout>
  );
}
