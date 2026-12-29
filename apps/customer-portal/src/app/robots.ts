import type { MetadataRoute } from "next";

export default function robots(): MetadataRoute.Robots {
  const configuredSiteUrl = process.env.NEXT_PUBLIC_SITE_URL?.trim().replace(/\/+$/, "");
  const siteUrl =
    configuredSiteUrl || (process.env.NODE_ENV !== "production" ? "http://localhost:3000" : "");
  return {
    rules: [
      {
        userAgent: "*",
        allow: ["/", "/about", "/pricing", "/contact", "/security", "/status", "/privacy", "/terms"],
        disallow: [
          "/analytics",
          "/approvals",
          "/automations",
          "/billing",
          "/campaigns",
          "/creative-studio",
          "/crm",
          "/dashboard",
          "/inbox",
          "/integrations/",
          "/publishing",
          "/seo",
          "/settings/",
        ],
      },
    ],
    ...(siteUrl ? { sitemap: `${siteUrl}/sitemap.xml` } : {}),
  };
}
