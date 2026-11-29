"use client";

import type { EmailVerificationSendResult, UserProfile } from "@damco/ts-types";
import { ApiClientError, apiRequest } from "@damco/ui";
import React, { useState } from "react";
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

  if (!user || user.is_verified || !accessToken) {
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
      className="mx-auto mt-4 max-w-7xl px-4 md:px-6"
    >
      <div className="rounded-[8px] border-2 border-[#FF9408] bg-[#FBEEDB] p-4 text-[#100D08] dark:border-[#FF9408]/60 dark:bg-[#241C14] dark:text-white">
        <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
          <div>
            <p className="text-xs font-bold uppercase tracking-wider text-[#94122C] dark:text-[#FF9408]">
              Action Recommended · Verify Account Email
            </p>
            <p className="text-sm font-medium">
              Confirm ownership of <strong>{user.email}</strong> via single-use 6-digit OTP to
              receive workflow approval and campaign budget alerts.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              disabled={busy}
              data-testid="send-verification-otp-btn"
              onClick={() => void handleSendOtp()}
              className="rounded-[6px] bg-[#100D08] px-3.5 py-2 text-xs font-bold uppercase tracking-wider text-white hover:bg-[#E32200] disabled:opacity-50 dark:bg-[#E32200]"
            >
              {otpSentInfo ? "Resend OTP" : "Send Verification OTP"}
            </button>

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
                className="w-32 rounded-[6px] border border-[#100D08]/25 bg-white px-3 py-1.5 text-sm font-bold tracking-widest text-[#100D08] dark:border-white/25 dark:bg-[#100D08] dark:text-white"
              />
              <button
                type="submit"
                disabled={busy || otpCode.trim().length !== 6}
                data-testid="verify-otp-confirm-btn"
                className="rounded-[6px] bg-[#E32200] px-3.5 py-2 text-xs font-bold uppercase tracking-wider text-white hover:bg-[#94122C] disabled:opacity-50"
              >
                Confirm OTP
              </button>
            </form>
          </div>
        </div>

        {errorMsg && (
          <p role="alert" data-testid="verify-otp-error" className="mt-2 text-xs font-bold text-[#E32200]">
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
