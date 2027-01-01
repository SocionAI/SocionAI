"use client";

import React from "react";
import { InfoHint, type CardHintSpec } from "./InfoHint";

export interface PulseCardProps {
  children: React.ReactNode;
  id?: string;
  variant?: "default" | "cream" | "hero";
  compact?: boolean;
  className?: string;
  title?: string;
  eyebrow?: string;
  icon?: React.ReactNode;
  hint?: CardHintSpec | string;
  actions?: React.ReactNode;
  "data-testid"?: string;
}

/**
 * Canonical SocionAI card featuring "The Pulse" motif:
 * solid teal corner indicator anchored on the outer top-right corner,
 * optional header row (unboxed 3D icon, teal uppercase eyebrow, bold title,
 * hint, actions) separated by a crisp horizontal divider, and clean body.
 */
export function PulseCard({
  children,
  id,
  variant = "default",
  compact = false,
  className = "",
  title,
  eyebrow,
  icon,
  hint,
  actions,
  "data-testid": testId,
}: PulseCardProps) {
  const radiusClass = "rounded-[10px]";
  const surfaceClass =
    variant === "cream"
      ? "bg-[#F0FDFA] text-[#0F172A] dark:bg-[#111827] dark:text-[#FFFFFF] border-[#E8D5B9] dark:border-[#334155]"
      : "bg-[#FFFFFF] text-[#0F172A] dark:bg-[#090D16] dark:text-[#FFFFFF] border-[#CBD5E1] dark:border-[#334155]";

  const hasCustomIcon = icon !== undefined && icon !== null;
  const resolvedIcon = hasCustomIcon ? (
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

  const headerPad = compact ? "px-4 py-3" : "px-6 py-4";
  const bodyPad = compact ? "p-4" : "p-6";

  return (
    <section
      id={id}
      data-testid={testId}
      className={`relative border shadow-sm transition-all duration-200 hover:-translate-y-0.5 hover:shadow-md motion-reduce:hover:translate-y-0 ${radiusClass} ${surfaceClass} ${className}`}
    >
      <span
        aria-hidden="true"
        className="pointer-events-none absolute -top-1 -right-1 h-2.5 w-2.5 rounded-[3px] bg-[#0F766E] ring-2 ring-[#FFFFFF] dark:ring-[#090D16]"
      />
      {(eyebrow || title || resolvedIcon || hint || actions) && (
        <div
          className={`flex flex-wrap items-start justify-between gap-4 border-b border-[#CBD5E1] dark:border-[#334155] ${headerPad}`}
        >
          <div className="flex min-w-0 items-center gap-3">
            {resolvedIcon ? (
              <span
                aria-hidden="true"
                className={
                  hasCustomIcon
                    ? "inline-flex h-10 w-10 shrink-0 items-center justify-center text-[#0F766E] dark:text-[#2DD4BF]"
                    : "inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-[8px] bg-[#0F766E]/10 text-[#0F766E] dark:bg-[#0F766E]/20 dark:text-[#2DD4BF]"
                }
              >
                {resolvedIcon}
              </span>
            ) : null}
            <div className="min-w-0">
              {eyebrow && (
                <div className="flex items-center gap-2">
                  <p className="text-xs font-bold uppercase tracking-[0.08em] text-[#0F766E] dark:text-[#2DD4BF]">
                    {eyebrow}
                  </p>
                  {!title && hint ? (
                    <InfoHint hint={hint} label={eyebrow} />
                  ) : null}
                </div>
              )}
              {title && (
                <div className="mt-0.5 flex items-center gap-2">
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
      <div className={bodyPad}>{children}</div>
    </section>
  );
}
