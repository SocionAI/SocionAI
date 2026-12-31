"use client";

import type { AuthSessionData } from "@socion/ts-types";
import { apiRequest, AuthModal, type AuthModalSessionPayload } from "@socion/ui";
import Link from "next/link";
import React from "react";
import { useCustomerSessionStore } from "@/store/session";

export interface CustomerAuthGateProps {
  open?: boolean;
  initialMode?: "login" | "register" | "reset";
  nextUrl?: string | null;
  onBackToHome?: () => void;
}

const PARTNER_PORTAL_URL =
  process.env.NEXT_PUBLIC_PARTNER_PORTAL_URL ?? "http://localhost:3001";

export function CustomerAuthGate({
  open = true,
  initialMode = "login",
  nextUrl,
  onBackToHome,
}: CustomerAuthGateProps): React.ReactElement {
  const setSession = useCustomerSessionStore((s) => s.setSession);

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
      eyebrow="CUSTOMER WORKSPACE"
      persona="CUSTOMER"
      modes={["login", "register", "reset"]}
      initialMode={initialMode}
      defaultOrgType="STANDARD"
      nextUrl={nextUrl}
      testIdPrefix="customer"
      onAuthenticated={handleAuthenticated}
      requestFn={apiRequest}
      footerSlot={
        <div className="space-y-2 border-t border-[#CBD5E1] pt-3 text-center text-xs text-[#475569] dark:border-[#334155] dark:text-[#94A3B8]">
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
            <Link href="/privacy" target="_blank" className="hover:text-[#0F766E] dark:hover:text-[#2DD4BF]">Privacy</Link>
            <Link href="/terms" target="_blank" className="hover:text-[#0F766E] dark:hover:text-[#2DD4BF]">Terms</Link>
            <Link href="/security" target="_blank" className="hover:text-[#0F766E] dark:hover:text-[#2DD4BF]">Security</Link>
            <Link href="/status" target="_blank" className="hover:text-[#0F766E] dark:hover:text-[#2DD4BF]">Status</Link>
          </nav>
        </div>
      }
    />
  );
}
