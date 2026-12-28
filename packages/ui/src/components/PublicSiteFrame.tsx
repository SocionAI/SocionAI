"use client";

import React from "react";
import { BrandLogo } from "./BrandLogo";
import {
  NavigationFooter,
  type FooterGroup,
  type FooterNewsletterProps,
  type FooterSocialLink,
} from "./NavigationFooter";
import { PublicHeader, type PublicNavItem } from "./PublicHeader";

export interface PublicLinkRenderer {
  (item: { href: string; label: string; className?: string }): React.ReactNode;
}

/** Canonical navigation for every public Customer surface. */
export const SITE_NAV_ITEMS: PublicNavItem[] = [
  { href: "/features", label: "Features" },
  { href: "/solutions", label: "Solutions" },
  { href: "/pricing", label: "Pricing" },
  { href: "/blog", label: "Blog" },
  { href: "/security", label: "Security" },
  { href: "/contact", label: "Contact" },
];

/** Canonical footer link groups shared by every public Customer surface. */
export const SITE_FOOTER_GROUPS: FooterGroup[] = [
  {
    title: "Product",
    links: [
      { href: "/features", label: "Features" },
      { href: "/solutions", label: "Solutions" },
      { href: "/pricing", label: "Pricing" },
      { href: "/blog", label: "Blog" },
    ],
  },
  {
    title: "Company & Trust",
    links: [
      { href: "/about", label: "About" },
      { href: "/security", label: "Security Trust Center" },
      { href: "/contact", label: "Contact" },
      { href: "/status", label: "System Status" },
    ],
  },
  {
    title: "Legal",
    links: [
      { href: "/privacy", label: "Privacy Policy" },
      { href: "/terms", label: "Terms of Service" },
      { href: "/refund-policy", label: "Refund Policy" },
      { href: "/data-deletion", label: "Data Deletion" },
      { href: "/acceptable-use", label: "Acceptable Use" },
      { href: "/cookies", label: "Cookie Policy" },
    ],
  },
];

const socialIcon = (path: string): React.ReactNode => (
  <svg aria-hidden="true" viewBox="0 0 24 24" className="h-4 w-4" fill="currentColor">
    <path d={path} />
  </svg>
);

/** Canonical social profiles shared by every public Customer surface. */
export const SITE_SOCIAL_LINKS: FooterSocialLink[] = [
  {
    label: "LinkedIn",
    href: "https://www.linkedin.com/company/socionai",
    icon: socialIcon(
      "M4.98 3.5A2.5 2.5 0 1 1 0 3.5a2.5 2.5 0 0 1 4.98 0ZM.25 8.25h4.5V24h-4.5V8.25Zm7.5 0h4.31v2.15h.06c.6-1.14 2.07-2.34 4.26-2.34 4.56 0 5.4 3 5.4 6.9V24h-4.5v-7.6c0-1.81-.03-4.14-2.52-4.14-2.52 0-2.91 1.97-2.91 4.01V24h-4.5V8.25Z",
    ),
  },
  {
    label: "X",
    href: "https://x.com/socionai",
    icon: socialIcon("M18.24 2H21.5l-7.13 8.15L22.75 22h-6.61l-5.18-6.77L4.99 22H1.72l7.64-8.73L1.25 2h6.77l4.68 6.19L18.24 2Zm-1.16 18h1.83L7.01 3.9H5.05L17.08 20Z"),
  },
  {
    label: "Facebook",
    href: "https://www.facebook.com/socionai",
    icon: socialIcon("M22 12a10 10 0 1 0-11.56 9.88v-6.99H7.9V12h2.54V9.8c0-2.5 1.49-3.89 3.77-3.89 1.09 0 2.24.2 2.24.2v2.46h-1.26c-1.24 0-1.63.77-1.63 1.56V12h2.78l-.44 2.89h-2.34v6.99A10 10 0 0 0 22 12Z"),
  },
  {
    label: "Instagram",
    href: "https://www.instagram.com/socionai",
    icon: socialIcon("M12 2.16c3.2 0 3.58.01 4.85.07 1.17.05 1.8.25 2.23.41.56.22.96.48 1.38.9.42.42.68.82.9 1.38.16.42.36 1.06.41 2.23.06 1.27.07 1.65.07 4.85s-.01 3.58-.07 4.85c-.05 1.17-.25 1.8-.41 2.23-.22.56-.48.96-.9 1.38-.42.42-.82.68-1.38.9-.42.16-1.06.36-2.23.41-1.27.06-1.65.07-4.85.07s-3.58-.01-4.85-.07c-1.17-.05-1.8-.25-2.23-.41a3.7 3.7 0 0 1-1.38-.9 3.7 3.7 0 0 1-.9-1.38c-.16-.42-.36-1.06-.41-2.23C2.17 15.58 2.16 15.2 2.16 12s.01-3.58.07-4.85c.05-1.17.25-1.8.41-2.23.22-.56.48-.96.9-1.38.42-.42.82-.68 1.38-.9.42-.16 1.06-.36 2.23-.41C8.42 2.17 8.8 2.16 12 2.16Zm0 5.68a4.16 4.16 0 1 0 0 8.32 4.16 4.16 0 0 0 0-8.32Zm0 6.86a2.7 2.7 0 1 1 0-5.4 2.7 2.7 0 0 1 0 5.4Zm5.3-7.02a.97.97 0 1 1-1.94 0 .97.97 0 0 1 1.94 0Z"),
  },
  {
    label: "YouTube",
    href: "https://www.youtube.com/@socionai",
    icon: socialIcon("M23.5 6.5a3 3 0 0 0-2.11-2.12C19.5 3.87 12 3.87 12 3.87s-7.5 0-9.39.51A3 3 0 0 0 .5 6.5C0 8.39 0 12 0 12s0 3.61.5 5.5a3 3 0 0 0 2.11 2.12c1.89.51 9.39.51 9.39.51s7.5 0 9.39-.51a3 3 0 0 0 2.11-2.12C24 15.61 24 12 24 12s0-3.61-.5-5.5ZM9.6 15.6V8.4l6.24 3.6-6.24 3.6Z"),
  },
];

