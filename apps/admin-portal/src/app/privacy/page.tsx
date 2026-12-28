import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function AdminPrivacyPage() {
  return (
    <PublicComplianceLayout title="Platform Administration Privacy & Governance" eyebrow="Admin Compliance">
      <section className="space-y-2">
        <h2 className="text-lg font-bold">1. Administrative Audit &amp; Least-Privilege Access</h2>
        <p>
          Platform administrators access tenant metadata strictly through audited control-plane endpoints with
          consolidated audit logging, RBAC Role Simulator validation, and PostgreSQL RLS enforcement.
        </p>
      </section>
      <section className="space-y-2">
        <h2 className="text-lg font-bold">2. Google API Services User Data Policy (Limited Use)</h2>
        <p>
          SocionAI&apos;s use and transfer to any other app of information received from Google APIs adheres to the Google
          API Services User Data Policy, including the Limited Use requirements.
        </p>
      </section>
    </PublicComplianceLayout>
  );
}
