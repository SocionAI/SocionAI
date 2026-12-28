import React from "react";

export interface ProviderBrandIconProps {
  providerKey: string;
  size?: "sm" | "md" | "lg";
  className?: string;
}

interface BrandMeta {
  bg: string;
  fg: string;
  label: string;
  svg: React.ReactNode;
}

const BRAND_MAP: Record<string, BrandMeta> = {
  google_business: {
    bg: "#1A73E8",
    fg: "#FFFFFF",
    label: "Google Business Profile",
    svg: (
      <svg viewBox="0 0 24 24" className="h-4 w-4" fill="currentColor" aria-hidden="true">
        <path d="M3 9l1-5h16l1 5v2a3 3 0 0 1-3 3c-1.08 0-2.02-.57-2.55-1.42A2.99 2.99 0 0 1 12.9 14a2.99 2.99 0 0 1-2.55-1.42A2.99 2.99 0 0 1 7.8 14 3 3 0 0 1 3 11V9zm2 6.5V20h14v-4.5c-.62.32-1.3.5-2 .5a4 4 0 0 1-2.55-.92A3.98 3.98 0 0 1 12 16a3.98 3.98 0 0 1-2.45-.92A4 4 0 0 1 7 16c-.7 0-1.38-.18-2-.5z" />
      </svg>
    ),
  },
  meta: {
    bg: "#0866FF",
    fg: "#FFFFFF",
    label: "Meta (Facebook & Instagram)",
    svg: (
      <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2.2" aria-hidden="true">
        <path d="M12 12c-2-3.5-4.5-5-6.5-5C3.5 7 2 8.8 2 11.5 2 14.5 4 17 6.5 17c2 0 3.7-1.6 5.5-5zm0 0c2 3.4 3.5 5 5.5 5 2.5 0 4.5-2.5 4.5-5.5C22 8.8 20.5 7 18.5 7c-2 0-4.5 1.5-6.5 5z" />
      </svg>
    ),
  },
  linkedin: {
    bg: "#0A66C2",
    fg: "#FFFFFF",
    label: "LinkedIn",
    svg: (
      <svg viewBox="0 0 24 24" className="h-4 w-4" fill="currentColor" aria-hidden="true">
        <path d="M6.94 8.5H3.56V19.5H6.94V8.5ZM5.25 3.5C4.14 3.5 3.25 4.39 3.25 5.5C3.25 6.6 4.14 7.5 5.25 7.5C6.35 7.5 7.25 6.6 7.25 5.5C7.25 4.39 6.35 3.5 5.25 3.5ZM20.44 13.02C20.44 9.88 18.76 8.22 16.16 8.22C14.37 8.22 13.48 9.2 13.02 9.93V8.5H9.65C9.7 9.48 9.65 19.5 9.65 19.5H13.02V13.36C13.02 13.02 13.05 12.69 13.15 12.45C13.42 11.78 14.03 11.09 15.07 11.09C16.41 11.09 17.06 12.11 17.06 13.6V19.5H20.44V13.02Z" />
      </svg>
    ),
  },
  x: {
    bg: "#0F172A",
    fg: "#FFFFFF",
    label: "X (Twitter)",
    svg: (
      <svg viewBox="0 0 24 24" className="h-4 w-4" fill="currentColor" aria-hidden="true">
        <path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z" />
      </svg>
    ),
  },
  youtube: {
    bg: "#FF0000",
    fg: "#FFFFFF",
    label: "YouTube",
    svg: (
      <svg viewBox="0 0 24 24" className="h-4 w-4" fill="currentColor" aria-hidden="true">
        <path d="M21.58 7.19a2.5 2.5 0 0 0-1.76-1.77C18.25 5 12 5 12 5s-6.25 0-7.82.42A2.5 2.5 0 0 0 2.42 7.19C2 8.77 2 12 2 12s0 3.23.42 4.81a2.5 2.5 0 0 0 1.76 1.77C5.75 19 12 19 12 19s6.25 0 7.82-.42a2.5 2.5 0 0 0 1.76-1.77C22 15.23 22 12 22 12s0-3.23-.42-4.81zM10 15V9l5.2 3-5.2 3z" />
      </svg>
    ),
  },
  pinterest: {
    bg: "#E60023",
    fg: "#FFFFFF",
    label: "Pinterest",
    svg: (
      <svg viewBox="0 0 24 24" className="h-4 w-4" fill="currentColor" aria-hidden="true">
        <path d="M12 2a10 10 0 0 0-3.64 19.31c-.05-.83-.09-2.1.02-3 .1-.82.66-5.22.66-5.22s-.17-.34-.17-.84c0-.79.46-1.38 1.03-1.38.49 0 .72.37.72.81 0 .49-.31 1.23-.48 1.91-.14.57.29 1.04.85 1.04 1.02 0 1.81-1.08 1.81-2.63 0-1.38-.99-2.34-2.4-2.34-1.64 0-2.6 1.23-2.6 2.5 0 .5.19 1.03.43 1.32.05.06.05.11.04.17-.04.18-.14.57-.16.65-.03.1-.09.13-.2.08-.73-.34-1.19-1.41-1.19-2.27 0-1.85 1.34-3.55 3.88-3.55 2.04 0 3.62 1.45 3.62 3.39 0 2.02-1.28 3.65-3.05 3.65-.6 0-1.16-.31-1.35-.68l-.37 1.4c-.13.51-.49 1.15-.73 1.54A10 10 0 1 0 12 2z" />
      </svg>
    ),
  },
  whatsapp: {
    bg: "#25D366",
    fg: "#FFFFFF",
    label: "WhatsApp Business",
    svg: (
      <svg viewBox="0 0 24 24" className="h-4 w-4" fill="currentColor" aria-hidden="true">
        <path d="M12.04 2a9.94 9.94 0 0 0-8.48 15.17L2 22l4.98-1.52A9.95 9.95 0 1 0 12.04 2zm5.8 14.13c-.24.68-1.41 1.3-1.95 1.38-.5.07-1.14.1-1.84-.12-.43-.14-.98-.32-1.68-.62-2.96-1.28-4.89-4.27-5.04-4.47-.15-.2-1.2-1.6-1.2-3.05s.76-2.16 1.03-2.46c.27-.3.59-.37.79-.37h.57c.18 0 .43-.07.67.51.24.59.84 2.04.91 2.19.07.15.12.32.02.52-.1.2-.15.32-.3.5-.15.17-.31.38-.44.51-.15.15-.3.31-.13.61.17.3.77 1.27 1.65 2.06 1.14 1.02 2.1 1.34 2.4 1.49.3.15.47.12.64-.07.17-.2.74-.86.94-1.16.2-.3.4-.25.67-.15.27.1 1.72.81 2.02.96.3.15.5.22.57.34.07.12.07.7-.17 1.38z" />
      </svg>
    ),
  },
  google_ads: {
    bg: "#FBBC04",
    fg: "#0F172A",
    label: "Google Ads",
    svg: (
      <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" aria-hidden="true">
        <path d="M5 18L12 5l7 13" />
        <circle cx="6" cy="18" r="2.2" fill="currentColor" />
      </svg>
    ),
  },
  google_analytics: {
    bg: "#E37400",
    fg: "#FFFFFF",
    label: "Google Analytics",
    svg: (
      <svg viewBox="0 0 24 24" className="h-4 w-4" fill="currentColor" aria-hidden="true">
        <rect x="4" y="13" width="3.5" height="7" rx="1" />
        <rect x="10.25" y="9" width="3.5" height="11" rx="1" />
        <rect x="16.5" y="4" width="3.5" height="16" rx="1" />
      </svg>
    ),
  },
  tiktok: {
    bg: "#0F172A",
    fg: "#FFFFFF",
    label: "TikTok",
    svg: (
      <svg viewBox="0 0 24 24" className="h-4 w-4" fill="currentColor" aria-hidden="true">
        <path d="M16.6 5.82s.51.5 0 0A4.28 4.28 0 0 1 15.54 3h-3.09v12.4a2.59 2.59 0 0 1-2.59 2.5c-1.42 0-2.6-1.16-2.6-2.6 0-1.72 1.66-3.01 3.37-2.48V9.66c-3.45-.46-6.47 2.22-6.47 5.64 0 3.33 2.76 5.7 5.69 5.7 3.14 0 5.69-2.55 5.69-5.7V9.01a7.35 7.35 0 0 0 4.3 1.38V7.3s-1.88.09-3.24-1.48z" />
      </svg>
    ),
  },
};

