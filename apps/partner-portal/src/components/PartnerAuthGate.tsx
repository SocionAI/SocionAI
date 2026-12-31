"use client";

import { AuthModal, type AuthModalSessionPayload } from "@socion/ui";
import React from "react";
import {
  PARTNER_ACCESS_DENIED_MESSAGE,
  partnerOrganizations,
  type SessionOrganization,
} from "@/lib/partner-access";

/**
 * Partner authentication & onboarding modal overlay.
 * Enforces agency org validation and supports Email + Mobile OTP + Pending Approval state.
 */
export function PartnerAuthGate({
  open = true,
  initialMode,
  nextUrl,
  onAuthenticated,
  onBackToHome,
}: {
  open?: boolean;
  initialMode: "login" | "register" | "reset";
  nextUrl?: string | null;
  onAuthenticated: (payload: AuthModalSessionPayload) => void;
  onBackToHome: () => void;
}): React.ReactElement {
  return (
    <AuthModal
      open={open}
      onClose={onBackToHome}
      eyebrow="PARTNER & AGENCY SUITE"
      persona="PARTNER"
      modes={["login", "register", "reset"]}
      initialMode={initialMode}
      defaultOrgType="AGENCY"
      nextUrl={nextUrl}
      testIdPrefix="partner"
      validateSession={(data: AuthModalSessionPayload) => {
        if (data.user.account_status === "APPROVAL_PENDING") return null;
        return partnerOrganizations(
          (data as unknown as { organizations?: SessionOrganization[] }).organizations,
        ).length > 0
          ? null
          : PARTNER_ACCESS_DENIED_MESSAGE;
      }}
      onAuthenticated={(payload, safeNext) => {
        onAuthenticated(payload);
        if (safeNext && typeof window !== "undefined") {
          window.history.replaceState(null, "", safeNext);
        }
      }}
    />
  );
}
