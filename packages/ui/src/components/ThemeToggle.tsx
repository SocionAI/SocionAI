"use client";

import React, { useSyncExternalStore } from "react";
import {
  getThemeSnapshot,
  setThemePreference,
  subscribeToTheme,
  type ThemePreference,
} from "../theme";

export interface ThemeToggleProps {
  theme?: ThemePreference;
  onToggle?: () => void;
  onThemeChange?: (theme: ThemePreference) => void;
  variant?: "pill" | "switch";
  className?: string;
}

const serverSnapshot = (): string => "system:light";

export function ThemeToggle({
  theme: themeProp,
  onToggle,
  onThemeChange,
  variant = "pill",
  className = "",
}: ThemeToggleProps): React.ReactElement {
  const snapshot = useSyncExternalStore(
    subscribeToTheme,
    getThemeSnapshot,
    serverSnapshot,
  );
  const [savedPreference, resolved] = snapshot.split(":");
  const preference = themeProp ?? (savedPreference as ThemePreference);
  const isDark =
    preference === "dark" || (preference === "system" && resolved === "dark");

  const handleToggle = (): void => {
    if (onToggle) {
      onToggle();
      return;
    }
    const next: ThemePreference = isDark ? "light" : "dark";
    if (onThemeChange) onThemeChange(next);
    else setThemePreference(next);
  };

  if (variant === "switch") {
    return (
      <button
        type="button"
        onClick={handleToggle}
        data-testid="theme-toggle"
        aria-pressed={isDark}
        aria-label={
          isDark
            ? "Dark Mode. Switch to Light Mode"
            : "Light Mode. Switch to Dark Mode"
        }
        title={isDark ? "Switch to Light Mode" : "Switch to Dark Mode"}
        className={`inline-flex shrink-0 items-center gap-2 rounded-full p-0.5 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0F766E] ${className}`}
      >
        <span className="text-[11px] font-semibold text-[#0F172A]/70 dark:text-white/75">
          {isDark ? "Dark" : "Light"}
        </span>
        <span
          aria-hidden="true"
          className={`relative inline-flex h-5 w-9 shrink-0 items-center rounded-full border transition-colors ${
            isDark
              ? "border-[#0F766E] bg-[#0F766E]"
              : "border-[#0F172A]/20 bg-[#CBD5E1] dark:border-white/20 dark:bg-[#1E293B]"
          }`}
        >
          <span
            className={`inline-block h-3.5 w-3.5 rounded-full bg-white shadow-xs transition-transform ${
              isDark ? "translate-x-4" : "translate-x-0.5"
            }`}
          />
        </span>
      </button>
    );
  }

  return (
    <button
      type="button"
      onClick={handleToggle}
      data-testid="theme-toggle"
      aria-pressed={isDark}
      aria-label={isDark ? "Switch to Light Mode" : "Switch to Dark Mode"}
      title={isDark ? "Switch to Light Mode" : "Switch to Dark Mode"}
      className={`inline-flex min-h-11 min-w-11 shrink-0 items-center justify-center rounded-full border border-[#0F172A]/15 bg-[#F8FAFC] text-[#0F172A] shadow-xs transition-all duration-200 hover:border-[#0F766E] hover:bg-[#F0FDFA] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0F766E] dark:border-white/15 dark:bg-[#1E293B] dark:text-white dark:hover:border-[#0F766E] dark:hover:bg-[#334155] ${className}`}
    >
      {isDark ? (
        <svg
          aria-hidden="true"
          viewBox="0 0 24 24"
          className="h-5 w-5 text-[#F59E0B] transition-transform duration-200"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z" />
        </svg>
      ) : (
        <svg
          aria-hidden="true"
          viewBox="0 0 24 24"
          className="h-5 w-5 text-[#0F766E] transition-transform duration-200"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <circle cx="12" cy="12" r="4" />
          <path d="M12 2v2" />
          <path d="M12 20v2" />
          <path d="m4.93 4.93 1.41 1.41" />
          <path d="m17.66 17.66 1.41 1.41" />
          <path d="M2 12h2" />
          <path d="M20 12h2" />
          <path d="m6.34 17.66-1.41 1.41" />
          <path d="m19.07 4.93-1.41 1.41" />
        </svg>
      )}
    </button>
  );
}
