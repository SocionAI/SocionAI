"use client";

import React, { useEffect, useId, useRef, useState } from "react";
import { usePwaInstall } from "./PwaRegistrar";
import { ThemeToggle } from "./ThemeToggle";

export interface UserMenuQuickLink {
  id: string;
  label: string;
  icon?: React.ReactNode;
  onSelect: () => void;
}

export interface UserMenuProps {
  email: string;
  displayName?: string | null;
  roleLabel?: string;
  organizationLabel?: string;
  statusLabel?: string;
  statusTone?: "success" | "brand" | "neutral";
  showThemeToggle?: boolean;
  quickLinks?: UserMenuQuickLink[];
  onSignOut: () => void;
  signingOut?: boolean;
  triggerTestId?: string;
  emailTestId?: string;
  logoutTestId?: string;
  statusTestId?: string;
}

function resolveGreetingName(displayName: string | null | undefined, email: string): string {
  const cleaned = displayName?.trim();
  if (cleaned) {
    return cleaned.split(/\s+/)[0] || cleaned;
  }
  const localPart = email.split("@")[0]?.trim();
  return localPart || "User";
}

function formatRoleLabel(roleLabel: string): string {
  return roleLabel
    .trim()
    .split(/[_\s-]+/)
    .filter(Boolean)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1).toLowerCase())
    .join(" ");
}

