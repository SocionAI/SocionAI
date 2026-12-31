"use client";

import React from "react";
import { useI18n, type SupportedLocale } from "../i18n/LocaleProvider";

export interface LocaleSwitcherProps {
  className?: string;
}

/**
 * Compact accessible language selector (en / es / ar RTL).
 * Syncs <html lang="..." dir="..."> via LocaleProvider and persists choice in localStorage.
 */
export function LocaleSwitcher({ className = "" }: LocaleSwitcherProps): React.ReactElement {
  const { locale, setLocale, availableLocales } = useI18n();

  const hasDisplayClass = /\b(hidden|block|flex|grid|inline-flex)\b/.test(className);

  return (
    <label
      className={`${hasDisplayClass ? "" : "inline-flex "}items-center gap-1.5 rounded-[8px] border border-[#0F172A]/15 bg-[#F8FAFC] px-2 py-1.5 text-xs font-semibold text-[#0F172A] transition-colors hover:border-[#0F766E] dark:border-white/15 dark:bg-[#1E293B] dark:text-white dark:hover:border-[#0F766E] ${className}`}
    >
      <svg
        aria-hidden="true"
        viewBox="0 0 24 24"
        className="h-3.5 w-3.5 shrink-0 text-[#0F766E] dark:text-[#2DD4BF]"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <circle cx="12" cy="12" r="10" />
        <path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20" />
        <path d="M2 12h20" />
      </svg>
      <span className="sr-only">Language</span>
      <select
        data-testid="locale-switcher"
        aria-label="Language"
        value={locale}
        onChange={(ev) => setLocale(ev.target.value as SupportedLocale)}
        className="cursor-pointer bg-transparent text-xs font-bold focus:outline-none dark:bg-[#1E293B]"
      >
        {availableLocales.map((opt) => (
          <option key={opt.code} value={opt.code}>
            {opt.code.toUpperCase()} — {opt.label}
          </option>
        ))}
      </select>
    </label>
  );
}
