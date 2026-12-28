import type { FooterGroup } from "@socion/ui";

/**
 * Footer navigation for the public Customer surfaces.
 *
 * Every link stays inside the Customer experience except the single, clearly
 * separated "Partner with us" entry point, which leaves for the independent Partner
 * Portal origin (see `.agents/rules/experience-separation.md`).
 */
export function customerFooterGroups(): FooterGroup[] {
  const partnerPortalUrl =
    process.env.NEXT_PUBLIC_PARTNER_PORTAL_URL ?? "http://localhost:3001";

  return [
    {
      title: "Product",
      links: [
        { href: "/features", label: "Features" },
        { href: "/solutions", label: "Solutions" },
        { href: "/pricing", label: "Pricing" },
        { href: "/#mobile-apps", label: "Mobile Apps" },
      ],
    },
    {
      title: "Company & Trust",
      links: [
        { href: "/about", label: "About" },
        { href: "/blog", label: "Blog" },
        { href: "/contact", label: "Contact" },
        { href: "/status", label: "System Status" },
        { href: "/security", label: "Security Trust Center" },
      ],
    },
    {
      title: "Partner Network",
      links: [{ href: partnerPortalUrl, label: "Partner with us" }],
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
  ];
}
