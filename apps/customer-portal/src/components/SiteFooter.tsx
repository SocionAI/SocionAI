"use client";

import {
  NavigationFooter,
  configuredFooterLinkIcon,
  resolveApiBaseUrl,
  useBrand,
  type FooterContactDetails,
  type FooterGroup,
  type FooterSocialLink,
} from "@socion/ui";
import { SOCIAL_LINKS, NEWSLETTER_CONFIG } from "@/lib/site-social";

interface FooterConfigLink {
  label?: string;
  href?: string;
  icon?: string;
}

interface FooterConfigGroup {
  title?: string;
  icon?: string;
  links?: FooterConfigLink[];
}

function renderConfiguredSocialIcon(
  iconKey: string | undefined,
  label: string,
  href: string,
): React.ReactNode {
  const icon = (iconKey || label).toLowerCase();
  const paths: Record<string, string> = {
    linkedin:
      "M4.98 3.5A2.5 2.5 0 1 1 0 3.5a2.5 2.5 0 0 1 4.98 0ZM.25 8.25h4.5V24h-4.5V8.25Zm7.5 0h4.31v2.15h.06c.6-1.14 2.07-2.34 4.26-2.34 4.56 0 5.4 3 5.4 6.9V24h-4.5v-7.6c0-1.81-.03-4.14-2.52-4.14-2.52 0-2.91 1.97-2.91 4.01V24h-4.5V8.25Z",
    instagram:
      "M7 2h10a5 5 0 0 1 5 5v10a5 5 0 0 1-5 5H7a5 5 0 0 1-5-5V7a5 5 0 0 1 5-5Zm5 5a5 5 0 1 0 0 10 5 5 0 0 0 0-10Zm5.5-1.5a1.5 1.5 0 1 0 0 3 1.5 1.5 0 0 0 0-3Z",
    youtube:
      "M23.5 6.5a3 3 0 0 0-2.11-2.12C19.5 3.87 12 3.87 12 3.87s-7.5 0-9.39.51A3 3 0 0 0 .5 6.5C0 8.39 0 12 0 12s0 3.61.5 5.5a3 3 0 0 0 2.11 2.12c1.89.51 9.39.51 9.39.51s7.5 0 9.39-.51a3 3 0 0 0 2.11-2.12C24 15.61 24 12 24 12s0-3.61-.5-5.5ZM9.6 15.6V8.4l6.24 3.6-6.24 3.6Z",
    facebook:
      "M22 12a10 10 0 1 0-11.56 9.88v-6.99H7.9V12h2.54V9.8c0-2.5 1.49-3.89 3.77-3.89 1.09 0 2.24.2 2.24.2v2.46h-1.26c-1.24 0-1.63.77-1.63 1.56V12h2.78l-.44 2.89h-2.34v6.99A10 10 0 0 0 22 12Z",
    x: "M18.9 2H22l-6.78 7.75L23.2 22h-6.25l-4.9-7.44L5.55 22H2.4l7.24-8.28L1.8 2h6.41l4.43 6.92L18.9 2Zm-1.1 18h1.73L7.26 3.89H5.4L17.8 20Z",
  };
  return paths[icon] ? (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      fill="currentColor"
      stroke="currentColor"
      strokeWidth="2"
    >
      <path d={paths[icon]} />
    </svg>
  ) : (
    configuredFooterLinkIcon(iconKey, label, href)
  );
}

function isSafeInternalHref(value: string): boolean {
  if (!value.startsWith("/")) return false;
  try {
    return new URL(value, "https://socionai.invalid").origin === "https://socionai.invalid";
  } catch {
    return false;
  }
}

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
  const { brand } = useBrand();
  const footerConfig = (
    brand.navigation_schema?.footer as
      | {
          customer?: {
            brand_title?: string | null;
            description?: string;
            groups?: FooterConfigGroup[];
            social_links?: Array<{
              label: string;
              href: string;
              icon?: string;
              enabled?: boolean;
              order?: number;
            }>;
            newsletter_enabled?: boolean;
            newsletter?: {
              enabled?: boolean;
              title?: string;
              description?: string;
              consent_label?: string;
            };
            contact?: FooterContactDetails;
          };
        }
      | undefined
  )?.customer;

  const configuredSocialLinks: FooterSocialLink[] = (
    footerConfig?.social_links || []
  )
    .filter((link) => {
      if (
        link.enabled === false ||
        typeof link.label !== "string" ||
        typeof link.href !== "string"
      ) {
        return false;
      }
      try {
        const url = new URL(link.href);
        return url.protocol === "https:" || url.protocol === "http:";
      } catch {
        return false;
      }
    })
    .sort((a, b) => (a.order ?? 999) - (b.order ?? 999))
    .map((link) => ({
      label: link.label,
      href: link.href,
      icon: renderConfiguredSocialIcon(link.icon, link.label, link.href),
    }));

  return (
    <NavigationFooter
      fullWidth={fullWidth}
      brandTitle={
        footerConfig?.brand_title === undefined
          ? brandTitle
          : footerConfig.brand_title
      }
      description={footerConfig?.description ?? description}
      groups={
        Array.isArray(footerConfig?.groups)
          ? footerConfig.groups.flatMap((group) => {
              if (!group || typeof group.title !== "string" || !Array.isArray(group.links)) {
                return [];
              }
              return [{
                title: group.title,
                icon: configuredFooterLinkIcon(group.icon, group.title),
                links: group.links.flatMap((link) =>
                  typeof link.label === "string" &&
                  typeof link.href === "string" &&
                  isSafeInternalHref(link.href)
                    ? [{
                        label: link.label,
                        href: link.href,
                        icon:
                          configuredFooterLinkIcon(
                            typeof link.icon === "string" ? link.icon : undefined,
                            link.label,
                            link.href,
                          ),
                      }]
                    : [],
                ),
              }];
            })
          : groups
      }
      socialLinks={
        footerConfig?.social_links !== undefined
          ? configuredSocialLinks
          : SOCIAL_LINKS
      }
      contactDetails={footerConfig?.contact}
      newsletter={
        footerConfig?.newsletter_enabled === false ||
        footerConfig?.newsletter?.enabled === false
          ? undefined
          : {
              title:
                footerConfig?.newsletter?.title ?? NEWSLETTER_CONFIG.title,
              description:
                footerConfig?.newsletter?.description ??
                NEWSLETTER_CONFIG.description,
              consentLabel:
                footerConfig?.newsletter?.consent_label ??
                NEWSLETTER_CONFIG.consentLabel,
              portalScope: "customer" as const,
              onSubmit: async (email: string, portalScope) => {
                const apiBase = resolveApiBaseUrl();
                const response = await fetch(
                  `${apiBase}/api/v1/public/newsletter/subscribe`,
                  {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    credentials: "omit",
                    body: JSON.stringify({
                      email,
                      consent: true,
                      portal_scope: portalScope,
                    }),
                  },
                );
                if (!response.ok) throw new Error("Subscription failed");
                const payload = (await response.json()) as {
                  data?: { status?: "accepted" | "consent_required" };
                };
                return payload.data?.status
                  ? { status: payload.data.status }
                  : { status: "accepted" as const };
              },
            }
      }
    />
  );
}
