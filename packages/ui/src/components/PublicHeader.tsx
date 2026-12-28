"use client";

import React, { useEffect, useRef, useState } from "react";
import { BrandLogo } from "./BrandLogo";
import { ThemeToggle } from "./ThemeToggle";

export interface PublicNavLinkItem {
  href: string;
  label: string;
}

export interface PublicNavDropdownItem {
  id: string;
  label: string;
  items: PublicNavLinkItem[];
}

export type PublicNavItem = PublicNavLinkItem | PublicNavDropdownItem;

export interface PublicHeaderAction {
  label: string;
  href?: string;
  onClick?: () => void;
  testId?: string;
}

export interface PublicHeaderProps {
  eyebrow?: string;
  title?: string;
  brandNode?: React.ReactNode;
  navItems?: PublicNavItem[];
  activeHref?: string;
  primaryAction?: PublicHeaderAction;
  renderLink?: (item: {
    href: string;
    label: string;
    className?: string;
    onClick?: () => void;
    role?: string;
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
    extra?: { role?: string; onClick?: () => void },
  ): React.ReactNode => {
    const isActive = Boolean(activeHref && item.href === activeHref);
    const mergedClass = `${className} ${isActive ? "text-[#0F766E] font-bold dark:text-[#2DD4BF]" : ""}`;
    if (renderLink) {
      return renderLink({
        href: item.href,
        label: item.label,
        className: mergedClass,
        onClick: extra?.onClick,
        role: extra?.role,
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
        className="border-b-2 border-[#0F766E] bg-white/95 shadow-xs backdrop-blur-md dark:bg-[#090D16]/95"
      >
        <div className="flex min-h-[68px] w-full items-center justify-between gap-3 px-4 py-2.5 sm:px-6 lg:px-10">
          <div className="flex min-w-0 items-center gap-3 sm:gap-4">
            {brandNode ?? <BrandLogo size={logoSize} />}
            {eyebrow || title ? (
              <div className="hidden min-w-0 border-l border-[#0F172A]/15 pl-3 sm:block dark:border-white/15">
                {eyebrow ? (
                  <p className="text-[11px] font-bold tracking-wider text-[#0F766E] uppercase dark:text-[#2DD4BF]">
                    {eyebrow}
                  </p>
                ) : null}
                {title ? (
                  <h1 className="truncate text-base font-bold sm:text-lg">{title}</h1>
                ) : null}
              </div>
            ) : null}
          </div>

          <div className="flex shrink-0 items-center gap-2 sm:gap-3">
            {hasNavItems ? (
              <nav
                aria-label={navAriaLabel}
                className="hidden items-center gap-1 text-xs font-semibold lg:flex"
              >
                {navItems!.map((item) => {
                  if (isDropdownItem(item)) {
                    const isOpen = openDropdown === item.id;
                    return (
                      <div key={item.id} className="relative">
                        <button
                          type="button"
                          aria-expanded={isOpen}
                          aria-haspopup="menu"
                          onClick={() => setOpenDropdown((cur) => (cur === item.id ? null : item.id))}
                          className="inline-flex min-h-10 items-center gap-1 rounded-md px-2.5 py-1.5 transition-colors hover:text-[#0F766E] focus-visible:outline-2 focus-visible:outline-[#0F766E] dark:hover:text-[#2DD4BF]"
                        >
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
                        {isOpen ? (
                          <div
                            role="menu"
                            className="absolute left-0 top-full z-50 mt-2 w-60 rounded-xl border border-[#CBD5E1] bg-white p-2 shadow-xl dark:border-[#334155] dark:bg-[#111827]"
                          >
                            {item.items.map((sub) => (
                              <React.Fragment key={sub.href}>
                                {renderNavLink(
                                  sub,
                                  "block rounded-lg px-3 py-2 text-xs font-medium hover:bg-[#F0FDFA] hover:text-[#0F766E] focus-visible:outline-2 focus-visible:outline-[#0F766E] dark:hover:bg-white/10 dark:hover:text-[#2DD4BF]",
                                  { role: "menuitem", onClick: () => setOpenDropdown(null) },
                                )}
                              </React.Fragment>
                            ))}
                          </div>
                        ) : null}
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
                className="inline-flex min-h-11 min-w-11 items-center justify-center rounded-[8px] border border-[#0F172A]/15 bg-[#F8FAFC] text-[#0F172A] transition-colors hover:border-[#0F766E] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0F766E] lg:hidden dark:border-white/15 dark:bg-[#1E293B] dark:text-white"
              >
                {mobileMenuOpen ? (
                  <svg aria-hidden="true" viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <path d="M18 6 6 18" />
                    <path d="m6 6 12 12" />
                  </svg>
                ) : (
                  <svg aria-hidden="true" viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <line x1="4" x2="20" y1="12" y2="12" />
                    <line x1="4" x2="20" y1="6" y2="6" />
                    <line x1="4" x2="20" y1="18" y2="18" />
                  </svg>
                )}
              </button>
            ) : null}

            {primaryAction ? (
              primaryAction.href ? (
                renderNavLink(
                  { href: primaryAction.href, label: primaryAction.label },
                  "inline-flex min-h-11 items-center rounded-[6px] bg-[#0F766E] px-4 py-2 text-xs font-bold text-white transition-colors hover:bg-[#115E59] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0F766E]",
                )
              ) : (
                <button
                  type="button"
                  data-testid={primaryAction.testId}
                  onClick={primaryAction.onClick}
                  className="inline-flex min-h-11 items-center rounded-[6px] bg-[#0F766E] px-4 py-2 text-xs font-bold text-white transition-colors hover:bg-[#115E59] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0F766E]"
                >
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
            className="border-t border-[#CBD5E1] bg-white px-4 py-3 text-xs font-semibold lg:hidden dark:border-[#334155] dark:bg-[#111827]"
          >
            <div className="flex flex-col gap-1">
              {navItems!.map((item) => {
                if (isDropdownItem(item)) {
                  return (
                    <div key={item.id} className="py-1">
                      <p className="px-3 py-1 text-[10px] font-bold tracking-wider uppercase text-[#0F766E] dark:text-[#2DD4BF]">
                        {item.label}
                      </p>
                      <div className="flex flex-col gap-0.5 pl-2">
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
            </div>
          </nav>
        ) : null}
      </header>
    </>
  );
}
