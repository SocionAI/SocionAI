"use client";

import React from "react";
import type { AccountLifecycleStatus } from "@socion/ts-types";

const IconShieldAlert = ({ className = "h-4 w-4" }: { className?: string }) => (<svg viewBox="0 0 24 24" className={className} fill="none" stroke="currentColor" strokeWidth="2"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z" /><path d="M12 8v4M12 16h.01" /></svg>);
const IconClock = ({ className = "h-4 w-4" }: { className?: string }) => (<svg viewBox="0 0 24 24" className={className} fill="none" stroke="currentColor" strokeWidth="2"><circle cx="12" cy="12" r="10" /><path d="M12 6v6l4 2" /></svg>);
const IconCheck = ({ className = "h-3.5 w-3.5" }: { className?: string }) => (<svg viewBox="0 0 24 24" className={className} fill="none" stroke="currentColor" strokeWidth="2"><circle cx="12" cy="12" r="10" /><path d="m9 12 2 2 4-4" /></svg>);

export function AccountAccessStatusBanner({
  accountStatus,
  emailVerified,
  mobileVerified,
  onVerifyClick,
}: {
  accountStatus?: AccountLifecycleStatus | string | null;
  emailVerified?: boolean;
  mobileVerified?: boolean;
  onVerifyClick?: () => void;
}): React.ReactElement | null {
  const status = (accountStatus ?? "ACTIVE").toUpperCase();
  if (status === "ACTIVE" && emailVerified && mobileVerified) return null;

  const isRestricted = [
    "APPROVAL_PENDING",
    "NO_ROLE",
    "REJECTED",
    "SUSPENDED",
    "DEACTIVATED",
  ].includes(status);

  return (
    <section
      aria-label="Account Access Status"
      data-testid="account-access-status-banner"
      className={`mb-4 rounded-xl border p-4 text-xs ${
        isRestricted
          ? "border-[#F59E0B] bg-[#FFFBEB] text-[#78350F] dark:bg-[#451A03]/40 dark:text-[#FDE68A]"
          : "border-[#0F766E]/40 bg-[#F0FDFA] text-[#134E4A] dark:bg-[#134E4A]/30 dark:text-[#CCFBF1]"
      }`}
    >
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div className="flex items-start gap-2.5">
          {isRestricted ? (
            <IconShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
          ) : (
            <IconClock className="mt-0.5 h-4 w-4 shrink-0" />
          )}
          <div>
            <p className="font-bold uppercase tracking-wider">Account Status: {status.replaceAll("_", " ")}</p>
            <p className="mt-0.5">
              {status === "APPROVAL_PENDING"
                ? "Your account has no approved role assigned yet. Access is strictly read-only to your own account status and public pages until an administrator approves your request."
                : status === "REJECTED" || status === "SUSPENDED" || status === "DEACTIVATED"
                  ? "This account is currently restricted from workspace mutations and billing actions. Contact support for assistance."
                  : "Complete Email and Mobile OTP verification to unlock full workspace access and 15-day trial eligibility."}
            </p>
            <div className="mt-1.5 flex flex-wrap gap-3 font-semibold">
              <span className="inline-flex items-center gap-1">
                <IconCheck className={`h-3.5 w-3.5 ${emailVerified ? "text-[#10B981]" : "opacity-40"}`} />
                Email {emailVerified ? "Verified" : "Pending"}
              </span>
              <span className="inline-flex items-center gap-1">
                <IconCheck className={`h-3.5 w-3.5 ${mobileVerified ? "text-[#10B981]" : "opacity-40"}`} />
                Mobile {mobileVerified ? "Verified" : "Pending"}
              </span>
            </div>
          </div>
        </div>
        {onVerifyClick && (!emailVerified || !mobileVerified) && (
          <button
            type="button"
            onClick={onVerifyClick}
            className="shrink-0 rounded-lg bg-[#0F766E] px-3 py-2 font-semibold text-white hover:bg-[#115E59]"
          >
            Complete Verification
          </button>
        )}
      </div>
    </section>
  );
}
