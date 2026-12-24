"use client";

import type {
  AuthSessionData,
  PasswordResetConfirmResult,
  PasswordResetRequestResult,
} from "@damco/ts-types";
import {
  apiRequest,
  ApiClientError,
  BrandLogo,
  Captcha,
  PulseCard,
  ThemeToggle,
} from "@damco/ui";
import React, { useCallback, useId, useState } from "react";
import { useCustomerSessionStore } from "@/store/session";

export interface CustomerAuthGateProps {
  initialMode?: "login" | "register" | "reset";
  onBackToHome?: () => void;
}

export function CustomerAuthGate({
  initialMode = "login",
  onBackToHome,
}: CustomerAuthGateProps): React.ReactElement {
  const formId = useId();
  const setSession = useCustomerSessionStore((s) => s.setSession);
  const [mode, setMode] = useState<"login" | "register" | "reset">(initialMode);

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [orgName, setOrgName] = useState("");
  const [orgType, setOrgType] = useState<"STANDARD" | "AGENCY">("STANDARD");
  const [resetRequested, setResetRequested] = useState(false);
  const [resetOtp, setResetOtp] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [mfaCode, setMfaCode] = useState("");
  const [needsMfa, setNeedsMfa] = useState(false);
  const [captchaToken, setCaptchaToken] = useState("");
  const [captchaVerified, setCaptchaVerified] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const handleCaptchaValidate = useCallback(
    (_id: string, verifiedToken: string, isVerified: boolean): void => {
      setCaptchaToken(verifiedToken);
      setCaptchaVerified(isVerified);
    },
    [],
  );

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
    setSuccessMsg(null);
    try {
      if (mode === "reset") {
        if (!resetRequested) {
          const res = await apiRequest<PasswordResetRequestResult>(
            "/api/v1/auth/password-reset/request",
            { method: "POST", body: { email } },
          );
          setResetRequested(true);
          setSuccessMsg(res.data.message);
          return;
        }
        const res = await apiRequest<PasswordResetConfirmResult>(
          "/api/v1/auth/password-reset/confirm",
          {
            method: "POST",
            body: { email, otp_code: resetOtp, new_password: newPassword },
          },
        );
        setSuccessMsg(res.data.message);
        setMode("login");
        setResetRequested(false);
        setResetOtp("");
        setNewPassword("");
        setPassword("");
        return;
      }

      const endpoint =
        mode === "login" ? "/api/v1/auth/login" : "/api/v1/auth/register";
      const safeCaptcha =
        captchaToken && captchaToken !== "e2e-webdriver-bypass" ? captchaToken : undefined;
      const payload =
        mode === "login"
          ? {
              email,
              password,
              ...(needsMfa && mfaCode ? { mfa_code: mfaCode } : {}),
              ...(safeCaptcha ? { captcha_token: safeCaptcha } : {}),
            }
          : {
              email,
              password,
              full_name: fullName,
              organization_name: orgName || `${fullName} Workspace`,
              org_type: orgType,
              ...(safeCaptcha ? { captcha_token: safeCaptcha } : {}),
            };

      const res = await apiRequest<AuthSessionData>(endpoint, {
        method: "POST",
        body: payload,
      });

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
      <div className="mx-auto max-w-xl">
        <div className="mb-8 flex flex-wrap items-center justify-between gap-4">
          <BrandLogo size="hero" />
          <ThemeToggle />
        </div>

        <PulseCard
          variant="hero"
          eyebrow="CUSTOMER & AGENCY COMMAND CENTER"
          title={
            mode === "login"
              ? "Sign In to Your Workspace"
              : mode === "register"
                ? "Create Account & Organization"
                : "Reset Account Password via Email OTP"
          }
        
        hint={{
          what: "Displays and manages customer & agency command center controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes customer & agency command center governance and day-to-day workflow execution.",
        }}
      >
          <p className="mb-6 text-base text-[#100D08]/80 dark:text-white/80">
            Manage multi-tenant organizations, omnichannel campaigns, teams,
            business locations, brand identity, and subscription billing from a
            single portal.
          </p>

          <div className="mb-6 flex flex-wrap gap-2">
            <button
              type="button"
              data-testid="customer-tab-login"
              onClick={() => {
                setMode("login");
                setResetRequested(false);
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
              data-testid="customer-tab-register"
              onClick={() => {
                setMode("register");
                setResetRequested(false);
                setErrorMsg(null);
              }}
              className={`rounded-md px-4 py-2 text-sm font-bold uppercase tracking-wider transition-colors ${
                mode === "register"
                  ? "bg-[#100D08] text-white dark:bg-[#E32200] dark:text-white"
                  : "bg-[#FBEEDB] text-[#100D08] hover:bg-[#100D08]/10 dark:bg-[#241E18] dark:text-white"
              }`}
            >
              Create Account
            </button>
            <button
              type="button"
              data-testid="customer-tab-reset"
              onClick={() => {
                setMode("reset");
                setErrorMsg(null);
              }}
              className={`rounded-md px-4 py-2 text-sm font-bold uppercase tracking-wider transition-colors ${
                mode === "reset"
                  ? "bg-[#100D08] text-white dark:bg-[#E32200] dark:text-white"
                  : "bg-[#FBEEDB] text-[#100D08] hover:bg-[#100D08]/10 dark:bg-[#241E18] dark:text-white"
              }`}
            >
              Forgot Password
            </button>
            {onBackToHome ? (
              <button
                type="button"
                data-testid="customer-auth-back-home"
                onClick={onBackToHome}
                className="ml-auto rounded-md border border-[#100D08]/20 px-3 py-2 text-xs font-bold uppercase tracking-wider hover:border-[#E32200] dark:border-white/20"
              >
                ← Back to Overview
              </button>
            ) : null}
          </div>

          {successMsg && (
            <div
              role="status"
              data-testid="customer-auth-success"
              className="mb-5 rounded-[6px] border border-emerald-600 bg-emerald-50 px-4 py-3 text-sm font-bold text-emerald-900 dark:bg-emerald-950/60 dark:text-emerald-200"
            >
              {successMsg}
            </div>
          )}

          {errorMsg && (
            <div
              role="alert"
              data-testid="customer-auth-error"
              className="mb-5 rounded-[6px] bg-[#E32200] px-4 py-3 text-sm font-bold text-white"
            >
              {errorMsg}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === "register" && (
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
                    data-testid="customer-register-fullname"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Priya Sharma"
                    className="w-full rounded-[6px] border border-[#100D08]/25 bg-white px-3.5 py-2.5 text-base text-[#100D08] dark:border-white/25 dark:bg-[#100D08] dark:text-white"
                  />
                </div>
                <div className="grid gap-4 sm:grid-cols-2">
                  <div>
                    <label
                      htmlFor={`${formId}-organization`}
                      className="mb-1 block text-xs font-bold uppercase tracking-wider"
                    >
                      Organization Name
                    </label>
                    <input
                      id={`${formId}-organization`}
                      autoComplete="organization"
                      type="text"
                      required
                      minLength={2}
                      data-testid="customer-register-org"
                      value={orgName}
                      onChange={(e) => setOrgName(e.target.value)}
                      placeholder="Acme Retail Group"
                      className="w-full rounded-[6px] border border-[#100D08]/25 bg-white px-3.5 py-2.5 text-base text-[#100D08] dark:border-white/25 dark:bg-[#100D08] dark:text-white"
                    />
                  </div>
                  <div>
                    <label
                      htmlFor={`${formId}-workspace-type`}
                      className="mb-1 block text-xs font-bold uppercase tracking-wider"
                    >
                      Workspace Type
                    </label>
                    <select
                      id={`${formId}-workspace-type`}
                      data-testid="customer-register-orgtype"
                      value={orgType}
                      onChange={(e) =>
                        setOrgType(e.target.value as "STANDARD" | "AGENCY")
                      }
                      className="w-full rounded-[6px] border border-[#100D08]/25 bg-white px-3.5 py-2.5 text-base text-[#100D08] dark:border-white/25 dark:bg-[#100D08] dark:text-white"
                    >
                      <option value="STANDARD">Standard Business</option>
                      <option value="AGENCY">Marketing Agency</option>
                    </select>
                  </div>
                </div>
              </>
            )}

            <div>
              <label
                htmlFor={`${formId}-email`}
                className="mb-1 block text-xs font-bold uppercase tracking-wider"
              >
                Work Email
              </label>
              <input
                id={`${formId}-email`}
                autoComplete="username"
                type="email"
                required
                data-testid={
                  mode === "login"
                    ? "customer-login-email"
                    : "customer-register-email"
                }
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="owner@company.com"
                className="w-full rounded-[6px] border border-[#100D08]/25 bg-white px-3.5 py-2.5 text-base text-[#100D08] dark:border-white/25 dark:bg-[#100D08] dark:text-white"
              />
            </div>

            {mode !== "reset" && (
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
                      ? "customer-login-password"
                      : "customer-register-password"
                  }
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Minimum 8 characters"
                  className="w-full rounded-[6px] border border-[#100D08]/25 bg-white px-3.5 py-2.5 text-base text-[#100D08] dark:border-white/25 dark:bg-[#100D08] dark:text-white"
                />
              </div>
            )}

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

            {mode === "reset" && resetRequested && (
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label
                    htmlFor={`${formId}-reset-code`}
                    className="mb-1 block text-xs font-bold uppercase tracking-wider"
                  >
                    6-Digit Email OTP
                  </label>
                  <input
                    id={`${formId}-reset-code`}
                    autoComplete="one-time-code"
                    inputMode="numeric"
                    pattern="[0-9]{6}"
                    type="text"
                    required
                    minLength={6}
                    maxLength={6}
                    data-testid="password-reset-otp-input"
                    value={resetOtp}
                    onChange={(e) => setResetOtp(e.target.value)}
                    placeholder="6-digit code"
                    className="w-full rounded-[6px] border border-[#100D08]/25 bg-white px-3.5 py-2.5 text-base font-bold tracking-widest text-[#100D08] dark:border-white/25 dark:bg-[#100D08] dark:text-white"
                  />
                </div>
                <div>
                  <label
                    htmlFor={`${formId}-new-password`}
                    className="mb-1 block text-xs font-bold uppercase tracking-wider"
                  >
                    New Password
                  </label>
                  <input
                    id={`${formId}-new-password`}
                    autoComplete="new-password"
                    type="password"
                    required
                    minLength={8}
                    data-testid="password-reset-new-password"
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    placeholder="Minimum 8 characters"
                    className="w-full rounded-[6px] border border-[#100D08]/25 bg-white px-3.5 py-2.5 text-base text-[#100D08] dark:border-white/25 dark:bg-[#100D08] dark:text-white"
                  />
                </div>
              </div>
            )}

            <button
              type="submit"
              disabled={submitting}
              data-testid={
                mode === "login"
                  ? "customer-login-submit"
                  : mode === "register"
                    ? "customer-register-submit"
                    : "customer-reset-submit"
              }
              className="w-full rounded-[6px] bg-[#E32200] px-5 py-3 text-base font-bold text-white transition-colors hover:bg-[#94122C] disabled:opacity-50"
            >
              {submitting
                ? "Processing..."
                : mode === "login"
                  ? "Sign In"
                  : mode === "register"
                    ? "Register & Launch Workspace"
                    : resetRequested
                      ? "Confirm OTP & Reset Password"
                      : "Send Password Reset OTP"}
            </button>
          </form>
        </PulseCard>
      </div>
    </main>
  );
}
