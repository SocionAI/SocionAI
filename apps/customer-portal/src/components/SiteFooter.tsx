"use client";

import {
  NavigationFooter,
  resolvePortalFooterConfig,
  subscribeToPortalNewsletter,
  useBrand,
  type FooterGroup,
} from "@socion/ui";
import { NEWSLETTER_CONFIG, SOCIAL_LINKS } from "@/lib/site-social";

interface SiteFooterProps {
  groups: FooterGroup[];
  brandTitle: string | null;
  description: string;
  fullWidth?: boolean;
}

/**
 * Shared Customer footer (public and authenticated).
 * Reads live Admin Brand Studio footer settings for the `customer` scope.
 */
export function SiteFooter({
  groups,
  brandTitle,
  description,
  fullWidth = true,
}: SiteFooterProps): React.ReactElement {
  const { brand } = useBrand();
  const hasConfiguredSocial = Array.isArray(
    (
      brand.navigation_schema?.footer as
        | { customer?: { social_links?: unknown[] } }
        | undefined
    )?.customer?.social_links,
  );
  const resolved = resolvePortalFooterConfig(
    brand.navigation_schema,
    "customer",
    groups,
  );

  return (
    <NavigationFooter
      fullWidth={fullWidth}
      brandTitle={
        resolved.brandTitle === undefined ? brandTitle : resolved.brandTitle
      }
      description={resolved.description ?? description}
      groups={resolved.groups}
      socialLinks={hasConfiguredSocial ? resolved.socialLinks : SOCIAL_LINKS}
      legalLinks={resolved.legalLinks}
      contactDetails={resolved.contactDetails}
      newsletter={
        resolved.newsletterEnabled
          ? {
              title: resolved.newsletterTitle || NEWSLETTER_CONFIG.title,
              description:
                resolved.newsletterDescription || NEWSLETTER_CONFIG.description,
              consentLabel:
                resolved.newsletterConsentLabel ||
                NEWSLETTER_CONFIG.consentLabel,
              portalScope: "customer",
              onSubmit: (email, portalScope) =>
                subscribeToPortalNewsletter(email, portalScope),
            }
          : undefined
      }
    />
  );
}
