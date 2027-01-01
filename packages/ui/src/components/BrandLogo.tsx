"use client";

import React, { useSyncExternalStore } from "react";
import { useBrand } from "./BrandContext";

const emptySubscribe = (): (() => void) => () => {};
const getClientHydrated = (): boolean => true;
const getServerHydrated = (): boolean => false;

function subscribeDomDark(onChange: () => void): () => void {
  if (typeof document === "undefined" || typeof MutationObserver === "undefined") {
    return () => {};
  }
  const observer = new MutationObserver(onChange);
  observer.observe(document.documentElement, {
    attributes: true,
    attributeFilter: ["class", "data-theme"],
  });
  return () => observer.disconnect();
}

function getDomDarkSnapshot(): boolean {
  return typeof document !== "undefined" && document.documentElement.classList.contains("dark");
}

function getDomDarkServerSnapshot(): boolean {
  return false;
}

export interface BrandLogoProps {
  variant?: "auto" | "light" | "dark";
  theme?: "light" | "dark";
  size?: "standard" | "hero" | "md" | "lg";
  className?: string;
}

/**
 * Original SocionAI "Synaptic Orbit" SVG Brand Mark & Dynamic White-Label Logo.
 * Uses Admin-configured logo URLs when uploaded, or renders the original
 * geometric Synaptic Orbit SVG mark + wordmark with zero external/legacy assets.
 */
export function BrandLogo({
  variant = "auto",
  theme,
  size = "standard",
  className = "",
}: BrandLogoProps) {
  const { brand } = useBrand();
  const autoDark = variant === "auto" && theme === undefined;
  const hydrated = useSyncExternalStore(emptySubscribe, getClientHydrated, getServerHydrated);
  const domDark = useSyncExternalStore(
    autoDark ? subscribeDomDark : emptySubscribe,
    getDomDarkSnapshot,
    getDomDarkServerSnapshot,
  );

  const effectiveTheme = theme ?? (domDark ? "dark" : "light");
  const isDark = variant === "dark" || (variant === "auto" && effectiveTheme === "dark");
  const customSrc = isDark ? brand.logo_dark_url : brand.logo_light_url;
  const heightClass = size === "hero" || size === "lg" ? "h-[52px]" : "h-9";
  const rawPrimary = isDark
    ? brand.palette_tokens?.primary_dark
    : brand.palette_tokens?.primary;
  const isLegacyIndigo = rawPrimary === "#4F46E5" || rawPrimary === "#6366F1";
  const primaryColor =
    rawPrimary && (!isLegacyIndigo || brand.is_white_labeled)
      ? rawPrimary
      : isDark
        ? "#0D9488"
        : "#0F766E";
  const rawAccent = brand.palette_tokens?.accent;
  const accentColor =
    rawAccent && (rawAccent !== "#0D9488" || brand.is_white_labeled)
      ? rawAccent
      : "#2DD4BF";
  const shouldShowCustom = hydrated && Boolean(customSrc);
  const markFill =
    rawPrimary && (!isLegacyIndigo || brand.is_white_labeled)
      ? rawPrimary
      : "#0F766E";

  return (
    <div
      className={`inline-flex min-w-0 max-w-full items-center gap-2.5 p-1 select-none ${className}`}
      data-testid="socion-brand-logo"
      data-logo-auto={autoDark ? "true" : undefined}
      data-logo-size={size === "hero" || size === "lg" ? "large" : "standard"}
      data-logo-variant={isDark ? "dark-knockout" : "light-primary"}
    >
      {shouldShowCustom ? (
        <img
          src={customSrc ?? ""}
          alt={brand.product_name}
          className={`${heightClass} w-auto object-contain`}
        />
      ) : (
        <div className="inline-flex min-w-0 items-center gap-2 sm:gap-2.5">
          <svg
            viewBox="0 0 40 40"
            className={`shrink-0 ${size === "hero" || size === "lg" ? "h-10 w-10" : "h-8 w-8"}`}
            fill="none"
            aria-hidden="true"
          >
            <rect
              width="40"
              height="40"
              rx="10"
              fill={autoDark ? undefined : primaryColor}
              className={autoDark ? "fill-[#0F766E] dark:fill-[#0D9488]" : undefined}
              style={
                autoDark && rawPrimary && (!isLegacyIndigo || brand.is_white_labeled)
                  ? { fill: markFill }
                  : undefined
              }
            />
            <circle cx="20" cy="20" r="11" stroke="#FFFFFF" strokeWidth="2.2" strokeDasharray="24 8" />
            <circle cx="20" cy="20" r="6" stroke={accentColor} strokeWidth="2.2" />
            <circle cx="20" cy="20" r="3" fill="#FFFFFF" />
            <circle cx="30" cy="11" r="2.2" fill={accentColor} />
          </svg>
          <div className="flex min-w-0 flex-col pr-0.5 leading-tight">
            <span
              className={`truncate font-bold tracking-tight ${
                size === "hero" || size === "lg" ? "text-xl" : "text-base"
              } ${
                autoDark
                  ? "text-slate-900 dark:text-white"
                  : isDark
                    ? "text-white"
                    : "text-slate-900"
              }`}
            >
              {brand.product_name}
            </span>
            <span
              className={`hidden truncate pb-0.5 text-[10px] font-medium tracking-wide min-[440px]:block ${
                autoDark
                  ? "text-slate-500 dark:text-slate-300"
                  : isDark
                    ? "text-slate-300"
                    : "text-slate-500"
              }`}
            >
              Social Media Marketing AI
            </span>
          </div>
        </div>
      )}
    </div>
  );
}
