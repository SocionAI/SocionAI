"use client";

import {
  PublicComplianceLayout as SharedPublicComplianceLayout,
  type ComplianceNavLink,
} from "@socion/ui";
import Link from "next/link";
import React from "react";

const PARTNER_HEADER_LINKS: ComplianceNavLink[] = [
  { href: "/pricing", label: "Partner Tiers" },
  { href: "/security", label: "Security" },
  { href: "/privacy", label: "Privacy" },
  { href: "/terms", label: "Terms" },
  { href: "/status", label: "Status" },
  { href: "/contact", label: "Contact" },
];

const PARTNER_FOOTER_LINKS: ComplianceNavLink[] = [
  { href: "/privacy", label: "Privacy Policy" },
  { href: "/terms", label: "Partner Terms" },
  { href: "/refund-policy", label: "Payout & Refund Policy" },
  { href: "/data-deletion", label: "Data Deletion" },
  { href: "/acceptable-use", label: "Acceptable Use" },
  { href: "/cookies", label: "Cookie Policy" },
  { href: "/security", label: "Security" },
  { href: "/pricing", label: "Partner Tiers" },
  { href: "/about", label: "About" },
  { href: "/contact", label: "Contact" },
  { href: "/status", label: "Status" },
];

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
      brandTitle="SocionAI for Partners"
      signInLabel="Partner Sign In"
      footerDescription="SocionAI for Partners Network — Enterprise Business Growth Platform"
      headerLinks={PARTNER_HEADER_LINKS}
      footerLinks={PARTNER_FOOTER_LINKS}
      newsletterScope="partner"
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
