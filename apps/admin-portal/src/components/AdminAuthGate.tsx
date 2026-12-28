"use client";

import type { AuthSessionData, HealthResponse } from "@socion/ts-types";
import {
  apiRequest,
  AuthGate,
  NavigationFooter,
  PublicHeader,
  StatusBadge,
  type AuthGateSessionPayload,
} from "@socion/ui";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import React from "react";
import { useAdminSessionStore } from "@/store/session";

export function AdminAuthGate(): React.ReactElement {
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
      initialMode="login"
      defaultOrgName="SocionAI Platform Administration"
      defaultOrgType="ENTERPRISE"
      testIdPrefix="admin"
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
      headerSlot={
        <div className="mb-8">
          <PublicHeader
            eyebrow="Platform Administration"
            navItems={[
              { href: "/about", label: "About" },
              { href: "/pricing", label: "Plans" },
              { href: "/security", label: "Security" },
              { href: "/privacy", label: "Privacy" },
              { href: "/terms", label: "Terms" },
              { href: "/status", label: "Status" },
              { href: "/contact", label: "Contact" },
            ]}
            renderLink={(item) => (
              <Link href={item.href} onClick={item.onClick} className={item.className}>
                {item.label}
              </Link>
            )}
          />
        </div>
      }
      footerSlot={
        <NavigationFooter
          className="mt-6"
          brandTitle="SocionAI Platform Administration"
          description="Internal platform operations, tenant governance, security, and billing administration."
          groups={[
            {
              title: "Operations",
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
