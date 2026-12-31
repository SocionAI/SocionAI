import React from "react";
import { Icon3D, type Icon3DName } from "./Icon3D";

const registeredIcons = new Set<Icon3DName>([
  "palette",
  "calendar",
  "pin",
  "check",
  "inbox",
  "users",
  "robot",
  "phone",
  "search",
  "chart",
  "shield",
  "mobile",
  "star",
  "doc",
  "mail",
  "chat",
  "megaphone",
  "globe",
  "shop",
  "sparkles",
  "hourglass",
  "video",
  "camera",
  "gear",
  "rocket",
  "bulb",
  "money",
  "chartbar",
  "key",
  "book",
  "ticket",
  "trophy",
  "bell",
  "compass",
  "magic",
]);

const iconAliases: Record<string, Icon3DName> = {
  about: "users",
  company: "users",
  contact: "mail",
  cookies: "shield",
  data: "shield",
  document: "doc",
  features: "magic",
  guide: "book",
  home: "compass",
  instagram: "camera",
  legal: "book",
  linkedin: "globe",
  partner: "users",
  plans: "money",
  pricing: "money",
  privacy: "shield",
  product: "sparkles",
  security: "shield",
  solutions: "compass",
  status: "chart",
  support: "mail",
  terms: "book",
  youtube: "video",
};

const semanticIconRules: ReadonlyArray<[RegExp, Icon3DName]> = [
  [/\b(price|pricing|plan|billing|payout|refund|payment|subscription)\b/, "money"],
  [/\b(security|privacy|cookie|deletion|acceptable|trust|compliance)\b/, "shield"],
  [/\b(blog|article|journal|terms|policy|legal|document)\b/, "book"],
  [/\b(contact|support|email|mail|newsletter)\b/, "mail"],
  [/\b(mobile|application|apps|phone)\b/, "mobile"],
  [/\b(status|health)\b/, "chart"],
  [/\b(integration|channel|social|global)\b/, "globe"],
  [/\b(tiktok|youtube|video)\b/, "video"],
  [/\b(instagram|camera)\b/, "camera"],
  [/\b(whatsapp|messenger|chat)\b/, "chat"],
  [/\b(pinterest|location|map)\b/, "pin"],
  [/\b(metering|analytics|report)\b/, "chart"],
  [/\b(approval|approved|check)\b/, "check"],
  [/\b(partner|company|about|team|user|role)\b/, "users"],
  [/\b(solution|business|workspace)\b/, "compass"],
  [/\b(features?|platform|creative|studio|automation|capability|ai)\b/, "magic"],
  [/\b(home|overview)\b/, "compass"],
];

export const FOOTER_ICON_KEYS = [
  "compass",
  "sparkles",
  "magic",
  "money",
  "users",
  "shield",
  "book",
  "doc",
  "mail",
  "phone",
  "pin",
  "globe",
  "chart",
  "video",
  "camera",
  "chat",
  "check",
  "gear",
  "rocket",
  "bulb",
  "bell",
] as const;

export const SOCIAL_ICON_KEYS = [
  "linkedin",
  "instagram",
  "youtube",
  "facebook",
  "x",
  "github",
  "tiktok",
  "whatsapp",
  "globe",
  "mail",
] as const;

