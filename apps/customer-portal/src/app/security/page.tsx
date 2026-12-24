import React from "react";
import { PublicComplianceLayout } from "@/components/PublicComplianceLayout";

export default function SecurityPage(): React.ReactElement {
  return (
    <PublicComplianceLayout title="Security &amp; Compliance" eyebrow="Trust Center">
      <section className="space-y-2">
        <h2 className="text-lg font-bold">1. Encryption &amp; Credential Vault</h2>
        <p>
          All OAuth access and refresh tokens are encrypted at rest using AES-256-GCM with unique
          12-byte initialization vectors and authenticated additional data (AAD). Passwords are
          hashed using salted Argon2id.
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="text-lg font-bold">2. Multi-Tenant Database Isolation</h2>
        <p>
          Every tenant-scoped database table enforces PostgreSQL Row-Level Security (RLS) bound to
          the verified organization context on each request.
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="text-lg font-bold">3. Account Protection</h2>
        <p>
          Workspaces support TOTP two-factor authentication, one-time recovery codes, password
          history/complexity policies, active device/session revocation, and CAPTCHA bot defense.
        </p>
      </section>
    </PublicComplianceLayout>
  );
}
