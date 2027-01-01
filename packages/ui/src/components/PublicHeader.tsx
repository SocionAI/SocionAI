"use client";

import React, { useEffect, useRef, useState } from "react";
import { BrandLogo } from "./BrandLogo";
import { LoadingSpinner } from "./LoadingStates";
import { PublicNavigationIcon } from "./PublicNavigationIcon";
import { ThemeToggle } from "./ThemeToggle";

export const LoginIcon = (
  <svg
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="2"
    strokeLinecap="round"
    strokeLinejoin="round"
  >
    <path d="M15 3h4a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-4" />
    <polyline points="10 17 15 12 10 7" />
    <line x1="15" x2="3" y1="12" y2="12" />
  </svg>
);

export const LogoutIcon = (
  <svg
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="2"
    strokeLinecap="round"
    strokeLinejoin="round"
  >
    <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
    <polyline points="16 17 21 12 16 7" />
    <line x1="21" x2="9" y1="12" y2="12" />
  </svg>
);

export const RegisterIcon = (
  <svg
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="2"
    strokeLinecap="round"
    strokeLinejoin="round"
  >
    <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" />
    <circle cx="9" cy="7" r="4" />
    <line x1="19" x2="19" y1="8" y2="14" />
    <line x1="22" x2="16" y1="11" y2="11" />
  </svg>
);

export const KeyIcon = (
  <svg
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="2"
    strokeLinecap="round"
    strokeLinejoin="round"
  >
    <circle cx="7.5" cy="15.5" r="5.5" />
    <path d="m21 2-9.6 9.6" />
    <path d="m15.5 7.5 3 3L22 7l-3-3" />
  </svg>
);

export interface PublicNavLinkItem {
  href: string;
  label: string;
  icon?: React.ReactNode;
}

export interface PublicNavDropdownItem {
  id: string;
  label: string;
  icon?: React.ReactNode;
  items: PublicNavLinkItem[];
}

export type PublicNavItem = PublicNavLinkItem | PublicNavDropdownItem;

export interface PublicHeaderAction {
  label: string;
  href?: string;
  onClick?: () => void;
  testId?: string;
  icon?: React.ReactNode;
  loading?: boolean;
  loadingLabel?: string;
}

export interface PublicHeaderProps {
  eyebrow?: string;
  title?: string;
  brandNode?: React.ReactNode;
  navItems?: PublicNavItem[];
  activeHref?: string;
  primaryAction?: PublicHeaderAction;
  secondaryAction?: PublicHeaderAction;
  renderLink?: (item: {
    href: string;
    label: string;
    className?: string;
    onClick?: () => void;
    role?: string;
    icon?: React.ReactNode;
    "aria-current"?: "page";
  }) => React.ReactNode;
  trailing?: React.ReactNode;
  banner?: React.ReactNode;
  logoSize?: "standard" | "hero";
  navAriaLabel?: string;
}

function isDropdownItem(item: PublicNavItem): item is PublicNavDropdownItem {
  return "items" in item;
}

/**
 * Unified public header for Landing, Compliance, Status, OAuth, and Auth Gate pages.
 * Pins ThemeToggle in a consistent right-hand utility slot across all public routes.
 */
