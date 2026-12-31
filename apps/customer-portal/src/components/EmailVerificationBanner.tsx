"use client";

import type {
  EmailVerificationSendResult,
  MobileOtpSendResult,
  UserProfile,
} from "@socion/ts-types";
import { ApiClientError, apiRequest, Button } from "@socion/ui";
import React, { useState } from "react";
import { Mail, ShieldCheck, Smartphone } from "lucide-react";
import { useCustomerSessionStore } from "@/store/session";

export function EmailVerificationBanner(): React.ReactElement | null {
  const accessToken = useCustomerSessionStore((s) => s.accessToken);
  const user = useCustomerSessionStore((s) => s.user);
  const setUser = useCustomerSessionStore((s) => s.setUser);

  const [otpSentInfo, setOtpSentInfo] = useState<EmailVerificationSendResult | null>(null);
  const [otpCode, setOtpCode] = useState("");
  const [phoneInput, setPhoneInput] = useState("");
  const [mobileSentInfo, setMobileSentInfo] = useState<MobileOtpSendResult | null>(null);
  const [mobileOtpCode, setMobileOtpCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  if (!user) return null;

  const needsEmail = !user.is_verified;
  const needsMobile = !user.phone_verified_at;
  if (!needsEmail && !needsMobile) return null;

  const handleSendOtp = async (): Promise<void> => {
    setBusy(true);
    setErrorMsg(null);
    setSuccessMsg(null);
    try {
      const res = await apiRequest<EmailVerificationSendResult>("/api/v1/auth/verify-email/send", {
        method: "POST",
        accessToken,
      });
      setOtpSentInfo(res.data);
      setSuccessMsg(`Verification code dispatched to ${res.data.masked_email}.`);
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to send verification code.");
    } finally {
      setBusy(false);
    }
  };

  const handleConfirmOtp = async (e: React.FormEvent<HTMLFormElement>): Promise<void> => {
    e.preventDefault();
    setBusy(true);
    setErrorMsg(null);
    setSuccessMsg(null);
    try {
      const res = await apiRequest<UserProfile>("/api/v1/auth/verify-email/confirm", {
        method: "POST",
        accessToken,
        body: { otp_code: otpCode.trim() },
      });
      setUser(res.data);
      setOtpCode("");
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Invalid verification code.");
    } finally {
      setBusy(false);
    }
  };

  const handleSendMobileOtp = async (): Promise<void> => {
    setBusy(true);
    setErrorMsg(null);
    setSuccessMsg(null);
    try {
      const res = await apiRequest<MobileOtpSendResult>("/api/v1/auth/verify-mobile/send", {
        method: "POST",
        accessToken,
        body: phoneInput.trim() ? { phone_e164: phoneInput.trim() } : {},
      });
      setMobileSentInfo(res.data);
      setSuccessMsg(`SMS verification code dispatched to ${res.data.masked_phone}.`);
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to send SMS code.");
    } finally {
      setBusy(false);
    }
  };

  const handleConfirmMobileOtp = async (e: React.FormEvent<HTMLFormElement>): Promise<void> => {
    e.preventDefault();
    setBusy(true);
    setErrorMsg(null);
    setSuccessMsg(null);
    try {
      const res = await apiRequest<UserProfile>("/api/v1/auth/verify-mobile/confirm", {
        method: "POST",
        accessToken,
        body: { otp_code: mobileOtpCode.trim() },
      });
      setUser(res.data);
      setMobileOtpCode("");
      setSuccessMsg("Mobile number verified successfully.");
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Invalid SMS verification code.");
    } finally {
      setBusy(false);
    }
  };

  if (needsEmail) {
    return (
      <section
        aria-label="Email Verification"
        data-testid="email-verification-banner"
        className="mt-4 w-full px-4 md:px-6"
      >
        <div className="rounded-[8px] border-2 border-[#F59E0B] bg-[#F0FDFA] p-4 text-[var(--brand-ink)] dark:border-[#F59E0B]/60 dark:bg-[#241C14] dark:text-white">
          <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
            <div>
              <p className="text-xs font-bold uppercase tracking-wider text-[#134E4A] dark:text-[#F59E0B]">
                Action Recommended · Verify Account Email
              </p>
              <p className="text-sm font-medium">
                Confirm ownership of <strong>{user.email}</strong> via single-use 6-digit OTP to
                receive workflow approval and campaign budget alerts.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <Button
                type="button"
                loading={busy}
                loadingLabel="Sending code"
                data-testid="send-verification-otp-btn"
                onClick={() => void handleSendOtp()}
                icon={<Mail />}
                variant="dark"
              >
                {otpSentInfo ? "Resend OTP" : "Send Verification OTP"}
              </Button>

              <form onSubmit={(e) => void handleConfirmOtp(e)} className="flex items-center gap-2">
                <input
                  type="text"
                  inputMode="numeric"
                  maxLength={6}
                  minLength={6}
                  required
                  aria-label="Email Verification OTP Code"
                  data-testid="verify-otp-code-input"
                  value={otpCode}
                  onChange={(e) => setOtpCode(e.target.value)}
                  placeholder="6-digit OTP"
                  className="w-32 rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-1.5 text-sm font-bold tracking-widest text-[var(--brand-ink)] dark:border-white/25 dark:bg-[var(--brand-ink)] dark:text-white"
                />
                <Button
                  type="submit"
                  disabled={otpCode.trim().length !== 6}
                  loading={busy}
                  loadingLabel="Confirming OTP"
                  data-testid="verify-otp-confirm-btn"
                  icon={<ShieldCheck />}
                >
                  Confirm OTP
                </Button>
              </form>
            </div>
          </div>

          {errorMsg && (
            <p role="alert" data-testid="verify-otp-error" className="mt-2 text-xs font-bold text-[var(--brand-primary)]">
              {errorMsg}
            </p>
          )}
          {successMsg && (
            <p role="status" data-testid="verify-otp-sent-msg" className="mt-2 text-xs font-bold text-emerald-700 dark:text-emerald-300">
              {successMsg}
            </p>
          )}
        </div>
      </section>
    );
  }

  return (
    <section
      aria-label="Mobile Verification"
      data-testid="mobile-verification-banner"
      className="mt-4 w-full px-4 md:px-6"
    >
      <div className="rounded-[8px] border-2 border-[#0F766E]/60 bg-[#F0FDFA] p-4 text-[var(--brand-ink)] dark:border-[#2DD4BF]/50 dark:bg-[#134E4A]/25 dark:text-white">
        <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
          <div>
            <p className="text-xs font-bold uppercase tracking-wider text-[#0F766E] dark:text-[#2DD4BF]">
              Action Required for Trial · Verify Mobile Number
            </p>
            <p className="text-sm font-medium">
              Verify your mobile number via SMS OTP to unlock 15-day trial eligibility and
              billing security alerts.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <input
              type="tel"
              aria-label="Mobile Number in E.164 Format"
              data-testid="verify-mobile-phone-input"
              value={phoneInput}
              onChange={(e) => setPhoneInput(e.target.value)}
              placeholder="+919876543210"
              className="w-40 rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-1.5 text-sm text-[var(--brand-ink)] dark:border-white/25 dark:bg-[var(--brand-ink)] dark:text-white"
            />
            <Button
              type="button"
              loading={busy}
              loadingLabel="Sending SMS"
              data-testid="send-mobile-otp-btn"
              onClick={() => void handleSendMobileOtp()}
              icon={<Smartphone />}
              variant="dark"
            >
              {mobileSentInfo ? "Resend SMS" : "Send SMS OTP"}
            </Button>
            <form onSubmit={(e) => void handleConfirmMobileOtp(e)} className="flex items-center gap-2">
              <input
                type="text"
                inputMode="numeric"
                maxLength={6}
                minLength={6}
                required
                aria-label="Mobile Verification OTP Code"
                data-testid="verify-mobile-otp-input"
                value={mobileOtpCode}
                onChange={(e) => setMobileOtpCode(e.target.value.replace(/\D/g, ""))}
                placeholder="6-digit OTP"
                className="w-32 rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-1.5 text-sm font-bold tracking-widest text-[var(--brand-ink)] dark:border-white/25 dark:bg-[var(--brand-ink)] dark:text-white"
              />
              <Button
                type="submit"
                disabled={mobileOtpCode.trim().length !== 6}
                loading={busy}
                loadingLabel="Confirming SMS"
                data-testid="verify-mobile-otp-confirm-btn"
                icon={<ShieldCheck />}
              >
                Verify Mobile
              </Button>
            </form>
          </div>
        </div>

        {errorMsg && (
          <p role="alert" data-testid="verify-mobile-error" className="mt-2 text-xs font-bold text-[#DC2626] dark:text-[#FCA5A5]">
            {errorMsg}
          </p>
        )}
        {successMsg && (
          <p role="status" data-testid="verify-mobile-sent-msg" className="mt-2 text-xs font-bold text-emerald-700 dark:text-emerald-300">
            {successMsg}
          </p>
        )}
      </div>
    </section>
  );
}
