"use client";

import React, { useState, useSyncExternalStore } from "react";

const emptySubscribe = (): (() => void) => () => {};
const getClientHydrated = (): boolean => true;
const getServerHydrated = (): boolean => false;
import { BrandLogo } from "./BrandLogo";
import { Button } from "./Button";
import { PublicNavigationIcon } from "./PublicNavigationIcon";

const MailIcon = (
  <svg
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth="2"
    strokeLinecap="round"
    strokeLinejoin="round"
  >
    <rect x="2" y="4" width="20" height="16" rx="2" />
    <path d="m22 7-10 6L2 7" />
  </svg>
);

export function configuredFooterLinkIcon(
  iconKey?: string,
  label?: string,
  href?: string,
): React.ReactNode {
  return <PublicNavigationIcon iconKey={iconKey} label={label} href={href} />;
}

export interface FooterNavLink {
  href: string;
  label: string;
  icon?: React.ReactNode;
}

export interface FooterGroup {
  title: string;
  icon?: React.ReactNode;
  links: FooterNavLink[];
}

export interface FooterSocialLink {
  label: string;
  href: string;
  icon: React.ReactNode;
}

export interface FooterContactDetails {
  email?: string;
  phone?: string;
  address?: string;
}

export type NewsletterPortalScope = "customer" | "partner" | "admin";

export interface FooterNewsletterProps {
  title: string;
  description: string;
  consentLabel: string;
  onSubmit: (
    email: string,
    portalScope: NewsletterPortalScope,
  ) => Promise<
    { status: "accepted" | "consent_required"; message?: string | null } | void
  >;
  portalScope: NewsletterPortalScope;
}

export interface NavigationFooterProps {
  brandTitle?: string | null;
  description?: string;
  copyrightText?: string;
  groups: FooterGroup[];
  fullWidth?: boolean;
  renderLink?: (
    item: FooterNavLink & { className?: string },
  ) => React.ReactNode;
  socialLinks?: FooterSocialLink[];
  legalLinks?: FooterNavLink[];
  contactDetails?: FooterContactDetails;
  newsletter?: FooterNewsletterProps;
  className?: string;
}

