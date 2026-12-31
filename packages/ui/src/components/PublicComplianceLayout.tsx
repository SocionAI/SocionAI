"use client";

import React from "react";
import { resolveApiBaseUrl } from "../api-client";
import {
  NavigationFooter,
  configuredFooterLinkIcon,
  type FooterContactDetails,
  type FooterGroup,
  type FooterNavLink,
  type NewsletterPortalScope,
  type FooterSocialLink,
} from "./NavigationFooter";
import { PublicHeader } from "./PublicHeader";
import { SocialPlatformIcon } from "./PublicNavigationIcon";
import { useBrand } from "./BrandContext";

/** Default brand social profiles; override via the component props per surface. */
export const DEFAULT_SOCIAL_LINKS: FooterSocialLink[] = [
  {
    label: "LinkedIn",
    href:
      process.env.NEXT_PUBLIC_LINKEDIN_URL ||
      "https://www.linkedin.com/company/socionai",
    icon: <SocialPlatformIcon iconKey="linkedin" label="LinkedIn" />,
  },
  {
    label: "X",
    href: process.env.NEXT_PUBLIC_X_URL || "https://x.com/socionai",
    icon: <SocialPlatformIcon iconKey="x" label="X" />,
  },
  {
    label: "Facebook",
    href:
      process.env.NEXT_PUBLIC_FACEBOOK_URL ||
      "https://www.facebook.com/socionai",
    icon: <SocialPlatformIcon iconKey="facebook" label="Facebook" />,
  },
  {
    label: "Instagram",
    href:
      process.env.NEXT_PUBLIC_INSTAGRAM_URL ||
      "https://www.instagram.com/socionai",
    icon: <SocialPlatformIcon iconKey="instagram" label="Instagram" />,
  },
  {
    label: "YouTube",
    href:
      process.env.NEXT_PUBLIC_YOUTUBE_URL ||
      "https://www.youtube.com/@socionai",
    icon: <SocialPlatformIcon iconKey="youtube" label="YouTube" />,
  },
];

export async function subscribeToPortalNewsletter(
  email: string,
  portalScope: NewsletterPortalScope,
): Promise<{ status: "accepted" | "consent_required"; message?: string | null }> {
  const apiBase = resolveApiBaseUrl();
  const response = await fetch(
    `${apiBase}/api/v1/public/newsletter/subscribe`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "omit",
      body: JSON.stringify({ email, consent: true, portal_scope: portalScope }),
    },
  );
  const body = (await response.json().catch(() => null)) as {
    data?: { status?: string; message?: string | null };
    error?: { message?: string };
    detail?: string;
  } | null;
  if (!response.ok) {
    throw new Error(
      body?.error?.message || body?.detail || "Subscription failed. Please try again.",
    );
  }
  const status =
    body?.data?.status === "consent_required" ? "consent_required" : "accepted";
  return { status, message: body?.data?.message ?? null };
}

export const DEFAULT_NEWSLETTER = {
  title: "Subscribe to our newsletter",
  description:
    "Get product updates, marketing tips, and platform news in your inbox.",
  consentLabel:
    "I agree to receive marketing emails and can unsubscribe at any time.",
  portalScope: "customer" as const,
  onSubmit: subscribeToPortalNewsletter,
};

export type ComplianceNavLink = FooterNavLink & {
  onClick?: () => void;
  role?: string;
  "aria-current"?: "page";
};
export type ComplianceFooterGroup = FooterGroup;

