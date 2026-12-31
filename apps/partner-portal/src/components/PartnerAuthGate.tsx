"use client";

import { AuthGate, PortalFooter, type AuthGateSessionPayload } from "@socion/ui";
import React from "react";
import { PartnerPublicHeader } from "@/components/PartnerPublicHeader";
import {
  PARTNER_ACCESS_DENIED_MESSAGE,
  partnerOrganizations,
  type SessionOrganization,
} from "@/lib/partner-access";

/**
 * Partner sign-in / registration gate.
 *
 * Validation runs against the server's answer (the login response carries each
 * organization's `org_type`), so a customer or administrator credential is refused
 * here with an explanation instead of reaching the Partner workspace.
 */
export function PartnerAuthGate({
  initialMode,
  onAuthenticated,
  onBackToHome,
}: {
  initialMode: "login" | "register" | "reset";
  onAuthenticated: (payload: AuthGateSessionPayload) => void;
  onBackToHome: () => void;
}): React.ReactElement {
  return (
    <AuthGate
      eyebrow="VENDORS, AGENCIES & SERVICE PROVIDERS"
      modes={["login", "register", "reset"]}
      initialMode={initialMode}
      defaultOrgType="AGENCY"
      orgPlaceholder="Partner / Agency / Vendor name"
      emailPlaceholder="partner@company.com"
      emailAriaLabel="Partner email"
      passwordAriaLabel="Password"
      testIdPrefix="partner"
      modeTitles={{
        login: "SocionAI for Partners",
        register: "Create Partner & Agency Account",
        reset: "Reset Partner Password via Email OTP",
      }}
      modeLabels={{ reset: "Forgot OTP" }}
      submitLabels={{
        login: "Sign In to SocionAI for Partners",
        register: "Create Partner Account",
      }}
      validateSession={(data: AuthGateSessionPayload) =>
        partnerOrganizations(
          (data as unknown as { organizations?: SessionOrganization[] }).organizations,
        ).length > 0
          ? null
          : PARTNER_ACCESS_DENIED_MESSAGE
      }
      onBackToHome={onBackToHome}
      backToHomeLabel="Back to Landing"
      onAuthenticated={onAuthenticated}
      pageHeaderSlot={<PartnerPublicHeader onLogin={undefined} onRegister={undefined} />}
      pageFooterSlot={
        <PortalFooter
          portalScope="partner"
          brandTitle="SocionAI for Partners"
        />
      }
    />
  );
}
