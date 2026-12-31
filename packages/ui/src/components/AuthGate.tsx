"use client";

import React, { useCallback, useId, useState } from "react";
import { apiRequest, ApiClientError } from "../api-client";
import { BrandLogo } from "./BrandLogo";
import { Captcha } from "./Captcha";
import { PulseCard } from "./PulseCard";
import { ThemeToggle } from "./ThemeToggle";

export type AuthGateMode = "login" | "register" | "reset" | "bootstrap";

export interface AuthGateSessionPayload {
  access_token: string;
  refresh_token: string;
  user: {
    id: string;
    email: string;
    full_name: string;
    is_active: boolean;
    is_platform_admin: boolean;
    [key: string]: unknown;
  };
  organizations: Array<{
    id: string;
    name: string;
    [key: string]: unknown;
  }>;
  default_organization_id: string | null;
}

export interface AuthGateProps {
  eyebrow: string;
  description?: string;
  modes?: AuthGateMode[];
  initialMode?: AuthGateMode;
  defaultOrgName?: string;
  defaultOrgType?: "STANDARD" | "AGENCY" | "ENTERPRISE";
  allowOrgTypeSelect?: boolean;
  orgPlaceholder?: string;
  emailPlaceholder?: string;
  emailAriaLabel?: string;
  passwordAriaLabel?: string;
  submitLabels?: Partial<Record<AuthGateMode, string>>;
  modeLabels?: Partial<Record<AuthGateMode, string>>;
  modeTitles?: Partial<Record<AuthGateMode, string>>;
  testIdPrefix?: string;
  headerSlot?: React.ReactNode;
  pageHeaderSlot?: React.ReactNode;
  pageFooterSlot?: React.ReactNode;
  cardActions?: React.ReactNode;
  footerSlot?: React.ReactNode;
  hint?: { what: string; when: string; why: string };
  onBackToHome?: () => void;
  backToHomeLabel?: string;
  validateSession?: (data: AuthGateSessionPayload) => string | null;
  onAuthenticated: (data: AuthGateSessionPayload) => void | Promise<void>;
  requestFn?: typeof apiRequest;
}

const DEFAULT_MODE_LABELS: Record<AuthGateMode, string> = {
  login: "Sign In",
  register: "Create Account",
  reset: "Forgot Password",
  bootstrap: "Bootstrap Admin",
};

const DEFAULT_MODE_TITLES: Record<AuthGateMode, string> = {
  login: "Sign In to Your Workspace",
  register: "Create Account & Organization",
  reset: "Reset Account Password via Email OTP",
  bootstrap: "Bootstrap Initial Platform Administrator",
};

const DEFAULT_SUBMIT_LABELS: Record<AuthGateMode, string> = {
  login: "Sign In",
  register: "Create Account",
  reset: "Reset Password",
  bootstrap: "Bootstrap Administrator",
};

