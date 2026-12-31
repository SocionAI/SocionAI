import type { MetadataRoute } from "next";

const PUBLIC_PATHS = [
  "",
  "/about",
  "/acceptable-use",
  "/ai-architecture",
  "/blog",
  "/contact",
  "/cookies",
  "/data-deletion",
  "/features",
  "/integrations-overview",
  "/mobile-apps",
  "/pricing",
  "/privacy",
  "/refund-policy",
  "/security",
  "/solutions",
  "/status",
  "/terms",
];

export default function sitemap(): MetadataRoute.Sitemap {
  const configuredSiteUrl = process.env.NEXT_PUBLIC_SITE_URL?.trim().replace(/\/+$/, "");
  const siteUrl =
    configuredSiteUrl || (process.env.NODE_ENV !== "production" ? "http://localhost:3000" : "");
  if (!siteUrl) return [];
  return PUBLIC_PATHS.map((path) => ({
    url: `${siteUrl}${path}`,
    changeFrequency: path === "" || path === "/status" ? "daily" : "monthly",
    priority: path === "" ? 1 : path === "/pricing" ? 0.9 : 0.6,
  }));
}
