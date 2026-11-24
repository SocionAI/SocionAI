"use client";

import React from "react";

export interface BrandLogoProps {
  variant?: "auto" | "light" | "dark";
  theme?: "light" | "dark";
  size?: "standard" | "hero" | "md" | "lg";
  className?: string;
}

/**
 * Official DAMCO Corporate Brand Logo.
 * Uses primary full-color mark on light surfaces (#FFFFFF / #FBEEDB)
 * and knockout white mark on dark surfaces (#100D08 / #E32200).
 * Preserves aspect ratio without filters, drop shadows, or distortion.
 */
export function BrandLogo({
  variant = "auto",
  theme = "light",
  size = "standard",
  className = "",
}: BrandLogoProps) {
  const useWhiteLogo = variant === "dark" || (variant === "auto" && theme === "dark");
  const src = useWhiteLogo ? "/branding/damco-logo-white.png" : "/branding/logo.png";
  const heightClass = size === "hero" || size === "lg" ? "h-[60px]" : "h-10";

  return (
    <div
      className={`inline-flex items-center p-2 select-none ${className}`}
      data-testid="damco-brand-logo"
      data-logo-variant={useWhiteLogo ? "dark-knockout" : "light-primary"}
    >
      <img
        src={src}
        alt="DAMCO — Ensuring Your Success, Always."
        className={`${heightClass} w-auto object-contain`}
      />
    </div>
  );
}