export function NavigationFooter({
  brandTitle = "SocionAI",
  description = "SocionAI — Enterprise Business Growth & Marketing Automation Platform",
  copyrightText,
  groups,
  fullWidth = true,
  renderLink,
  socialLinks = [],
  legalLinks = [],
  contactDetails,
  newsletter,
  className = "",
}: NavigationFooterProps): React.ReactElement {
  const hydrated = useSyncExternalStore(
    emptySubscribe,
    getClientHydrated,
    getServerHydrated,
  );
  const resolvedCopyrightText =
    copyrightText ??
    `© ${hydrated ? new Date().getFullYear() : new Date().getUTCFullYear()} SocionAI. All rights reserved.`;
  const [collapsedGroups, setCollapsedGroups] = useState<Record<string, boolean>>({});
  const [email, setEmail] = useState("");
  const [consent, setConsent] = useState(false);
  const [subscribeState, setSubscribeState] = useState<
    "idle" | "busy" | "done" | "error"
  >("idle");
  const [subscribeMessage, setSubscribeMessage] = useState("");

  const toggleGroup = (title: string): void => {
    setCollapsedGroups((prev) => ({ ...prev, [title]: !prev[title] }));
  };

  const submitNewsletter = async (): Promise<void> => {
    if (!newsletter || subscribeState === "busy") return;
    const trimmed = email.trim();
    if (!trimmed || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmed)) {
      setSubscribeState("error");
      setSubscribeMessage("Please enter a valid email address.");
      return;
    }
    if (!consent) {
      setSubscribeState("error");
      setSubscribeMessage("Please provide consent before subscribing.");
      return;
    }
    setSubscribeState("busy");
    setSubscribeMessage("");
    try {
      const result = await newsletter.onSubmit(trimmed, newsletter.portalScope);
      const resultStatus =
        result && "status" in result ? result.status : undefined;
      if (resultStatus === "consent_required") {
        setSubscribeState("error");
        setSubscribeMessage(
          (result && "message" in result && result.message) ||
            "Please provide consent before subscribing.",
        );
        return;
      }
      setEmail("");
      setSubscribeState("done");
      setSubscribeMessage(
        (result && "message" in result && result.message) ||
          "Thanks — your subscription request was accepted. Check your inbox for confirmation and unsubscribe details.",
      );
    } catch (err) {
      setSubscribeState("error");
      setSubscribeMessage(
        err instanceof Error && err.message
          ? err.message
          : "Subscription failed. Try again.",
      );
    }
  };

  const linkNode = (
    item: FooterNavLink,
    classNameStr?: string,
  ): React.ReactNode =>
    renderLink ? (
      renderLink({
        ...item,
        icon: item.icon ?? configuredFooterLinkIcon(undefined, item.label, item.href),
        className: classNameStr,
      })
    ) : (
      <a key={item.href} href={item.href} className={classNameStr}>
        {(
          item.icon ??
          configuredFooterLinkIcon(undefined, item.label, item.href)
        ) ? (
          <span
            className="mr-1.5 inline-flex h-3.5 w-3.5 items-center justify-center [&_svg]:h-full [&_svg]:w-full"
            aria-hidden="true"
          >
            {item.icon ?? configuredFooterLinkIcon(undefined, item.label, item.href)}
          </span>
        ) : null}
        {item.label}
      </a>
    );

  return (
    <footer
      data-testid="public-site-footer"
      className={`border-t border-[#CBD5E1] bg-white py-8 text-xs dark:border-[#334155] dark:bg-[#090D16] ${className}`}
    >
      <div
        className={`grid w-full grid-cols-1 gap-x-8 gap-y-8 px-4 sm:grid-cols-2 sm:px-6 xl:grid-cols-[1.4fr_repeat(3,minmax(0,1fr))_1.8fr] xl:px-10 ${
          fullWidth ? "" : "mx-auto max-w-7xl"
        }`}
      >
        <div className="space-y-2 sm:order-1 xl:order-none">
          <a
            href="/"
            aria-label="Home"
            data-testid="footer-brand-link"
            className="inline-flex items-center rounded-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0F766E]"
          >
            <BrandLogo size="standard" className="p-0" />
          </a>
          {brandTitle !== null && (
            <p className="font-bold text-[#0F172A] dark:text-white">
              {brandTitle}
            </p>
          )}
          <p className="text-[#475569] dark:text-[#94A3B8]">{description}</p>
          {contactDetails &&
          (contactDetails.email || contactDetails.phone || contactDetails.address) ? (
            <address className="space-y-1 not-italic text-[#475569] dark:text-[#94A3B8]">
              {contactDetails.email ? (
                <p className="flex items-center gap-1.5">
                  <span className="inline-flex h-4 w-4 items-center justify-center" aria-hidden="true">
                    {configuredFooterLinkIcon("mail", "Email")}
                  </span>
                  <a href={`mailto:${contactDetails.email}`} className="underline">
                    {contactDetails.email}
                  </a>
                </p>
              ) : null}
              {contactDetails.phone ? (
                <p className="flex items-center gap-1.5">
                  <span className="inline-flex h-4 w-4 items-center justify-center" aria-hidden="true">
                    {configuredFooterLinkIcon("phone", "Phone")}
                  </span>
                  <a
                    href={`tel:${contactDetails.phone.replace(/[^\d+]/g, "")}`}
                    className="underline"
                  >
                    {contactDetails.phone}
                  </a>
                </p>
              ) : null}
              {contactDetails.address ? (
                <p className="flex items-start gap-1.5">
                  <span className="mt-0.5 inline-flex h-4 w-4 shrink-0 items-center justify-center" aria-hidden="true">
                    {configuredFooterLinkIcon("pin", "Address")}
                  </span>
                  {contactDetails.address}
                </p>
              ) : null}
            </address>
          ) : null}
        </div>
        <div className="col-span-full grid grid-cols-2 gap-x-6 gap-y-5 sm:order-3 sm:grid-cols-3 xl:contents">
          {groups.map((group, groupIndex) => {
            const isOpen = !collapsedGroups[group.title];
            const isOddLast =
              groups.length % 2 === 1 && groupIndex === groups.length - 1;
            const panelId = `footer-group-${group.title.toLowerCase().replace(/[^a-z0-9]+/g, "-")}`;
            const groupIcon =
              group.icon ?? configuredFooterLinkIcon(undefined, group.title);
            return (
              <div
                key={group.title}
                className={`border-t border-[#CBD5E1]/70 pt-3 sm:border-t-0 sm:pt-0 dark:border-[#334155]/70 ${
                  isOddLast ? "col-span-2 sm:col-span-1" : ""
                }`}
              >
                <button
                  type="button"
                  aria-expanded={isOpen}
                  aria-controls={panelId}
                  onClick={() => toggleGroup(group.title)}
                  className="mb-1.5 flex min-h-9 w-full items-center justify-between text-left font-bold tracking-wider uppercase text-[#0F172A]/85 focus-visible:outline-2 focus-visible:outline-[#0F766E] sm:hidden dark:text-white/85"
                >
                  <span className="inline-flex items-center gap-2">
                    <span className="inline-flex h-4 w-4 shrink-0 items-center justify-center" aria-hidden="true">
                      {groupIcon}
                    </span>
                    {group.title}
                  </span>
                  <svg
                    aria-hidden="true"
                    viewBox="0 0 24 24"
                    className={`h-4 w-4 shrink-0 transition-transform duration-200 ${isOpen ? "rotate-180" : ""}`}
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  >
                    <path d="m6 9 6 6 6-6" />
                  </svg>
                </button>
                <p className="hidden items-center gap-2 font-bold tracking-wider uppercase text-[#0F172A]/65 sm:mb-2 sm:flex dark:text-white/65">
                  <span className="inline-flex h-4 w-4 shrink-0 items-center justify-center" aria-hidden="true">
                    {groupIcon}
                  </span>
                  {group.title}
                </p>
                <nav
                  id={panelId}
                  aria-label={`${group.title} links`}
                  className={`${
                    isOpen
                      ? isOddLast
                        ? "grid grid-cols-2 sm:flex"
                        : "flex"
                      : "hidden"
                  } flex-col gap-x-4 gap-y-1.5 pb-1 sm:flex sm:pb-0`}
                >
                  {group.links.map((item) => (
                    <React.Fragment key={item.href}>
                      {linkNode(
                        item,
                        "inline-flex min-h-9 items-center hover:text-[#0F766E] focus-visible:outline-2 focus-visible:outline-[#0F766E] sm:min-h-7 dark:hover:text-[#2DD4BF]",
                      )}
                    </React.Fragment>
                  ))}
                </nav>
              </div>
            );
          })}
        </div>

        {(socialLinks.length > 0 || newsletter) && (
          <div className="flex flex-col gap-4 sm:order-2 xl:order-none">
            {newsletter ? (
              <div className="space-y-2.5">
                <p className="text-sm font-bold text-[#0F172A] dark:text-white">
                  {newsletter.title}
                </p>
                <p className="text-xs text-[#475569] dark:text-[#94A3B8]">
                  {newsletter.description}
                </p>
                <form
                  noValidate
                  className="flex flex-col gap-2 min-[420px]:flex-row min-[420px]:flex-wrap"
                  onSubmit={(event) => {
                    event.preventDefault();
                    void submitNewsletter();
                  }}
                >
                  <label className="sr-only" htmlFor="footer-newsletter-email">
                    Email address
                  </label>
                  <input
                    id="footer-newsletter-email"
                    type="email"
                    required
                    autoComplete="email"
                    value={email}
                    onChange={(event) => {
                      setEmail(event.target.value);
                      if (subscribeState === "error") {
                        setSubscribeState("idle");
                        setSubscribeMessage("");
                      }
                    }}
                    placeholder="you@company.com"
                    aria-invalid={subscribeState === "error" || undefined}
                    className="min-h-11 w-full min-w-[10rem] flex-1 rounded-md border border-[#CBD5E1] px-3 py-2 text-xs dark:border-[#334155] dark:bg-[#111827]"
                  />
                  <Button
                    type="submit"
                    data-testid="footer-newsletter-submit"
                    disabled={!consent && email.trim().length === 0}
                    loading={subscribeState === "busy"}
                    loadingLabel="Subscribing"
                    icon={MailIcon}
                    className="w-full shrink-0 justify-center min-[420px]:w-auto"
                  >
                    {subscribeState === "busy" ? "Subscribing…" : "Subscribe"}
                  </Button>
                </form>
                <label className="flex items-start gap-2 text-xs text-[#475569] dark:text-[#94A3B8]">
                  <input
                    type="checkbox"
                    checked={consent}
                    onChange={(event) => setConsent(event.target.checked)}
                    className="mt-0.5"
                  />
                  <span>{newsletter.consentLabel}</span>
                </label>
                {subscribeState === "done" && (
                  <p
                    role="status"
                    data-testid="footer-newsletter-status"
                    className="text-xs text-[#0F766E] dark:text-[#2DD4BF]"
                  >
                    {subscribeMessage}
                  </p>
                )}
                {subscribeState === "error" && (
                  <p
                    role="alert"
                    data-testid="footer-newsletter-error"
                    className="text-xs text-red-600 dark:text-red-400"
                  >
                    {subscribeMessage || "Subscription failed. Try again."}
                  </p>
                )}
              </div>
            ) : null}
          </div>
        )}

        <div className="col-span-full space-y-2 border-t border-[#CBD5E1] pt-5 text-[#475569] sm:order-4 xl:order-none dark:border-[#334155] dark:text-[#94A3B8]">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
              <p suppressHydrationWarning>{resolvedCopyrightText}</p>
              {legalLinks.length > 0 ? (
                <nav
                  aria-label="Legal links"
                  className="flex flex-wrap items-center gap-x-3 gap-y-1"
                >
                  {legalLinks.map((item) => (
                    <React.Fragment key={`${item.href}:${item.label}`}>
                      {linkNode(
                        item,
                        "inline-flex items-center hover:text-[#0F766E] focus-visible:outline-2 focus-visible:outline-[#0F766E] dark:hover:text-[#2DD4BF]",
                      )}
                    </React.Fragment>
                  ))}
                </nav>
              ) : null}
            </div>
            {socialLinks.length > 0 ? (
              <div
                className="flex flex-wrap items-center gap-2"
                aria-label="Social media links"
              >
                {socialLinks.map((link) => (
                  <a
                    key={link.label}
                    href={link.href}
                    aria-label={link.label}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-[#CBD5E1] text-[#0F766E] transition-colors hover:bg-[#F0FDFA] focus-visible:outline-2 focus-visible:outline-[#0F766E] dark:border-[#334155] dark:text-[#2DD4BF] dark:hover:bg-white/10"
                  >
                    {link.icon}
                  </a>
                ))}
              </div>
            ) : null}
          </div>
        </div>
      </div>
    </footer>
  );
}