export interface PublicComplianceLayoutProps {
  title: string;
  eyebrow: string;
  lastUpdated?: string;
  brandTitle?: string;
  brandNode?: React.ReactNode;
  signInLabel?: string;
  signInHref?: string;
  header?: React.ReactNode;
  footerDescription?: string;
  headerLinks?: ComplianceNavLink[];
  footerLinks?: ComplianceNavLink[];
  footerGroups?: ComplianceFooterGroup[];
  fullWidthFooter?: boolean;
  newsletterScope?: NewsletterPortalScope;
  renderLink?: (
    item: ComplianceNavLink & { className?: string },
  ) => React.ReactNode;
  children: React.ReactNode;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

const LEGACY_HASH_ROUTE_MAP: Record<string, string> = {
  "/#mobile-apps": "/mobile-apps",
  "/#integrations": "/integrations-overview",
  "/#architecture": "/ai-architecture",
  "/#partner-features": "/capabilities",
  "/#partner-mobile": "/mobile-apps",
  "/#security-posture": "/security-controls",
  "/#operations-scope": "/operations-scope",
};

function normalizeSafeInternalHref(value: string): string {
  return LEGACY_HASH_ROUTE_MAP[value.trim()] ?? value.trim();
}

function isSafeInternalHref(value: string): boolean {
  if (!value.startsWith("/")) return false;
  try {
    return new URL(value, "https://socionai.invalid").origin === "https://socionai.invalid";
  } catch {
    return false;
  }
}

function socialIconFor(
  iconKey: string | undefined,
  label: string,
  href: string,
): React.ReactNode {
  return <SocialPlatformIcon iconKey={iconKey} label={label} href={href} />;
}

export interface ResolvedPortalFooterConfig {
  groups: FooterGroup[];
  socialLinks: FooterSocialLink[];
  legalLinks: FooterNavLink[];
  contactDetails?: FooterContactDetails;
  newsletterEnabled: boolean;
  newsletterTitle: string;
  newsletterDescription: string;
  newsletterConsentLabel: string;
  brandTitle?: string | null;
  description?: string;
}

export function resolvePortalFooterConfig(
  navigationSchema: Record<string, unknown> | undefined,
  portalScope: NewsletterPortalScope,
  defaultGroups: FooterGroup[],
): ResolvedPortalFooterConfig {
  const footerRoot = isRecord(navigationSchema?.footer)
    ? navigationSchema.footer
    : undefined;
  const scopeFooter =
    footerRoot && isRecord(footerRoot[portalScope])
      ? footerRoot[portalScope]
      : undefined;

  const groups: FooterGroup[] = Array.isArray(scopeFooter?.groups)
    ? scopeFooter.groups.flatMap((rawGroup): FooterGroup[] => {
        if (
          !isRecord(rawGroup) ||
          typeof rawGroup.title !== "string" ||
          !Array.isArray(rawGroup.links)
        ) {
          return [];
        }
        return [
          {
            title: rawGroup.title,
            icon:
              typeof rawGroup.icon === "string"
                ? configuredFooterLinkIcon(rawGroup.icon, rawGroup.title)
                : undefined,
            links: rawGroup.links.flatMap((rawLink): FooterNavLink[] =>
              isRecord(rawLink) &&
              typeof rawLink.label === "string" &&
              typeof rawLink.href === "string" &&
              isSafeInternalHref(rawLink.href)
                ? [
                    {
                      label: rawLink.label,
                      href: normalizeSafeInternalHref(rawLink.href),
                      icon: configuredFooterLinkIcon(
                        typeof rawLink.icon === "string"
                          ? rawLink.icon
                          : undefined,
                        rawLink.label,
                        rawLink.href,
                      ),
                    },
                  ]
                : [],
            ),
          },
        ];
      })
    : defaultGroups;

  const socialLinks: FooterSocialLink[] = Array.isArray(
    scopeFooter?.social_links,
  )
    ? scopeFooter.social_links
        .flatMap((rawLink): Array<FooterSocialLink & { order: number }> => {
          if (
            !isRecord(rawLink) ||
            rawLink.enabled === false ||
            typeof rawLink.label !== "string" ||
            typeof rawLink.href !== "string"
          ) {
            return [];
          }
          try {
            const url = new URL(rawLink.href);
            if (url.protocol !== "https:" && url.protocol !== "http:") {
              return [];
            }
            return [
              {
                label: rawLink.label,
                href: url.href,
                icon: socialIconFor(
                  typeof rawLink.icon === "string" ? rawLink.icon : undefined,
                  rawLink.label,
                  rawLink.href,
                ),
                order:
                  typeof rawLink.order === "number" &&
                  Number.isFinite(rawLink.order)
                    ? rawLink.order
                    : 999,
              },
            ];
          } catch {
            return [];
          }
        })
        .sort((a, b) => a.order - b.order)
        .map(({ order: _order, ...link }) => link)
    : DEFAULT_SOCIAL_LINKS;

  const legalLinks: FooterNavLink[] = Array.isArray(scopeFooter?.legal_links)
    ? scopeFooter.legal_links.flatMap((rawLink): FooterNavLink[] =>
        isRecord(rawLink) &&
        typeof rawLink.label === "string" &&
        typeof rawLink.href === "string" &&
        isSafeInternalHref(rawLink.href)
          ? [
              {
                label: rawLink.label,
                href: rawLink.href,
                icon: configuredFooterLinkIcon(
                  typeof rawLink.icon === "string" ? rawLink.icon : "shield",
                  rawLink.label,
                  rawLink.href,
                ),
              },
            ]
          : [],
      )
    : [];

  const newsletterConfig = isRecord(scopeFooter?.newsletter)
    ? scopeFooter.newsletter
    : undefined;
  const newsletterEnabled =
    scopeFooter?.newsletter_enabled !== false &&
    newsletterConfig?.enabled !== false;
  const contactConfig = isRecord(scopeFooter?.contact)
    ? scopeFooter.contact
    : undefined;
  const contactDetails: FooterContactDetails | undefined = contactConfig
    ? {
        email:
          typeof contactConfig.email === "string" &&
          /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(contactConfig.email)
            ? contactConfig.email
            : undefined,
        phone:
          typeof contactConfig.phone === "string" &&
          /[0-9]/.test(contactConfig.phone)
            ? contactConfig.phone
            : undefined,
        address:
          typeof contactConfig.address === "string"
            ? contactConfig.address
            : undefined,
      }
    : undefined;

  return {
    groups,
    socialLinks,
    legalLinks,
    contactDetails,
    newsletterEnabled,
    newsletterTitle:
      typeof newsletterConfig?.title === "string"
        ? newsletterConfig.title
        : DEFAULT_NEWSLETTER.title,
    newsletterDescription:
      typeof newsletterConfig?.description === "string"
        ? newsletterConfig.description
        : DEFAULT_NEWSLETTER.description,
    newsletterConsentLabel:
      typeof newsletterConfig?.consent_label === "string"
        ? newsletterConfig.consent_label
        : DEFAULT_NEWSLETTER.consentLabel,
    brandTitle:
      scopeFooter?.brand_title === null ||
      typeof scopeFooter?.brand_title === "string"
        ? (scopeFooter.brand_title as string | null)
        : undefined,
    description:
      typeof scopeFooter?.description === "string"
        ? scopeFooter.description
        : undefined,
  };
}

const DEFAULT_HEADER_LINKS: ComplianceNavLink[] = [
  { href: "/pricing", label: "Pricing" },
  { href: "/security", label: "Security" },
  { href: "/privacy", label: "Privacy" },
  { href: "/terms", label: "Terms" },
  { href: "/status", label: "Status" },
  { href: "/contact", label: "Contact" },
];

const DEFAULT_FOOTER_GROUPS: ComplianceFooterGroup[] = [
  {
    title: "Product",
    links: [
      { href: "/features", label: "Features" },
      { href: "/solutions", label: "Solutions" },
      { href: "/pricing", label: "Pricing" },
      { href: "/mobile-apps", label: "Mobile Apps" },
    ],
  },
  {
    title: "Company & Trust",
    links: [
      { href: "/about", label: "About" },
      { href: "/blog", label: "Blog" },
      { href: "/contact", label: "Contact" },
      { href: "/security", label: "Security Trust Center" },
      {
        href: process.env.NEXT_PUBLIC_PARTNER_PORTAL_URL ?? "http://localhost:3001",
        label: "Partner with us",
      },
    ],
  },
  {
    title: "Legal",
    links: [
      { href: "/privacy", label: "Privacy Policy" },
      { href: "/terms", label: "Terms & Conditions" },
      { href: "/refund-policy", label: "Refund Policy" },
      { href: "/data-deletion", label: "Data Deletion" },
      { href: "/acceptable-use", label: "Acceptable Use" },
      { href: "/cookies", label: "Cookie Policy" },
    ],
  },
];

export function PublicComplianceLayout({
  title,
  eyebrow,
  lastUpdated = "December 26, 2026",
  brandTitle = "SocionAI",
  brandNode,
  signInLabel = "Portal Sign In",
  signInHref = "/",
  header,
  footerDescription = "SocionAI — Enterprise Business Growth & Marketing Automation Platform",
  headerLinks = DEFAULT_HEADER_LINKS,
  footerLinks,
  footerGroups,
  fullWidthFooter = false,
  newsletterScope = "customer",
  renderLink,
  children,
}: PublicComplianceLayoutProps): React.ReactElement {
  const { brand } = useBrand();
  const resolvedFooterGroups: ComplianceFooterGroup[] =
    footerGroups ??
    (footerLinks
      ? [{ title: "Links & Legal", links: footerLinks }]
      : DEFAULT_FOOTER_GROUPS);
  const resolved = resolvePortalFooterConfig(
    brand.navigation_schema,
    newsletterScope,
    resolvedFooterGroups,
  );

  const resolvedBrandNode =
    brandNode ??
    (renderLink ? (
      renderLink({
        href: "/",
        label: brandTitle,
        className:
          "text-base font-bold tracking-tight text-[#0F766E] dark:text-[#2DD4BF]",
      })
    ) : (
      <a
        href="/"
        className="text-base font-bold tracking-tight text-[#0F766E] dark:text-[#2DD4BF]"
      >
        {brandTitle}
      </a>
    ));

  return (
    <div className="min-h-screen bg-[#F8FAFC] text-[#0F172A] dark:bg-[#090D16] dark:text-[#F8FAFC]">
      {header ?? (
        <PublicHeader
          brandNode={resolvedBrandNode}
          navItems={headerLinks}
          navAriaLabel="Public compliance navigation"
          primaryAction={{ label: signInLabel, href: signInHref }}
          renderLink={(item) =>
            renderLink ? (
              renderLink({
                href: item.href,
                label: item.label,
                className: item.className,
                onClick: item.onClick,
                role: item.role,
                icon: item.icon,
                "aria-current": item["aria-current"],
              })
            ) : (
              <a
                key={item.href}
                role={item.role}
                href={item.href}
                onClick={item.onClick}
                aria-current={item["aria-current"]}
                className={item.className}
              >
                {item.icon ? (
                  <span
                    className="mr-1.5 inline-flex h-4 w-4 items-center justify-center [&_svg]:h-full [&_svg]:w-full"
                    aria-hidden="true"
                  >
                    {item.icon}
                  </span>
                ) : null}
                {item.label}
              </a>
            )
          }
        />
      )}

      <main className="w-full px-4 py-10 sm:px-6 lg:px-10">
        <p className="text-xs font-bold tracking-wider text-[#0F766E] uppercase dark:text-[#2DD4BF]">
          {eyebrow}
        </p>
        <h1 className="mt-1 text-3xl font-bold tracking-tight">{title}</h1>
        <p className="mt-2 text-xs text-[#475569] dark:text-[#94A3B8]">
          Effective / Last Updated: {lastUpdated}
        </p>
        <article className="mt-8 space-y-6 text-sm leading-relaxed">
          {children}
        </article>
      </main>

      <NavigationFooter
        className="mt-16"
        brandTitle={
          resolved.brandTitle === undefined ? brandTitle : resolved.brandTitle
        }
        description={resolved.description ?? footerDescription}
        groups={resolved.groups}
        socialLinks={resolved.socialLinks}
        legalLinks={resolved.legalLinks}
        contactDetails={resolved.contactDetails}
        newsletter={
          resolved.newsletterEnabled
            ? {
                ...DEFAULT_NEWSLETTER,
                title: resolved.newsletterTitle,
                description: resolved.newsletterDescription,
                consentLabel: resolved.newsletterConsentLabel,
                portalScope: newsletterScope,
                onSubmit: (email) =>
                  subscribeToPortalNewsletter(email, newsletterScope),
              }
            : undefined
        }
        fullWidth={fullWidthFooter}
        renderLink={renderLink}
      />
    </div>
  );
}
