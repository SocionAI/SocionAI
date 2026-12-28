"use client";

import { EnvironmentBanner, PublicHeader, type PublicNavItem } from "@socion/ui";
import Link from "next/link";
import React from "react";

export const SITE_NAV_ITEMS: PublicNavItem[] = [
  {
    id: "platform",
    label: "Platform",
    items: [
      { href: "/features", label: "Capabilities & AI Studio" },
      { href: "/#integrations", label: "Channel Integrations" },
      { href: "/#architecture", label: "AI Metering & Approval Demo" },
    ],
  },
  {
    id: "solutions",
    label: "Solutions",
    items: [
      { href: "/solutions", label: "For Businesses & Teams" },
      { href: "/#mobile-apps", label: "Customer Mobile Apps" },
      { href: "/about", label: "About SocionAI" },
    ],
  },
  { href: "/pricing", label: "Pricing" },
  { href: "/blog", label: "Blog" },
  { href: "/security", label: "Security" },
  { href: "/contact", label: "Contact" },
];

export interface SiteHeaderProps {
  banner?: React.ReactNode;
  onLogin?: () => void;
  loginHref?: string;
  activeHref?: string;
}

/**
 * Single shared public site header used by the marketing landing page,
 * compliance pages (features, pricing, security, legal) and the blog so every
 * public screen renders the same navigation, actions and environment banner.
 */
export function SiteHeader({
  banner,
  onLogin,
  loginHref = "/",
  activeHref,
}: SiteHeaderProps): React.ReactElement {
  return (
    <PublicHeader
      eyebrow="Workspace"
      banner={banner ?? <EnvironmentBanner />}
      navItems={SITE_NAV_ITEMS}
      activeHref={activeHref}
      navAriaLabel="Public Navigation"
      primaryAction={
        onLogin
          ? { label: "Login", testId: "public-header-login-btn", onClick: onLogin }
          : { label: "Login", href: loginHref, testId: "public-header-login-btn" }
      }
      renderLink={(item) => (
        <Link
          href={item.href}
          className={item.className}
          onClick={item.onClick}
          role={item.role}
          aria-current={item["aria-current"]}
        >
          {item.label}
        </Link>
      )}
    />
  );
}