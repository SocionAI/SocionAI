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
  "PUBLISHED",
]);

const WARNING_STATUSES = new Set([
  "PENDING",
  "PENDING_APPROVAL",
  "SUBMITTED_FOR_REVIEW",
  "IN_REVIEW",
  "PARTIALLY_APPROVED",
  "RESUBMITTED",
  "REVISION_REQUESTED",
  "TRIALING",
  "STARTED",
  "PAST_DUE",
  "GRACE_PERIOD",
  "DRAFT",
  "PROCESSING",
  "SCHEDULED",
  "QUEUED",
  "PAUSED",
]);

const DANGER_STATUSES = new Set([
  "SUSPENDED",
  "UNHEALTHY",
  "REJECTED",
  "WITHDRAWN",
  "INVALIDATED",
  "OVERDUE",
  "FAILED",
  "REQUIRES_ATTENTION",
  "REVOKED",
  "EXPIRED",
  "CANCELLED",
  "ARCHIVED",
  "FAILURE",
]);

export function StatusBadge({ status, className = "" }: StatusBadgeProps) {
  const safeStatus = typeof status === "string" && status.trim() ? status.trim() : "UNKNOWN";
  const normalized = safeStatus.toUpperCase();
  let palette = "bg-[#0F172A] text-[#FFFFFF] dark:bg-[#F0FDFA] dark:text-[#0F172A]";

  if (POSITIVE_STATUSES.has(normalized)) {
    palette = "bg-[#0F766E] text-[#FFFFFF] dark:bg-[#0D9488] dark:text-[#FFFFFF]";
  } else if (WARNING_STATUSES.has(normalized)) {
    palette = "bg-[#F59E0B] text-[#0F172A]";
  } else if (DANGER_STATUSES.has(normalized)) {
    palette = "bg-[#94122C] text-[#FFFFFF]";
  }

  return (
    <span
      className={`inline-flex items-center rounded-[6px] px-2.5 py-0.5 text-xs font-bold uppercase tracking-wider ${palette} ${className}`}
    >
      {safeStatus}
    </span>
  );
}