export function PublicHeader({
  eyebrow,
  title,
  brandNode,
  navItems,
  activeHref,
  primaryAction,
  secondaryAction,
  renderLink,
  trailing,
  banner,
  logoSize = "standard",
  navAriaLabel = "Public navigation",
}: PublicHeaderProps): React.ReactElement {
  const [openDropdown, setOpenDropdown] = useState<string | null>(null);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const headerRef = useRef<HTMLElement | null>(null);
  const mobileToggleRef = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent): void => {
      if (e.key === "Escape") {
        setOpenDropdown(null);
        setMobileMenuOpen((wasOpen) => {
          if (wasOpen) {
            requestAnimationFrame(() => mobileToggleRef.current?.focus());
          }
          return false;
        });
      }
    };
    const onPointerDown = (e: MouseEvent): void => {
      if (headerRef.current && !headerRef.current.contains(e.target as Node)) {
        setOpenDropdown(null);
        setMobileMenuOpen(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    document.addEventListener("mousedown", onPointerDown);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      document.removeEventListener("mousedown", onPointerDown);
    };
  }, []);

  const renderNavLink = (
    item: PublicNavLinkItem,
    className: string,
    extra?: { role?: string; onClick?: () => void; icon?: React.ReactNode },
  ): React.ReactNode => {
    const isActive = Boolean(activeHref && item.href === activeHref);
    const mergedClass = `${className} ${isActive ? "text-[#0F766E] font-bold dark:text-[#2DD4BF]" : ""}`;
    const icon =
      extra?.icon ??
      item.icon ??
      <PublicNavigationIcon label={item.label} href={item.href} />;
    if (renderLink) {
      return renderLink({
        href: item.href,
        label: item.label,
        className: mergedClass,
        onClick: extra?.onClick,
        role: extra?.role,
        icon,
        "aria-current": isActive ? "page" : undefined,
      });
    }
    return (
      <a
        key={item.href}
        href={item.href}
        role={extra?.role}
        aria-current={isActive ? "page" : undefined}
        onClick={extra?.onClick}
        className={mergedClass}
      >
        {icon ? (
          <span
            className="mr-1.5 inline-flex h-4 w-4 items-center justify-center [&_svg]:h-full [&_svg]:w-full"
            aria-hidden="true"
          >
            {icon}
          </span>
        ) : null}
        {item.label}
      </a>
    );
  };

  const hasNavItems = Boolean(navItems && navItems.length > 0);

  return (
    <>
      {banner}
      <header
        ref={headerRef}
        data-testid="public-site-header"
        className="relative z-40 border-b-2 border-[#0F766E] bg-white/95 shadow-xs backdrop-blur-md dark:bg-[#090D16]/95"
      >
        <div className="flex min-h-[68px] w-full items-center justify-between gap-2 px-3 py-2.5 sm:gap-3 sm:px-6 xl:px-10">
          <div className="flex min-w-0 shrink-0 items-center gap-2 sm:gap-4">
            {brandNode ?? (
              <a
                href="/"
                aria-label="Home"
                data-testid="public-header-brand-link"
                className="inline-flex min-w-0 shrink-0 items-center rounded-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0F766E]"
              >
                <BrandLogo size={logoSize} />
              </a>
            )}
            {eyebrow || title ? (
              <div className="hidden min-w-0 shrink-0 border-l border-[#0F172A]/15 pl-3 sm:block xl:hidden 2xl:block dark:border-white/15">
                {eyebrow ? (
                  <p className="whitespace-nowrap text-[11px] font-bold tracking-wider text-[#0F766E] uppercase dark:text-[#2DD4BF]">
                    {eyebrow}
                  </p>
                ) : null}
                {title ? (
                  <p className="whitespace-nowrap text-base font-bold sm:text-lg">
                    {title}
                  </p>
                ) : null}
              </div>
            ) : null}
          </div>

          <div className="flex shrink-0 items-center gap-1.5 sm:gap-2.5">
            {hasNavItems ? (
              <nav
                aria-label={navAriaLabel}
                className="hidden items-center gap-1 whitespace-nowrap text-xs font-semibold xl:flex"
              >
                {navItems!.map((item, navIndex) => {
                  if (isDropdownItem(item)) {
                    const isOpen = openDropdown === item.id;
                    const dropdownId = `public-header-dropdown-${item.id.replace(/[^a-z0-9_-]/gi, "-")}`;
                    const alignmentClass =
                      navIndex >= navItems!.length - 2 ? "right-0" : "left-0";
                    return (
                      <div
                        key={item.id}
                        className={`relative ${isOpen ? "z-50" : ""}`}
                      >
                        <button
                          type="button"
                          aria-expanded={isOpen}
                          aria-controls={dropdownId}
                          data-testid={`public-header-dropdown-trigger-${item.id}`}
                          onClick={() =>
                            setOpenDropdown((cur) =>
                              cur === item.id ? null : item.id,
                            )
                          }
                          className="inline-flex min-h-10 items-center gap-1 rounded-md px-2.5 py-1.5 transition-colors hover:text-[#0F766E] focus-visible:outline-2 focus-visible:outline-[#0F766E] dark:hover:text-[#2DD4BF]"
                        >
                          <span
                            className="inline-flex h-4 w-4 items-center justify-center [&_svg]:h-full [&_svg]:w-full"
                            aria-hidden="true"
                          >
                            {item.icon ?? (
                              <PublicNavigationIcon label={item.label} />
                            )}
                          </span>
                          <span>{item.label}</span>
                          <svg
                            aria-hidden="true"
                            viewBox="0 0 24 24"
                            className={`h-3.5 w-3.5 transition-transform ${isOpen ? "rotate-180" : ""}`}
                            fill="none"
                            stroke="currentColor"
                            strokeWidth="2"
                            strokeLinecap="round"
                            strokeLinejoin="round"
                          >
                            <path d="m6 9 6 6 6-6" />
                          </svg>
                        </button>
                        <div
                          id={dropdownId}
                          hidden={!isOpen}
                          data-testid={`public-header-dropdown-panel-${item.id}`}
                          className={`absolute ${alignmentClass} top-full z-50 mt-2 max-h-[min(70vh,24rem)] w-[min(18rem,calc(100vw-2rem))] overflow-y-auto rounded-xl border border-[#CBD5E1] bg-white p-2 shadow-xl dark:border-[#334155] dark:bg-[#111827]`}
                        >
                          {item.items.map((sub) => (
                            <React.Fragment key={sub.href}>
                              {renderNavLink(
                                sub,
                                "flex min-h-11 items-center rounded-lg px-3 py-2 text-xs font-medium hover:bg-[#F0FDFA] hover:text-[#0F766E] focus-visible:outline-2 focus-visible:outline-[#0F766E] dark:hover:bg-white/10 dark:hover:text-[#2DD4BF]",
                                { onClick: () => setOpenDropdown(null) },
                              )}
                            </React.Fragment>
                          ))}
                        </div>
                      </div>
                    );
                  }
                  return (
                    <React.Fragment key={item.href}>
                      {renderNavLink(
                        item,
                        "inline-flex min-h-10 items-center rounded-md px-2.5 py-1.5 transition-colors hover:text-[#0F766E] focus-visible:outline-2 focus-visible:outline-[#0F766E] dark:hover:text-[#2DD4BF]",
                      )}
                    </React.Fragment>
                  );
                })}
              </nav>
            ) : null}

            <ThemeToggle />

            {hasNavItems ? (
              <button
                ref={mobileToggleRef}
                type="button"
                aria-label="Toggle navigation menu"
                aria-expanded={mobileMenuOpen}
                aria-controls="public-header-mobile-nav"
                data-testid="public-mobile-menu-toggle"
                onClick={() => setMobileMenuOpen((v) => !v)}
                className="inline-flex min-h-11 min-w-11 items-center justify-center rounded-[8px] border border-[#0F172A]/15 bg-[#F8FAFC] text-[#0F172A] transition-colors hover:border-[#0F766E] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0F766E] xl:hidden dark:border-white/15 dark:bg-[#1E293B] dark:text-white"
              >
                {mobileMenuOpen ? (
                  <svg
                    aria-hidden="true"
                    viewBox="0 0 24 24"
                    className="h-5 w-5"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  >
                    <path d="M18 6 6 18" />
                    <path d="m6 6 12 12" />
                  </svg>
                ) : (
                  <svg
                    aria-hidden="true"
                    viewBox="0 0 24 24"
                    className="h-5 w-5"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  >
                    <line x1="4" x2="20" y1="12" y2="12" />
                    <line x1="4" x2="20" y1="6" y2="6" />
                    <line x1="4" x2="20" y1="18" y2="18" />
                  </svg>
                )}
              </button>
            ) : null}

            {secondaryAction ? (
              secondaryAction.href ? (
                <div className="hidden sm:inline-flex" data-testid={secondaryAction.testId}>
                  {renderNavLink(
                    { href: secondaryAction.href, label: secondaryAction.label },
                    "inline-flex min-h-11 items-center rounded-[6px] border border-[#0F766E]/40 px-3.5 py-2 text-xs font-bold text-[#0F766E] transition-colors hover:bg-[#F0FDFA] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0F766E] dark:border-[#2DD4BF]/40 dark:text-[#2DD4BF] dark:hover:bg-white/10",
                    { icon: secondaryAction.icon ?? LoginIcon },
                  )}
                </div>
              ) : (
                <button
                  type="button"
                  data-testid={secondaryAction.testId}
                  onClick={secondaryAction.onClick}
                  disabled={secondaryAction.loading}
                  aria-busy={secondaryAction.loading || undefined}
                  className="hidden min-h-11 items-center gap-1.5 rounded-[6px] border border-[#0F766E]/40 px-3 py-2 text-xs font-bold text-[#0F766E] transition-colors hover:bg-[#F0FDFA] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0F766E] disabled:opacity-60 sm:inline-flex dark:border-[#2DD4BF]/40 dark:text-[#2DD4BF] dark:hover:bg-white/10"
                >
                  {secondaryAction.loading ? (
                    <LoadingSpinner
                      size="sm"
                      label={secondaryAction.loadingLabel ?? "Working"}
                    />
                  ) : secondaryAction.icon ? (
                    <span
                      className="inline-flex h-4 w-4 items-center justify-center [&_svg]:h-full [&_svg]:w-full"
                      aria-hidden="true"
                    >
                      {secondaryAction.icon}
                    </span>
                  ) : null}
                  <span>{secondaryAction.label}</span>
                </button>
              )
            ) : null}

            {primaryAction ? (
              primaryAction.href ? (
                <div className="inline-flex" data-testid={primaryAction.testId}>
                  {renderNavLink(
                    { href: primaryAction.href, label: primaryAction.label },
                    "inline-flex min-h-11 items-center rounded-[6px] bg-[#0F766E] px-4 py-2 text-xs font-bold text-white transition-colors hover:bg-[#115E59] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0F766E]",
                    { icon: primaryAction.icon ?? LoginIcon },
                  )}
                </div>
              ) : (
                <button
                  type="button"
                  data-testid={primaryAction.testId}
                  onClick={primaryAction.onClick}
                  disabled={primaryAction.loading}
                  aria-busy={primaryAction.loading || undefined}
                  className="inline-flex min-h-11 items-center rounded-[6px] bg-[#0F766E] px-4 py-2 text-xs font-bold text-white transition-colors hover:bg-[#115E59] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0F766E]"
                >
                  {primaryAction.loading ? (
                    <LoadingSpinner
                      size="sm"
                      label={primaryAction.loadingLabel ?? "Working"}
                    />
                  ) : primaryAction.icon ? (
                    <span
                      className="mr-1.5 inline-flex h-4 w-4 items-center justify-center [&_svg]:h-full [&_svg]:w-full"
                      aria-hidden="true"
                    >
                      {primaryAction.icon}
                    </span>
                  ) : null}
                  {primaryAction.label}
                </button>
              )
            ) : null}

            {trailing}
          </div>
        </div>

        {hasNavItems && mobileMenuOpen ? (
          <nav
            id="public-header-mobile-nav"
            aria-label="Mobile navigation"
            className="max-h-[calc(100dvh-70px)] overflow-y-auto border-t border-[#CBD5E1] bg-white px-4 py-3 text-xs font-semibold xl:hidden dark:border-[#334155] dark:bg-[#111827]"
          >
            <div className="flex flex-col gap-1">
              {navItems!.map((item) => {
                if (isDropdownItem(item)) {
                  const isOpen = openDropdown === item.id;
                  const dropdownId = `public-header-mobile-dropdown-${item.id.replace(/[^a-z0-9_-]/gi, "-")}`;
                  return (
                    <div key={item.id} className="py-1">
                      <button
                        type="button"
                        aria-expanded={isOpen}
                        aria-controls={dropdownId}
                        data-testid={`public-header-mobile-dropdown-trigger-${item.id}`}
                        onClick={() =>
                          setOpenDropdown((current) =>
                            current === item.id ? null : item.id,
                          )
                        }
                        className="flex min-h-11 w-full items-center justify-between rounded-md px-3 py-2 text-left font-bold text-[#0F172A] hover:bg-[#F0FDFA] focus-visible:outline-2 focus-visible:outline-[#0F766E] dark:text-white dark:hover:bg-white/10"
                      >
                        <span className="flex items-center gap-2">
                          <span className="inline-flex h-4 w-4 items-center justify-center" aria-hidden="true">
                            {item.icon ?? (
                              <PublicNavigationIcon label={item.label} />
                            )}
                          </span>
                          {item.label}
                        </span>
                        <svg
                          aria-hidden="true"
                          viewBox="0 0 24 24"
                          className={`h-4 w-4 transition-transform ${isOpen ? "rotate-180" : ""}`}
                          fill="none"
                          stroke="currentColor"
                          strokeWidth="2"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                        >
                          <path d="m6 9 6 6 6-6" />
                        </svg>
                      </button>
                      <div
                        id={dropdownId}
                        hidden={!isOpen}
                        data-testid={`public-header-mobile-dropdown-panel-${item.id}`}
                        className="flex flex-col gap-0.5 pl-3"
                      >
                        {item.items.map((sub) => (
                          <React.Fragment key={sub.href}>
                            {renderNavLink(
                              sub,
                              "flex min-h-11 items-center rounded-md px-3 py-2 transition-colors hover:bg-[#F0FDFA] hover:text-[#0F766E] focus-visible:outline-2 focus-visible:outline-[#0F766E] dark:hover:bg-white/10 dark:hover:text-[#2DD4BF]",
                              { onClick: () => setMobileMenuOpen(false) },
                            )}
                          </React.Fragment>
                        ))}
                      </div>
                    </div>
                  );
                }
                return (
                  <React.Fragment key={item.href}>
                    {renderNavLink(
                      item,
                      "flex min-h-11 items-center rounded-md px-3 py-2 transition-colors hover:bg-[#F0FDFA] hover:text-[#0F766E] focus-visible:outline-2 focus-visible:outline-[#0F766E] dark:hover:bg-white/10 dark:hover:text-[#2DD4BF]",
                      { onClick: () => setMobileMenuOpen(false) },
                    )}
                  </React.Fragment>
                );
              })}
              {secondaryAction ? (
                <div className="mt-2 border-t border-[#CBD5E1] pt-2 sm:hidden dark:border-[#334155]">
                  {secondaryAction.href ? (
                    renderNavLink(
                      { href: secondaryAction.href, label: secondaryAction.label },
                      "flex min-h-11 w-full items-center justify-center rounded-[6px] border border-[#0F766E]/40 px-3.5 py-2 text-xs font-bold text-[#0F766E] transition-colors hover:bg-[#F0FDFA] focus-visible:outline-2 focus-visible:outline-[#0F766E] dark:border-[#2DD4BF]/40 dark:text-[#2DD4BF] dark:hover:bg-white/10",
                      {
                        icon: secondaryAction.icon ?? LoginIcon,
                        onClick: () => setMobileMenuOpen(false),
                      },
                    )
                  ) : (
                    <button
                      type="button"
                      data-testid={
                        secondaryAction.testId
                          ? `${secondaryAction.testId}-mobile`
                          : undefined
                      }
                      disabled={secondaryAction.loading}
                      onClick={() => {
                        setMobileMenuOpen(false);
                        secondaryAction.onClick?.();
                      }}
                      className="flex min-h-11 w-full items-center justify-center gap-1.5 rounded-[6px] border border-[#0F766E]/40 px-3.5 py-2 text-xs font-bold text-[#0F766E] transition-colors hover:bg-[#F0FDFA] focus-visible:outline-2 focus-visible:outline-[#0F766E] disabled:opacity-60 dark:border-[#2DD4BF]/40 dark:text-[#2DD4BF] dark:hover:bg-white/10"
                    >
                      {secondaryAction.loading ? (
                        <LoadingSpinner
                          size="sm"
                          label={secondaryAction.loadingLabel ?? "Working"}
                        />
                      ) : secondaryAction.icon ? (
                        <span
                          className="inline-flex h-4 w-4 items-center justify-center [&_svg]:h-full [&_svg]:w-full"
                          aria-hidden="true"
                        >
                          {secondaryAction.icon}
                        </span>
                      ) : null}
                      <span>{secondaryAction.label}</span>
                    </button>
                  )}
                </div>
              ) : null}
            </div>
          </nav>
        ) : null}
      </header>
    </>
  );
}
