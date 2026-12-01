"use client";

import React, { useEffect, useState } from "react";
import { brandTokens } from "../brandTokens";

export interface BrandLogoProps {
  variant?: "auto" | "light" | "dark";
  theme?: "light" | "dark";
  size?: "standard" | "hero" | "md" | "lg";
  className?: string;
}

/**
 * Original GBS AI product mark, shared by both portals.
 * Automatically syncs with `<html class="dark">` when `variant="auto"`
 * and no explicit `theme` prop is supplied.
 */
export function BrandLogo({
  variant = "auto",
  theme,
  size = "standard",
  className = "",
}: BrandLogoProps) {
  const [domDark, setDomDark] = useState(false);

  useEffect(() => {
    if (
      variant !== "auto" ||
      theme !== undefined ||
      typeof document === "undefined"
    ) {
      return;
    }
    const root = document.documentElement;
    const sync = (): void => {
      setDomDark(root.classList.contains("dark"));
    };
    sync();
    const observer = new MutationObserver(sync);
    observer.observe(root, {
      attributes: true,
      attributeFilter: ["class", "data-theme"],
    });
    return () => observer.disconnect();
  }, [variant, theme]);

  const effectiveTheme = theme ?? (domDark ? "dark" : "light");
  const useWhiteLogo =
    variant === "dark" || (variant === "auto" && effectiveTheme === "dark");
  const { ink, accent } = brandTokens[useWhiteLogo ? "dark" : "light"];
  const markup = `<svg xmlns="http://www.w3.org/2000/svg" width="164" height="40" viewBox="0 0 164 40"><g fill="none" stroke="${accent}" stroke-width="3" stroke-linecap="round"><path d="M5 28V12l14-8 14 8v16l-14 8z"/><path d="m12 23 7-11 7 11m-11-3h8"/></g><text x="44" y="29" fill="${ink}" font-family="Segoe UI,Arial,sans-serif" font-size="27" font-weight="650">GBS AI</text></svg>`;
  const src = `data:image/svg+xml,${encodeURIComponent(markup)}`;

  return (
    <div
      className={`gbs-brand-logo ${className}`}
      data-testid="damco-brand-logo"
      data-logo-auto={variant === "auto" && theme === undefined ? "true" : undefined}
      data-logo-size={size === "hero" || size === "lg" ? "large" : "standard"}
      data-logo-variant={useWhiteLogo ? "dark-knockout" : "light-primary"}
    >
      <img src={src} alt="GBS AI" width={164} height={40} />
    </div>
  );
}
