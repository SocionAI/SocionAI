"use client";

import React, { useEffect, useId, useRef } from "react";
import { LoadingSpinner } from "./LoadingStates";

export interface OtpInputProps {
  value: string;
  onChange: (value: string) => void;
  length?: number;
  channel: "email" | "mobile";
  maskedDestination?: string | null;
  expiresInSeconds?: number;
  cooldownSeconds?: number;
  remainingAttempts?: number | null;
  disabled?: boolean;
  verifying?: boolean;
  resending?: boolean;
  error?: string | null;
  statusMessage?: string | null;
  onResend?: () => void;
  onComplete?: (code: string) => void;
  testIdPrefix?: string;
}

const IconMail = (): React.ReactElement => (
  <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
    <rect x="2" y="4" width="20" height="16" rx="2" />
    <path d="m22 7-10 6L2 7" />
  </svg>
);

const IconPhone = (): React.ReactElement => (
  <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
    <rect x="6" y="2" width="12" height="20" rx="2" />
    <path d="M12 18h.01" />
  </svg>
);

const IconRefresh = ({ spinning = false }: { spinning?: boolean }): React.ReactElement => (
  <svg
    viewBox="0 0 24 24"
    className={`h-3.5 w-3.5 ${spinning ? "animate-spin" : ""}`}
    fill="none"
    stroke="currentColor"
    strokeWidth="2"
    strokeLinecap="round"
    strokeLinejoin="round"
    aria-hidden="true"
  >
    <path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8" />
    <path d="M21 3v5h-5" />
    <path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16" />
    <path d="M8 16H3v5" />
  </svg>
);

