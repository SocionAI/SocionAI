"use client";

import React from "react";

export interface AppShellNavItem {
  id: string;
  label: string;
}

export interface AppShellProps {
  productEyebrow: string;
  productTitle: React.ReactNode;
  navAriaLabel: string;
  items: AppShellNavItem[];
  activeId: string;
  onNavigate: (id: string) => void;
  /** Prefix for per-item `data-testid`, for example `admin-nav` or `customer-nav`. */
  navTestIdPrefix: string;
  leading?: React.ReactNode;
  trailing?: React.ReactNode;
  banner?: React.ReactNode;
  children: React.ReactNode;
}

/**
 * Full-bleed application frame.
 * Desktop (`md` and up) keeps section navigation under the header.
 * Phone widths pin the same navigation to the footer so every section stays reachable
 * without a hamburger menu. Targets are at least 40px, with safe-area padding.
 */
export function AppShell({
  productEyebrow,
  productTitle,
  navAriaLabel,
  items,
  activeId,
  onNavigate,
  navTestIdPrefix,
  leading,
  trailing,
  banner,
  children,
}: AppShellProps): React.ReactElement {
  return (
    <div className="min-h-screen w-full bg-[#FBEEDB]/40 pb-[calc(4.5rem+env(safe-area-inset-bottom))] text-[#100D08] md:pb-0 dark:bg-[#100D08] dark:text-white">
      {banner}
      <header className="w-full border-b-2 border-[#E32200] bg-white px-4 py-3 md:px-6 dark:bg-[#181410]">
        <div className="flex w-full flex-wrap items-center justify-between gap-3">
          <div data-testid="app-shell-context" className="flex min-w-0 basis-full flex-wrap items-center gap-3 xl:basis-auto xl:flex-1">
            {leading}
            <div className="hidden min-w-0 border-l border-[#100D08]/20 pl-4 sm:block dark:border-white/20">
              <p className="text-xs font-bold tracking-widest text-[#E32200] uppercase">{productEyebrow}</p>
              <div className="font-heading truncate text-sm font-bold">{productTitle}</div>
            </div>
          </div>
          <div data-testid="app-shell-actions" className="flex min-w-0 max-w-full flex-wrap items-center gap-2 md:gap-3">{trailing}</div>
        </div>
      </header>

      <nav
        aria-label={navAriaLabel}
        data-testid="app-shell-nav"
        className="fixed inset-x-0 bottom-0 z-40 w-full border-t border-[#E5DDD2] bg-white pb-[env(safe-area-inset-bottom)] md:static md:z-auto md:border-t-0 md:border-b md:border-[#100D08]/10 md:bg-white md:pb-0 dark:border-[#3A322C] dark:bg-[#181410] md:dark:border-white/10 md:dark:bg-[#14100C]"
      >
        <div className="flex w-full gap-1.5 overflow-x-auto px-2 py-2 md:flex-wrap md:overflow-visible md:px-4 md:py-2.5 lg:px-6">
          {items.map((item) => {
            const active = item.id === activeId;
            return (
              <button
                key={item.id}
                type="button"
                data-testid={`${navTestIdPrefix}-${item.id}`}
                aria-current={active ? "page" : undefined}
                onClick={() => onNavigate(item.id)}
                className={`min-h-10 shrink-0 rounded-[6px] px-3.5 text-xs font-bold tracking-wider uppercase focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#E32200] ${
                  active
                    ? "bg-[#E32200] text-white"
                    : "bg-[#FBEEDB] text-[#100D08] hover:bg-[#100D08] hover:text-white dark:bg-[#26201A] dark:text-white dark:hover:bg-[#E32200]"
                }`}
              >
                {item.label}
              </button>
            );
          })}
        </div>
      </nav>

      <main className="w-full px-4 py-6 md:px-6 md:py-8 lg:px-8">{children}</main>
    </div>
  );
}
