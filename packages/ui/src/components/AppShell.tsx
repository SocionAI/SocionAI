"use client";

import React, {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  useSyncExternalStore,
} from "react";

const emptySubscribe = (): (() => void) => () => {};
const getClientHydrated = (): boolean => true;
const getServerHydrated = (): boolean => false;
import { ThemeToggle } from "./ThemeToggle";
import { LocaleSwitcher } from "./LocaleSwitcher";
import { TextScaleToggle } from "./TextScaleToggle";

export interface AppShellNavItem {
  id: string;
  label: string;
  shortLabel?: string;
  group?: string;
  icon?: React.ReactNode;
  keywords?: string[];
  /** Pin this item into the mobile 4-slot bottom rail ahead of non-pinned items. */
  mobilePrimary?: boolean;
}

export interface AppShellFooterLink {
  href: string;
  label: string;
}

export interface AppShellEntitySearchResult {
  id: string;
  type: string;
  title: string;
  subtitle?: string;
  target_tab: string;
}

export interface AppShellProps {
  productEyebrow?: string;
  productTitle?: React.ReactNode;
  navAriaLabel: string;
  items: AppShellNavItem[];
  groupIcons?: Record<string, React.ReactNode>;
  activeId: string;
  onNavigate: (id: string) => void;
  /** Optional async entity search callback for the Ctrl+K command palette. */
  onEntitySearch?: (query: string) => Promise<AppShellEntitySearchResult[]>;
  /** Optional callback fired with the full entity record when selected from the command palette. */
  onSelectEntity?: (result: AppShellEntitySearchResult) => void;
  /** Prefix for per-item `data-testid`, for example `admin-nav` or `customer-nav`. */
  navTestIdPrefix: string;
  leading?: React.ReactNode;
  trailing?: ReactNodeFallback;
  showThemeToggle?: boolean;
  /** Enable desktop sidebar collapse toggle between full width and compact icon rail. */
  collapsibleSidebar?: boolean;
  /** Compact authenticated footer links (defaults to Privacy, Terms, Status). */
  footerLinks?: AppShellFooterLink[];
  /** Optional full portal footer rendered after login (preserves `app-shell-footer` landmark). */
  footer?: React.ReactNode;
  banner?: React.ReactNode;
  children: React.ReactNode;
}

type ReactNodeFallback = React.ReactNode;

const DEFAULT_FOOTER_LINKS: AppShellFooterLink[] = [
  { href: "/privacy", label: "Privacy" },
  { href: "/terms", label: "Terms" },
  { href: "/status", label: "Status" },
];

function trapFocusWithin(
  event: KeyboardEvent,
  container: HTMLElement | null,
): void {
  if (event.key !== "Tab" || !container) return;
  const focusable = Array.from(
    container.querySelectorAll<HTMLElement>(
      'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])',
    ),
  ).filter((el) => el.offsetParent !== null || el === document.activeElement);
  if (focusable.length === 0) return;
  const first = focusable[0]!;
  const last = focusable[focusable.length - 1]!;
  const active = document.activeElement as HTMLElement | null;
  if (event.shiftKey) {
    if (!active || active === first || !container.contains(active)) {
      event.preventDefault();
      last.focus();
    }
  } else if (!active || active === last || !container.contains(active)) {
    event.preventDefault();
    first.focus();
  }
}

interface GroupedNavSection {
  group: string;
  slug: string;
  items: AppShellNavItem[];
}

function toGroupSlug(name: string): string {
  return name
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");
}

function groupNavItems(items: AppShellNavItem[]): GroupedNavSection[] {
  const order: string[] = [];
  const map = new Map<string, AppShellNavItem[]>();
  for (const item of items) {
    const groupName = item.group ?? "General";
    if (!map.has(groupName)) {
      order.push(groupName);
      map.set(groupName, []);
    }
    map.get(groupName)!.push(item);
  }
  return order.map((group) => ({
    group,
    slug: toGroupSlug(group),
    items: map.get(group)!,
  }));
}