export function AuthGate({
  eyebrow,
  description,
  modes = ["login", "register", "reset"],
  initialMode = "login",
  defaultOrgName = "",
  defaultOrgType = "STANDARD",
  allowOrgTypeSelect = false,
  orgPlaceholder = "Acme Retail Group",
  emailPlaceholder = "you@company.com",
  emailAriaLabel,
  passwordAriaLabel,
  submitLabels,
  modeLabels,
  modeTitles,
  testIdPrefix = "auth",
  headerSlot,
  pageHeaderSlot,
  pageFooterSlot,
  cardActions,
  footerSlot,
  hint,
  onBackToHome,
  backToHomeLabel = "← Back to Overview",
  validateSession,
  onAuthenticated,
  requestFn = apiRequest,
}: AuthGateProps): React.ReactElement {
  const formId = useId();
  const [mode, setMode] = useState<AuthGateMode>(initialMode);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [bootstrapToken, setBootstrapToken] = useState("");
  const [fullName, setFullName] = useState("");
  const [orgName, setOrgName] = useState(defaultOrgName);
  const [orgType, setOrgType] = useState<"STANDARD" | "AGENCY" | "ENTERPRISE">(
    defaultOrgType,
  );
  const [resetRequested, setResetRequested] = useState(false);
  const [resetOtp, setResetOtp] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [showNewPassword, setShowNewPassword] = useState(false);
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
      const safeCaptcha =
        captchaToken && captchaToken !== "e2e-webdriver-bypass"
          ? captchaToken
          : undefined;
      if (mode === "reset") {
        if (!resetRequested) {
          const res = await requestFn<{ message: string }>(
            "/api/v1/auth/password-reset/request",
            {
              method: "POST",
              body: {
                email,
                ...(safeCaptcha ? { captcha_token: safeCaptcha } : {}),
              },
            },
          );
          setResetRequested(true);
          setSuccessMsg(res.data.message);
          return;
        }
        const res = await requestFn<{ message: string }>(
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
        mode === "login"
          ? "/api/v1/auth/login"
          : mode === "bootstrap"
            ? "/api/v1/auth/bootstrap-admin"
            : "/api/v1/auth/register";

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

      const res = await requestFn<AuthGateSessionPayload>(endpoint, {
        method: "POST",
        body: payload,
        ...(mode === "bootstrap" ? { headers: { "X-Bootstrap-Token": bootstrapToken } } : {}),
      });
      setBootstrapToken("");

      if (validateSession) {
        const validationError = validateSession(res.data);
        if (validationError) {
          setErrorMsg(validationError);
          return;
        }
      }

      await onAuthenticated(res.data);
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

  const resolvedTitle =
    modeTitles?.[mode] ?? DEFAULT_MODE_TITLES[mode];
  const resolvedSubmit =
    mode === "reset"
      ? resetRequested
        ? "Confirm Password Reset"
        : "Send Reset OTP"
      : submitLabels?.[mode] ?? DEFAULT_SUBMIT_LABELS[mode];

  const inputCls =
    "w-full rounded-[6px] border border-[#CBD5E1] bg-white px-3.5 py-2.5 text-sm text-[#0F172A] placeholder:text-[#64748B] focus:border-[#0F766E] focus:outline-none focus:ring-2 focus:ring-[#0F766E]/20 dark:border-[#334155] dark:bg-[#090D16] dark:text-[#F8FAFC] dark:placeholder:text-[#64748B]";

  return (
    <div className="flex min-h-screen flex-col bg-[#F0FDFA] text-[#0F172A] dark:bg-[#090D16] dark:text-[#F8FAFC]">
      {pageHeaderSlot}
      <main className="flex-1 px-4 py-10 sm:px-6">
        <div className="mx-auto max-w-xl">
          {!pageHeaderSlot &&
            (headerSlot ?? (
              <div className="mb-8 flex flex-wrap items-center justify-between gap-4">
                <a
                  href="/"
                  aria-label="Home"
                  onClick={
                    onBackToHome
                      ? (e) => {
                          e.preventDefault();
                          onBackToHome();
                        }
                      : undefined
                  }
                  className="inline-flex items-center rounded-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0F766E]"
                >
                  <BrandLogo size="hero" />
                </a>
                <ThemeToggle />
              </div>
            ))}

        <h1 className="sr-only">{resolvedTitle}</h1>
        <PulseCard
          variant="hero"
          eyebrow={eyebrow}
          title={resolvedTitle}
          actions={cardActions}
          hint={hint}
        >
          {description ? (
            <p className="mb-6 text-sm text-[#475569] dark:text-[#94A3B8]">
              {description}
            </p>
          ) : null}

          <div className="mb-6 flex flex-wrap items-center gap-2">
            {modes.map((m) => (
              <button
                key={m}
                type="button"
                data-testid={`${testIdPrefix}-tab-${m}`}
                onClick={() => {
                  setMode(m);
                  setBootstrapToken("");
                  setResetRequested(false);
                  setErrorMsg(null);
                  setSuccessMsg(null);
                }}
                className={`min-h-9 rounded-md px-3.5 py-2 text-xs font-bold tracking-wider uppercase transition-colors ${
                  mode === m
                    ? "bg-[#0F766E] text-white"
                    : "border border-[#CBD5E1] bg-white text-[#0F172A] hover:border-[#0F766E] hover:bg-[#F0FDFA] dark:border-[#334155] dark:bg-[#1E293B] dark:text-[#F8FAFC] dark:hover:bg-[#334155]"
                }`}
              >
                {modeLabels?.[m] ?? DEFAULT_MODE_LABELS[m]}
              </button>
            ))}
            {onBackToHome ? (
              <button
                type="button"
                data-testid={`${testIdPrefix}-auth-back-home`}
                onClick={onBackToHome}
                className="ml-auto min-h-9 rounded-md border border-[#CBD5E1] px-3 py-2 text-xs font-bold tracking-wider uppercase hover:border-[#0F766E] dark:border-[#334155]"
              >
                {backToHomeLabel}
              </button>
            ) : null}
          </div>

          {successMsg ? (
            <div
              role="status"
              data-testid={`${testIdPrefix}-auth-success`}
              className="mb-5 rounded-[6px] border border-emerald-600 bg-emerald-50 px-4 py-3 text-sm font-semibold text-emerald-900 dark:bg-emerald-950/60 dark:text-emerald-200"
            >
              {successMsg}
            </div>
          ) : null}

          {errorMsg ? (
            <div
              role="alert"
              data-testid={`${testIdPrefix}-auth-error`}
              className="mb-5 rounded-[6px] bg-[#DC2626] px-4 py-3 text-sm font-semibold text-white"
            >
              {errorMsg}
            </div>
          ) : null}

          <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4">
            {mode === "bootstrap" && (
              <div>
                <label
                  htmlFor={`${formId}-bootstrap-token`}
                  className="mb-1 block text-xs font-bold tracking-wider uppercase"
                >
                  Bootstrap token
                </label>
                <input
                  id={`${formId}-bootstrap-token`}
                  type="password"
                  autoComplete="off"
                  required
                  value={bootstrapToken}
                  onChange={(e) => setBootstrapToken(e.target.value)}
                  className={inputCls}
                />
              </div>
            )}
            {(mode === "register" || mode === "bootstrap") && (
              <>
                <div>
                  <label
                    htmlFor={`${formId}-name`}
                    className="mb-1 block text-xs font-bold tracking-wider uppercase"
                  >
                    Full Name
                  </label>
                  <input
                    id={`${formId}-name`}
                    autoComplete="name"
                    type="text"
                    required
                    minLength={2}
                    data-testid={`${testIdPrefix}-register-fullname`}
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Priya Sharma"
                    className={inputCls}
                  />
                </div>

                <div className={allowOrgTypeSelect ? "grid gap-4 sm:grid-cols-2" : ""}>
                  <div>
                    <label
                      htmlFor={`${formId}-organization`}
                      className="mb-1 block text-xs font-bold tracking-wider uppercase"
                    >
                      Organization Name
                    </label>
                    <input
                      id={`${formId}-organization`}
                      autoComplete="organization"
                      type="text"
                      required={mode === "register"}
                      minLength={2}
                      data-testid={`${testIdPrefix}-register-org`}
                      value={orgName}
                      onChange={(e) => setOrgName(e.target.value)}
                      placeholder={orgPlaceholder}
                      className={inputCls}
                    />
                  </div>
                  {allowOrgTypeSelect ? (
                    <div>
                      <label
                        htmlFor={`${formId}-workspace-type`}
                        className="mb-1 block text-xs font-bold tracking-wider uppercase"
                      >
                        Workspace Type
                      </label>
                      <select
                        id={`${formId}-workspace-type`}
                        data-testid={`${testIdPrefix}-register-orgtype`}
                        value={orgType}
                        onChange={(e) =>
                          setOrgType(
                            e.target.value as "STANDARD" | "AGENCY" | "ENTERPRISE",
                          )
                        }
                        className={inputCls}
                      >
                        <option value="STANDARD">Standard Business</option>
                        <option value="AGENCY">Marketing Agency</option>
                      </select>
                    </div>
                  ) : null}
                </div>
              </>
            )}

            <div>
              <label
                htmlFor={`${formId}-email`}
                className="mb-1 block text-xs font-bold tracking-wider uppercase"
              >
                Email Address
              </label>
              <input
                id={`${formId}-email`}
                name="email"
                type="email"
                autoComplete="email"
                aria-label={emailAriaLabel}
                required
                data-testid={`${testIdPrefix}-${mode}-email`}
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder={emailPlaceholder}
                className={inputCls}
              />
            </div>

            {mode !== "reset" && (
              <div>
                <label
                  htmlFor={`${formId}-password`}
                  className="mb-1 block text-xs font-bold tracking-wider uppercase"
                >
                  Password
                </label>
                <div className="relative">
                  <input
                    id={`${formId}-password`}
                    name="password"
                    type={showPassword ? "text" : "password"}
                    autoComplete={mode === "login" ? "current-password" : "new-password"}
                    aria-label={passwordAriaLabel}
                    required
                    minLength={8}
                    data-testid={`${testIdPrefix}-${mode}-password`}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="••••••••"
                    className={`${inputCls} pr-16`}
                  />
                  <button
                    type="button"
                    data-testid={`${testIdPrefix}-password-toggle`}
                    aria-label={showPassword ? "Hide password" : "Show password"}
                    aria-pressed={showPassword}
                    onClick={() => setShowPassword((prev) => !prev)}
                    className="absolute right-2 top-1/2 -translate-y-1/2 rounded px-2 py-1 text-xs font-bold text-[#0F766E] hover:bg-[#F0FDFA] focus-visible:outline-2 focus-visible:outline-[#0F766E] dark:text-[#2DD4BF] dark:hover:bg-[#1E293B]"
                  >
                    {showPassword ? "Hide" : "Show"}
                  </button>
                </div>
              </div>
            )}

            {mode === "reset" && resetRequested && (
              <>
                <div>
                  <label
                    htmlFor={`${formId}-otp`}
                    className="mb-1 block text-xs font-bold tracking-wider uppercase"
                  >
                    6-Digit Email OTP
                  </label>
                  <input
                    id={`${formId}-otp`}
                    name="otp_code"
                    type="text"
                    autoComplete="one-time-code"
                    required
                    data-testid="password-reset-otp-input"
                    value={resetOtp}
                    onChange={(e) => setResetOtp(e.target.value)}
                    placeholder="123456"
                    className={inputCls}
                  />
                </div>
                <div>
                  <label
                    htmlFor={`${formId}-new-password`}
                    className="mb-1 block text-xs font-bold tracking-wider uppercase"
                  >
                    New Password
                  </label>
                  <div className="relative">
                    <input
                      id={`${formId}-new-password`}
                      name="new_password"
                      type={showNewPassword ? "text" : "password"}
                      autoComplete="new-password"
                      required
                      minLength={8}
                      data-testid="password-reset-new-password"
                      value={newPassword}
                      onChange={(e) => setNewPassword(e.target.value)}
                      placeholder="••••••••"
                      className={`${inputCls} pr-16`}
                    />
                    <button
                      type="button"
                      data-testid={`${testIdPrefix}-new-password-toggle`}
                      aria-label={showNewPassword ? "Hide new password" : "Show new password"}
                      aria-pressed={showNewPassword}
                      onClick={() => setShowNewPassword((prev) => !prev)}
                      className="absolute right-2 top-1/2 -translate-y-1/2 rounded px-2 py-1 text-xs font-bold text-[#0F766E] hover:bg-[#F0FDFA] focus-visible:outline-2 focus-visible:outline-[#0F766E] dark:text-[#2DD4BF] dark:hover:bg-[#1E293B]"
                    >
                      {showNewPassword ? "Hide" : "Show"}
                    </button>
                  </div>
                </div>
              </>
            )}

            {mode === "login" && needsMfa && (
              <div>
                <label
                  htmlFor={`${formId}-mfa`}
                  className="mb-1 block text-xs font-bold tracking-wider uppercase"
                >
                  Authenticator / Recovery Code
                </label>
                <input
                  id={`${formId}-mfa`}
                  type="text"
                  autoComplete="one-time-code"
                  required
                  data-testid={`${testIdPrefix}-auth-mfa`}
                  value={mfaCode}
                  onChange={(e) => setMfaCode(e.target.value)}
                  placeholder="123456"
                  className={inputCls}
                />
              </div>
            )}

            <Captcha onValidate={handleCaptchaValidate} />

            <button
              type="submit"
              disabled={submitting}
              data-testid={`${testIdPrefix}-${mode}-submit`}
              className="min-h-11 w-full rounded-[6px] bg-[#0F766E] px-4 py-2.5 text-sm font-bold text-white transition-colors hover:bg-[#115E59] disabled:opacity-50"
            >
              {submitting ? "Authenticating..." : resolvedSubmit}
            </button>
          </form>

          {footerSlot}
        </PulseCard>
        </div>
      </main>
      {pageFooterSlot}
    </div>
  );
}
