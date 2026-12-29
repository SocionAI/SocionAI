"use client";

import { NavigationFooter, type FooterGroup } from "@socion/ui";
import { SOCIAL_LINKS, NEWSLETTER_CONFIG } from "@/lib/site-social";

interface SiteFooterProps {
  groups: FooterGroup[];
  brandTitle: string | null;
  description: string;
  fullWidth?: boolean;
}

/**
 * Shared public footer (client boundary). Builds the newsletter handler here so
 * server components can render it with serializable props only.
 */
export function SiteFooter({
  groups,
  brandTitle,
  description,
  fullWidth = true,
}: SiteFooterProps): React.ReactElement {
  return (
    <NavigationFooter
      fullWidth={fullWidth}
      brandTitle={brandTitle}
      description={description}
      copyrightText="© 2026 SocionAI All rights reserved."
      groups={groups}
      socialLinks={SOCIAL_LINKS}
      newsletter={{
        title: NEWSLETTER_CONFIG.title,
        description: NEWSLETTER_CONFIG.description,
        consentLabel: NEWSLETTER_CONFIG.consentLabel,
        onSubmit: async (email: string) => {
          const apiBase = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
          const response = await fetch(`${apiBase}/api/v1/public/newsletter/subscribe`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            credentials: "omit",
            body: JSON.stringify({ email, consent: true }),
          });
          if (!response.ok) throw new Error("Subscription failed");
        },
      }}
    />
  );
}