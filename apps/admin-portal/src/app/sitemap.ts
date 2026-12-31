import type { MetadataRoute } from "next";

const PUBLIC_PATHS = [
  "",
  "/about",
  "/acceptable-use",
  "/contact",
  "/cookies",
  "/data-deletion",
  "/operations-scope",
  "/pricing",
  "/privacy",
  "/refund-policy",
  "/security",
  "/security-controls",
  "/status",
  "/terms",
];

export default function sitemap(): MetadataRoute.Sitemap {
  const configuredSiteUrl = process.env.NEXT_PUBLIC_SITE_URL?.trim().replace(/\/+$/, "");
  const siteUrl =
    configuredSiteUrl || (process.env.NODE_ENV !== "production" ? "http://localhost:3002" : "");
  if (!siteUrl) return [];
  return PUBLIC_PATHS.map((path) => ({
    url: `${siteUrl}${path}`,
    changeFrequency: path === "" || path === "/status" ? "daily" : "monthly",
    priority: path === "" ? 1 : 0.5,
  }));
}
