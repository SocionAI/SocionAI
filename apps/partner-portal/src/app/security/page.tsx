import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function PartnerSecurityPage() {
  return (
    <PublicComplianceLayout title="Partner Security & Tenant Isolation" eyebrow="Security">
      <p>
        Partner accounts are protected by Argon2id password hashing, TOTP Multi-Factor Authentication with 8 hashed
        recovery codes, dynamic SVG + audio CAPTCHA, AES-256-GCM OAuth token encryption, and PostgreSQL RLS.
      </p>
    </PublicComplianceLayout>
  );
}
