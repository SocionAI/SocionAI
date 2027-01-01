import { useCallback, useEffect, useState } from "react";
import { AppState, type AppStateStatus } from "react-native";
import type { MobilePersona } from "../apiClient";

export interface MobileFooterLink {
  label: string;
  href: string;
  icon?: string;
}

export interface MobileFooterGroup {
  title: string;
  links: MobileFooterLink[];
}

export interface MobileSocialLink {
  label: string;
  href: string;
  icon: string;
  enabled: boolean;
  order: number;
}

export interface MobileNewsletterConfig {
  enabled: boolean;
  title: string;
  description: string;
  consentLabel: string;
}

export interface MobileResolvedFooterConfig {
  brandTitle: string;
  description: string;
  groups: MobileFooterGroup[];
  legalLinks: MobileFooterLink[];
  socialLinks: MobileSocialLink[];
  contact: {
    email?: string;
    phone?: string;
    address?: string;
  };
  newsletter: MobileNewsletterConfig;
}

export interface MobileBrandBootstrap {
  productName: string;
  tagline: string;
  description: string;
  brandVersion: number;
  footer: MobileResolvedFooterConfig;
  loading: boolean;
  refresh: () => Promise<void>;
}

const DEFAULT_FOOTER_DESCRIPTIONS: Record<MobilePersona, string> = {
  customer: "SocionAI — Enterprise Business Growth & Marketing Automation Platform",
  partner: "SocionAI for Partners Network — Agencies, Vendors & Service Providers",
  admin: "SocionAI Platform Administration — Multi-Tenant Governance & Compliance",
};

const DEFAULT_FOOTER_TITLES: Record<MobilePersona, string> = {
  customer: "SocionAI",
  partner: "SocionAI for Partners",
  admin: "SocionAI Platform Administration",
};

