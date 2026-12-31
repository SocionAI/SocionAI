"use client";

import {
  BrandLogo,
  PublicComplianceLayout as SharedPublicComplianceLayout,
  type ComplianceFooterGroup,
  type ComplianceNavLink,
} from "@socion/ui";
import Link from "next/link";
import React from "react";
import { SiteHeader } from "@/components/SiteHeader";
import { customerFooterGroups } from "@/lib/site-footer";

const CUSTOMER_HEADER_LINKS: ComplianceNavLink[] = [
  { href: "/features", label: "Features" },
  { href: "/solutions", label: "Solutions" },
  { href: "/pricing", label: "Pricing" },
  { href: "/security", label: "Security" },
  { href: "/privacy", label: "Privacy" },
  { href: "/terms", label: "Terms" },
  { href: "/status", label: "Status" },
  { href: "/contact", label: "Contact" },
];

const CUSTOMER_FOOTER_GROUPS: ComplianceFooterGroup[] = customerFooterGroups();

const CUSTOMER_FOOTER_LINKS: ComplianceNavLink[] =
  CUSTOMER_FOOTER_GROUPS.flatMap((group) => group.links);

export function PublicComplianceLayout({
  title,
  eyebrow,
  lastUpdated = "December 26, 2026",
  children,
}: {
  title: string;
  eyebrow: string;
  lastUpdated?: string;
  children: React.ReactNode;
}): React.ReactElement {
  return (
    <SharedPublicComplianceLayout
      title={title}
      eyebrow={eyebrow}
      lastUpdated={lastUpdated}
      brandTitle="SocionAI"
      brandNode={
        <Link
          href="/"
          aria-label="SocionAI Workspace Home"
          className="inline-flex items-center rounded-md focus-visible:outline-2 focus-visible:outline-[var(--brand-primary)]"
        >
          <BrandLogo size="standard" />
        </Link>
      }
      signInLabel="Portal Sign In"
      header={<SiteHeader />}
      footerDescription="AI marketing, social publishing, business profiles, CRM, and analytics for growing businesses."
      headerLinks={CUSTOMER_HEADER_LINKS}
      footerLinks={CUSTOMER_FOOTER_LINKS}
      footerGroups={CUSTOMER_FOOTER_GROUPS}
      fullWidthFooter={true}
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
    >
      {children}
    </SharedPublicComplianceLayout>
  );
}
