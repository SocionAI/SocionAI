import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function PartnerCookiesPage() {
  return (
    <PublicComplianceLayout title="Partner Portal Cookie Policy" eyebrow="Sessions & Cookies">
      <p>
        GBS AI Partner Portal uses strictly necessary HttpOnly, Secure, SameSite=Strict session cookies and
        CSRF/anti-abuse tokens to protect partner accounts and MFA sessions.
      </p>
    </PublicComplianceLayout>
  );
}