function formatSeconds(sec: number): string {
  const s = Math.max(0, Math.floor(sec));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

/**
 * Reusable 6-digit OTP verification component for Email and Mobile authentication workflows.
 * Supports auto-advance, backspace/arrow navigation, paste, cooldown timer, expiry countdown,
 * remaining-attempt feedback, circular loading indicators, and full keyboard/screen-reader access.
 */
export function OtpInput({
  value,
  onChange,
  length = 6,
  channel,
  maskedDestination,
  expiresInSeconds,
  cooldownSeconds = 0,
  remainingAttempts = null,
  disabled = false,
  verifying = false,
  resending = false,
  error = null,
  statusMessage = null,
  onResend,
  onComplete,
  testIdPrefix = "otp",
}: OtpInputProps): React.ReactElement {
  const groupId = useId();
  const inputRefs = useRef<Array<HTMLInputElement | null>>([]);
  const digits = Array.from({ length }, (_, idx) => value[idx] ?? "");

  useEffect(() => {
    if (value.length === 0 && inputRefs.current[0] && !disabled) {
      // Only keep focus steady; caller controls autofocus
    }
  }, [disabled, value.length]);

  const updateDigitAt = (index: number, raw: string): void => {
    const clean = raw.replace(/\D/g, "");
    if (!clean) {
      const next = digits.slice();
      next[index] = "";
      onChange(next.join(""));
      return;
    }

    if (clean.length > 1) {
      const merged = (value.slice(0, index) + clean).slice(0, length);
      onChange(merged);
      const nextIdx = Math.min(length - 1, merged.length - 1);
      inputRefs.current[nextIdx]?.focus();
      if (merged.length === length) onComplete?.(merged);
      return;
    }

    const next = digits.slice();
    next[index] = clean[0] ?? "";
    const joined = next.join("");
    onChange(joined);
    if (index < length - 1) {
      inputRefs.current[index + 1]?.focus();
    }
    if (joined.length === length && !next.includes("")) {
      onComplete?.(joined);
    }
  };

  const handleKeyDown = (index: number, e: React.KeyboardEvent<HTMLInputElement>): void => {
    if (e.key === "Backspace" && !digits[index] && index > 0) {
      inputRefs.current[index - 1]?.focus();
    } else if (e.key === "ArrowLeft" && index > 0) {
      e.preventDefault();
      inputRefs.current[index - 1]?.focus();
    } else if (e.key === "ArrowRight" && index < length - 1) {
      e.preventDefault();
      inputRefs.current[index + 1]?.focus();
    }
  };

  const handlePaste = (e: React.ClipboardEvent<HTMLInputElement>): void => {
    const pasted = e.clipboardData.getData("text").replace(/\D/g, "").slice(0, length);
    if (!pasted) return;
    e.preventDefault();
    onChange(pasted);
    const target = Math.min(length - 1, pasted.length - 1);
    inputRefs.current[target]?.focus();
    if (pasted.length === length) onComplete?.(pasted);
  };

  const expired = typeof expiresInSeconds === "number" && expiresInSeconds <= 0;

  return (
    <div
      data-testid={`${testIdPrefix}-container`}
      className="space-y-3 rounded-xl border border-[#CBD5E1] bg-[#F8FAFC] p-4 dark:border-[#334155] dark:bg-[#1E293B]/60"
    >
      <div className="flex items-center justify-between gap-2 text-xs">
        <div className="flex items-center gap-2 font-semibold text-[#0F172A] dark:text-[#F8FAFC]">
          <span className="text-[#0F766E] dark:text-[#2DD4BF]">
            {channel === "email" ? <IconMail /> : <IconPhone />}
          </span>
          <span>
            {channel === "email" ? "Email OTP" : "Mobile SMS OTP"}
            {maskedDestination ? ` · ${maskedDestination}` : ""}
          </span>
        </div>
        {typeof expiresInSeconds === "number" ? (
          <span
            data-testid={`${testIdPrefix}-expiry`}
            className={`rounded-full px-2 py-0.5 font-mono text-[10px] font-bold ${
              expired
                ? "bg-red-500/15 text-red-700 dark:text-red-300"
                : expiresInSeconds <= 30
                  ? "bg-amber-500/15 text-amber-700 dark:text-amber-300"
                  : "bg-[#0F766E]/10 text-[#0F766E] dark:bg-[#2DD4BF]/15 dark:text-[#2DD4BF]"
            }`}
          >
            {expired ? "Expired" : formatSeconds(expiresInSeconds)}
          </span>
        ) : null}
      </div>

      <div
        role="group"
        aria-labelledby={`${groupId}-label`}
        className="flex items-center justify-between gap-1.5 sm:gap-2"
      >
        <span id={`${groupId}-label`} className="sr-only">
          Enter {length}-digit {channel === "email" ? "email" : "mobile"} verification code
        </span>
        {digits.map((digit, idx) => (
          <input
            key={idx}
            ref={(el) => {
              inputRefs.current[idx] = el;
            }}
            type="text"
            inputMode="numeric"
            pattern="[0-9]*"
            maxLength={length}
            autoComplete={idx === 0 ? "one-time-code" : "off"}
            value={digit}
            disabled={disabled || verifying}
            aria-label={`Digit ${idx + 1} of ${length}`}
            data-testid={`${testIdPrefix}-digit-${idx}`}
            onChange={(e) => updateDigitAt(idx, e.target.value)}
            onKeyDown={(e) => handleKeyDown(idx, e)}
            onPaste={handlePaste}
            className="h-12 w-full max-w-[3.25rem] rounded-lg border border-[#CBD5E1] bg-white text-center font-mono text-lg font-bold text-[#0F172A] transition focus:border-[#0F766E] focus:outline-none focus:ring-2 focus:ring-[#0F766E]/30 disabled:opacity-50 dark:border-[#334155] dark:bg-[#0F172A] dark:text-[#F8FAFC] dark:focus:border-[#2DD4BF]"
          />
        ))}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <div className="flex items-center gap-2">
          {verifying ? (
            <span className="inline-flex items-center gap-1.5 font-semibold text-[#0F766E] dark:text-[#2DD4BF]">
              <LoadingSpinner size="sm" label="Verifying code" />
              Verifying…
            </span>
          ) : remainingAttempts !== null ? (
            <span className="text-[#475569] dark:text-[#94A3B8]">
              {remainingAttempts} attempt(s) left
            </span>
          ) : null}
        </div>
        {onResend ? (
          <button
            type="button"
            data-testid={`${testIdPrefix}-resend`}
            onClick={onResend}
            disabled={disabled || resending || cooldownSeconds > 0}
            aria-label={
              cooldownSeconds > 0
                ? `Resend ${channel} OTP available in ${cooldownSeconds} seconds`
                : `Resend ${channel} OTP`
            }
            className="inline-flex items-center gap-1.5 font-semibold text-[#0F766E] transition hover:underline focus-visible:outline-2 focus-visible:outline-[#0F766E] disabled:opacity-50 dark:text-[#2DD4BF]"
          >
            <IconRefresh spinning={resending} />
            {cooldownSeconds > 0 ? `Resend in ${cooldownSeconds}s` : "Resend code"}
          </button>
        ) : null}
      </div>

      {error ? (
        <p role="alert" data-testid={`${testIdPrefix}-error`} className="text-xs font-semibold text-red-700 dark:text-red-300">
          {error}
        </p>
      ) : null}
      {statusMessage ? (
        <p role="status" data-testid={`${testIdPrefix}-status`} className="text-xs font-semibold text-emerald-700 dark:text-emerald-300">
          {statusMessage}
        </p>
      ) : null}
    </div>
  );
}
