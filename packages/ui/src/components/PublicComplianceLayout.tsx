"use client";

import React from "react";
import {
  NavigationFooter,
  type FooterGroup,
  type FooterNavLink,
  type FooterSocialLink,
} from "./NavigationFooter";
import { PublicHeader } from "./PublicHeader";

const socialIcon = (path: string): React.ReactNode => (
  <svg aria-hidden="true" viewBox="0 0 24 24" className="h-4 w-4" fill="currentColor">
    <path d={path} />
  </svg>
);

/** Default brand social profiles; override via the component props per surface. */
export const DEFAULT_SOCIAL_LINKS: FooterSocialLink[] = [
  {
    label: "LinkedIn",
    href: process.env.NEXT_PUBLIC_LINKEDIN_URL || "https://www.linkedin.com/company/socionai",
    icon: socialIcon(
      "M4.98 3.5A2.5 2.5 0 1 1 0 3.5a2.5 2.5 0 0 1 4.98 0ZM.25 8.25h4.5V24h-4.5V8.25Zm7.5 0h4.31v2.15h.06c.6-1.14 2.07-2.34 4.26-2.34 4.56 0 5.4 3 5.4 6.9V24h-4.5v-7.6c0-1.81-.03-4.14-2.52-4.14-2.52 0-2.91 1.97-2.91 4.01V24h-4.5V8.25Z",
    ),
  },
  {
    label: "X",
    href: process.env.NEXT_PUBLIC_X_URL || "https://x.com/socionai",
    icon: socialIcon("M18.24 2H21.5l-7.13 8.15L22.75 22h-6.61l-5.18-6.77L4.99 22H1.72l7.64-8.73L1.25 2h6.77l4.68 6.19L18.24 2Zm-1.16 18h1.83L7.01 3.9H5.05L17.08 20Z"),
  },
  {
    label: "Facebook",
    href: process.env.NEXT_PUBLIC_FACEBOOK_URL || "https://www.facebook.com/socionai",
    icon: socialIcon("M22 12a10 10 0 1 0-11.56 9.88v-6.99H7.9V12h2.54V9.8c0-2.5 1.49-3.89 3.77-3.89 1.09 0 2.24.2 2.24.2v2.46h-1.26c-1.24 0-1.63.77-1.63 1.56V12h2.78l-.44 2.89h-2.34v6.99A10 10 0 0 0 22 12Z"),
  },
  {
    label: "Instagram",
    href: process.env.NEXT_PUBLIC_INSTAGRAM_URL || "https://www.instagram.com/socionai",
    icon: socialIcon("M12 2.16c3.2 0 3.58.01 4.85.07 1.17.05 1.8.25 2.23.41.56.22.96.48 1.38.9.42.42.68.82.9 1.38.16.42.36 1.06.41 2.23.06 1.27.07 1.65.07 4.85s-.01 3.58-.07 4.85c-.05 1.17-.25 1.8-.41 2.23-.22.56-.48.96-.9 1.38-.42.42-.82.68-1.38.9-.42.16-1.06.36-2.23.41-1.27.06-1.65.07-4.85.07s-3.58-.01-4.85-.07c-1.17-.05-1.8-.25-2.23-.41a3.7 3.7 0 0 1-1.38-.9 3.7 3.7 0 0 1-.9-1.38c-.16-.42-.36-1.06-.41-2.23C2.17 15.58 2.16 15.2 2.16 12s.01-3.58.07-4.85c.05-1.17.25-1.8.41-2.23.22-.56.48-.96.9-1.38.42-.42.82-.68 1.38-.9.42-.16 1.06-.36 2.23-.41C8.42 2.17 8.8 2.16 12 2.16Zm0 5.68a4.16 4.16 0 1 0 0 8.32 4.16 4.16 0 0 0 0-8.32Zm0 6.86a2.7 2.7 0 1 1 0-5.4 2.7 2.7 0 0 1 0 5.4Zm5.3-7.02a.97.97 0 1 1-1.94 0 .97.97 0 0 1 1.94 0Z"),
  },
  {
    label: "YouTube",
    href: process.env.NEXT_PUBLIC_YOUTUBE_URL || "https://www.youtube.com/@socionai",
    icon: socialIcon("M23.5 6.5a3 3 0 0 0-2.11-2.12C19.5 3.87 12 3.87 12 3.87s-7.5 0-9.39.51A3 3 0 0 0 .5 6.5C0 8.39 0 12 0 12s0 3.61.5 5.5a3 3 0 0 0 2.11 2.12c1.89.51 9.39.51 9.39.51s7.5 0 9.39-.51a3 3 0 0 0 2.11-2.12C24 15.61 24 12 24 12s0-3.61-.5-5.5ZM9.6 15.6V8.4l6.24 3.6-6.24 3.6Z"),
  },
];

async function defaultSubscribe(email: string): Promise<void> {
  const apiBase = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
  const response = await fetch(`${apiBase}/api/v1/public/newsletter/subscribe`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "omit",
    body: JSON.stringify({ email, consent: true }),
  });
  if (!response.ok) throw new Error("Subscription failed");
}

export const DEFAULT_NEWSLETTER = {
  title: "Subscribe to our newsletter",
  description: "Get product updates, marketing tips, and platform news in your inbox.",
  consentLabel: "I agree to receive marketing emails and can unsubscribe at any time.",
  onSubmit: defaultSubscribe,
};

export type ComplianceNavLink = FooterNavLink;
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
  renderLink?: (
    item: ComplianceNavLink & { className?: string },
  ) => React.ReactNode;
  children: React.ReactNode;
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
      { href: "/#mobile-apps", label: "Mobile Apps" },
    ],
  },
  {
    title: "Company & Trust",
    links: [
      { href: "/about", label: "About" },
      { href: "/blog", label: "Blog" },
      { href: "/contact", label: "Contact" },
      { href: "/security", label: "Security Trust Center" },
      { href: "/partners", label: "Partner with us" },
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
  renderLink,
  children,
}: PublicComplianceLayoutProps): React.ReactElement {
  const resolvedFooterGroups: ComplianceFooterGroup[] = footerGroups ??
    (footerLinks ? [{ title: "Links & Legal", links: footerLinks }] : DEFAULT_FOOTER_GROUPS);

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
            renderLink({ href: item.href, label: item.label, className: item.className })
          ) : (
            <a
              key={item.href}
              href={item.href}
              onClick={item.onClick}
              className={item.className}
            >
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
        <article className="mt-8 space-y-6 text-sm leading-relaxed">{children}</article>
      </main>

      <NavigationFooter
        className="mt-16"
        brandTitle={brandTitle}
        description={footerDescription}
        groups={resolvedFooterGroups}
        socialLinks={DEFAULT_SOCIAL_LINKS}
        newsletter={DEFAULT_NEWSLETTER}
        fullWidth={fullWidthFooter}
        renderLink={renderLink}
      />
    </div>
  );
}
