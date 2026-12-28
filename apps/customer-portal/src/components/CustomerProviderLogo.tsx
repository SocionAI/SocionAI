"use client";

import { ProviderBrandIcon } from "@socion/ui";
import React from "react";

export interface CustomerProviderLogoProps {
  providerKey: string;
  size?: "sm" | "md" | "lg";
  className?: string;
}

interface ExtendedBrandMeta {
  bg: string;
  fg: string;
  label: string;
  svg: React.ReactNode;
}

const EXTENDED_BRANDS: Record<string, ExtendedBrandMeta> = {
  gemini: {
    bg: "#1A73E8",
    fg: "#FFFFFF",
    label: "Google Gemini",
    svg: (
      <svg viewBox="0 0 24 24" className="h-4 w-4" fill="currentColor" aria-hidden="true">
        <path d="M12 2C12 7.52 16.48 12 22 12C16.48 12 12 16.48 12 22C12 16.48 7.52 12 2 12C7.52 12 12 7.52 12 2Z" />
      </svg>
    ),
  },
  openai: {
    bg: "#10A37F",
    fg: "#FFFFFF",
    label: "OpenAI",
    svg: (
      <svg viewBox="0 0 24 24" className="h-4 w-4" fill="currentColor" aria-hidden="true">
        <path d="M22.28 9.82a5.98 5.98 0 0 0-.52-4.91 6.05 6.05 0 0 0-6.51-2.9A6.07 6.07 0 0 0 4.98 4.18a5.98 5.98 0 0 0-4 2.9 6.05 6.05 0 0 0 .74 7.1 5.98 5.98 0 0 0 .51 4.91 6.05 6.05 0 0 0 6.51 2.9A5.98 5.98 0 0 0 13.26 24a6.06 6.06 0 0 0 5.77-4.21 5.99 5.99 0 0 0 4-2.9 6.06 6.06 0 0 0-.75-7.07zM13.26 22.43a4.48 4.48 0 0 1-2.88-1.04l.14-.08 4.78-2.76a.8.8 0 0 0 .39-.68v-6.74l2.02 1.17a.07.07 0 0 1 .04.05v5.58a4.5 4.5 0 0 1-4.49 4.5zM3.6 18.3a4.47 4.47 0 0 1-.54-3.01l.14.09 4.78 2.76a.77.77 0 0 0 .78 0l5.84-3.37v2.33a.08.08 0 0 1-.03.06L9.74 19.95a4.5 4.5 0 0 1-6.14-1.65zM2.34 7.9a4.49 4.49 0 0 1 2.37-1.97V11.6a.77.77 0 0 0 .39.68l5.81 3.35-2.02 1.17a.08.08 0 0 1-.07 0l-4.83-2.79A4.5 4.5 0 0 1 2.34 7.9zm16.6 3.86L13.1 8.36l2.02-1.16a.08.08 0 0 1 .07 0l4.83 2.79a4.49 4.49 0 0 1-.68 8.1v-5.67a.79.79 0 0 0-.4-.66zm2.01-3.02l-.14-.09-4.77-2.78a.78.78 0 0 0-.79 0L9.41 9.23V6.9a.07.07 0 0 1 .03-.06l4.83-2.79a4.5 4.5 0 0 1 6.68 4.66zM8.31 12.86l-2.02-1.16a.08.08 0 0 1-.04-.06V6.07a4.5 4.5 0 0 1 7.38-3.45l-.14.08-4.78 2.76a.8.8 0 0 0-.39.68l-.01 6.72zm1.1-2.37l2.6-1.5 2.6 1.5v3l-2.6 1.5-2.6-1.5v-3z" />
      </svg>
    ),
  },
  anthropic: {
    bg: "#D97757",
    fg: "#FFFFFF",
    label: "Anthropic Claude",
    svg: (
      <svg viewBox="0 0 24 24" className="h-4 w-4" fill="currentColor" aria-hidden="true">
        <path d="M13.83 4h2.54l4.63 16h-2.46l-1.08-3.84h-4.96L11.42 20H8.96L13.83 4zm-.62 9.86h3.54L15 7.56l-1.79 6.3zM7.64 4h2.46L5.47 20H3L7.64 4z" />
      </svg>
    ),
  },
  google_search_console: {
    bg: "#4285F4",
    fg: "#FFFFFF",
    label: "Google Search Console",
    svg: (
      <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2.1" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <circle cx="10.5" cy="10.5" r="5.5" />
        <path d="M14.7 14.7L20 20" />
        <path d="M8.5 11.5v-2" />
        <path d="M10.5 11.5v-3" />
        <path d="M12.5 11.5v-1" />
      </svg>
    ),
  },
};

export function CustomerProviderLogo({
  providerKey,
  size = "md",
  className = "",
}: CustomerProviderLogoProps): React.ReactElement {
  const key = providerKey.trim().toLowerCase();
  const ext = EXTENDED_BRANDS[key];
  if (ext) {
    const sizeClass =
      size === "sm"
        ? "h-6 w-6 rounded-[6px]"
        : size === "lg"
          ? "h-10 w-10 rounded-[10px]"
          : "h-8 w-8 rounded-[8px]";
    return (
      <span
        role="img"
        aria-label={ext.label}
        title={ext.label}
        style={{ backgroundColor: ext.bg, color: ext.fg }}
        className={`inline-flex shrink-0 items-center justify-center shadow-xs ${sizeClass} ${className}`}
      >
        {ext.svg}
      </span>
    );
  }
  return <ProviderBrandIcon providerKey={providerKey} size={size} className={className} />;
}