export function UserMenu({
  email,
  displayName,
  roleLabel,
  organizationLabel,
  statusLabel,
  statusTone = "brand",
  showThemeToggle = true,
  quickLinks = [],
  onSignOut,
  signingOut = false,
  triggerTestId = "user-menu-trigger",
  emailTestId = "user-menu-email",
  logoutTestId = "user-menu-logout",
  statusTestId,
}: UserMenuProps): React.ReactElement {
  const [open, setOpen] = useState(false);
  const menuId = useId();
  const containerRef = useRef<HTMLDivElement | null>(null);
  const triggerRef = useRef<HTMLButtonElement | null>(null);

  const firstName = resolveGreetingName(displayName, email);
  const { canInstall, promptInstall } = usePwaInstall();

  useEffect(() => {
    if (!open) return;
    const handlePointerDown = (event: MouseEvent): void => {
      if (
        containerRef.current &&
        !containerRef.current.contains(event.target as Node)
      ) {
        setOpen(false);
      }
    };
    const handleKeyDown = (event: KeyboardEvent): void => {
      if (event.key === "Escape") {
        setOpen(false);
        triggerRef.current?.focus();
      }
    };
    document.addEventListener("mousedown", handlePointerDown);
    window.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("mousedown", handlePointerDown);
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [open]);

  const badgeClass =
    statusTone === "success"
      ? "bg-emerald-100 text-emerald-900 dark:bg-emerald-900/50 dark:text-emerald-200"
      : statusTone === "brand"
        ? "bg-[#330033] text-white dark:bg-[#E32200]"
        : "bg-[#FBEEDB] text-[#100D08] dark:bg-[#26201A] dark:text-white";

  return (
    <div ref={containerRef} className="relative inline-flex shrink-0">
      <button
        ref={triggerRef}
        type="button"
        data-testid={triggerTestId}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? menuId : undefined}
        aria-label={`Account menu for ${email}`}
        onClick={() => setOpen((prev) => !prev)}
        className="inline-flex min-h-10 max-w-[200px] items-center gap-2 rounded-[8px] border border-[#100D08]/15 bg-[#FBEEDB] px-2.5 text-xs font-bold text-[#100D08] shadow-xs transition-colors hover:border-[#E32200] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#E32200] dark:border-white/15 dark:bg-[#26201A] dark:text-white dark:hover:border-[#E32200]"
      >
        <span
          aria-hidden="true"
          className="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-[#E32200] text-white"
        >
          <svg
            viewBox="0 0 24 24"
            className="h-3.5 w-3.5"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2" />
            <circle cx="12" cy="7" r="4" />
          </svg>
        </span>
        <span className="truncate whitespace-nowrap">Hi, {firstName}</span>
        <svg
          aria-hidden="true"
          viewBox="0 0 24 24"
          className={`h-3.5 w-3.5 shrink-0 transition-transform ${open ? "rotate-180" : ""}`}
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="m6 9 6 6 6-6" />
        </svg>
      </button>

      {open ? (
        <div
          id={menuId}
          role="menu"
          aria-label="Account actions"
          data-testid="user-menu-dropdown"
          className="absolute right-0 top-full z-50 mt-2 w-[min(calc(100vw-1.5rem),20rem)] max-w-80 origin-top-right rounded-[10px] border border-[#100D08]/15 bg-white p-2 shadow-xl dark:border-white/15 dark:bg-[#181410]"
        >
          <div className="border-b border-[#100D08]/10 px-2.5 py-2.5 dark:border-white/10">
            <div className="flex items-center gap-2.5">
              <span
                aria-hidden="true"
                className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-[#E32200]/10 text-[#E32200] dark:bg-[#E32200]/20"
              >
                <svg
                  viewBox="0 0 24 24"
                  className="h-4 w-4"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                >
                  <path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2" />
                  <circle cx="12" cy="7" r="4" />
                </svg>
              </span>
              <div className="min-w-0 flex-1">
                {displayName ? (
                  <p className="truncate text-sm font-bold text-[#100D08] dark:text-white">
                    {displayName}
                  </p>
                ) : null}
                <p
                  data-testid={emailTestId}
                  className="truncate text-xs font-medium text-[#100D08]/75 dark:text-white/75"
                >
                  {email}
                </p>
              </div>
            </div>
            <div className="mt-2.5 flex flex-wrap items-center justify-between gap-1.5">
              <div className="flex min-w-0 flex-wrap items-center gap-1.5">
                {organizationLabel ? (
                  <span className="max-w-full truncate rounded-[6px] border border-[#100D08]/10 bg-[#FAF8F5] px-2 py-0.5 text-[10px] font-bold text-[#100D08]/85 dark:border-white/10 dark:bg-[#26201A] dark:text-white/85">
                    {organizationLabel}
                  </span>
                ) : null}
                {roleLabel ? (
                  <span
                    title={`Permission role: ${roleLabel}`}
                    className="rounded-[6px] border border-[#E32200]/20 bg-[#E32200]/10 px-2 py-0.5 text-[10px] font-bold tracking-wide text-[#94122C] uppercase dark:border-[#FF9408]/30 dark:bg-[#FF9408]/15 dark:text-[#FF9408]"
                  >
                    {formatRoleLabel(roleLabel)}
                  </span>
                ) : null}
              </div>
              {statusLabel ? (
                <span
                  data-testid={statusTestId}
                  className={`shrink-0 rounded-[6px] px-2 py-0.5 text-[10px] font-bold tracking-wider uppercase ${badgeClass}`}
                >
                  {statusLabel}
                </span>
              ) : null}
            </div>
          </div>

          {showThemeToggle ? (
            <div className="border-b border-[#100D08]/10 py-1 dark:border-white/10">
              <div className="flex min-h-9 w-full items-center justify-between gap-2 rounded-[6px] px-2.5 text-xs font-semibold text-[#100D08] dark:text-white">
                <span className="flex items-center gap-2">
                  <svg
                    aria-hidden="true"
                    viewBox="0 0 24 24"
                    className="h-4 w-4 shrink-0 text-[#E32200]"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  >
                    <circle cx="12" cy="12" r="4" />
                    <path d="M12 2v2" />
                    <path d="M12 20v2" />
                    <path d="m4.93 4.93 1.41 1.41" />
                    <path d="m17.66 17.66 1.41 1.41" />
                    <path d="M2 12h2" />
                    <path d="M20 12h2" />
                    <path d="m6.34 17.66-1.41 1.41" />
                    <path d="m19.07 4.93-1.41 1.41" />
                  </svg>
                  <span>Appearance</span>
                </span>
                <ThemeToggle variant="switch" />
              </div>
            </div>
          ) : null}

          {quickLinks.length > 0 ? (
            <div className="border-b border-[#100D08]/10 py-1 dark:border-white/10">
              {quickLinks.map((link) => (
                <button
                  key={link.id}
                  type="button"
                  role="menuitem"
                  data-testid={`user-menu-link-${link.id}`}
                  onClick={() => {
                    setOpen(false);
                    link.onSelect();
                  }}
                  className="flex min-h-9 w-full items-center gap-2 rounded-[6px] px-2.5 text-left text-xs font-semibold text-[#100D08] transition-colors hover:bg-[#FBEEDB] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#E32200] dark:text-white dark:hover:bg-[#26201A]"
                >
                  {link.icon ? (
                    <span aria-hidden="true" className="shrink-0 text-[#E32200]">
                      {link.icon}
                    </span>
                  ) : null}
                  <span>{link.label}</span>
                </button>
              ))}
            </div>
          ) : null}

          <div className="pt-1 space-y-1">
            {canInstall ? (
              <button
                type="button"
                role="menuitem"
                data-testid="user-menu-install-pwa"
                onClick={() => {
                  setOpen(false);
                  void promptInstall();
                }}
                className="flex min-h-9 w-full items-center justify-between rounded-[6px] px-2.5 text-left text-xs font-semibold text-[#100D08] transition-colors hover:bg-[#FBEEDB] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#E32200] dark:text-white dark:hover:bg-[#26201A]"
              >
                <span>Install App (PWA)</span>
                <span aria-hidden="true" className="text-[#E32200]">↓</span>
              </button>
            ) : null}
            <button
              type="button"
              role="menuitem"
              data-testid={logoutTestId}
              disabled={signingOut}
              aria-busy={signingOut}
              onClick={() => {
                setOpen(false);
                onSignOut();
              }}
              className="flex min-h-10 w-full items-center justify-between rounded-[6px] px-2.5 text-left text-xs font-bold tracking-wider text-[#E32200] uppercase transition-colors hover:bg-[#E32200] hover:text-white focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#E32200] disabled:opacity-50"
            >
              <span>{signingOut ? "Signing out..." : "Sign Out"}</span>
              <svg
                aria-hidden="true"
                viewBox="0 0 24 24"
                className="h-4 w-4"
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
            </button>
          </div>
        </div>
      ) : null}
    </div>
  );
}