function getCompactBadge(label: string): string {
  const words = label
    .replace(/[^a-zA-Z0-9\s]/g, " ")
    .trim()
    .split(/\s+/)
    .filter(Boolean);
  const first = words[0];
  const second = words[1];
  if (first && second) {
    return `${first[0] ?? ""}${second[0] ?? ""}`.toUpperCase();
  }
  return (first ?? "GO").slice(0, 2).toUpperCase();
}

function getMobileShortLabel(item: AppShellNavItem): string {
  if (item.shortLabel) return item.shortLabel;
  const firstWord = item.label.split(/[\s&/]+/)[0] ?? item.label;
  return firstWord.length > 8 ? firstWord.slice(0, 8) : firstWord;
}

/**
 * Full-bleed application frame:
 * - Header: BrandLogo + optional OrgSwitcher | Centered AWS-style Ctrl+K search | UserMenu.
 * - Desktop (`md+`): Expandable/collapsible grouped left sidebar with Group Icons + Item Icons.
 * - Mobile (`< md`): Clean 5-slot bottom bar (4 primary [Icon]+label items + "More" sheet).
 */
export function AppShell({
  navAriaLabel,
  items,
  groupIcons = {},
  activeId,
  onNavigate,
  onEntitySearch,
  onSelectEntity,
  navTestIdPrefix,
  leading,
  trailing,
  showThemeToggle = true,
  collapsibleSidebar = true,
  footerLinks = DEFAULT_FOOTER_LINKS,
  footer,
  banner,
  children,
}: AppShellProps): React.ReactElement {
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [moreOpen, setMoreOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [groupOverrides, setGroupOverrides] = useState<Record<string, boolean>>(
    {},
  );
  const [query, setQuery] = useState("");
  const [entityResults, setEntityResults] = useState<
    AppShellEntitySearchResult[]
  >([]);
  const [entitySearching, setEntitySearching] = useState(false);
  const [highlightedIndex, setHighlightedIndex] = useState(0);
  const searchInputRef = useRef<HTMLInputElement | null>(null);
  const paletteDialogRef = useRef<HTMLDivElement | null>(null);
  const moreSheetRef = useRef<HTMLDivElement | null>(null);
  const prevFocusRef = useRef<HTMLElement | null>(null);

  const hydrated = useSyncExternalStore(
    emptySubscribe,
    getClientHydrated,
    getServerHydrated,
  );
  const groupedSections = useMemo(() => groupNavItems(items), [items]);
  const mobilePrimaryItems = useMemo(() => {
    const pinned = items.filter((item) => item.mobilePrimary);
    return (pinned.length > 0 ? pinned : items).slice(0, 4);
  }, [items]);

  const activeGroup = useMemo(
    () => items.find((item) => item.id === activeId)?.group ?? "General",
    [items, activeId],
  );

  const isGroupExpanded = useCallback(
    (groupName: string) =>
      groupOverrides[groupName] ?? groupName === activeGroup,
    [activeGroup, groupOverrides],
  );

  const toggleGroup = useCallback(
    (groupName: string) => {
      setGroupOverrides((prev) => {
        const current = prev[groupName] ?? groupName === activeGroup;
        return {
          ...prev,
          [groupName]: !current,
        };
      });
    },
    [activeGroup],
  );

  const filteredItems = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return items;
    return items.filter((item) => {
      const hay = [item.label, item.group ?? "", ...(item.keywords ?? [])]
        .join(" ")
        .toLowerCase();
      return hay.includes(q);
    });
  }, [items, query]);

  const openPalette = useCallback(() => {
    prevFocusRef.current = document.activeElement as HTMLElement | null;
    setQuery("");
    setHighlightedIndex(0);
    setPaletteOpen(true);
  }, []);

  const closePalette = useCallback(() => {
    setPaletteOpen(false);
    window.requestAnimationFrame(() => prevFocusRef.current?.focus());
  }, []);

  const handleSelectItem = useCallback(
    (id: string) => {
      onNavigate(id);
      setMoreOpen(false);
      closePalette();
    },
    [onNavigate, closePalette],
  );

  const handleSelectEntity = useCallback(
    (hit: AppShellEntitySearchResult) => {
      if (onSelectEntity) onSelectEntity(hit);
      else onNavigate(hit.target_tab);
      setMoreOpen(false);
      closePalette();
    },
    [onSelectEntity, onNavigate, closePalette],
  );

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        if (paletteOpen) {
          closePalette();
        } else {
          openPalette();
        }
      } else if (event.key === "Escape") {
        if (paletteOpen) {
          event.preventDefault();
          closePalette();
        } else if (moreOpen) {
          event.preventDefault();
          setMoreOpen(false);
        }
      } else if (event.key === "Tab") {
        if (paletteOpen) trapFocusWithin(event, paletteDialogRef.current);
        else if (moreOpen) trapFocusWithin(event, moreSheetRef.current);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [paletteOpen, moreOpen, openPalette, closePalette]);

  useEffect(() => {
    if (paletteOpen) {
      window.requestAnimationFrame(() => searchInputRef.current?.focus());
    }
  }, [paletteOpen]);

  useEffect(() => {
    if (moreOpen) {
      window.requestAnimationFrame(() => {
        moreSheetRef.current
          ?.querySelector<HTMLButtonElement>("button")
          ?.focus();
      });
    }
  }, [moreOpen]);

  useEffect(() => {
    setHighlightedIndex(0);
  }, [query, entityResults.length]);

  useEffect(() => {
    if (!paletteOpen || !onEntitySearch) {
      setEntityResults([]);
      setEntitySearching(false);
      return;
    }
    const trimmed = query.trim();
    if (trimmed.length < 2) {
      setEntityResults([]);
      setEntitySearching(false);
      return;
    }
    let cancelled = false;
    setEntitySearching(true);
    const timer = window.setTimeout(() => {
      void onEntitySearch(trimmed)
        .then((rows) => {
          if (!cancelled) setEntityResults(rows);
        })
        .catch(() => {
          if (!cancelled) setEntityResults([]);
        })
        .finally(() => {
          if (!cancelled) setEntitySearching(false);
        });
    }, 220);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [paletteOpen, query, onEntitySearch]);

  const totalPaletteCount = filteredItems.length + entityResults.length;

  const handlePaletteKeyDown = (
    event: React.KeyboardEvent<HTMLInputElement>,
  ) => {
    if (totalPaletteCount === 0) return;
    if (event.key === "ArrowDown") {
      event.preventDefault();
      setHighlightedIndex((prev) => (prev + 1) % totalPaletteCount);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setHighlightedIndex(
        (prev) => (prev - 1 + totalPaletteCount) % totalPaletteCount,
      );
    } else if (event.key === "Enter") {
      event.preventDefault();
      if (highlightedIndex < filteredItems.length) {
        const target = filteredItems[highlightedIndex] ?? filteredItems[0];
        if (target) handleSelectItem(target.id);
      } else {
        const entity = entityResults[highlightedIndex - filteredItems.length];
        if (entity) handleSelectEntity(entity);
      }
    }
  };

  return (
    <div className="min-h-screen w-full overflow-x-clip bg-[#F0FDFA]/40 pb-[calc(4.75rem+env(safe-area-inset-bottom))] text-[#0F172A] md:flex md:flex-col md:pb-0 dark:bg-[#0F172A] dark:text-white">
      {banner}

      <header className="sticky top-0 z-30 w-full border-b-2 border-[#0F766E] bg-white/95 px-3 py-2 shadow-xs backdrop-blur-md md:px-6 md:py-2.5 dark:bg-[#090D16]/95">
        <div className="flex w-full flex-wrap items-center justify-between gap-2 md:flex-nowrap md:gap-4">
          <div
            data-testid="app-shell-context"
            className="flex min-w-0 flex-1 items-center gap-2 overflow-hidden sm:gap-3 md:flex-initial md:shrink-0"
          >
            {leading}
          </div>
          <div className="order-3 flex w-full min-w-0 justify-center md:order-2 md:flex-1 md:px-4">
            <button
              type="button"
              data-testid="app-shell-command-trigger"
              onClick={openPalette}
              aria-label="Open command palette (Ctrl+K)"
              className="flex min-h-10 w-full max-w-md min-w-0 items-center justify-between gap-3 rounded-[8px] border border-[#0F172A]/15 bg-[#F8FAFC] px-3 text-xs font-medium text-[#0F172A]/75 transition-colors hover:border-[#0F766E] hover:text-[#0F172A] dark:border-white/15 dark:bg-[#1E293B] dark:text-white/75 dark:hover:border-[#0F766E] dark:hover:text-white"
            >
              <span className="flex min-w-0 items-center gap-2 truncate">
                <svg
                  aria-hidden="true"
                  viewBox="0 0 24 24"
                  className="h-3.5 w-3.5 shrink-0 text-[#0F766E]"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                >
                  <circle cx="11" cy="11" r="8" />
                  <path d="m21 21-4.3-4.3" />
                </svg>
                <span className="truncate">
                  Search workspaces, channels, or settings...
                </span>
              </span>
              <kbd className="hidden shrink-0 rounded border border-[#0F172A]/20 bg-white px-1.5 py-0.5 text-[10px] font-bold text-[#0F172A]/70 sm:inline-block dark:border-white/20 dark:bg-[#090D16] dark:text-white/70">
                Ctrl+K
              </kbd>
            </button>
          </div>
          <div
            data-testid="app-shell-actions"
            className="order-2 flex shrink-0 items-center justify-end gap-1.5 md:order-3 md:gap-3"
          >
            {showThemeToggle ? <ThemeToggle /> : null}
            <div className="hidden md:inline-flex">
              <TextScaleToggle />
            </div>
            <div className="hidden md:inline-flex">
              <LocaleSwitcher />
            </div>
            {trailing}
          </div>
        </div>
      </header>

      <div className="flex w-full flex-1 md:items-stretch">
        <aside
          data-collapsed={sidebarCollapsed ? "true" : "false"}
          className={`shrink-0 transition-[width] duration-200 md:sticky md:top-[62px] md:max-h-[calc(100vh-62px)] md:self-start md:overflow-y-auto md:border-r md:border-[#0F172A]/10 md:bg-white dark:md:border-white/10 dark:md:bg-[#090D16] ${
            sidebarCollapsed ? "md:w-[72px]" : "md:w-64"
          }`}
        >
          <nav
            aria-label={navAriaLabel}
            data-testid="app-shell-nav"
            className="fixed inset-x-0 bottom-0 z-40 w-full border-t border-[#CBD5E1] bg-white/95 pb-[env(safe-area-inset-bottom)] backdrop-blur-md md:static md:z-auto md:flex md:h-full md:flex-col md:border-t-0 md:bg-transparent md:pb-0 md:backdrop-blur-none dark:border-[#334155] dark:bg-[#090D16]/95 md:dark:bg-transparent"
          >
            {/* Desktop grouped expandable sidebar */}
            <div className="hidden w-full space-y-2.5 overflow-y-auto px-3 py-4 md:block">
              {collapsibleSidebar ? (
                <div
                  className={`mb-1 flex ${sidebarCollapsed ? "justify-center" : "justify-end"}`}
                >
                  <button
                    type="button"
                    data-testid="app-shell-sidebar-collapse-btn"
                    aria-label={
                      sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"
                    }
                    aria-expanded={!sidebarCollapsed}
                    title={
                      sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"
                    }
                    onClick={() => setSidebarCollapsed((prev) => !prev)}
                    className="inline-flex min-h-8 min-w-8 items-center justify-center rounded-[6px] border border-[#0F172A]/15 bg-[#F8FAFC] text-[#0F172A]/75 transition-colors hover:border-[#0F766E] hover:text-[#0F766E] focus-visible:outline-2 focus-visible:outline-[#0F766E] dark:border-white/15 dark:bg-[#1E293B] dark:text-white/75 dark:hover:text-[#2DD4BF]"
                  >
                    <svg
                      aria-hidden="true"
                      viewBox="0 0 24 24"
                      className={`h-4 w-4 transition-transform ${sidebarCollapsed ? "rotate-180" : ""}`}
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="2"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    >
                      <path d="m15 18-6-6 6-6" />
                    </svg>
                  </button>
                </div>
              ) : null}
              {sidebarCollapsed ? (
                <div className="flex flex-col items-center gap-1.5">
                  {items.map((item) => {
                    const active = item.id === activeId;
                    return (
                      <button
                        key={item.id}
                        type="button"
                        title={item.label}
                        aria-label={item.label}
                        data-testid={`${navTestIdPrefix}-${item.id}`}
                        aria-current={active ? "page" : undefined}
                        onClick={() => onNavigate(item.id)}
                        className={`flex min-h-10 min-w-10 items-center justify-center rounded-[8px] transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0F766E] ${
                          active
                            ? "bg-[#0F766E] text-white shadow-sm"
                            : "text-[#0F172A] hover:bg-[#F0FDFA] dark:text-white dark:hover:bg-[#1E293B]"
                        }`}
                      >
                        {item.icon ?? (
                          <span
                            aria-hidden="true"
                            className="text-[10px] font-extrabold opacity-75"
                          >
                            {getCompactBadge(item.label)}
                          </span>
                        )}
                      </button>
                    );
                  })}
                </div>
              ) : (
                groupedSections.map((section) => {
                  const expanded = isGroupExpanded(section.group);
                  const groupIcon = groupIcons[section.group];
                  return (
                    <div key={section.group} className="space-y-1">
                      <button
                        type="button"
                        data-testid={`${navTestIdPrefix}-group-${section.slug}`}
                        aria-expanded={expanded}
                        onClick={() => toggleGroup(section.group)}
                        className="flex min-h-8 w-full items-center justify-between gap-2 rounded-[6px] px-2 py-1 text-left text-[11px] font-extrabold tracking-wider text-[#0F172A]/75 uppercase transition-colors hover:bg-[#F0FDFA]/70 hover:text-[#0F172A] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#0F766E] dark:text-white/75 dark:hover:bg-[#1E293B] dark:hover:text-white"
                      >
                        <span className="flex min-w-0 items-center gap-2">
                          {groupIcon ? (
                            <span
                              aria-hidden="true"
                              className="shrink-0 text-[#0F766E]"
                            >
                              {groupIcon}
                            </span>
                          ) : null}
                          <span className="truncate">{section.group}</span>
                        </span>
                        <svg
                          aria-hidden="true"
                          viewBox="0 0 24 24"
                          className={`h-3.5 w-3.5 shrink-0 transition-transform ${
                            expanded ? "rotate-180" : ""
                          }`}
                          fill="none"
                          stroke="currentColor"
                          strokeWidth="2"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                        >
                          <path d="m6 9 6 6 6-6" />
                        </svg>
                      </button>

                      {expanded ? (
                        <div className="flex flex-col gap-1 pl-1">
                          {section.items.map((item) => {
                            const active = item.id === activeId;
                            return (
                              <button
                                key={item.id}
                                type="button"
                                title={item.label}
                                data-testid={`${navTestIdPrefix}-${item.id}`}
                                aria-current={active ? "page" : undefined}
                                onClick={() => onNavigate(item.id)}
                                className={`flex min-h-10 w-full items-center justify-start gap-2.5 whitespace-nowrap rounded-[8px] px-3 text-xs font-bold tracking-wide transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0F766E] ${
                                  active
                                    ? "bg-[#0F766E] text-white shadow-sm"
                                    : "text-[#0F172A] hover:bg-[#F0FDFA] dark:text-white dark:hover:bg-[#1E293B]"
                                }`}
                              >
                                {item.icon ? (
                                  <span aria-hidden="true" className="shrink-0">
                                    {item.icon}
                                  </span>
                                ) : (
                                  <span
                                    aria-hidden="true"
                                    className="text-[10px] font-extrabold opacity-75"
                                  >
                                    {getCompactBadge(item.label)}
                                  </span>
                                )}
                                <span className="truncate">{item.label}</span>
                              </button>
                            );
                          })}
                        </div>
                      ) : null}
                    </div>
                  );
                })
              )}
            </div>

            {/* Mobile 5-slot bottom rail: 4 primary [Icon]+label items + More sheet */}
            <div className="grid w-full grid-cols-5 gap-1 px-1.5 py-1.5 md:hidden">
              {mobilePrimaryItems.map((item) => {
                const active = item.id === activeId && !moreOpen;
                return (
                  <button
                    key={item.id}
                    type="button"
                    title={item.label}
                    data-testid={`${navTestIdPrefix}-mobile-${item.id}`}
                    aria-current={active ? "page" : undefined}
                    onClick={() => {
                      setMoreOpen(false);
                      onNavigate(item.id);
                    }}
                    className={`flex min-h-[50px] flex-col items-center justify-center gap-0.5 rounded-[8px] px-1 py-1 text-[10px] font-bold transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#0F766E] ${
                      active
                        ? "bg-[#0F766E] text-white shadow-sm"
                        : "text-[#0F172A]/85 hover:bg-[#F0FDFA] dark:text-white/85 dark:hover:bg-[#1E293B]"
                    }`}
                  >
                    <span aria-hidden="true" className="shrink-0">
                      {item.icon ?? getCompactBadge(item.label)}
                    </span>
                    <span className="max-w-full truncate">
                      {getMobileShortLabel(item)}
                    </span>
                  </button>
                );
              })}

              <button
                type="button"
                data-testid={`${navTestIdPrefix}-more`}
                aria-expanded={moreOpen}
                aria-label="More workspaces"
                onClick={() => setMoreOpen((prev) => !prev)}
                className={`flex min-h-[50px] flex-col items-center justify-center gap-0.5 rounded-[8px] px-1 py-1 text-[10px] font-bold transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#0F766E] ${
                  moreOpen
                    ? "bg-[#0F766E] text-white shadow-sm"
                    : "text-[#0F172A]/85 hover:bg-[#F0FDFA] dark:text-white/85 dark:hover:bg-[#1E293B]"
                }`}
              >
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
                  <circle cx="12" cy="12" r="1" />
                  <circle cx="19" cy="12" r="1" />
                  <circle cx="5" cy="12" r="1" />
                </svg>
                <span>More</span>
              </button>
            </div>
          </nav>
        </aside>

        <div className="flex min-w-0 max-w-full flex-1 flex-col">
          <main className="min-w-0 max-w-full flex-1 px-4 py-6 md:px-6 md:py-8 lg:px-8">
            {children}
          </main>
          {footer ? (
            <div
              data-testid="app-shell-footer"
              className="pb-20 md:pb-0 md:pr-24 lg:pr-24"
            >
              {footer}
            </div>
          ) : footerLinks.length > 0 ? (
            <footer
              data-testid="app-shell-footer"
              className="border-t border-[#0F172A]/10 bg-white/60 px-4 py-3 pb-20 text-[11px] text-[#475569] md:px-6 md:pb-3 md:pr-24 lg:px-8 lg:pr-24 dark:border-white/10 dark:bg-[#090D16]/60 dark:text-[#94A3B8]"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span suppressHydrationWarning>
                  &copy;{" "}
                  {hydrated ? new Date().getFullYear() : new Date().getUTCFullYear()}{" "}
                  SocionAI
                </span>
                <nav
                  aria-label="Workspace legal links"
                  className="flex flex-wrap items-center gap-3"
                >
                  {footerLinks.map((link) => (
                    <a
                      key={link.href}
                      href={link.href}
                      className="font-medium transition-colors hover:text-[#0F766E] focus-visible:outline-2 focus-visible:outline-[#0F766E] dark:hover:text-[#2DD4BF]"
                    >
                      {link.label}
                    </a>
                  ))}
                </nav>
              </div>
            </footer>
          ) : null}
        </div>
      </div>

      {/* Mobile slide-up "More" workspaces sheet */}
      {moreOpen && (
        <div
          className="fixed inset-0 z-50 flex items-end bg-black/55 backdrop-blur-xs md:hidden"
          onClick={() => setMoreOpen(false)}
        >
          <div
            ref={moreSheetRef}
            role="dialog"
            aria-modal="true"
            aria-label="All Workspaces"
            data-testid={`${navTestIdPrefix}-more-sheet`}
            className="max-h-[78vh] w-full overflow-y-auto rounded-t-[16px] border-t-2 border-[#0F766E] bg-white p-4 pb-[calc(1rem+env(safe-area-inset-bottom))] shadow-2xl dark:bg-[#090D16]"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="mb-3 flex items-center justify-between border-b border-[#0F172A]/10 pb-2.5 dark:border-white/10">
              <p className="text-sm font-extrabold">All Workspaces</p>
              <button
                type="button"
                data-testid={`${navTestIdPrefix}-more-close`}
                onClick={() => setMoreOpen(false)}
                className="min-h-9 rounded-[6px] border border-[#0F172A]/15 px-2.5 text-xs font-bold hover:border-[#0F766E] dark:border-white/15"
              >
                Close
              </button>
            </div>

            <div className="space-y-3">
              {groupedSections.map((section) => {
                const expanded = isGroupExpanded(section.group);
                const groupIcon = groupIcons[section.group];
                return (
                  <div key={section.group} className="space-y-1.5">
                    <button
                      type="button"
                      data-testid={`${navTestIdPrefix}-more-group-${section.slug}`}
                      aria-expanded={expanded}
                      onClick={() => toggleGroup(section.group)}
                      className="flex min-h-9 w-full items-center justify-between rounded-[6px] bg-[#F8FAFC] px-2.5 text-xs font-extrabold tracking-wider text-[#0F172A] uppercase dark:bg-[#1E293B] dark:text-white"
                    >
                      <span className="flex items-center gap-2">
                        {groupIcon ? (
                          <span aria-hidden="true" className="text-[#0F766E]">
                            {groupIcon}
                          </span>
                        ) : null}
                        <span>{section.group}</span>
                      </span>
                      <span>{expanded ? "−" : "+"}</span>
                    </button>
                    {expanded ? (
                      <div className="grid grid-cols-2 gap-1.5">
                        {section.items.map((item) => {
                          const active = item.id === activeId;
                          return (
                            <button
                              key={item.id}
                              type="button"
                              data-testid={`${navTestIdPrefix}-more-item-${item.id}`}
                              onClick={() => {
                                onNavigate(item.id);
                                setMoreOpen(false);
                              }}
                              className={`flex min-h-10 items-center gap-2 rounded-[8px] px-2.5 text-left text-xs font-bold transition-colors ${
                                active
                                  ? "bg-[#0F766E] text-white"
                                  : "bg-[#F0FDFA]/60 text-[#0F172A] hover:bg-[#F0FDFA] dark:bg-[#1E293B]/80 dark:text-white"
                              }`}
                            >
                              {item.icon ? (
                                <span aria-hidden="true" className="shrink-0">
                                  {item.icon}
                                </span>
                              ) : null}
                              <span className="truncate">{item.label}</span>
                            </button>
                          );
                        })}
                      </div>
                    ) : null}
                  </div>
                );
              })}
            </div>

            <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-[#0F172A]/10 pt-3 dark:border-white/10">
              <TextScaleToggle />
              <LocaleSwitcher />
            </div>
          </div>
        </div>
      )}

      {paletteOpen && (
        <div
          className="fixed inset-0 z-50 flex items-start justify-center bg-black/55 p-4 pt-20 backdrop-blur-xs"
          onClick={closePalette}
        >
          <div
            ref={paletteDialogRef}
            role="dialog"
            aria-modal="true"
            aria-label="Workspace Command Palette"
            data-testid="app-shell-command-palette"
            className="w-full max-w-lg overflow-hidden rounded-[12px] border border-[#0F172A]/15 bg-white shadow-2xl dark:border-white/15 dark:bg-[#090D16]"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center gap-2 border-b border-[#0F172A]/10 px-4 py-3 dark:border-white/10">
              <input
                ref={searchInputRef}
                type="text"
                data-testid="app-shell-command-input"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                onKeyDown={handlePaletteKeyDown}
                placeholder="Type a workspace, channel, or setting..."
                className="w-full bg-transparent text-sm font-medium outline-none placeholder:text-[#0F172A]/45 dark:placeholder:text-white/45"
              />
              <button
                type="button"
                onClick={closePalette}
                className="rounded border border-[#0F172A]/15 px-2 py-0.5 text-[11px] font-bold opacity-70 hover:opacity-100 dark:border-white/15"
              >
                ESC
              </button>
            </div>
            <ul className="max-h-80 overflow-y-auto p-2">
              {filteredItems.length === 0 &&
              entityResults.length === 0 &&
              !entitySearching ? (
                <li className="px-3 py-6 text-center text-xs opacity-65">
                  No matching workspace or record found.
                </li>
              ) : (
                <>
                  {filteredItems.map((item, idx) => {
                    const isHighlighted = idx === highlightedIndex;
                    const isActive = item.id === activeId;
                    return (
                      <li key={item.id}>
                        <button
                          type="button"
                          data-testid={`command-item-${item.id}`}
                          onClick={() => handleSelectItem(item.id)}
                          onMouseEnter={() => setHighlightedIndex(idx)}
                          className={`flex w-full items-center justify-between rounded-[8px] px-3 py-2 text-left text-sm transition-colors ${
                            isHighlighted
                              ? "bg-[#0F766E] text-white"
                              : "hover:bg-[#F0FDFA] dark:hover:bg-[#1E293B]"
                          }`}
                        >
                          <span className="flex items-center gap-2 font-semibold">
                            {item.icon ? (
                              <span
                                aria-hidden="true"
                                className="shrink-0 opacity-85"
                              >
                                {item.icon}
                              </span>
                            ) : null}
                            <span>{item.label}</span>
                          </span>
                          <span
                            className={`text-[11px] font-bold uppercase ${
                              isHighlighted ? "text-white/85" : "opacity-55"
                            }`}
                          >
                            {isActive ? "Current" : (item.group ?? "Workspace")}
                          </span>
                        </button>
                      </li>
                    );
                  })}
                  {entitySearching ? (
                    <li className="px-3 py-2 text-[11px] font-semibold opacity-65">
                      Searching workspace records...
                    </li>
                  ) : null}
                  {entityResults.length > 0 ? (
                    <li className="mt-2 border-t border-[#0F172A]/10 px-3 pt-2 pb-1 text-[10px] font-extrabold tracking-wider uppercase opacity-55 dark:border-white/10">
                      Matching Records
                    </li>
                  ) : null}
                  {entityResults.map((hit, entityIdx) => {
                    const combinedIdx = filteredItems.length + entityIdx;
                    const isHighlighted = combinedIdx === highlightedIndex;
                    return (
                      <li key={`${hit.type}-${hit.id}`}>
                        <button
                          type="button"
                          data-testid={`command-entity-${hit.type}-${hit.id}`}
                          onClick={() => handleSelectEntity(hit)}
                          onMouseEnter={() => setHighlightedIndex(combinedIdx)}
                          className={`flex w-full items-center justify-between rounded-[8px] px-3 py-2 text-left text-sm transition-colors ${
                            isHighlighted
                              ? "bg-[#0F766E] text-white"
                              : "hover:bg-[#F0FDFA] dark:hover:bg-[#1E293B]"
                          }`}
                        >
                          <span className="min-w-0 truncate">
                            <span className="block truncate font-semibold">
                              {hit.title}
                            </span>
                            {hit.subtitle ? (
                              <span
                                className={`block truncate text-[11px] ${
                                  isHighlighted ? "text-white/85" : "opacity-65"
                                }`}
                              >
                                {hit.subtitle}
                              </span>
                            ) : null}
                          </span>
                          <span
                            className={`ml-2 shrink-0 rounded px-1.5 py-0.5 text-[10px] font-bold uppercase ${
                              isHighlighted
                                ? "bg-white/20 text-white"
                                : "bg-[#0F766E]/10 text-[#0F766E]"
                            }`}
                          >
                            {hit.type}
                          </span>
                        </button>
                      </li>
                    );
                  })}
                </>
              )}
            </ul>
          </div>
        </div>
      )}
    </div>
  );
}
