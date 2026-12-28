"use client";

import type { AuthSessionData } from "@socion/ts-types";
import { apiRequest, AuthGate, type AuthGateSessionPayload } from "@socion/ui";
import React from "react";
import { useCustomerSessionStore } from "@/store/session";

export interface CustomerAuthGateProps {
  initialMode?: "login" | "register" | "reset";
  onBackToHome?: () => void;
}

export function CustomerAuthGate({
  initialMode = "login",
  onBackToHome,
}: CustomerAuthGateProps): React.ReactElement {
  const setSession = useCustomerSessionStore((s) => s.setSession);

  const handleAuthenticated = (payload: AuthGateSessionPayload): void => {
    const data = payload as unknown as AuthSessionData;
    setSession({
      accessToken: data.access_token,
      refreshToken: data.refresh_token,
      user: data.user,
      organizations: data.organizations,
      activeOrgId: data.default_organization_id,
    });
  };

  return (
    <AuthGate
      eyebrow="CUSTOMER & AGENCY COMMAND CENTER"
      description="Manage multi-tenant organizations, omnichannel campaigns, teams, business locations, brand identity, and subscription billing from a single portal."
      modes={["login", "register", "reset"]}
      initialMode={initialMode}
      allowOrgTypeSelect
      testIdPrefix="customer"
      onBackToHome={onBackToHome}
      onAuthenticated={handleAuthenticated}
      requestFn={apiRequest}
      hint={{
        what: "Displays and manages customer & agency command center controls, records, and operational status.",
        when: "Updates automatically on load and after mutations or background syncs.",
        why: "Centralizes customer & agency command center governance and day-to-day workflow execution.",
      }}
    />
  );
}
