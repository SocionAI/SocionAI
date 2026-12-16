"use client";

import React, { useEffect, useState } from "react";

export interface BrandLogoProps {
  variant?: "auto" | "light" | "dark";
  theme?: "light" | "dark";
  size?: "standard" | "hero" | "md" | "lg";
  className?: string;
}

/**
 * Official DAMCO Corporate Brand Logo.
 * Uses primary full-color mark on light surfaces (`/branding/logo.png`)
 * and knockout white mark on dark surfaces (`/branding/damco-logo-white.png`).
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
  const [hydrated, setHydrated] = useState(false);

  useEffect(() => {
    setHydrated(true);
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
  const src = useWhiteLogo ? "/branding/damco-logo-white.png" : "/branding/logo.png";
  const heightClass = size === "hero" || size === "lg" ? "h-[60px]" : "h-10";

  const shouldRenderImg = variant !== "auto" || theme !== undefined || hydrated;

  return (
    <div
      className={`inline-flex items-center p-1 select-none ${className}`}
      data-testid="damco-brand-logo"
      data-logo-auto={variant === "auto" && theme === undefined ? "true" : undefined}
      data-logo-size={size === "hero" || size === "lg" ? "large" : "standard"}
      data-logo-variant={useWhiteLogo ? "dark-knockout" : "light-primary"}
    >
      {shouldRenderImg ? (
        <img
          src={src}
          alt="DAMCO — Ensuring Your Success, Always."
          className={`${heightClass} w-auto object-contain`}
        />
      ) : (
        <span aria-hidden="true" className={`${heightClass} inline-block w-32`} />
      )}
    </div>
  );
}
