"use client";

import { AuthGate, NavigationFooter, type AuthGateSessionPayload } from "@socion/ui";
import Link from "next/link";
import React from "react";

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
      pageFooterSlot={
        <NavigationFooter
          fullWidth
          brandTitle="SocionAI for Partners"
          description="Partner, agency, restaurant, and vendor operations with multi-client isolation, bookings, and payouts."
          groups={[
            {
              title: "Platform",
              links: [
                { href: "/about", label: "About" },
                { href: "/pricing", label: "Plans" },
                { href: "/status", label: "Status" },
                { href: "/contact", label: "Contact" },
              ],
            },
            {
              title: "Trust & Security",
              links: [
                { href: "/security", label: "Security" },
                { href: "/data-deletion", label: "Data Deletion" },
              ],
            },
            {
              title: "Legal",
              links: [
                { href: "/privacy", label: "Privacy" },
                { href: "/terms", label: "Terms" },
                { href: "/refund-policy", label: "Refund Policy" },
                { href: "/acceptable-use", label: "Acceptable Use" },
                { href: "/cookies", label: "Cookies" },
              ],
            },
          ]}
          renderLink={(item) => (
            <Link href={item.href} className={item.className}>
              {item.label}
            </Link>
          )}
        />
      }
    />
  );
}