const DEFAULT_FOOTER_GROUPS: Record<MobilePersona, MobileFooterGroup[]> = {
  customer: [
    {
      title: "Product",
      links: [
        { label: "Features", href: "/features" },
        { label: "Channel Integrations", href: "/integrations-overview" },
        { label: "AI Architecture", href: "/ai-architecture" },
        { label: "Solutions", href: "/solutions" },
        { label: "Mobile Apps", href: "/mobile-apps" },
        { label: "Pricing", href: "/pricing" },
        { label: "Blog", href: "/blog" },
      ],
    },
    {
      title: "Trust & Status",
      links: [
        { label: "Security", href: "/security" },
        { label: "System Status", href: "/status" },
        { label: "About", href: "/about" },
        { label: "Contact", href: "/contact" },
      ],
    },
    {
      title: "Legal",
      links: [
        { label: "Privacy Policy", href: "/privacy" },
        { label: "Terms & Conditions", href: "/terms" },
        { label: "Refund Policy", href: "/refund-policy" },
        { label: "Data Deletion", href: "/data-deletion" },
        { label: "Acceptable Use", href: "/acceptable-use" },
        { label: "Cookie Policy", href: "/cookies" },
      ],
    },
  ],
  partner: [
    {
      title: "Partner Hub",
      links: [
        { label: "Capabilities", href: "/capabilities" },
        { label: "Mobile Apps", href: "/mobile-apps" },
        { label: "About", href: "/about" },
        { label: "Pricing", href: "/pricing" },
        { label: "Contact", href: "/contact" },
        { label: "System Status", href: "/status" },
      ],
    },
    {
      title: "Trust",
      links: [
        { label: "Security", href: "/security" },
        { label: "Acceptable Use", href: "/acceptable-use" },
      ],
    },
    {
      title: "Legal",
      links: [
        { label: "Privacy Policy", href: "/privacy" },
        { label: "Terms & Conditions", href: "/terms" },
        { label: "Refund Policy", href: "/refund-policy" },
        { label: "Data Deletion", href: "/data-deletion" },
        { label: "Cookie Policy", href: "/cookies" },
      ],
    },
  ],
  admin: [
    {
      title: "Governance",
      links: [
        { label: "Security Controls", href: "/security-controls" },
        { label: "Operations Scope", href: "/operations-scope" },
        { label: "Plans", href: "/pricing" },
        { label: "About", href: "/about" },
        { label: "Security", href: "/security" },
        { label: "System Status", href: "/status" },
        { label: "Contact", href: "/contact" },
      ],
    },
    {
      title: "Compliance",
      links: [
        { label: "Acceptable Use", href: "/acceptable-use" },
        { label: "Data Deletion", href: "/data-deletion" },
        { label: "Cookie Policy", href: "/cookies" },
      ],
    },
    {
      title: "Legal",
      links: [
        { label: "Privacy Policy", href: "/privacy" },
        { label: "Terms & Conditions", href: "/terms" },
        { label: "Refund Policy", href: "/refund-policy" },
      ],
    },
  ],
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

const LEGACY_HASH_ROUTE_MAP: Record<string, string> = {
  "/#mobile-apps": "/mobile-apps",
  "/#integrations": "/integrations-overview",
  "/#architecture": "/ai-architecture",
  "/#partner-features": "/capabilities",
  "/#partner-mobile": "/mobile-apps",
  "/#security-posture": "/security-controls",
  "/#operations-scope": "/operations-scope",
};

function asLinks(value: unknown): MobileFooterLink[] {
  if (!Array.isArray(value)) return [];
  const links: MobileFooterLink[] = [];
  for (const item of value) {
    if (!isRecord(item)) continue;
    const label = typeof item.label === "string" ? item.label.trim() : "";
    const rawHref = typeof item.href === "string" ? item.href.trim() : "";
    const href = LEGACY_HASH_ROUTE_MAP[rawHref] ?? rawHref;
    if (!label || !href) continue;
    links.push({
      label,
      href,
      icon: typeof item.icon === "string" ? item.icon : undefined,
    });
  }
  return links;
}

export function resolveMobileFooterConfig(
  navigationSchema: Record<string, unknown> | undefined,
  persona: MobilePersona,
): MobileResolvedFooterConfig {
  const footerRoot = isRecord(navigationSchema?.footer) ? navigationSchema.footer : undefined;
  const scoped = isRecord(footerRoot?.[persona]) ? footerRoot[persona] : undefined;

  const groups: MobileFooterGroup[] = Array.isArray(scoped?.groups)
    ? scoped.groups
        .filter(isRecord)
        .map((g) => ({
          title: typeof g.title === "string" ? g.title.trim() : "",
          links: asLinks(g.links),
        }))
        .filter((g) => g.title.length > 0 && g.links.length > 0)
    : DEFAULT_FOOTER_GROUPS[persona];

  const socialLinks: MobileSocialLink[] = Array.isArray(scoped?.social_links)
    ? scoped.social_links
        .filter(isRecord)
        .map((item, idx) => ({
          label: typeof item.label === "string" ? item.label.trim() : "",
          href: typeof item.href === "string" ? item.href.trim() : "",
          icon: typeof item.icon === "string" ? item.icon : "globe",
          enabled: item.enabled !== false,
          order: typeof item.order === "number" ? item.order : idx + 1,
        }))
        .filter((item) => item.enabled && item.label.length > 0 && /^https?:\/\//i.test(item.href))
        .sort((a, b) => a.order - b.order)
    : [];

  const newsletterRaw = isRecord(scoped?.newsletter) ? scoped.newsletter : undefined;
  const newsletterEnabled =
    scoped?.newsletter_enabled !== false && newsletterRaw?.enabled !== false;

  const contactRaw = isRecord(scoped?.contact) ? scoped.contact : undefined;

  return {
    brandTitle:
      typeof scoped?.brand_title === "string" && scoped.brand_title.trim()
        ? scoped.brand_title.trim()
        : DEFAULT_FOOTER_TITLES[persona],
    description:
      typeof scoped?.description === "string" && scoped.description.trim()
        ? scoped.description.trim()
        : DEFAULT_FOOTER_DESCRIPTIONS[persona],
    groups,
    legalLinks: asLinks(scoped?.legal_links),
    socialLinks,
    contact: {
      email: typeof contactRaw?.email === "string" ? contactRaw.email : undefined,
      phone: typeof contactRaw?.phone === "string" ? contactRaw.phone : undefined,
      address: typeof contactRaw?.address === "string" ? contactRaw.address : undefined,
    },
    newsletter: {
      enabled: newsletterEnabled,
      title:
        typeof newsletterRaw?.title === "string" && newsletterRaw.title.trim()
          ? newsletterRaw.title.trim()
          : "Subscribe to our newsletter",
      description:
        typeof newsletterRaw?.description === "string" && newsletterRaw.description.trim()
          ? newsletterRaw.description.trim()
          : "Get product updates, platform news, and operational notices.",
      consentLabel:
        typeof newsletterRaw?.consent_label === "string" && newsletterRaw.consent_label.trim()
          ? newsletterRaw.consent_label.trim()
          : "I agree to receive email updates and can unsubscribe anytime.",
    },
  };
}

/**
 * Fetches Admin-published branding and portal-scoped footer settings from
 * `/api/v1/public/bootstrap` on mount and whenever the mobile app returns to foreground.
 */
export function useMobileBrandBootstrap(
  apiBaseUrl: string,
  persona: MobilePersona,
): MobileBrandBootstrap {
  const [productName, setProductName] = useState("SocionAI");
  const [tagline, setTagline] = useState(
    "Enterprise Agentic AI for Social Marketing & Revenue Growth",
  );
  const [description, setDescription] = useState(DEFAULT_FOOTER_DESCRIPTIONS[persona]);
  const [brandVersion, setBrandVersion] = useState(1);
  const [navigationSchema, setNavigationSchema] = useState<Record<string, unknown>>({});
  const [loading, setLoading] = useState(false);

  const refresh = useCallback(async (): Promise<void> => {
    setLoading(true);
    try {
      const normalized = apiBaseUrl.replace(/\/$/, "");
      const res = await fetch(`${normalized}/api/v1/public/bootstrap`, {
        method: "GET",
        cache: "no-store",
        headers: { Accept: "application/json" },
      });
      if (!res.ok) return;
      const body = (await res.json()) as {
        data?: {
          product_name?: string;
          tagline?: string;
          description?: string;
          brand_version?: number;
          navigation_schema?: Record<string, unknown>;
        };
      };
      if (body.data?.product_name) setProductName(body.data.product_name);
      if (body.data?.tagline) setTagline(body.data.tagline);
      if (body.data?.description) setDescription(body.data.description);
      if (typeof body.data?.brand_version === "number") setBrandVersion(body.data.brand_version);
      if (isRecord(body.data?.navigation_schema)) setNavigationSchema(body.data.navigation_schema);
    } catch {
      // Offline / unreachable backend keeps safe SocionAI defaults
    } finally {
      setLoading(false);
    }
  }, [apiBaseUrl]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  useEffect(() => {
    const subscription = AppState.addEventListener("change", (nextState: AppStateStatus) => {
      if (nextState === "active") {
        void refresh();
      }
    });
    return () => subscription.remove();
  }, [refresh]);

  return {
    productName,
    tagline,
    description,
    brandVersion,
    footer: resolveMobileFooterConfig(navigationSchema, persona),
    loading,
    refresh,
  };
}
