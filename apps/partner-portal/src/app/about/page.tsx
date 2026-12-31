import { Icon3D, PulseCard } from "@socion/ui";
import Link from "next/link";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function PartnerAboutPage() {
  return (
    <PublicComplianceLayout
      title="About SocionAI Partner Network"
      eyebrow="Partner Ecosystem"
      lastUpdated="December 31, 2026"
    >
      <div className="space-y-8">
        <section className="space-y-3">
          <p className="text-base leading-relaxed">
            <strong>SocionAI for Partners</strong> is the dedicated operating portal for marketing
            agencies, restaurants, local service vendors, and white-label resellers. It stays
            strictly separated from the Customer Workspace and Platform Administration console so
            every partner team manages only authorized client accounts, business listings, staff
            availability, KYC records, and settlement statements.
          </p>
          <p className="text-sm leading-relaxed text-[#475569] dark:text-[#94A3B8]">
            Whether you run bookings for a single neighborhood venue or coordinate campaigns across
            dozens of client locations, Partner Web, Android, and iOS keep day-to-day execution
            consistent, auditable, and tenant-isolated.
          </p>
        </section>

        <section className="grid gap-5 md:grid-cols-3">
          <PulseCard eyebrow="WHO WE SERVE" title="Agencies & Resellers">
            <div className="mb-3">
              <Icon3D name="users" size="h-9 w-9" />
            </div>
            <p className="text-sm leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Onboard client brands into isolated workspaces, apply custom domains and white-label
              presentation where enabled, and track account health with role-based staff access.
            </p>
          </PulseCard>
          <PulseCard eyebrow="WHO WE SERVE" title="Restaurants & Local Vendors">
            <div className="mb-3">
              <Icon3D name="shop" size="h-9 w-9" />
            </div>
            <p className="text-sm leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Keep business profiles and local directory NAP records synchronized, configure
              weekday staff schedules, and manage customer bookings without switching platforms.
            </p>
          </PulseCard>
          <PulseCard eyebrow="WHO WE SERVE" title="Service Providers">
            <div className="mb-3">
              <Icon3D name="calendar" size="h-9 w-9" />
            </div>
            <p className="text-sm leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Submit verification documents once, publish structured availability windows, and
              review period payout records across desktop and mobile apps.
            </p>
          </PulseCard>
        </section>

        <section className="space-y-4">
          <h2 className="text-xl font-bold">How Partner Onboarding Works</h2>
          <div className="grid gap-4 md:grid-cols-4">
            {[
              {
                step: "1",
                title: "Register Partner Account",
                body: "Create an agency or vendor organization with verified email and CAPTCHA protection.",
              },
              {
                step: "2",
                title: "Complete KYC Review",
                body: "Upload business license or registration documents for tracked verification status.",
              },
              {
                step: "3",
                title: "Configure Operations",
                body: "Add staff availability windows, queue directory listings, and enable TOTP MFA.",
              },
              {
                step: "4",
                title: "Operate & Settle",
                body: "Manage authorized clients across Web, Android, and iOS with transparent payout tracking.",
              },
            ].map((item) => (
              <div
                key={item.step}
                className="rounded-xl border border-[#CBD5E1] bg-white p-5 dark:border-[#334155] dark:bg-[#111827]"
              >
                <span className="inline-flex h-7 w-7 items-center justify-center rounded-full bg-[#0F766E] text-xs font-bold text-white">
                  {item.step}
                </span>
                <h3 className="mt-3 text-sm font-bold">{item.title}</h3>
                <p className="mt-1.5 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
                  {item.body}
                </p>
              </div>
            ))}
          </div>
        </section>

        <section className="rounded-xl border border-[#CBD5E1] bg-[#F8FAFC] p-6 dark:border-[#334155] dark:bg-[#090D16]">
          <h2 className="text-base font-bold">Third-Party Trademarks</h2>
          <p className="mt-2 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
            Google, Google Business Profile, Google Analytics, Google Ads, YouTube, Meta, Facebook,
            Instagram, LinkedIn, X (Twitter), WhatsApp, Pinterest, and Apple Maps are trademarks of
            their respective owners. SocionAI is an independent software platform and is not
            affiliated with, endorsed by, or sponsored by those companies.
          </p>
          <div className="mt-4 flex flex-wrap gap-3 text-xs font-bold">
            <Link href="/pricing" className="text-[#0F766E] underline dark:text-[#2DD4BF]">
              Explore Partner Tiers
            </Link>
            <Link href="/security" className="text-[#0F766E] underline dark:text-[#2DD4BF]">
              Review Partner Security
            </Link>
            <Link href="/contact" className="text-[#0F766E] underline dark:text-[#2DD4BF]">
              Contact Partner Onboarding
            </Link>
          </div>
        </section>
      </div>
    </PublicComplianceLayout>
  );
}
