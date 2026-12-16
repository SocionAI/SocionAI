"use client";

import React from "react";
import { InfoHint, type CardHintSpec } from "./InfoHint";

export interface PulseCardProps {
  children: React.ReactNode;
  variant?: "default" | "cream" | "hero";
  className?: string;
  title?: string;
  eyebrow?: string;
  icon?: React.ReactNode;
  hint?: CardHintSpec | string;
  actions?: React.ReactNode;
  "data-testid"?: string;
}

/**
 * Implements DAMCO's official "The Pulse" motif:
 * two overlapping rounded rectangles anchored at the top-right corner
 * using strict solid brand fills (no gradients).
 */
export function PulseCard({
  children,
  variant = "default",
  className = "",
  title,
  eyebrow,
  icon,
  hint,
  actions,
  "data-testid": testId,
}: PulseCardProps) {
  const isHero = variant === "hero";
  const radiusClass = isHero ? "rounded-[30px]" : "rounded-[10px]";
  const surfaceClass =
    variant === "cream"
      ? "bg-[#FBEEDB] text-[#100D08] dark:bg-[#1E1813] dark:text-[#FFFFFF] border-[#E8D5B9] dark:border-[#3A2E25]"
      : "bg-[#FFFFFF] text-[#100D08] dark:bg-[#181410] dark:text-[#FFFFFF] border-[#E5DDD2] dark:border-[#2E2720]";

  const resolvedIcon =
    icon !== undefined ? (
      icon
    ) : title ? (
      <svg
        viewBox="0 0 24 24"
        className="h-4 w-4"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <rect width="7" height="7" x="3" y="3" rx="1" />
        <rect width="7" height="7" x="14" y="3" rx="1" />
        <rect width="7" height="7" x="14" y="14" rx="1" />
        <rect width="7" height="7" x="3" y="14" rx="1" />
      </svg>
    ) : null;

  return (
    <section
      data-testid={testId}
      className={`relative border shadow-sm transition-colors ${radiusClass} ${surfaceClass} ${className}`}
    >
      <span
        aria-hidden="true"
        className="pointer-events-none absolute -top-1.5 -right-1.5 h-3.5 w-3.5 rounded-[4px] bg-[#E32200]"
      />
      {(eyebrow || title || resolvedIcon || hint || actions) && (
        <div className="flex flex-wrap items-start justify-between gap-4 border-b border-[#E5DDD2] dark:border-[#2E2720] px-6 py-4">
          <div className="flex min-w-0 items-start gap-3">
            {resolvedIcon ? (
              <span
                aria-hidden="true"
                className="mt-0.5 inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-[8px] bg-[#E32200]/10 text-[#E32200] dark:bg-[#E32200]/20 dark:text-[#FF9408]"
              >
                {resolvedIcon}
              </span>
            ) : null}
            <div className="min-w-0">
              {eyebrow && (
                <div className="flex items-center gap-2">
                  <p className="text-xs font-bold uppercase tracking-[0.08em] text-[#94122C] dark:text-[#FF9408]">
                    {eyebrow}
                  </p>
                  {!title && hint ? (
                    <InfoHint hint={hint} label={eyebrow} />
                  ) : null}
                </div>
              )}
              {title && (
                <div className="mt-1 flex items-center gap-2">
                  <h2 className="text-lg font-bold tracking-tight">{title}</h2>
                  {hint ? <InfoHint hint={hint} label={title} /> : null}
                </div>
              )}
              {!title && !eyebrow && hint ? (
                <InfoHint hint={hint} label="Card details" />
              ) : null}
            </div>
          </div>
          {actions && <div className="flex items-center gap-2">{actions}</div>}
        </div>
      )}
      <div className="p-6">{children}</div>
    </section>
  );
}
