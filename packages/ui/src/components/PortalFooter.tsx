"use client";

import React from "react";
import { useBrand } from "./BrandContext";
import {
  NavigationFooter,
  type FooterGroup,
  type NewsletterPortalScope,
} from "./NavigationFooter";
import {
  DEFAULT_NEWSLETTER,
  resolvePortalFooterConfig,
  subscribeToPortalNewsletter,
} from "./PublicComplianceLayout";

const PORTAL_DEFAULT_GROUPS: Record<NewsletterPortalScope, FooterGroup[]> = {
  customer: [
    {
      title: "Product",
      links: [
        { href: "/features", label: "Features" },
        { href: "/integrations-overview", label: "Channel Integrations" },
        { href: "/ai-architecture", label: "AI Architecture" },
        { href: "/solutions", label: "Solutions" },
        { href: "/mobile-apps", label: "Mobile Apps" },
        { href: "/pricing", label: "Pricing" },
        { href: "/blog", label: "Blog" },
      ],
    },
    {
      title: "Trust & Status",
      links: [
        { href: "/security", label: "Security" },
        { href: "/status", label: "System Status" },
        { href: "/about", label: "About" },
        { href: "/contact", label: "Contact" },
      ],
    },
    {
      title: "Legal",
      links: [
        { href: "/privacy", label: "Privacy Policy" },
        { href: "/terms", label: "Terms & Conditions" },
        { href: "/refund-policy", label: "Refund Policy" },
        { href: "/data-deletion", label: "Data Deletion" },
        { href: "/acceptable-use", label: "Acceptable Use" },
        { href: "/cookies", label: "Cookie Policy" },
      ],
    },
  ],
  partner: [
    {
      title: "Partner Hub",
      links: [
        { href: "/", label: "Partner Portal" },
        { href: "/capabilities", label: "Capabilities" },
        { href: "/mobile-apps", label: "Mobile Apps" },
        { href: "/about", label: "About" },
        { href: "/pricing", label: "Pricing" },
        { href: "/contact", label: "Contact" },
        { href: "/status", label: "System Status" },
      ],
    },
    {
      title: "Trust",
      links: [
        { href: "/security", label: "Security" },
        { href: "/acceptable-use", label: "Acceptable Use" },
      ],
    },
    {
      title: "Legal",
      links: [
        { href: "/privacy", label: "Privacy Policy" },
        { href: "/terms", label: "Terms & Conditions" },
        { href: "/refund-policy", label: "Refund Policy" },
        { href: "/data-deletion", label: "Data Deletion" },
        { href: "/cookies", label: "Cookie Policy" },
      ],
    },
  ],
  admin: [
    {
      title: "Governance",
      links: [
        { href: "/", label: "Control Center" },
        { href: "/security-controls", label: "Security Controls" },
        { href: "/operations-scope", label: "Operations Scope" },
        { href: "/pricing", label: "Plans" },
        { href: "/about", label: "About" },
        { href: "/security", label: "Security" },
        { href: "/status", label: "System Status" },
        { href: "/contact", label: "Contact" },
      ],
    },
    {
      title: "Compliance",
      links: [
        { href: "/acceptable-use", label: "Acceptable Use" },
        { href: "/data-deletion", label: "Data Deletion" },
        { href: "/cookies", label: "Cookie Policy" },
      ],
    },
    {
      title: "Legal",
      links: [
        { href: "/privacy", label: "Privacy Policy" },
        { href: "/terms", label: "Terms & Conditions" },
        { href: "/refund-policy", label: "Refund Policy" },
      ],
    },
  ],
};

const PORTAL_DEFAULT_DESCRIPTIONS: Record<NewsletterPortalScope, string> = {
  customer: "SocionAI — Enterprise Business Growth & Marketing Automation Platform",
  partner: "SocionAI for Partners Network — Enterprise Business Growth Platform",
  admin: "SocionAI Platform Administration — Multi-Tenant Governance & Compliance",
};

export interface PortalFooterProps {
  portalScope: NewsletterPortalScope;
  brandTitle?: string | null;
  description?: string;
  groups?: FooterGroup[];
  fullWidth?: boolean;
  className?: string;
}

/**
 * Dynamic, live Admin-configured footer shared by authenticated Customer,
 * Partner, and Admin workspaces so the full portal footer stays visible
 * before and after login.
 */
export function PortalFooter({
  portalScope,
  brandTitle = "SocionAI",
  description,
  groups,
  fullWidth = true,
  className = "",
}: PortalFooterProps): React.ReactElement {
  const { brand } = useBrand();
  const resolved = resolvePortalFooterConfig(
    brand.navigation_schema,
    portalScope,
    groups ?? PORTAL_DEFAULT_GROUPS[portalScope],
  );

  return (
    <NavigationFooter
      fullWidth={fullWidth}
      className={className}
      brandTitle={
        resolved.brandTitle === undefined ? brandTitle : resolved.brandTitle
      }
      description={
        resolved.description ??
        description ??
        PORTAL_DEFAULT_DESCRIPTIONS[portalScope]
      }
      groups={resolved.groups}
      socialLinks={resolved.socialLinks}
      legalLinks={resolved.legalLinks}
      contactDetails={resolved.contactDetails}
      newsletter={
        resolved.newsletterEnabled
          ? {
              ...DEFAULT_NEWSLETTER,
              title: resolved.newsletterTitle,
              description: resolved.newsletterDescription,
              consentLabel: resolved.newsletterConsentLabel,
              portalScope,
              onSubmit: (email, scope) =>
                subscribeToPortalNewsletter(email, scope),
            }
          : undefined
      }
    />
  );
}
