"use client";

import React from "react";
import { InfoHint, type CardHintSpec } from "./InfoHint";

export interface KpiStatCardProps {
  title: string;
  value: React.ReactNode;
  subtitle?: React.ReactNode;
  icon?: React.ReactNode;
  badge?: React.ReactNode;
  hint?: CardHintSpec | string;
  tone?: "cream" | "surface";
  testId?: string;
  valueTestId?: string;
  className?: string;
}

/**
 * Reusable KPI / Probe stat card with consistent icon, optional status badge,
 * and accessible (?) InfoHint popover.
 */
export function KpiStatCard({
  title,
  value,
  subtitle,
  icon,
  badge,
  hint,
  tone = "cream",
  testId,
  valueTestId,
  className = "",
}: KpiStatCardProps): React.ReactElement {
  const surfaceClass =
    tone === "surface"
      ? "border-[#E5DDD5] bg-white dark:border-[#3A322C] dark:bg-[#100D08]"
      : "border-[#E5DDD5] bg-[#FAF8F5] dark:border-[#3A322C] dark:bg-[#1E1813]";

  return (
    <div
      data-testid={testId}
      className={`rounded-[8px] border p-4 transition-colors ${surfaceClass} ${className}`}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="flex min-w-0 items-center gap-2">
          {icon ? (
            <span
              aria-hidden="true"
              className="inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-[6px] bg-[#E32200]/10 text-[#E32200] dark:bg-[#E32200]/20 dark:text-[#FF9408]"
            >
              {icon}
            </span>
          ) : null}
          <p className="truncate text-xs font-bold uppercase tracking-wide opacity-80">
            {title}
          </p>
        </div>
        <div className="flex shrink-0 items-center gap-1.5">
          {badge}
          {hint ? <InfoHint hint={hint} label={title} /> : null}
        </div>
      </div>

      <div className="mt-2 text-2xl font-bold" data-testid={valueTestId}>
        {value}
      </div>

      {subtitle ? (
        <div className="mt-1 text-xs opacity-75">{subtitle}</div>
      ) : null}
    </div>
  );
}
