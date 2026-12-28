import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function PartnerCookiesPage() {
  return (
    <PublicComplianceLayout title="SocionAI for Partners Cookie Policy" eyebrow="Sessions & Cookies">
      <p>
        SocionAI for Partners uses strictly necessary HttpOnly, Secure, SameSite=Strict session cookies and
        CSRF/anti-abuse tokens to protect partner accounts and MFA sessions.
      </p>
    </PublicComplianceLayout>
  );
}
