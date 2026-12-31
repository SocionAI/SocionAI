"use client";

import {
  EnvironmentBanner,
  KeyIcon,
  LoginIcon,
  LogoutIcon,
  PublicHeader,
  type PublicNavItem,
} from "@socion/ui";
import Link from "next/link";
import React from "react";

export const ADMIN_PUBLIC_NAV_ITEMS: PublicNavItem[] = [
  {
    id: "governance",
    label: "Governance",
    items: [
      { href: "/#security-posture", label: "Security & Access Controls" },
      { href: "/#operations-scope", label: "Platform Operations Scope" },
      { href: "/pricing", label: "Commercial Plans" },
    ],
  },
  {
    id: "trust",
    label: "Trust",
    items: [
      { href: "/security", label: "Security Architecture" },
      { href: "/privacy", label: "Privacy Policy" },
      { href: "/terms", label: "Platform Terms" },
    ],
  },
  { href: "/about", label: "About" },
  { href: "/status", label: "Status" },
  { href: "/contact", label: "Contact" },
];

export interface AdminPublicHeaderProps {
  banner?: React.ReactNode;
  activeHref?: string;
  onSignIn?: () => void;
  onBootstrap?: () => void;
  signInHref?: string;
  bootstrapHref?: string;
  isAuthenticated?: boolean;
  onLogout?: () => void;
  logoutLoading?: boolean;
}

/**
 * Shared public header for the Admin Landing Page, Auth Gate, and public
 * compliance routes. Preserves navigation icons, ARIA state, and responsive menu.
 */
export function AdminPublicHeader({
  banner,
  activeHref,
  onSignIn,
  onBootstrap,
  signInHref = "/?mode=login",
  bootstrapHref = "/?mode=bootstrap",
  isAuthenticated = false,
  onLogout,
  logoutLoading = false,
}: AdminPublicHeaderProps): React.ReactElement {
  return (
    <PublicHeader
      eyebrow="Platform Administration"
      title="Control Center"
      banner={banner ?? <EnvironmentBanner />}
      navItems={ADMIN_PUBLIC_NAV_ITEMS}
      activeHref={activeHref}
      navAriaLabel="Admin public navigation"
      secondaryAction={
        isAuthenticated && onLogout
          ? {
              label: logoutLoading ? "Signing out…" : "Logout",
              testId: "admin-public-header-logout-btn",
              onClick: onLogout,
              icon: LogoutIcon,
              loading: logoutLoading,
              loadingLabel: "Signing out",
            }
          : !isAuthenticated
            ? onBootstrap
              ? {
                  label: "Bootstrap",
                  testId: "admin-public-header-bootstrap-btn",
                  onClick: onBootstrap,
                  icon: KeyIcon,
                }
              : {
                  label: "Bootstrap",
                  href: bootstrapHref,
                  testId: "admin-public-header-bootstrap-btn",
                  icon: KeyIcon,
                }
            : undefined
      }
      primaryAction={
        isAuthenticated
          ? {
              label: "Control Center",
              href: signInHref,
              testId: "admin-public-header-console-btn",
              icon: LoginIcon,
            }
          : onSignIn
            ? {
                label: "Sign In",
                testId: "admin-public-header-login-btn",
                onClick: onSignIn,
                icon: LoginIcon,
              }
            : {
                label: "Sign In",
                href: signInHref,
                testId: "admin-public-header-login-btn",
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
