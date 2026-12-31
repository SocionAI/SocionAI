"use client";

import type { AuthSessionData } from "@socion/ts-types";
import { apiRequest, AuthModal, type AuthModalSessionPayload } from "@socion/ui";
import React from "react";
import { useAdminSessionStore } from "@/store/session";

export interface AdminAuthGateProps {
  open?: boolean;
  initialMode?: "login" | "reset";
  nextUrl?: string | null;
  onBackToHome?: () => void;
}

/**
 * Admin console authentication modal overlay.
 * Strictly forbids self-registration; supports Login (+ MFA) and Forgot Password OTP.
 * Initial platform administrator provisioning is performed via CLI (`scripts/bootstrap_platform_admin.py`).
 */
export function AdminAuthGate({
  open = true,
  initialMode = "login",
  nextUrl,
  onBackToHome,
}: AdminAuthGateProps): React.ReactElement {
  const setSession = useAdminSessionStore((s) => s.setSession);

  const handleAuthenticated = (
    payload: AuthModalSessionPayload,
    safeNext: string | null,
  ): void => {
    const data = payload as unknown as AuthSessionData;
    setSession({
      accessToken: data.access_token,
      refreshToken: data.refresh_token,
      user: data.user,
      organizations: data.organizations,
      activeOrgId: data.default_organization_id,
    });
    if (safeNext && typeof window !== "undefined") {
      window.history.replaceState(null, "", safeNext);
    }
  };

  return (
    <AuthModal
      open={open}
      onClose={() => onBackToHome?.()}
      eyebrow="PLATFORM ADMINISTRATION"
      persona="ADMIN"
      modes={["login", "reset"]}
      initialMode={initialMode}
      defaultOrgName="SocionAI Platform Administration"
      defaultOrgType="ENTERPRISE"
      nextUrl={nextUrl}
      testIdPrefix="admin"
      validateSession={(data) =>
        !data.user.is_platform_admin
          ? "This account is not a Platform Administrator. Use the Customer or Partner portal instead."
          : null
      }
      onAuthenticated={handleAuthenticated}
      requestFn={apiRequest}
    />
  );
}
