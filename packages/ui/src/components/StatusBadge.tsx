"use client";

import React from "react";

export interface StatusBadgeProps {
  status: string;
  className?: string;
}

const POSITIVE_STATUSES = new Set([
  "ACTIVE",
  "HEALTHY",
  "VERIFIED",
  "PAID",
  "SUCCESS",
  "APPROVED",
  "ACCEPTED",
  "CONFIRMED",
  "READY",
]);

const WARNING_STATUSES = new Set([
  "PENDING",
  "TRIALING",
  "STARTED",
  "PAST_DUE",
  "GRACE_PERIOD",
  "DRAFT",
  "PROCESSING",
]);

const DANGER_STATUSES = new Set([
  "SUSPENDED",
  "UNHEALTHY",
  "REJECTED",
  "FAILED",
  "REVOKED",
  "EXPIRED",
  "CANCELLED",
  "ARCHIVED",
  "FAILURE",
]);

export function StatusBadge({ status, className = "" }: StatusBadgeProps) {
  const normalized = status.toUpperCase();
  let palette = "bg-[#100D08] text-[#FFFFFF] dark:bg-[#FBEEDB] dark:text-[#100D08]";

  if (POSITIVE_STATUSES.has(normalized)) {
    palette = "bg-[#330033] text-[#FFFFFF] dark:bg-[#721562] dark:text-[#FFFFFF]";
  } else if (WARNING_STATUSES.has(normalized)) {
    palette = "bg-[#FF9408] text-[#100D08]";
  } else if (DANGER_STATUSES.has(normalized)) {
    palette = "bg-[#E32200] text-[#FFFFFF]";
  }

  return (
    <span
      className={`inline-flex items-center rounded-[6px] px-2.5 py-0.5 text-xs font-bold uppercase tracking-wider ${palette} ${className}`}
    >
      {status}
    </span>
  );
}
