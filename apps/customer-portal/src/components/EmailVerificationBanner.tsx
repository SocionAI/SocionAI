"use client";

import type { EmailVerificationSendResult, UserProfile } from "@socion/ts-types";
import { ApiClientError, apiRequest, Button } from "@socion/ui";
import React, { useState } from "react";
import { Mail, ShieldCheck } from "lucide-react";
import { useCustomerSessionStore } from "@/store/session";

export function EmailVerificationBanner(): React.ReactElement | null {
  const accessToken = useCustomerSessionStore((s) => s.accessToken);
  const user = useCustomerSessionStore((s) => s.user);
  const setUser = useCustomerSessionStore((s) => s.setUser);

  const [otpSentInfo, setOtpSentInfo] = useState<EmailVerificationSendResult | null>(null);
  const [otpCode, setOtpCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  if (!user || user.is_verified) {
    return null;
  }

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
