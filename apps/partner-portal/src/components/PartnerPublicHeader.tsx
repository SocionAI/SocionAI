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

const CUSTOMER_PORTAL_URL =
  process.env.NEXT_PUBLIC_CUSTOMER_PORTAL_URL ?? "http://localhost:3000";

export const PARTNER_PUBLIC_NAV_ITEMS: PublicNavItem[] = [
  {
    id: "network",
    label: "Partner Hub",
    items: [
      { href: "/#partner-features", label: "Partner Capabilities" },
      { href: "/#partner-mobile", label: "Partner Mobile Apps" },
      { href: "/about", label: "About Partner Network" },
    ],
  },
  {
    id: "resources",
    label: "Trust",
    items: [
      { href: "/security", label: "Security" },
      { href: "/privacy", label: "Privacy Policy" },
      { href: "/terms", label: "Partner Terms" },
    ],
  },
  { href: "/pricing", label: "Pricing" },
  { href: "/status", label: "Status" },
  { href: "/contact", label: "Contact" },
  { href: CUSTOMER_PORTAL_URL, label: "SocionAI Workspace" },
];

export interface PartnerPublicHeaderProps {
  banner?: React.ReactNode;
  activeHref?: string;
  onLogin?: () => void;
  onRegister?: () => void;
  loginHref?: string;
  registerHref?: string;
  isAuthenticated?: boolean;
  onLogout?: () => void;
  logoutLoading?: boolean;
}

/**
 * Shared public header for the Partner Landing Page, Auth Gate, Access Denied,
 * and Partner compliance routes. Preserves navigation icons, ARIA state, and
 * responsive mobile navigation.
 */
export function PartnerPublicHeader({
  banner,
  activeHref,
  onLogin,
  onRegister,
  loginHref = "/?mode=login",
  registerHref = "/?mode=register",
  isAuthenticated = false,
  onLogout,
  logoutLoading = false,
}: PartnerPublicHeaderProps): React.ReactElement {
  return (
    <PublicHeader
      eyebrow="SocionAI Partner Network"
      title="SocionAI for Partners"
      banner={banner ?? <EnvironmentBanner />}
      navItems={PARTNER_PUBLIC_NAV_ITEMS}
      activeHref={activeHref}
      navAriaLabel="Partner public navigation"
      secondaryAction={
        isAuthenticated && onLogout
          ? {
              label: logoutLoading ? "Signing out…" : "Logout",
              testId: "partner-public-header-logout-btn",
              onClick: onLogout,
              icon: LogoutIcon,
              loading: logoutLoading,
              loadingLabel: "Signing out",
            }
          : !isAuthenticated
            ? onRegister
              ? {
                  label: "Register",
                  testId: "partner-public-header-register-btn",
                  onClick: onRegister,
                  icon: RegisterIcon,
                }
              : {
                  label: "Register",
                  href: registerHref,
                  testId: "partner-public-header-register-btn",
                  icon: RegisterIcon,
                }
            : undefined
      }
      primaryAction={
        isAuthenticated
          ? {
              label: "Partner Portal",
              href: loginHref,
              testId: "partner-public-header-portal-btn",
              icon: LoginIcon,
            }
          : onLogin
            ? {
                label: "Login",
                testId: "partner-public-header-login-btn",
                onClick: onLogin,
                icon: LoginIcon,
              }
            : {
                label: "Login",
                href: loginHref,
                testId: "partner-public-header-login-btn",
                icon: LoginIcon,
              }
      }
      renderLink={(item) => {
        const isExternal = /^https?:\/\//i.test(item.href);
        const content = (
          <>
            {item.icon ? (
              <span
                className="mr-1.5 inline-flex h-4 w-4 items-center justify-center [&_svg]:h-full [&_svg]:w-full"
                aria-hidden="true"
              >
                {item.icon}
              </span>
            ) : null}
            {item.label}
          </>
        );
        if (isExternal) {
          return (
            <a
              href={item.href}
              className={item.className}
              onClick={item.onClick}
              role={item.role}
              rel="noopener noreferrer"
            >
              {content}
            </a>
          );
        }
        return (
          <Link
            href={item.href}
            className={item.className}
            onClick={item.onClick}
            role={item.role}
            aria-current={item["aria-current"]}
          >
            {content}
          </Link>
        );
      }}
    />
  );
}