const ALIASES: Record<string, string> = {
  gbp: "google_business",
  facebook: "meta",
  instagram: "meta",
  twitter: "x",
  ga4: "google_analytics",
};

export function ProviderBrandIcon({
  providerKey,
  size = "md",
  className = "",
}: ProviderBrandIconProps): React.ReactElement {
  const normalized = providerKey.trim().toLowerCase();
  const key = ALIASES[normalized] ?? normalized;
  const meta = BRAND_MAP[key];
  const sizeClass =
    size === "sm"
      ? "h-6 w-6 rounded-[6px]"
      : size === "lg"
        ? "h-10 w-10 rounded-[10px]"
        : "h-8 w-8 rounded-[8px]";

  if (!meta) {
    return (
      <span
        aria-label={providerKey}
        title={providerKey}
        className={`inline-flex shrink-0 items-center justify-center bg-[#0F766E] text-xs font-extrabold text-white uppercase ${sizeClass} ${className}`}
      >
        {providerKey.slice(0, 2).toUpperCase()}
      </span>
    );
  }

  return (
    <span
      aria-label={meta.label}
      title={meta.label}
      style={{ backgroundColor: meta.bg, color: meta.fg }}
      className={`inline-flex shrink-0 items-center justify-center shadow-xs ${sizeClass} ${className}`}
    >
      {meta.svg}
    </span>
  );
}
