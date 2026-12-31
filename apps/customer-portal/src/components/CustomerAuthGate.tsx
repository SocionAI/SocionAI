"use client";

import type { AuthSessionData } from "@socion/ts-types";
import { apiRequest, AuthGate, type AuthGateSessionPayload } from "@socion/ui";
import Link from "next/link";
import React from "react";
import { SiteFooter } from "@/components/SiteFooter";
import { SiteHeader } from "@/components/SiteHeader";
import { customerFooterGroups } from "@/lib/site-footer";
import { useCustomerSessionStore } from "@/store/session";

export interface CustomerAuthGateProps {
  initialMode?: "login" | "register" | "reset";
  onBackToHome?: () => void;
}

const PARTNER_PORTAL_URL =
  process.env.NEXT_PUBLIC_PARTNER_PORTAL_URL ?? "http://localhost:3001";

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
      eyebrow="CUSTOMER WORKSPACE"
      description="Manage your business profiles, omnichannel campaigns, teams, AI content, analytics, and subscription billing from a single workspace."
      modes={["login", "register", "reset"]}
      initialMode={initialMode}
      defaultOrgType="STANDARD"
      testIdPrefix="customer"
      onBackToHome={onBackToHome}
      onAuthenticated={handleAuthenticated}
      requestFn={apiRequest}
      hint={{
        what: "Sign in, create a standard customer workspace, or reset your password via email OTP.",
        when: "Shown when no authenticated customer session is active.",
        why: "Protects workspace access with MFA, CAPTCHA, and strict tenant isolation.",
      }}
      pageHeaderSlot={<SiteHeader />}
      pageFooterSlot={
        <SiteFooter
          groups={customerFooterGroups()}
          brandTitle="SocionAI"
          description="SocionAI — Enterprise Business Growth & Marketing Automation Platform"
        />
      }
      footerSlot={
        <div className="mt-6 space-y-3 border-t border-[#CBD5E1] pt-4 text-center text-xs text-[#475569] dark:border-[#334155] dark:text-[#94A3B8]">
          <p>
            Agency, vendor, or service provider?{" "}
            <a
              href={PARTNER_PORTAL_URL}
              className="font-bold text-[#0F766E] underline underline-offset-2 hover:text-[#115E59] dark:text-[#2DD4BF]"
            >
              Partner with us
            </a>
          </p>
          <nav aria-label="Authentication legal links" className="flex flex-wrap items-center justify-center gap-3">
            <Link href="/privacy" className="hover:text-[#0F766E] dark:hover:text-[#2DD4BF]">Privacy</Link>
            <Link href="/terms" className="hover:text-[#0F766E] dark:hover:text-[#2DD4BF]">Terms</Link>
            <Link href="/security" className="hover:text-[#0F766E] dark:hover:text-[#2DD4BF]">Security</Link>
            <Link href="/data-deletion" className="hover:text-[#0F766E] dark:hover:text-[#2DD4BF]">Data Deletion</Link>
            <Link href="/status" className="hover:text-[#0F766E] dark:hover:text-[#2DD4BF]">Status</Link>
          </nav>
        </div>
      }
    />
  );
}