const SOCIAL_SVG_PATHS: Record<string, string> = {
  linkedin:
    "M4.98 3.5A2.5 2.5 0 1 1 0 3.5a2.5 2.5 0 0 1 4.98 0ZM.25 8.25h4.5V24h-4.5V8.25Zm7.5 0h4.31v2.15h.06c.6-1.14 2.07-2.34 4.26-2.34 4.56 0 5.4 3 5.4 6.9V24h-4.5v-7.6c0-1.81-.03-4.14-2.52-4.14-2.52 0-2.91 1.97-2.91 4.01V24h-4.5V8.25Z",
  instagram:
    "M7 2h10a5 5 0 0 1 5 5v10a5 5 0 0 1-5 5H7a5 5 0 0 1-5-5V7a5 5 0 0 1 5-5Zm5 5a5 5 0 1 0 0 10 5 5 0 0 0 0-10Zm5.5-1.5a1.5 1.5 0 1 0 0 3 1.5 1.5 0 0 0 0-3Z",
  youtube:
    "M23.5 6.5a3 3 0 0 0-2.11-2.12C19.5 3.87 12 3.87 12 3.87s-7.5 0-9.39.51A3 3 0 0 0 .5 6.5C0 8.39 0 12 0 12s0 3.61.5 5.5a3 3 0 0 0 2.11 2.12c1.89.51 9.39.51 9.39.51s7.5 0 9.39-.51a3 3 0 0 0 2.11-2.12C24 15.61 24 12 24 12s0-3.61-.5-5.5ZM9.6 15.6V8.4l6.24 3.6-6.24 3.6Z",
  facebook:
    "M22 12a10 10 0 1 0-11.56 9.88v-6.99H7.9V12h2.54V9.8c0-2.5 1.49-3.89 3.77-3.89 1.09 0 2.24.2 2.24.2v2.46h-1.26c-1.24 0-1.63.77-1.63 1.56V12h2.78l-.44 2.89h-2.34v6.99A10 10 0 0 0 22 12Z",
  x: "M18.9 2H22l-6.78 7.75L23.2 22h-6.25l-4.9-7.44L5.55 22H2.4l7.24-8.28L1.8 2h6.41l4.43 6.92L18.9 2Zm-1.1 18h1.73L7.26 3.89H5.4L17.8 20Z",
  github:
    "M12 .5C5.65.5.5 5.65.5 12c0 5.08 3.29 9.39 7.86 10.91.58.11.79-.25.79-.56 0-.28-.01-1.02-.02-2-3.2.7-3.88-1.54-3.88-1.54-.52-1.33-1.28-1.68-1.28-1.68-1.05-.72.08-.7.08-.7 1.16.08 1.77 1.19 1.77 1.19 1.03 1.77 2.7 1.26 3.36.96.1-.75.4-1.26.73-1.55-2.55-.29-5.24-1.28-5.24-5.68 0-1.25.45-2.28 1.18-3.08-.12-.29-.51-1.46.11-3.04 0 0 .97-.31 3.17 1.18a11 11 0 0 1 5.77 0c2.2-1.49 3.17-1.18 3.17-1.18.62 1.58.23 2.75.11 3.04.74.8 1.18 1.83 1.18 3.08 0 4.41-2.69 5.39-5.25 5.67.41.35.78 1.05.78 2.12 0 1.53-.01 2.76-.01 3.14 0 .31.21.68.8.56A11.51 11.51 0 0 0 23.5 12C23.5 5.65 18.35.5 12 .5Z",
};

export function resolvePublicNavigationIcon(
  iconKey?: string,
  label?: string,
  href?: string,
): Icon3DName {
  const normalizedKey = (iconKey ?? "").toLowerCase().replace(/[^a-z0-9]/g, "");
  if (registeredIcons.has(normalizedKey as Icon3DName)) {
    return normalizedKey as Icon3DName;
  }
  if (iconAliases[normalizedKey]) return iconAliases[normalizedKey];

  const semanticText = `${iconKey ?? ""} ${label ?? ""} ${href ?? ""}`.toLowerCase();
  for (const [pattern, iconName] of semanticIconRules) {
    if (pattern.test(semanticText)) return iconName;
  }
  return "globe";
}

export function PublicNavigationIcon({
  iconKey,
  label,
  href,
  size = "h-4 w-4",
}: {
  iconKey?: string;
  label?: string;
  href?: string;
  size?: string;
}): React.ReactElement {
  return (
    <Icon3D
      name={resolvePublicNavigationIcon(iconKey, label, href)}
      size={size}
    />
  );
}

export function SocialPlatformIcon({
  iconKey,
  label,
  href,
}: {
  iconKey?: string;
  label?: string;
  href?: string;
}): React.ReactElement {
  const normalized = (iconKey || label || "").toLowerCase().trim();
  const path = SOCIAL_SVG_PATHS[normalized];
  if (path) {
    return (
      <svg
        aria-hidden="true"
        viewBox="0 0 24 24"
        className="h-4 w-4"
        fill="currentColor"
      >
        <path d={path} />
      </svg>
    );
  }
  return <PublicNavigationIcon iconKey={iconKey} label={label} href={href} />;
}
