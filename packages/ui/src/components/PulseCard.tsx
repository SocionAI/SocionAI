"use client";

import React from "react";

export interface PulseCardProps {
  children: React.ReactNode;
  variant?: "default" | "cream" | "hero";
  className?: string;
  title?: string;
  eyebrow?: string;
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
  actions,
  "data-testid": testId,
}: PulseCardProps) {
  const isHero = variant === "hero";
  const radiusClass = isHero ? "rounded-[30px]" : "rounded-[10px]";
  const surfaceClass =
    variant === "cream"
      ? "bg-[#FBEEDB] text-[#100D08] dark:bg-[#1E1813] dark:text-[#FFFFFF] border-[#E8D5B9] dark:border-[#3A2E25]"
      : "bg-[#FFFFFF] text-[#100D08] dark:bg-[#181410] dark:text-[#FFFFFF] border-[#E5DDD2] dark:border-[#2E2720]";

  return (
    <section
      data-testid={testId}
      className={`relative border shadow-sm transition-colors ${radiusClass} ${surfaceClass} ${className}`}
    >
      <span
        aria-hidden="true"
        className="pointer-events-none absolute -top-1.5 -right-1.5 h-3.5 w-3.5 rounded-[4px] bg-[#E32200]"
      />
      {(eyebrow || title || actions) && (
        <div className="flex flex-wrap items-start justify-between gap-4 border-b border-[#E5DDD2] dark:border-[#2E2720] px-6 py-4">
          <div>
            {eyebrow && (
              <p className="text-xs font-bold uppercase tracking-[0.08em] text-[#94122C] dark:text-[#FF9408]">
                {eyebrow}
              </p>
            )}
            {title && (
              <h2 className="mt-1 text-lg font-bold tracking-tight">{title}</h2>
            )}
          </div>
          {actions && <div className="flex items-center gap-2">{actions}</div>}
        </div>
      )}
      <div className="p-6">{children}</div>
    </section>
  );
}
