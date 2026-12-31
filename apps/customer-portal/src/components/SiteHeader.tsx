"use client";

import {
  EnvironmentBanner,
  LoginIcon,
  LogoutIcon,
  PublicHeader,
  RegisterIcon,
  type PublicNavItem,
} from "@socion/ui";
import Link from "next/link";
import React from "react";

export const SITE_NAV_ITEMS: PublicNavItem[] = [
  {
    id: "platform",
    label: "Platform",
    items: [
      { href: "/features", label: "Capabilities & AI Studio" },
      { href: "/integrations-overview", label: "Channel Integrations" },
      { href: "/ai-architecture", label: "AI Metering & Approval Demo" },
    ],
  },
  {
    id: "solutions",
    label: "Solutions",
    items: [
      { href: "/solutions", label: "For Businesses & Teams" },
      { href: "/mobile-apps", label: "Customer Mobile Apps" },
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
  onRegister?: () => void;
  loginHref?: string;
  registerHref?: string;
  onLogout?: () => void;
  logoutLoading?: boolean;
  isAuthenticated?: boolean;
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
  onRegister,
  loginHref = "/?mode=login",
  registerHref = "/?mode=register",
  onLogout,
  logoutLoading = false,
  isAuthenticated = false,
  activeHref,
}: SiteHeaderProps): React.ReactElement {
  return (
    <PublicHeader
      eyebrow="Workspace"
      banner={banner ?? <EnvironmentBanner />}
      navItems={SITE_NAV_ITEMS}
      activeHref={activeHref}
      navAriaLabel="Public Navigation"
      secondaryAction={
        isAuthenticated && onLogout
          ? {
              label: logoutLoading ? "Signing out…" : "Logout",
              testId: "public-header-logout-btn",
              onClick: onLogout,
              icon: LogoutIcon,
              loading: logoutLoading,
              loadingLabel: "Signing out",
            }
          : !isAuthenticated
            ? onRegister
              ? {
                  label: "Register",
                  testId: "public-header-register-btn",
                  onClick: onRegister,
                  icon: RegisterIcon,
                }
              : {
                  label: "Register",
                  href: registerHref,
                  testId: "public-header-register-btn",
                  icon: RegisterIcon,
                }
            : undefined
      }
      primaryAction={
        isAuthenticated
          ? {
              label: "Workspace",
              href: loginHref,
              testId: "public-header-workspace-btn",
              icon: LoginIcon,
            }
          : onLogin
            ? {
                label: "Login",
                testId: "public-header-login-btn",
                onClick: onLogin,
                icon: LoginIcon,
              }
            : {
                label: "Login",
                href: loginHref,
                testId: "public-header-login-btn",
                icon: LoginIcon,
              }
      }
      renderLink={(item) => (
        <Link
          href={item.href}
          className={item.className}
          onClick={item.onClick}
          role={item.role}
          aria-current={item["aria-current"]}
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
        </Link>
      )}
    />
  );
}
