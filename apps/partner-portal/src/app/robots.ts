import type { MetadataRoute } from "next";

export default function robots(): MetadataRoute.Robots {
  const siteUrl = process.env.NEXT_PUBLIC_SITE_URL ?? "http://localhost:3001";
  return {
    rules: [
      {
        userAgent: "*",
        allow: ["/", "/about", "/pricing", "/contact", "/security", "/status", "/privacy", "/terms"],
        disallow: ["/bookings", "/customers", "/payouts", "/settings/", "/whitelabel"],
      },
    ],
    sitemap: `${siteUrl}/sitemap.xml`,
  };
}
