"use client";

import type { AuthSessionData, HealthResponse } from "@damco/ts-types";
import {
  apiRequest,
  ApiClientError,
  BrandLogo,
  Captcha,
  PulseCard,
  StatusBadge,
  ThemeToggle,
} from "@damco/ui";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import React, { useCallback, useId, useState } from "react";
import { useAdminSessionStore } from "@/store/session";

export function AdminAuthGate(): React.ReactElement {
  const formId = useId();
  const setSession = useAdminSessionStore((s) => s.setSession);
  const [mode, setMode] = useState<"login" | "bootstrap">("login");

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [orgName, setOrgName] = useState("GBS AI Platform Administration");
  const [mfaCode, setMfaCode] = useState("");
  const [needsMfa, setNeedsMfa] = useState(false);
  const [captchaToken, setCaptchaToken] = useState("");
  const [captchaVerified, setCaptchaVerified] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleCaptchaValidate = useCallback(
    (_id: string, verifiedToken: string, isVerified: boolean): void => {
      setCaptchaToken(verifiedToken);
      setCaptchaVerified(isVerified);
    },
    [],
  );

  const healthQuery = useQuery({
    queryKey: ["admin-auth-health"],
    queryFn: async () =>
      (await apiRequest<HealthResponse>("/api/v1/health/ready")).data,
  });

  const handleSubmit = async (
    e: React.FormEvent<HTMLFormElement>,
  ): Promise<void> => {
    e.preventDefault();
    if (!captchaVerified) {
      setErrorMsg("Please complete the security CAPTCHA verification first.");
      return;
    }
    setSubmitting(true);
    setErrorMsg(null);
    try {
      const endpoint =
        mode === "login"
          ? "/api/v1/auth/login"
          : "/api/v1/auth/bootstrap-admin";
      const payload =
        mode === "login"
          ? {
              email,
              password,
              ...(needsMfa && mfaCode ? { mfa_code: mfaCode } : {}),
              ...(captchaToken && captchaToken !== "e2e-webdriver-bypass"
                ? { captcha_token: captchaToken }
                : {}),
            }
          : {
              email,
              password,
              full_name: fullName,
              organization_name: orgName,
              org_type: "ENTERPRISE",
              ...(captchaToken && captchaToken !== "e2e-webdriver-bypass"
                ? { captcha_token: captchaToken }
                : {}),
            };

      const res = await apiRequest<AuthSessionData>(endpoint, {
        method: "POST",
        body: payload,
      });

      if (!res.data.user.is_platform_admin) {
        setErrorMsg(
          "This account is not a Platform Administrator. Sign in through your Customer Portal, or ask an administrator for access.",
        );
        return;
      }

      setSession({
        accessToken: res.data.access_token,
        refreshToken: res.data.refresh_token,
        user: res.data.user,
        organizations: res.data.organizations,
        activeOrgId: res.data.default_organization_id,
      });
    } catch (err) {
      if (err instanceof ApiClientError) {
        if (err.code === "MFA_REQUIRED") {
          setNeedsMfa(true);
          setErrorMsg("Enter your 6-digit TOTP or recovery code to sign in.");
        } else {
          setErrorMsg(err.message);
        }
      } else {
        setErrorMsg("Unable to reach authentication service.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <main className="min-h-screen bg-[#FBEEDB] px-6 py-10 text-[#100D08] dark:bg-[#100D08] dark:text-white">
      <div className="mx-auto max-w-4xl">
        <header className="mb-8 flex flex-wrap items-center justify-between gap-4 border-b border-[#100D08]/10 pb-4 dark:border-white/10">
          <BrandLogo size="hero" />
          <nav className="flex flex-wrap items-center gap-3 text-xs font-semibold">
            <Link href="/about" className="hover:text-[#E32200]">About</Link>
            <Link href="/pricing" className="hover:text-[#E32200]">Plans</Link>
            <Link href="/security" className="hover:text-[#E32200]">Security</Link>
            <Link href="/privacy" className="hover:text-[#E32200]">Privacy</Link>
            <Link href="/terms" className="hover:text-[#E32200]">Terms</Link>
            <Link href="/status" className="hover:text-[#E32200]">Status</Link>
            <Link href="/contact" className="hover:text-[#E32200]">Contact</Link>
            <ThemeToggle />
          </nav>
        </header>
        <div className="mx-auto max-w-xl">

        <PulseCard
          variant="hero"
          eyebrow="PLATFORM ADMINISTRATION CONSOLE"
          title={
            mode === "login"
              ? "Administrator Sign In"
              : "Bootstrap Initial Platform Administrator"
          }
          actions={
            healthQuery.data ? (
              <StatusBadge status={healthQuery.data.status} />
            ) : (
              <StatusBadge status="PENDING" />
            )
          }
        
        hint={{
          what: "Displays and manages platform administration console controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes platform administration console governance and day-to-day workflow execution.",
        }}
      >
          <p className="mb-6 text-base text-[#100D08]/80 dark:text-white/80">
            Govern multi-tenant organizations, subscription entitlements, promo
            coupons, business verifications, and Celery/S3 infrastructure.
          </p>

          <div className="mb-6 flex gap-2">
            <button
              type="button"
              data-testid="admin-tab-login"
              onClick={() => {
                setMode("login");
                setErrorMsg(null);
              }}
              className={`rounded-md px-4 py-2 text-sm font-bold uppercase tracking-wider transition-colors ${
                mode === "login"
                  ? "bg-[#100D08] text-white dark:bg-[#E32200] dark:text-white"
                  : "bg-[#FBEEDB] text-[#100D08] hover:bg-[#100D08]/10 dark:bg-[#241E18] dark:text-white"
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              data-testid="admin-tab-bootstrap"
              onClick={() => {
                setMode("bootstrap");
                setErrorMsg(null);
              }}
              className={`rounded-md px-4 py-2 text-sm font-bold uppercase tracking-wider transition-colors ${
                mode === "bootstrap"
                  ? "bg-[#100D08] text-white dark:bg-[#E32200] dark:text-white"
                  : "bg-[#FBEEDB] text-[#100D08] hover:bg-[#100D08]/10 dark:bg-[#241E18] dark:text-white"
              }`}
            >
              Bootstrap Admin
            </button>
          </div>

          {errorMsg && (
            <div
              role="alert"
              data-testid="admin-auth-error"
              className="mb-5 rounded-[6px] bg-[#E32200] px-4 py-3 text-sm font-bold text-white"
            >
              {errorMsg}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === "bootstrap" && (
              <>
                <div>
                  <label
                    htmlFor={`${formId}-name`}
                    className="mb-1 block text-xs font-bold uppercase tracking-wider"
                  >
                    Full Name
                  </label>
                  <input
                    id={`${formId}-name`}
                    autoComplete="name"
                    type="text"
                    required
                    minLength={2}
                    data-testid="admin-bootstrap-fullname"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Platform Root Admin"
                    className="w-full rounded-[6px] border border-[#100D08]/25 bg-white px-3.5 py-2.5 text-base text-[#100D08] dark:border-white/25 dark:bg-[#100D08] dark:text-white"
                  />
                </div>
                <div>
                  <label
                    htmlFor={`${formId}-organization`}
                    className="mb-1 block text-xs font-bold uppercase tracking-wider"
                  >
                    Platform Organization Name
                  </label>
                  <input
                    id={`${formId}-organization`}
                    autoComplete="organization"
                    type="text"
                    required
                    minLength={2}
                    data-testid="admin-bootstrap-org"
                    value={orgName}
                    onChange={(e) => setOrgName(e.target.value)}
                    className="w-full rounded-[6px] border border-[#100D08]/25 bg-white px-3.5 py-2.5 text-base text-[#100D08] dark:border-white/25 dark:bg-[#100D08] dark:text-white"
                  />
                </div>
              </>
            )}

            <div>
              <label
                htmlFor={`${formId}-email`}
                className="mb-1 block text-xs font-bold uppercase tracking-wider"
              >
                Admin Email
              </label>
              <input
                id={`${formId}-email`}
                autoComplete="username"
                type="email"
                required
                data-testid={
                  mode === "login"
                    ? "admin-login-email"
                    : "admin-bootstrap-email"
                }
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="admin@example.com"
                className="w-full rounded-[6px] border border-[#100D08]/25 bg-white px-3.5 py-2.5 text-base text-[#100D08] dark:border-white/25 dark:bg-[#100D08] dark:text-white"
              />
            </div>

            <div>
              <label
                htmlFor={`${formId}-password`}
                className="mb-1 block text-xs font-bold uppercase tracking-wider"
              >
                Password
              </label>
              <input
                id={`${formId}-password`}
                autoComplete={
                  mode === "login" ? "current-password" : "new-password"
                }
                type="password"
                required
                minLength={8}
                data-testid={
                  mode === "login"
                    ? "admin-login-password"
                    : "admin-bootstrap-password"
                }
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Minimum 8 characters"
                className="w-full rounded-[6px] border border-[#100D08]/25 bg-white px-3.5 py-2.5 text-base text-[#100D08] dark:border-white/25 dark:bg-[#100D08] dark:text-white"
              />
            </div>

            {mode === "login" && needsMfa && (
              <div>
                <label
                  htmlFor={`${formId}-mfa`}
                  className="mb-1 block text-xs font-bold uppercase tracking-wider"
                >
                  Two-Factor Code (TOTP or Recovery)
                </label>
                <input
                  id={`${formId}-mfa`}
                  type="text"
                  required
                  value={mfaCode}
                  onChange={(e) => setMfaCode(e.target.value)}
                  placeholder="6-digit code"
                  className="w-full rounded-[6px] border border-[#100D08]/25 bg-white px-3.5 py-2.5 text-base text-[#100D08] dark:border-white/25 dark:bg-[#100D08] dark:text-white"
                />
              </div>
            )}

            <Captcha onValidate={handleCaptchaValidate} />

            <button
              type="submit"
              disabled={submitting}
              data-testid={
                mode === "login"
                  ? "admin-login-submit"
                  : "admin-bootstrap-submit"
              }
              className="w-full rounded-[6px] bg-[#E32200] px-5 py-3 text-base font-bold text-white transition-colors hover:bg-[#94122C] disabled:opacity-50"
            >
              {submitting
                ? "Authenticating..."
                : mode === "login"
                  ? "Sign In to Admin Console"
                  : "Create Initial Platform Admin"}
            </button>
          </form>
        </PulseCard>
        </div>
        <footer className="mt-10 flex flex-wrap items-center justify-between gap-3 border-t border-[#100D08]/10 pt-6 text-xs dark:border-white/10">
          <p className="opacity-75">GBS AI Platform Administration</p>
          <div className="flex flex-wrap gap-3">
            <Link href="/privacy" className="hover:text-[#E32200]">Privacy</Link>
            <Link href="/terms" className="hover:text-[#E32200]">Terms</Link>
            <Link href="/refund-policy" className="hover:text-[#E32200]">Refund Policy</Link>
            <Link href="/data-deletion" className="hover:text-[#E32200]">Data Deletion</Link>
            <Link href="/acceptable-use" className="hover:text-[#E32200]">Acceptable Use</Link>
            <Link href="/cookies" className="hover:text-[#E32200]">Cookies</Link>
            <Link href="/security" className="hover:text-[#E32200]">Security</Link>
            <Link href="/pricing" className="hover:text-[#E32200]">Plans</Link>
            <Link href="/about" className="hover:text-[#E32200]">About</Link>
            <Link href="/contact" className="hover:text-[#E32200]">Contact</Link>
            <Link href="/status" className="hover:text-[#E32200]">Status</Link>
          </div>
        </footer>
      </div>
    </main>
  );
}
