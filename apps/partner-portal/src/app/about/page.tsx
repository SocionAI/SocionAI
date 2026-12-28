import { Scale } from "lucide-react";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function PartnerAboutPage() {
  return (
    <PublicComplianceLayout title="About SocionAI Partner Network" eyebrow="About">
      <div className="space-y-4">
        <section className="rounded-xl border border-[#CBD5E1] bg-white p-5 dark:border-[#334155] dark:bg-[#111827]">
          <h2 className="flex items-center gap-2 text-base font-bold text-[var(--brand-ink)] dark:text-[#F8FAFC]">
            <Scale className="h-4 w-4 text-[var(--brand-primary)] dark:text-[#2DD4BF]" aria-hidden="true" />
            Third-Party Trademarks
          </h2>
          <p className="mt-2 text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
            Google, Google Business Profile, Google Analytics, Google Ads, YouTube, Meta, Facebook,
            Instagram, LinkedIn, X (Twitter), WhatsApp, Pinterest, and TikTok are trademarks of
            their respective owners. SocionAI is not affiliated with, endorsed by, or sponsored by
            these companies.
          </p>
        </section>

        <section className="rounded-xl border border-[#CBD5E1] bg-white p-5 dark:border-[#334155] dark:bg-[#111827]">
          <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
            The SocionAI Partner &amp; Vendor Portal empowers agencies, restaurants, and service
            providers to manage KYC onboarding, multi-directory NAP listings, bookings, customer
            success plans, and settlements in one workspace.
          </p>
        </section>
      </div>
    </PublicComplianceLayout>
  );
}