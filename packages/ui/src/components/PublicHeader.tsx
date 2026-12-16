"use client";

import React from "react";
import { BrandLogo } from "./BrandLogo";
import { ThemeToggle } from "./ThemeToggle";

export interface PublicHeaderProps {
  eyebrow?: string;
  title?: string;
  trailing?: React.ReactNode;
  banner?: React.ReactNode;
  logoSize?: "standard" | "hero";
}

/**
 * Unified header for unauthenticated and public pages
 * (Auth Gates, `/status`, and `/integrations/callback`).
 */
export function PublicHeader({
  eyebrow,
  title,
  trailing,
  banner,
  logoSize = "standard",
}: PublicHeaderProps): React.ReactElement {
  return (
    <>
      {banner}
      <header className="border-b-2 border-[#E32200] bg-white/95 px-4 py-3 shadow-xs backdrop-blur-md sm:px-6 dark:bg-[#181410]/95">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3">
          <div className="flex min-w-0 flex-wrap items-center gap-3 sm:gap-4">
            <BrandLogo size={logoSize} />
            {eyebrow || title ? (
              <div className="min-w-0 border-l border-[#100D08]/15 pl-3 dark:border-white/15">
                {eyebrow ? (
                  <p className="text-[11px] font-bold tracking-wider text-[#E32200] uppercase">
                    {eyebrow}
                  </p>
                ) : null}
                {title ? <h1 className="truncate text-base font-bold sm:text-lg">{title}</h1> : null}
              </div>
            ) : null}
          </div>
          <div className="flex items-center gap-2.5">
            <ThemeToggle />
            {trailing}
          </div>
        </div>
      </header>
    </>
  );
}