export interface PublicSiteFrameProps {
  children: React.ReactNode;
  eyebrow?: string;
  activeHref?: string;
  signInLabel?: string;
  signInHref?: string;
  onSignIn?: () => void;
  renderLink?: PublicLinkRenderer;
  brandTitle?: string;
  description?: string;
  newsletter?: FooterNewsletterProps;
  headerBanner?: React.ReactNode;
  fullWidthFooter?: boolean;
}

/**
 * Single reusable public shell: one header, one footer, one set of links,
 * social profiles and newsletter signup across every public Customer page.
 */
export function PublicSiteFrame({
  children,
  eyebrow = "Workspace",
  activeHref,
  signInLabel = "Sign In",
  signInHref = "/?auth=required",
  onSignIn,
  renderLink,
  brandTitle = "SocionAI Workspace",
  description = "Grow your business with AI: plan and publish social content, manage Google and Facebook business profiles, nurture leads in the built-in CRM, and track results with clear analytics.",
  newsletter,
  headerBanner,
  fullWidthFooter = true,
}: PublicSiteFrameProps): React.ReactElement {
  const brandNode = (
    <a
      href="/"
      aria-label="Workspace home"
      className="inline-flex items-center rounded-sm focus-visible:outline-2 focus-visible:outline-[#0F766E]"
    >
      <BrandLogo />
    </a>
  );

  return (
    <div className="flex min-h-screen flex-col bg-[#F8FAFC] text-[#0F172A] dark:bg-[#090D16] dark:text-[#F8FAFC]">
      <PublicHeader
        eyebrow={eyebrow}
        brandNode={brandNode}
        navItems={SITE_NAV_ITEMS}
        activeHref={activeHref}
        navAriaLabel="Public navigation"
        banner={headerBanner}
        primaryAction={
          onSignIn
            ? { label: signInLabel, onClick: onSignIn, testId: "public-header-signin-btn" }
            : { label: signInLabel, href: signInHref }
        }
        renderLink={renderLink ? (item) => renderLink({ href: item.href, label: item.label, className: item.className }) : undefined}
      />
      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-10 sm:px-6 sm:py-14">
        {children}
      </main>
      <NavigationFooter
        fullWidth={fullWidthFooter}
        brandTitle={brandTitle}
        description={description}
        groups={SITE_FOOTER_GROUPS}
        socialLinks={SITE_SOCIAL_LINKS}
        newsletter={newsletter}
        renderLink={renderLink}
      />
    </div>
  );
}