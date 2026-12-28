import { SITE_SOCIAL_LINKS, type FooterSocialLink } from "@socion/ui";

/**
 * Public Customer social profiles.
 *
 * Re-exported from the shared UI package so every public Customer surface publishes
 * the same canonical brand profiles from a single source of truth.
 */
export const SOCIAL_LINKS: FooterSocialLink[] = SITE_SOCIAL_LINKS;

/** Newsletter block copy rendered by the shared `NavigationFooter`. */
export const NEWSLETTER_CONFIG = {
  title: "Subscribe to our newsletter",
  description: "Get product updates, marketing tips, and platform news in your inbox.",
  consentLabel: "I agree to receive marketing emails and can unsubscribe at any time.",
} as const;
