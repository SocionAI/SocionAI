"use client";

import React from "react";

export interface ThemeToggleProps {
  theme?: "light" | "dark";
  onToggle?: () => void;
  className?: string;
}

export function ThemeToggle({ theme: themeProp, onToggle: onToggleProp, className = "" }: ThemeToggleProps) {
  const [internalTheme, setInternalTheme] = React.useState<"light" | "dark">("light");
  const theme = themeProp ?? internalTheme;
  const onToggle = onToggleProp ?? (() => {
    const next = theme === "dark" ? "light" : "dark";
    setInternalTheme(next);
    document.documentElement.classList.toggle("dark", next === "dark");
  });
  const isDark = theme === "dark";
  return (
    <button
      type="button"
      onClick={onToggle}
      data-testid="theme-toggle"
      aria-label={isDark ? "Switch to Light Mode" : "Switch to Dark Mode"}
      className={`inline-flex items-center gap-2 rounded-[8px] border border-[#E5DDD2] dark:border-[#3A2E25] bg-[#FBEEDB] dark:bg-[#100D08] px-3 py-1.5 text-sm font-bold text-[#100D08] dark:text-[#FFFFFF] hover:border-[#E32200] transition-colors cursor-pointer ${className}`}
    >
      <span
        aria-hidden="true"
        className={`h-2.5 w-2.5 rounded-full ${isDark ? "bg-[#FF9408]" : "bg-[#E32200]"}`}
      />
      <span>{isDark ? "Dark Mode" : "Light Mode"}</span>
    </button>
  );
}
