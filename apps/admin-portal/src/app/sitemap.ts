import type { MetadataRoute } from "next";

export default function sitemap(): MetadataRoute.Sitemap {
  const siteUrl = process.env.NEXT_PUBLIC_SITE_URL ?? "http://localhost:3002";
  return [
    {
      url: `${siteUrl}/status`,
      changeFrequency: "daily",
      priority: 0.5,
    },
  ];
}
