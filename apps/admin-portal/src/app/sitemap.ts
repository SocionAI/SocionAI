import type { MetadataRoute } from "next";

export default function sitemap(): MetadataRoute.Sitemap {
  const configuredSiteUrl = process.env.NEXT_PUBLIC_SITE_URL?.trim().replace(/\/+$/, "");
  const siteUrl =
    configuredSiteUrl || (process.env.NODE_ENV !== "production" ? "http://localhost:3002" : "");
  if (!siteUrl) return [];
  return [
    {
      url: `${siteUrl}/status`,
      changeFrequency: "daily",
      priority: 0.5,
    },
  ];
}
