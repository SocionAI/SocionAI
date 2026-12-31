import { PulseCard } from "@socion/ui";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function AdminDataDeletionPage() {
  return (
    <PublicComplianceLayout
      title="Data Deletion & Erasure Governance"
      eyebrow="Compliance & Erasure"
      lastUpdated="December 31, 2026"
    >
      <div className="space-y-6">
        <p className="text-base leading-relaxed text-[#475569] dark:text-[#94A3B8]">
          This page outlines how SocionAI handles verified erasure requests across Customer,
          Partner, and Administration portals while maintaining legal audit integrity and strict
          tenant isolation.
        </p>

        <section className="grid gap-5 md:grid-cols-3">
          <PulseCard eyebrow="IDENTITY CHECK" title="Verified Request Intake">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Erasure requests require authenticated ownership or verified email confirmation to
              prevent unauthorized deletion of tenant records or newsletter subscriptions.
            </p>
          </PulseCard>
          <PulseCard eyebrow="SCOPED REMOVAL" title="Portal & Tenant Isolation">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Admin newsletter deletion removes records strictly within the selected portal scope
              (customer, partner, or admin) and emits a redacted audit event.
            </p>
          </PulseCard>
          <PulseCard eyebrow="RETENTION LIMITS" title="Minimal Audit Footprint">
            <p className="text-xs leading-relaxed text-[#475569] dark:text-[#94A3B8]">
              Once erasure completes, personal content and active OAuth tokens are purged while
              non-sensitive audit references required by law remain intact. Contact{" "}
              <strong className="text-[#0F172A] dark:text-[#F8FAFC]">privacy@socionai.com</strong>.
            </p>
          </PulseCard>
        </section>
      </div>
    </PublicComplianceLayout>
  );
}
