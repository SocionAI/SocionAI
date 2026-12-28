"use client";

import React, { useState } from "react";
import { Button } from "./Button";

const MailIcon = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <rect x="2" y="4" width="20" height="16" rx="2" />
    <path d="m22 7-10 6L2 7" />
  </svg>
);

export interface FooterNavLink {
  href: string;
  label: string;
}

export interface FooterGroup {
  title: string;
  links: FooterNavLink[];
}

export interface FooterSocialLink {
  label: string;
  href: string;
  icon: React.ReactNode;
}

export interface FooterNewsletterProps {
  title: string;
  description: string;
  consentLabel: string;
  onSubmit: (email: string) => Promise<void>;
}

export interface NavigationFooterProps {
  brandTitle?: string;
  description?: string;
  groups: FooterGroup[];
  fullWidth?: boolean;
  renderLink?: (
    item: FooterNavLink & { className?: string },
  ) => React.ReactNode;
  socialLinks?: FooterSocialLink[];
  newsletter?: FooterNewsletterProps;
  className?: string;
}

export function NavigationFooter({
  brandTitle = "SocionAI",
  description = "SocionAI — Enterprise Business Growth & Marketing Automation Platform",
  groups,
  fullWidth = false,
  renderLink,
  socialLinks = [],
  newsletter,
  className = "",
}: NavigationFooterProps): React.ReactElement {
  const [openGroups, setOpenGroups] = useState<Record<string, boolean>>({});
  const [email, setEmail] = useState("");
  const [consent, setConsent] = useState(false);
  const [subscribeState, setSubscribeState] = useState<"idle" | "busy" | "done" | "error">("idle");

  const toggleGroup = (title: string): void => {
    setOpenGroups((prev) => ({ ...prev, [title]: !prev[title] }));
  };

  const submitNewsletter = async (): Promise<void> => {
    if (!newsletter || !email.trim() || !consent || subscribeState === "busy") return;
    setSubscribeState("busy");
    try {
      await newsletter.onSubmit(email.trim());
      setEmail("");
      setSubscribeState("done");
    } catch {
      setSubscribeState("error");
    }
  };

  const linkNode = (item: FooterNavLink, classNameStr?: string): React.ReactNode =>
    renderLink ? (
      renderLink({ ...item, className: classNameStr })
    ) : (
      <a key={item.href} href={item.href} className={classNameStr}>
        {item.label}
      </a>
    );

  return (
    <footer
      className={`border-t border-[#CBD5E1] bg-white py-8 text-xs dark:border-[#334155] dark:bg-[#090D16] ${className}`}
    >
      <div
        className={`grid w-full grid-cols-1 gap-x-8 gap-y-8 px-4 sm:px-6 sm:grid-cols-2 lg:grid-cols-[minmax(0,1.5fr)_repeat(auto-fit,minmax(10rem,1fr))] lg:px-10 ${
          fullWidth ? "" : "mx-auto max-w-7xl"
        }`}
      >
        <div className="space-y-2">
          <div className="flex items-center gap-2.5">
            <svg viewBox="0 0 40 40" className="h-9 w-9" fill="none" aria-hidden="true">
              <rect width="40" height="40" rx="10" fill="#0F766E" />
              <circle cx="20" cy="20" r="11" stroke="#FFFFFF" strokeWidth="2.2" strokeDasharray="24 8" />
              <circle cx="20" cy="20" r="6" stroke="#5EEAD4" strokeWidth="2.2" />
              <circle cx="20" cy="20" r="3" fill="#FFFFFF" />
            </svg>
            <div className="flex flex-col leading-none">
              <span className="text-base font-bold tracking-tight text-[#0F172A] dark:text-white">SocionAI</span>
              <span className="text-[10px] font-medium tracking-wide text-[#475569] dark:text-[#94A3B8]">
                Social Media Marketing AI
              </span>
            </div>
          </div>
          <p className="font-bold text-[#0F172A] dark:text-white">{brandTitle}</p>
          <p className="text-[#475569] dark:text-[#94A3B8]">{description}</p>
        </div>
        {groups.map((group) => {
          const isOpen = Boolean(openGroups[group.title]);
          const panelId = `footer-group-${group.title.toLowerCase().replace(/[^a-z0-9]+/g, "-")}`;
          return (
            <div
              key={group.title}
              className="border-t border-[#CBD5E1]/70 pt-2 md:border-t-0 md:pt-0 dark:border-[#334155]/70"
            >
              <button
                type="button"
                aria-expanded={isOpen}
                aria-controls={panelId}
                onClick={() => toggleGroup(group.title)}
                className="flex min-h-11 w-full items-center justify-between text-left font-bold tracking-wider uppercase text-[#0F172A]/80 focus-visible:outline-2 focus-visible:outline-[#0F766E] md:hidden dark:text-white/80"
              >
                <span>{group.title}</span>
                <svg
                  aria-hidden="true"
                  viewBox="0 0 24 24"
                  className={`h-4 w-4 transition-transform duration-200 ${isOpen ? "rotate-180" : ""}`}
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                >
                  <path d="m6 9 6 6 6-6" />
                </svg>
              </button>
              <p className="hidden font-bold tracking-wider uppercase text-[#0F172A]/65 md:mb-2 md:block dark:text-white/65">
                {group.title}
              </p>
              <nav
                id={panelId}
                aria-label={`${group.title} links`}
                className={`${isOpen ? "flex" : "hidden"} flex-col gap-1.5 pb-2 md:flex md:pb-0`}
              >
                {group.links.map((item) => (
                  <React.Fragment key={item.href}>
                    {linkNode(
                      item,
                      "inline-flex min-h-9 items-center hover:text-[#0F766E] focus-visible:outline-2 focus-visible:outline-[#0F766E] md:min-h-0 dark:hover:text-[#2DD4BF]",
                    )}
                  </React.Fragment>
                ))}
              </nav>
            </div>
          );
        })}

        {(socialLinks.length > 0 || newsletter) && (
          <div className="flex flex-col gap-4">
            {newsletter ? (
              <div className="space-y-2.5">
                <p className="text-sm font-bold text-[#0F172A] dark:text-white">{newsletter.title}</p>
                <p className="text-xs text-[#475569] dark:text-[#94A3B8]">{newsletter.description}</p>
                <form
                  className="flex flex-wrap gap-2"
                  onSubmit={(event) => {
                    event.preventDefault();
                    void submitNewsletter();
                  }}
                >
                  <label className="sr-only" htmlFor="footer-newsletter-email">Email address</label>
                  <input
                    id="footer-newsletter-email"
                    type="email"
                    required
                    autoComplete="email"
                    value={email}
                    onChange={(event) => setEmail(event.target.value)}
                    placeholder="you@company.com"
                    className="min-h-11 w-full min-w-[10rem] flex-1 rounded-md border border-[#CBD5E1] px-3 py-2 text-xs dark:border-[#334155] dark:bg-[#111827]"
                  />
                  <Button
                    type="submit"
                    disabled={!consent}
                    loading={subscribeState === "busy"}
                    loadingLabel="Subscribing"
                    icon={MailIcon}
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
                  <p role="status" className="text-xs text-[#0F766E] dark:text-[#2DD4BF]">Thanks — check your inbox to confirm.</p>
                )}
                {subscribeState === "error" && (
                  <p role="alert" className="text-xs text-red-600 dark:text-red-400">Subscription failed. Try again.</p>
                )}
              </div>
            ) : null}

            {socialLinks.length > 0 ? (
              <div className="flex flex-wrap items-center gap-2.5" aria-label="Social media links">
                {socialLinks.map((link) => (
                  <a
                    key={link.label}
                    href={link.href}
                    aria-label={link.label}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-full border border-[#CBD5E1] text-[#0F766E] transition-colors hover:bg-[#F0FDFA] focus-visible:outline-2 focus-visible:outline-[#0F766E] dark:border-[#334155] dark:text-[#2DD4BF] dark:hover:bg-white/10"
                  >
                    {link.icon}
                  </a>
                ))}
              </div>
            ) : null}
          </div>
        )}

        <div className="col-span-full space-y-1.5 border-t border-[#CBD5E1] pt-5 text-[#475569] dark:border-[#334155] dark:text-[#94A3B8]">
          <p>
            &copy; {new Date().getFullYear()} SocionAI. All rights reserved.
          </p>
          <p className="text-[11px] leading-relaxed">
            Google, Google Business Profile, Google Analytics, Google Ads, YouTube, Meta, Facebook,
            Instagram, LinkedIn, X (Twitter), WhatsApp, Pinterest, and TikTok are trademarks of
            their respective owners. SocionAI is not affiliated with, endorsed by, or sponsored by
            these companies.
          </p>
        </div>
      </div>
    </footer>
  );
}
