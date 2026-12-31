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

export function resolvePublicNavigationIcon(
  iconKey?: string,
  label?: string,
  href?: string,
): Icon3DName {
  const normalizedKey = (iconKey ?? "").toLowerCase().replace(/[^a-z0-9]/g, "");
  if (registeredIcons.has(normalizedKey)) return normalizedKey;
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
