import { Icon3D, PulseCard } from "@socion/ui";
import Link from "next/link";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function PartnerCapabilitiesPage() {
  return (
    <PublicComplianceLayout
      title="Partner, Agency & Vendor Capabilities"
      eyebrow="Partner Hub"
      lastUpdated="December 31, 2026"
    >
      <div className="space-y-8" data-testid="partner-capabilities-page">
        <section className="space-y-3">
          <p className="text-base leading-relaxed">
            <strong>SocionAI for Partners</strong> equips agencies, restaurants, local vendors, and
            multi-location service providers with tenant-isolated client management, KYC document
            verification, weekday booking schedules, directory NAP sync, and transparent payouts.
          </p>
        </section>

        <section className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
          <PulseCard eyebrow="CLIENT GOVERNANCE" title="Multi-Client Tenant Switcher">
            <div className="mb-3">
              <Icon3D name="users" size="h-9 w-9" />
            </div>
            <p className="text-sm leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Switch seamlessly between authorized client workspaces while PostgreSQL Row-Level
              Security guarantees zero cross-client data bleed.
            </p>
          </PulseCard>

          <PulseCard eyebrow="VERIFICATION" title="KYC & Approval State Tracking">
            <div className="mb-3">
              <Icon3D name="shield" size="h-9 w-9" />
            </div>
            <p className="text-sm leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Submit business registration documents, monitor Pending/Approved/Role-Assigned status,
              and enforce read-only guardrails until privileges are approved.
            </p>
          </PulseCard>

          <PulseCard eyebrow="SCHEDULING" title="Bookings & Directory Operations">
            <div className="mb-3">
              <Icon3D name="calendar" size="h-9 w-9" />
            </div>
            <p className="text-sm leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Configure staff weekday availability slots, prevent overlapping bookings, and push
              consistent business listings across external directories.
            </p>
          </PulseCard>
        </section>

        <div className="flex flex-wrap gap-3">
          <Link
            href="/mobile-apps"
            className="inline-flex min-h-10 items-center rounded-lg border border-[#CBD5E1] px-4 py-2 text-sm font-semibold hover:border-[#0F766E] dark:border-[#334155]"
          >
            Partner Mobile Apps
          </Link>
          <Link
            href="/pricing"
            className="inline-flex min-h-10 items-center rounded-lg bg-[#0F766E] px-4 py-2 text-sm font-bold text-white hover:bg-[#115E59]"
          >
            View Partner Tiers
          </Link>
        </div>
      </div>
    </PublicComplianceLayout>
  );
}
