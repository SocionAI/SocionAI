"use client";

import type { AuthSessionData, HealthResponse } from "@socion/ts-types";
import {
  apiRequest,
  AuthGate,
  PortalFooter,
  StatusBadge,
  type AuthGateSessionPayload,
} from "@socion/ui";
import { useQuery } from "@tanstack/react-query";
import React from "react";
import { AdminPublicHeader } from "@/components/AdminPublicHeader";
import { useAdminSessionStore } from "@/store/session";

export interface AdminAuthGateProps {
  initialMode?: "login" | "bootstrap";
  onBackToHome?: () => void;
}

export function AdminAuthGate({
  initialMode = "login",
  onBackToHome,
}: AdminAuthGateProps): React.ReactElement {
  const setSession = useAdminSessionStore((s) => s.setSession);

  const healthQuery = useQuery({
    queryKey: ["admin-auth-health"],
    queryFn: async () =>
      (await apiRequest<HealthResponse>("/api/v1/health/ready")).data,
  });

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
      eyebrow="PLATFORM ADMINISTRATION CONSOLE"
      modes={["login", "bootstrap"]}
      initialMode={initialMode}
      defaultOrgName="SocionAI Platform Administration"
      defaultOrgType="ENTERPRISE"
      testIdPrefix="admin"
      onBackToHome={onBackToHome}
      backToHomeLabel="Back to Admin Landing"
      modeTitles={{
        login: "Administrator Sign In",
        bootstrap: "Bootstrap Initial Platform Administrator",
      }}
      submitLabels={{
        login: "Sign In to Admin Console",
        bootstrap: "Create Initial Platform Admin",
      }}
      validateSession={(data) =>
        !data.user.is_platform_admin
          ? "This account is not a Platform Administrator. Sign in through your Customer Portal, or ask an administrator for access."
          : null
      }
      onAuthenticated={handleAuthenticated}
      requestFn={apiRequest}
      cardActions={
        healthQuery.data ? (
          <StatusBadge status={healthQuery.data.status} />
        ) : (
          <StatusBadge status="PENDING" />
        )
      }
      pageHeaderSlot={<AdminPublicHeader onSignIn={undefined} />}
      pageFooterSlot={
        <PortalFooter
          portalScope="admin"
          brandTitle="SocionAI Platform Administration"
        />
      }
    />
  );
}
