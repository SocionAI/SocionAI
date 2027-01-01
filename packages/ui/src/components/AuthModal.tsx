"use client";

import React, { useCallback, useEffect, useId, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { apiRequest, ApiClientError } from "../api-client";
import { BrandLogo } from "./BrandLogo";
import { Captcha } from "./Captcha";
import { Button } from "./Button";
import { OtpInput } from "./OtpInput";

interface AuthChallengePayload {
  otp_required: true;
  challenge_token: string;
  challenge_purpose: "LOGIN" | "REGISTER";
  required_channels: Array<"email" | "mobile">;
  email_verified: boolean;
  mobile_verified: boolean;
  masked_email: string;
  masked_phone?: string | null;
  expires_in_seconds: number;
  cooldown_seconds: number;
  delivery_status: string;
  account_status?: string;
}

function isAuthChallengePayload(value: unknown): value is AuthChallengePayload {
  return (
    typeof value === "object" &&
    value !== null &&
    (value as { otp_required?: unknown }).otp_required === true &&
    typeof (value as { challenge_token?: unknown }).challenge_token === "string"
  );
}

const IconX = () => (<svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2"><path d="M18 6 6 18M6 6l12 12" /></svg>);
const IconMail = ({ className = "h-4 w-4" }: { className?: string }) => (<svg viewBox="0 0 24 24" className={className} fill="none" stroke="currentColor" strokeWidth="2"><rect x="2" y="4" width="20" height="16" rx="2" /><path d="m22 7-10 6L2 7" /></svg>);
const IconPhone = ({ className = "h-4 w-4" }: { className?: string }) => (<svg viewBox="0 0 24 24" className={className} fill="none" stroke="currentColor" strokeWidth="2"><rect x="6" y="2" width="12" height="20" rx="2" /><path d="M12 18h.01" /></svg>);
const IconShield = ({ className = "h-4 w-4" }: { className?: string }) => (<svg viewBox="0 0 24 24" className={className} fill="none" stroke="currentColor" strokeWidth="2"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z" /><path d="m9 12 2 2 4-4" /></svg>);
const IconLock = ({ className = "h-4 w-4" }: { className?: string }) => (<svg viewBox="0 0 24 24" className={className} fill="none" stroke="currentColor" strokeWidth="2"><rect x="3" y="11" width="18" height="11" rx="2" /><path d="M7 11V7a5 5 0 0 1 10 0v4" /></svg>);
const IconEye = () => (<svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2"><path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z" /><circle cx="12" cy="12" r="3" /></svg>);
const IconEyeOff = () => (<svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2"><path d="M9.88 9.88a3 3 0 1 0 4.24 4.24M10.73 5.08A10.43 10.43 0 0 1 12 5c7 0 10 7 10 7a13.16 13.16 0 0 1-1.67 2.68M6.61 6.61A13.526 13.526 0 0 0 2 12s3 7 10 7a9.74 9.74 0 0 0 5.39-1.61M2 2l20 20" /></svg>);
const IconBack = () => (<svg viewBox="0 0 24 24" className="h-3.5 w-3.5" fill="none" stroke="currentColor" strokeWidth="2"><path d="m12 19-7-7 7-7M19 12H5" /></svg>);

export type AuthModalMode =
  | "login"
  | "register"
  | "reset"
  | "verify-email"
  | "verify-mobile"
  | "pending-approval"
  | "bootstrap";

export interface AuthModalSessionPayload {
  access_token: string;
  refresh_token: string;
  user: {
    id: string;
    email: string;
    full_name: string;
    is_active: boolean;
    is_verified?: boolean;
    is_platform_admin: boolean;
    platform_role?: string | null;
    account_status?: string;
    phone_e164?: string | null;
    phone_verified_at?: string | null;
    [key: string]: unknown;
  };
  organizations: Array<{
    organization_id?: string;
    id?: string;
    name?: string;
    organization_name?: string;
    org_type?: string;
    role?: string;
    [key: string]: unknown;
  }>;
  default_organization_id: string | null;
}

function isRestrictedAccountStatus(status?: string | null): boolean {
  return ["APPROVAL_PENDING", "NO_ROLE", "REJECTED", "SUSPENDED", "DEACTIVATED"].includes(
    (status ?? "").toUpperCase(),
  );
}

export function validateSafeRedirectPath(rawNext: string | null | undefined): string | null {
  if (!rawNext) return null;
  const trimmed = rawNext.trim();
  if (!trimmed.startsWith("/") || trimmed.startsWith("//") || trimmed.startsWith("/\\")) {
    return null;
  }
  return trimmed;
}

export interface AuthModalProps {
  open: boolean;
  onClose: () => void;
  eyebrow: string;
  persona: "CUSTOMER" | "PARTNER" | "ADMIN";
  modes?: AuthModalMode[];
  initialMode?: AuthModalMode;
  defaultOrgName?: string;
  defaultOrgType?: "STANDARD" | "AGENCY" | "ENTERPRISE";
  nextUrl?: string | null;
  testIdPrefix?: string;
  footerSlot?: React.ReactNode;
  validateSession?: (data: AuthModalSessionPayload) => string | null;
  onAuthenticated: (data: AuthModalSessionPayload, nextPath: string | null) => void | Promise<void>;
  requestFn?: typeof apiRequest;
  requireMobileVerificationStep?: boolean;
  /** Disable portal rendering in isolated unit tests that assert inside a detached container. */
  disablePortal?: boolean;
}

interface DraftState {
  identifier: string;
  email: string;
  phoneE164: string;
  password: string;
  fullName: string;
  orgName: string;
  mfaCode: string;
  bootstrapToken: string;
  termsAccepted: boolean;
  privacyAccepted: boolean;
  resetOtp: string;
  newPassword: string;
  emailOtp: string;
  mobileOtp: string;
}

function getFocusableElements(container: HTMLElement): HTMLElement[] {
  return Array.from(
    container.querySelectorAll<HTMLElement>(
      "a[href], button, input, select, textarea, [tabindex]",
    ),
  ).filter((el) => {
    const s = window.getComputedStyle(el);
    return (
      el.tabIndex >= 0 &&
      !el.matches(":disabled") &&
      !el.hidden &&
      s.display !== "none" &&
      s.visibility !== "hidden"
    );
  });
}

export function AuthModal({
  open,
  onClose,
  eyebrow,
  persona,
  modes,
  initialMode = "login",
  defaultOrgName = "",
  defaultOrgType = "STANDARD",
  nextUrl,
  testIdPrefix = "auth",
  footerSlot,
  validateSession,
  onAuthenticated,
  requestFn = apiRequest,
  requireMobileVerificationStep = true,
  disablePortal = false,
}: AuthModalProps): React.ReactElement | null {
  const allowedModes: AuthModalMode[] =
    modes ??
    (persona === "ADMIN" ? ["login", "reset"] : ["login", "register", "reset"]);

  const titleId = useId();
  const descId = useId();
  const dialogRef = useRef<HTMLDivElement>(null);
  const previousFocusRef = useRef<HTMLElement | null>(null);
  const inFlightRef = useRef(false);

  const [mounted, setMounted] = useState(false);
  const [mode, setMode] = useState<AuthModalMode>(initialMode);
  const [draft, setDraft] = useState<DraftState>({
    identifier: "",
    email: "",
    phoneE164: "",
    password: "",
    fullName: "",
    orgName: defaultOrgName,
    mfaCode: "",
    bootstrapToken: "",
    termsAccepted: false,
    privacyAccepted: false,
    resetOtp: "",
    newPassword: "",
    emailOtp: "",
    mobileOtp: "",
  });
  const [showPassword, setShowPassword] = useState(false);
  const [needsMfa, setNeedsMfa] = useState(false);
  const [resetRequested, setResetRequested] = useState(false);
  const [captchaToken, setCaptchaToken] = useState("");
  const [captchaVerified, setCaptchaVerified] = useState(false);
  const [busy, setBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [pendingSession, setPendingSession] = useState<AuthModalSessionPayload | null>(null);
  const [challengeState, setChallengeState] = useState<AuthChallengePayload | null>(null);
  const [otpExpiry, setOtpExpiry] = useState<number>(300);
  const [remainingAttempts, setRemainingAttempts] = useState<number | null>(null);
  const [emailCooldown, setEmailCooldown] = useState(0);
  const [mobileCooldown, setMobileCooldown] = useState(0);

  useEffect(() => setMounted(true), []);
  useEffect(() => {
    if (open) {
      setMode(initialMode);
      setErrorMsg(null);
      setSuccessMsg(null);
    }
  }, [open, initialMode]);

  useEffect(() => {
    if (emailCooldown <= 0) return;
    const t = window.setTimeout(() => setEmailCooldown((c) => Math.max(0, c - 1)), 1000);
    return () => window.clearTimeout(t);
  }, [emailCooldown]);

  useEffect(() => {
    if (mobileCooldown <= 0) return;
    const t = window.setTimeout(() => setMobileCooldown((c) => Math.max(0, c - 1)), 1000);
    return () => window.clearTimeout(t);
  }, [mobileCooldown]);

  useEffect(() => {
    if (!challengeState || otpExpiry <= 0) return;
    if (mode !== "verify-email" && mode !== "verify-mobile") return;
    const t = window.setTimeout(() => setOtpExpiry((c) => Math.max(0, c - 1)), 1000);
    return () => window.clearTimeout(t);
  }, [challengeState, mode, otpExpiry]);

  // Accessible focus trap, Escape close, body scroll lock & focus restoration
  useEffect(() => {
    if (!open || !mounted) return;
    previousFocusRef.current =
      document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const origOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";

    const timer = window.setTimeout(() => {
      const dialog = dialogRef.current;
      if (dialog) (getFocusableElements(dialog)[0] ?? dialog).focus();
    }, 20);

    const handleKeyDown = (e: KeyboardEvent): void => {
      if (e.key === "Escape" && !busy) {
        e.preventDefault();
        onClose();
        return;
      }
      if (e.key === "Tab" && dialogRef.current) {
        const items = getFocusableElements(dialogRef.current);
        if (!items.length) return;
        const first = items[0];
        const last = items[items.length - 1];
        if (e.shiftKey && first && document.activeElement === first) {
          e.preventDefault();
          last?.focus();
        } else if (!e.shiftKey && last && document.activeElement === last) {
          e.preventDefault();
          first?.focus();
        }
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("keydown", handleKeyDown);
      document.body.style.overflow = origOverflow;
      previousFocusRef.current?.focus();
    };
  }, [open, mounted, busy, onClose]);

  const updateField = <K extends keyof DraftState>(key: K, value: DraftState[K]): void => {
    setDraft((prev) => ({ ...prev, [key]: value }));
  };

  const switchMode = (nextMode: AuthModalMode): void => {
    setErrorMsg(null);
    setSuccessMsg(null);
    if (nextMode === "register" && !draft.email && draft.identifier.includes("@")) {
      updateField("email", draft.identifier);
    } else if (nextMode === "login" && !draft.identifier && draft.email) {
      updateField("identifier", draft.email);
    }
    setMode(nextMode);
  };

  const handleCaptchaValidate = useCallback(
    (_id: string, verifiedToken: string, isVerified: boolean): void => {
      setCaptchaToken(verifiedToken);
      setCaptchaVerified(isVerified);
    },
    [],
  );

  const finalizeSession = async (session: AuthModalSessionPayload): Promise<void> => {
    const safeNext = validateSafeRedirectPath(nextUrl);
    await onAuthenticated(session, safeNext);
    onClose();
  };

  const sendEmailOtp = async (session: AuthModalSessionPayload | null): Promise<void> => {
    try {
      if (challengeState) {
        const res = await requestFn<AuthChallengePayload>("/api/v1/auth/challenge/send-otp", {
          method: "POST",
          body: { challenge_token: challengeState.challenge_token, channel: "email" },
        });
        setChallengeState(res.data);
        setEmailCooldown(res.data.cooldown_seconds || 60);
        setOtpExpiry(res.data.expires_in_seconds || 300);
        setRemainingAttempts(null);
        setSuccessMsg(`Verification code sent to ${res.data.masked_email}.`);
        return;
      }
      if (!session) return;
      const res = await requestFn<{ masked_email: string; cooldown_seconds: number }>(
        "/api/v1/auth/verify-email/send",
        { method: "POST", accessToken: session.access_token },
      );
      setEmailCooldown(res.data.cooldown_seconds || 60);
      setSuccessMsg(`Verification code sent to ${res.data.masked_email}.`);
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to dispatch email OTP.");
    }
  };

  const sendMobileOtp = async (session: AuthModalSessionPayload | null): Promise<void> => {
    try {
      if (challengeState) {
        const res = await requestFn<AuthChallengePayload>("/api/v1/auth/challenge/send-otp", {
          method: "POST",
          body: {
            challenge_token: challengeState.challenge_token,
            channel: "mobile",
            ...(draft.phoneE164.trim() ? { phone_e164: draft.phoneE164.trim() } : {}),
          },
        });
        setChallengeState(res.data);
        setMobileCooldown(res.data.cooldown_seconds || 60);
        setOtpExpiry(res.data.expires_in_seconds || 300);
        setRemainingAttempts(null);
        setSuccessMsg(
          `SMS verification code sent to ${res.data.masked_phone ?? draft.phoneE164}.`,
        );
        return;
      }
      if (!session) return;
      const res = await requestFn<{ masked_phone: string; cooldown_seconds: number }>(
        "/api/v1/auth/verify-mobile/send",
        {
          method: "POST",
          accessToken: session.access_token,
          body: draft.phoneE164 ? { phone_e164: draft.phoneE164 } : {},
        },
      );
      setMobileCooldown(res.data.cooldown_seconds || 60);
      setSuccessMsg(`SMS verification code sent to ${res.data.masked_phone}.`);
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to dispatch SMS OTP.");
    }
  };

  const handleSubmit = async (e: React.FormEvent<HTMLFormElement>): Promise<void> => {
    e.preventDefault();
    if (inFlightRef.current || busy) return;

    const safeCaptcha =
      captchaToken && captchaToken !== "e2e-webdriver-bypass" ? captchaToken : undefined;

    if (["login", "register", "reset", "bootstrap"].includes(mode) && !captchaVerified) {
      setErrorMsg("Please complete the security CAPTCHA check first.");
      return;
    }

    if (mode === "register") {
      if (!draft.termsAccepted || !draft.privacyAccepted) {
        setErrorMsg("You must accept the Terms of Service and Privacy Policy to continue.");
        return;
      }
    }

    inFlightRef.current = true;
    setBusy(true);
    setErrorMsg(null);
    setSuccessMsg(null);

    try {
      if (mode === "reset") {
        if (!resetRequested) {
          const res = await requestFn<{ message: string }>("/api/v1/auth/password-reset/request", {
            method: "POST",
            body: {
              email: draft.email || draft.identifier,
              ...(safeCaptcha ? { captcha_token: safeCaptcha } : {}),
            },
          });
          setResetRequested(true);
          setSuccessMsg(res.data.message);
          return;
        }
        const res = await requestFn<{ message: string }>("/api/v1/auth/password-reset/confirm", {
          method: "POST",
          body: {
            email: draft.email || draft.identifier,
            otp_code: draft.resetOtp.trim(),
            new_password: draft.newPassword,
          },
        });
        setSuccessMsg(res.data.message);
        setResetRequested(false);
        updateField("resetOtp", "");
        updateField("newPassword", "");
        setMode("login");
        return;
      }

      if (mode === "verify-email" && (challengeState || pendingSession)) {
        if (challengeState) {
          const res = await requestFn<AuthModalSessionPayload | AuthChallengePayload>(
            "/api/v1/auth/challenge/verify-otp",
            {
              method: "POST",
              body: {
                challenge_token: challengeState.challenge_token,
                channel: "email",
                otp_code: draft.emailOtp.trim(),
              },
            },
          );
          updateField("emailOtp", "");
          setRemainingAttempts(null);
          if (isAuthChallengePayload(res.data)) {
            setChallengeState(res.data);
            setOtpExpiry(res.data.expires_in_seconds || 300);
            setSuccessMsg("Email verified. Complete mobile verification to continue.");
            if (!res.data.mobile_verified && res.data.required_channels.includes("mobile")) {
              setMode("verify-mobile");
            }
            return;
          }
          if (validateSession) {
            const errText = validateSession(res.data);
            if (errText) {
              setErrorMsg(errText);
              return;
            }
          }
          setChallengeState(null);
          if (isRestrictedAccountStatus(res.data.user.account_status)) {
            setPendingSession(res.data);
            setMode("pending-approval");
            return;
          }
          await finalizeSession(res.data);
          return;
        }
        if (pendingSession) {
          const res = await requestFn<AuthModalSessionPayload["user"]>(
            "/api/v1/auth/verify-email/confirm",
            {
              method: "POST",
              accessToken: pendingSession.access_token,
              body: { otp_code: draft.emailOtp.trim() },
            },
          );
          const updated: AuthModalSessionPayload = { ...pendingSession, user: res.data };
          setPendingSession(updated);
          updateField("emailOtp", "");
          setSuccessMsg("Email verified successfully.");
          if (requireMobileVerificationStep && !res.data.phone_verified_at) {
            setMode("verify-mobile");
            if (draft.phoneE164) await sendMobileOtp(updated);
            return;
          }
          if (isRestrictedAccountStatus(res.data.account_status)) {
            setMode("pending-approval");
            return;
          }
          await finalizeSession(updated);
          return;
        }
      }

      if (mode === "verify-mobile" && (challengeState || pendingSession)) {
        if (challengeState) {
          const res = await requestFn<AuthModalSessionPayload | AuthChallengePayload>(
            "/api/v1/auth/challenge/verify-otp",
            {
              method: "POST",
              body: {
                challenge_token: challengeState.challenge_token,
                channel: "mobile",
                otp_code: draft.mobileOtp.trim(),
              },
            },
          );
          updateField("mobileOtp", "");
          setRemainingAttempts(null);
          if (isAuthChallengePayload(res.data)) {
            setChallengeState(res.data);
            setOtpExpiry(res.data.expires_in_seconds || 300);
            if (!res.data.email_verified && res.data.required_channels.includes("email")) {
              setMode("verify-email");
            }
            return;
          }
          if (validateSession) {
            const errText = validateSession(res.data);
            if (errText) {
              setErrorMsg(errText);
              return;
            }
          }
          setChallengeState(null);
          if (isRestrictedAccountStatus(res.data.user.account_status)) {
            setPendingSession(res.data);
            setMode("pending-approval");
            return;
          }
          await finalizeSession(res.data);
          return;
        }
        if (pendingSession) {
          const res = await requestFn<AuthModalSessionPayload["user"]>(
            "/api/v1/auth/verify-mobile/confirm",
            {
              method: "POST",
              accessToken: pendingSession.access_token,
              body: { otp_code: draft.mobileOtp.trim() },
            },
          );
          const updated: AuthModalSessionPayload = { ...pendingSession, user: res.data };
          setPendingSession(updated);
          updateField("mobileOtp", "");
          setSuccessMsg("Mobile number verified successfully.");
          if (isRestrictedAccountStatus(res.data.account_status)) {
            setMode("pending-approval");
            return;
          }
          await finalizeSession(updated);
          return;
        }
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
              identifier: draft.identifier.trim(),
              ...(draft.identifier.includes("@") ? { email: draft.identifier.trim() } : {}),
              password: draft.password,
              ...(needsMfa && draft.mfaCode ? { mfa_code: draft.mfaCode.trim() } : {}),
              ...(safeCaptcha ? { captcha_token: safeCaptcha } : {}),
            }
          : {
              email: draft.email.trim(),
              password: draft.password,
              full_name: draft.fullName.trim(),
              ...(draft.phoneE164.trim() ? { phone_e164: draft.phoneE164.trim() } : {}),
              organization_name: draft.orgName.trim() || `${draft.fullName.trim()} Workspace`,
              org_type: persona === "PARTNER" ? "AGENCY" : defaultOrgType,
              requested_persona: persona === "PARTNER" ? "PARTNER" : "CUSTOMER",
              terms_accepted: draft.termsAccepted,
              privacy_accepted: draft.privacyAccepted,
              consent_version: "2026-12-01",
              source_app: `${persona.toLowerCase()}_portal`,
              ...(safeCaptcha ? { captcha_token: safeCaptcha } : {}),
            };

      const res = await requestFn<AuthModalSessionPayload | AuthChallengePayload>(endpoint, {
        method: "POST",
        includeIdempotencyKey: true,
        body: payload,
        ...(mode === "bootstrap" ? { headers: { "X-Bootstrap-Token": draft.bootstrapToken } } : {}),
      });

      if (isAuthChallengePayload(res.data)) {
        setChallengeState(res.data);
        setOtpExpiry(res.data.expires_in_seconds || 300);
        setEmailCooldown(res.data.cooldown_seconds || 60);
        setRemainingAttempts(null);
        setMode(res.data.email_verified ? "verify-mobile" : "verify-email");
        setSuccessMsg(
          res.data.email_verified
            ? `Enter the 6-digit SMS code sent to ${res.data.masked_phone ?? "your mobile"}.`
            : `Verification code sent to ${res.data.masked_email}.`,
        );
        return;
      }

      if (validateSession) {
        const errText = validateSession(res.data);
        if (errText) {
          setErrorMsg(errText);
          return;
        }
      }

      if (mode === "register") {
        setPendingSession(res.data);
        setMode("verify-email");
        await sendEmailOtp(res.data);
        return;
      }

      if (
        mode === "login" &&
        isRestrictedAccountStatus(res.data.user.account_status)
      ) {
        setPendingSession(res.data);
        setMode("pending-approval");
        return;
      }

      await finalizeSession(res.data);
    } catch (err) {
      if (err instanceof ApiClientError) {
        const details = err.details as { remaining_attempts?: number; attempts_remaining?: number } | undefined;
        const left = details?.remaining_attempts ?? details?.attempts_remaining;
        if (typeof left === "number") setRemainingAttempts(left);
        if (err.code === "MFA_REQUIRED") {
          setNeedsMfa(true);
          setErrorMsg("Enter your 6-digit authenticator or recovery code.");
        } else {
          setErrorMsg(err.message);
        }
      } else {
        setErrorMsg("Unable to reach authentication service. Please try again.");
      }
    } finally {
      setBusy(false);
      inFlightRef.current = false;
    }
  };

  if (!open || !mounted) return null;

  const heading =
    mode === "login"
      ? `Sign in to ${eyebrow}`
      : mode === "register"
        ? `Create your ${persona === "PARTNER" ? "Partner" : "Customer"} account`
        : mode === "reset"
          ? "Reset password via OTP"
          : mode === "verify-email"
            ? "Verify your email address"
            : mode === "verify-mobile"
              ? "Verify your mobile number"
              : mode === "pending-approval"
                ? "Approval pending — read-only access"
                : "Bootstrap initial administrator";

  const modalTree = (
    <div
      className="fixed inset-0 z-[100] flex items-end justify-center bg-[#0F172A]/65 p-0 backdrop-blur-sm sm:items-center sm:p-4"
      role="presentation"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget && !busy) onClose();
      }}
      data-testid={`${testIdPrefix}-auth-modal-backdrop`}
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={descId}
        data-testid={`${testIdPrefix}-auth-modal`}
        className="relative max-h-[94dvh] w-full overflow-y-auto rounded-t-2xl border border-[#CBD5E1] bg-white p-5 text-[#0F172A] shadow-2xl dark:border-[#334155] dark:bg-[#0F172A] dark:text-[#F8FAFC] sm:max-w-lg sm:rounded-2xl sm:p-6"
      >
        <div className="flex items-start justify-between gap-3">
          <div>
            <div className="mb-2">
              <BrandLogo />
            </div>
            <p className="text-[11px] font-bold uppercase tracking-wider text-[#0F766E] dark:text-[#2DD4BF]">
              {eyebrow}
            </p>
            <h2 id={titleId} className="mt-1 text-xl font-bold tracking-tight">
              {heading}
            </h2>
            <p id={descId} className="mt-1 text-xs text-[#475569] dark:text-[#94A3B8]">
              {mode === "register"
                ? "Your 15-day trial does not start at signup — it activates only after verification, plan selection, and confirmed checkout."
                : "Secure session backed by server-side RBAC, OTP verification, and tenant isolation."}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={busy}
            aria-label="Close authentication modal"
            data-testid={`${testIdPrefix}-auth-modal-close`}
            className="rounded-lg p-2 text-[#475569] transition hover:bg-[#F1F5F9] hover:text-[#0F172A] focus-visible:outline-2 focus-visible:outline-[#0F766E] dark:text-[#94A3B8] dark:hover:bg-[#1E293B] dark:hover:text-white"
          >
            <IconX />
          </button>
        </div>

        {["login", "register", "reset", "bootstrap"].includes(mode) && (
          <div
            role="tablist"
            aria-label="Authentication mode"
            className="mt-4 flex flex-wrap gap-1.5 rounded-xl bg-[#F1F5F9] p-1 dark:bg-[#1E293B]"
          >
            {allowedModes.map((m) => (
              <button
                key={m}
                type="button"
                role="tab"
                aria-selected={mode === m}
                data-testid={`${testIdPrefix}-tab-${m}`}
                onClick={() => switchMode(m)}
                className={`flex-1 rounded-lg px-3 py-2 text-xs font-semibold transition ${
                  mode === m
                    ? "bg-white text-[#0F766E] shadow-sm dark:bg-[#0F172A] dark:text-[#2DD4BF]"
                    : "text-[#475569] hover:text-[#0F172A] dark:text-[#94A3B8] dark:hover:text-white"
                }`}
              >
                {m === "login"
                  ? "Sign In"
                  : m === "register"
                    ? "Create Account"
                    : m === "reset"
                      ? "Forgot Password"
                      : "Bootstrap Admin"}
              </button>
            ))}
          </div>
        )}

        <div aria-live="polite" className="mt-3 space-y-2">
          {errorMsg && (
            <div
              role="alert"
              data-testid={`${testIdPrefix}-auth-error`}
              className="rounded-lg border border-[#EF4444]/40 bg-[#FEF2F2] px-3 py-2 text-xs font-medium text-[#991B1B] dark:bg-[#450A0A]/60 dark:text-[#FECACA]"
            >
              {errorMsg}
            </div>
          )}
          {successMsg && (
            <div
              role="status"
              className="rounded-lg border border-[#10B981]/40 bg-[#ECFDF5] px-3 py-2 text-xs font-medium text-[#065F46] dark:bg-[#064E3B]/50 dark:text-[#A7F3D0]"
            >
              {successMsg}
            </div>
          )}
        </div>

        {mode === "pending-approval" && pendingSession ? (
          <div className="mt-4 space-y-4 rounded-xl border border-[#F59E0B]/50 bg-[#FFFBEB] p-4 text-xs text-[#78350F] dark:bg-[#451A03]/40 dark:text-[#FDE68A]">
            <div className="flex items-center gap-2 font-bold">
              <IconShield className="h-4 w-4" />
              {pendingSession.user.account_status === "NO_ROLE"
                ? "No Role Assigned — Restricted Read-Only Access"
                : pendingSession.user.account_status === "SUSPENDED" ||
                    pendingSession.user.account_status === "REJECTED" ||
                    pendingSession.user.account_status === "DEACTIVATED"
                  ? `Account ${String(pendingSession.user.account_status).replaceAll("_", " ")} — Restricted Read-Only Access`
                  : "Account Under Review (No Role Assigned Yet)"}
            </div>
            <p>
              Until an authorized administrator approves your account and assigns a valid role,
              access is strictly limited to reading your own account verification status and
              public pages. Workspace mutations, billing, and protected records remain locked.
            </p>
            <Button
              type="button"
              variant="dark"
              onClick={() => void finalizeSession(pendingSession)}
            >
              Continue in Read-Only Status View
            </Button>
          </div>
        ) : (
          <form onSubmit={(e) => void handleSubmit(e)} className="mt-4 space-y-3.5">
            {mode === "login" && (
              <>
                <div>
                  <label className="mb-1 block text-xs font-semibold">Email or Verified Mobile</label>
                  <input
                    type="text"
                    required
                    autoComplete="username"
                    value={draft.identifier}
                    onChange={(e) => updateField("identifier", e.target.value)}
                    placeholder="you@company.com or +919876543210"
                    data-testid={`${testIdPrefix}-modal-identifier`}
                    className="w-full rounded-lg border border-[#CBD5E1] bg-white px-3 py-2.5 text-sm outline-none focus:border-[#0F766E] dark:border-[#334155] dark:bg-[#1E293B]"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold">Password</label>
                  <div className="relative">
                    <input
                      type={showPassword ? "text" : "password"}
                      required
                      autoComplete="current-password"
                      value={draft.password}
                      onChange={(e) => updateField("password", e.target.value)}
                      data-testid={`${testIdPrefix}-modal-password`}
                      className="w-full rounded-lg border border-[#CBD5E1] bg-white px-3 py-2.5 pr-10 text-sm outline-none focus:border-[#0F766E] dark:border-[#334155] dark:bg-[#1E293B]"
                    />
                    <button
                      type="button"
                      aria-label={showPassword ? "Hide password" : "Show password"}
                      onClick={() => setShowPassword((s) => !s)}
                      className="absolute right-2.5 top-2.5 text-[#64748B] hover:text-[#0F172A] dark:hover:text-white"
                    >
                      {showPassword ? <IconEyeOff /> : <IconEye />}
                    </button>
                  </div>
                </div>
                {needsMfa && (
                  <div>
                    <label className="mb-1 block text-xs font-semibold">
                      TOTP / Recovery Code
                    </label>
                    <input
                      type="text"
                      required
                      inputMode="numeric"
                      autoComplete="one-time-code"
                      value={draft.mfaCode}
                      onChange={(e) => updateField("mfaCode", e.target.value)}
                      placeholder="6-digit authenticator code"
                      className="w-full rounded-lg border border-[#CBD5E1] bg-white px-3 py-2.5 text-sm tracking-widest outline-none focus:border-[#0F766E] dark:border-[#334155] dark:bg-[#1E293B]"
                    />
                  </div>
                )}
              </>
            )}

            {(mode === "register" || mode === "bootstrap") && (
              <>
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-xs font-semibold">Full Name</label>
                    <input
                      type="text"
                      required
                      value={draft.fullName}
                      onChange={(e) => updateField("fullName", e.target.value)}
                      placeholder="Alex Mercer"
                      data-testid={`${testIdPrefix}-modal-fullname`}
                      className="w-full rounded-lg border border-[#CBD5E1] bg-white px-3 py-2 text-sm dark:border-[#334155] dark:bg-[#1E293B]"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-semibold">
                      {persona === "PARTNER" ? "Agency / Partner Name" : "Organization Name"}
                    </label>
                    <input
                      type="text"
                      required
                      value={draft.orgName}
                      onChange={(e) => updateField("orgName", e.target.value)}
                      placeholder="Acme Growth Labs"
                      className="w-full rounded-lg border border-[#CBD5E1] bg-white px-3 py-2 text-sm dark:border-[#334155] dark:bg-[#1E293B]"
                    />
                  </div>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold">Work Email</label>
                  <input
                    type="email"
                    required
                    value={draft.email}
                    onChange={(e) => updateField("email", e.target.value)}
                    placeholder="you@company.com"
                    data-testid={`${testIdPrefix}-modal-email`}
                    className="w-full rounded-lg border border-[#CBD5E1] bg-white px-3 py-2 text-sm dark:border-[#334155] dark:bg-[#1E293B]"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold">
                    Mobile Number (E.164 for SMS OTP)
                  </label>
                  <input
                    type="tel"
                    value={draft.phoneE164}
                    onChange={(e) => updateField("phoneE164", e.target.value)}
                    placeholder="+919876543210"
                    data-testid={`${testIdPrefix}-modal-phone`}
                    className="w-full rounded-lg border border-[#CBD5E1] bg-white px-3 py-2 text-sm dark:border-[#334155] dark:bg-[#1E293B]"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold">Password (min 8 chars)</label>
                  <input
                    type="password"
                    required
                    minLength={8}
                    value={draft.password}
                    onChange={(e) => updateField("password", e.target.value)}
                    data-testid={`${testIdPrefix}-modal-password`}
                    className="w-full rounded-lg border border-[#CBD5E1] bg-white px-3 py-2 text-sm dark:border-[#334155] dark:bg-[#1E293B]"
                  />
                </div>
                {mode === "bootstrap" && (
                  <div>
                    <label className="mb-1 block text-xs font-semibold">Bootstrap Token</label>
                    <input
                      type="password"
                      required
                      value={draft.bootstrapToken}
                      onChange={(e) => updateField("bootstrapToken", e.target.value)}
                      className="w-full rounded-lg border border-[#CBD5E1] bg-white px-3 py-2 text-sm dark:border-[#334155] dark:bg-[#1E293B]"
                    />
                  </div>
                )}
                {mode === "register" && (
                  <div className="space-y-2 rounded-lg border border-[#CBD5E1]/70 bg-[#F8FAFC] p-3 text-xs dark:border-[#334155] dark:bg-[#1E293B]/60">
                    <label className="flex items-start gap-2">
                      <input
                        type="checkbox"
                        checked={draft.termsAccepted}
                        onChange={(e) => updateField("termsAccepted", e.target.checked)}
                        className="mt-0.5"
                      />
                      <span>
                        I agree to the{" "}
                        <a href="/terms" target="_blank" rel="noopener noreferrer" className="font-semibold text-[#0F766E] underline dark:text-[#2DD4BF]">
                          Terms of Service
                        </a>{" "}
                        and understand that no privileged role or trial starts automatically on signup.
                      </span>
                    </label>
                    <label className="flex items-start gap-2">
                      <input
                        type="checkbox"
                        checked={draft.privacyAccepted}
                        onChange={(e) => updateField("privacyAccepted", e.target.checked)}
                        className="mt-0.5"
                      />
                      <span>
                        I accept the{" "}
                        <a href="/privacy" target="_blank" rel="noopener noreferrer" className="font-semibold text-[#0F766E] underline dark:text-[#2DD4BF]">
                          Privacy Policy
                        </a>{" "}
                        and consent to OTP verification messages.
                      </span>
                    </label>
                  </div>
                )}
              </>
            )}

            {mode === "reset" && (
              <>
                <div>
                  <label className="mb-1 block text-xs font-semibold">Registered Email</label>
                  <input
                    type="email"
                    required
                    value={draft.email || draft.identifier}
                    onChange={(e) => updateField("email", e.target.value)}
                    placeholder="you@company.com"
                    className="w-full rounded-lg border border-[#CBD5E1] bg-white px-3 py-2 text-sm dark:border-[#334155] dark:bg-[#1E293B]"
                  />
                </div>
                {resetRequested && (
                  <>
                    <input
                      type="text"
                      required
                      maxLength={6}
                      inputMode="numeric"
                      autoComplete="one-time-code"
                      value={draft.resetOtp}
                      onChange={(e) => updateField("resetOtp", e.target.value)}
                      placeholder="6-digit OTP code"
                      data-testid="password-reset-otp-input"
                      className="w-full rounded-lg border border-[#CBD5E1] bg-white px-3 py-2 text-sm tracking-widest dark:border-[#334155] dark:bg-[#1E293B]"
                    />
                    <input
                      type="password"
                      required
                      minLength={8}
                      value={draft.newPassword}
                      onChange={(e) => updateField("newPassword", e.target.value)}
                      placeholder="New password (min 8 chars)"
                      data-testid="password-reset-new-password"
                      className="w-full rounded-lg border border-[#CBD5E1] bg-white px-3 py-2 text-sm dark:border-[#334155] dark:bg-[#1E293B]"
                    />
                  </>
                )}
              </>
            )}

            {mode === "verify-email" && (challengeState || pendingSession) && (
              <OtpInput
                value={draft.emailOtp}
                onChange={(v) => updateField("emailOtp", v)}
                channel="email"
                maskedDestination={challengeState?.masked_email ?? pendingSession?.user.email}
                expiresInSeconds={challengeState ? otpExpiry : undefined}
                cooldownSeconds={emailCooldown}
                remainingAttempts={remainingAttempts}
                verifying={busy}
                onResend={() => void sendEmailOtp(pendingSession)}
                testIdPrefix={`${testIdPrefix}-email-otp`}
              />
            )}

            {mode === "verify-mobile" && (challengeState || pendingSession) && (
              <div className="space-y-3">
                <input
                  type="tel"
                  value={draft.phoneE164}
                  onChange={(e) => updateField("phoneE164", e.target.value)}
                  placeholder="+919876543210"
                  aria-label="Mobile number in E.164 format"
                  className="w-full rounded-lg border border-[#CBD5E1] bg-white px-3 py-2 text-sm dark:border-[#334155] dark:bg-[#0F172A]"
                />
                <OtpInput
                  value={draft.mobileOtp}
                  onChange={(v) => updateField("mobileOtp", v)}
                  channel="mobile"
                  maskedDestination={challengeState?.masked_phone ?? (draft.phoneE164 || undefined)}
                  expiresInSeconds={challengeState ? otpExpiry : undefined}
                  cooldownSeconds={mobileCooldown}
                  remainingAttempts={remainingAttempts}
                  verifying={busy}
                  onResend={() => void sendMobileOtp(pendingSession)}
                  testIdPrefix={`${testIdPrefix}-mobile-otp`}
                />
              </div>
            )}

            {["login", "register", "reset", "bootstrap"].includes(mode) && (
              <Captcha onValidate={handleCaptchaValidate} />
            )}

            <Button
              type="submit"
              loading={busy}
              loadingLabel="Processing..."
              icon={<IconLock className="h-4 w-4" />}
              data-testid={mode === "reset" ? `${testIdPrefix}-reset-submit` : `${testIdPrefix}-modal-submit`}
              className="w-full justify-center"
            >
              {mode === "login"
                ? "Sign In"
                : mode === "register"
                  ? "Create Account & Verify"
                  : mode === "reset"
                    ? resetRequested
                      ? "Confirm Password Reset"
                      : "Send Reset OTP"
                    : mode === "verify-email"
                      ? "Confirm Email OTP"
                      : mode === "verify-mobile"
                        ? "Confirm Mobile OTP"
                        : "Bootstrap Administrator"}
            </Button>

            {mode === "reset" && (
              <button
                type="button"
                onClick={() => switchMode("login")}
                className="flex w-full items-center justify-center gap-1 text-xs font-medium text-[#475569] hover:text-[#0F766E] dark:text-[#94A3B8]"
              >
                <IconBack /> Back to Sign In
              </button>
            )}
          </form>
        )}

        {footerSlot && <div className="mt-4">{footerSlot}</div>}
      </div>
    </div>
  );
  return disablePortal ? modalTree : createPortal(modalTree, document.body);
}
