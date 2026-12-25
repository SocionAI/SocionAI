import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function AdminSecurityPage() {
  return (
    <PublicComplianceLayout title="Platform Security, SOC & RLS Architecture" eyebrow="Security">
      <p>
        Enforces PostgreSQL FORCE ROW LEVEL SECURITY across all tenant tables, AES-256-GCM OAuth token vaulting,
        SSRF-hardened URL Threat SOAR, TOTP MFA, and dynamic SVG + audio CAPTCHA.
      </p>
    </PublicComplianceLayout>
  );
}
