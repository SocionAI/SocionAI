"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { apiRequest } from "../api-client";

export interface BrandBootstrapConfig {
  product_name: string;
  short_name: string;
  tagline: string;
  description: string;
  logo_light_url?: string | null;
  logo_dark_url?: string | null;
  favicon_url?: string | null;
  app_icon_url?: string | null;
  login_banner_url?: string | null;
  support_email: string;
  palette_tokens: Record<string, string>;
  typography_tokens: Record<string, string>;
  component_styles: Record<string, unknown>;
  navigation_schema: Record<string, unknown>;
  custom_css?: string | null;
  is_white_labeled: boolean;
  brand_version: number;
}

const DEFAULT_SUPPORT_EMAIL =
  (typeof process !== "undefined" ? process.env.NEXT_PUBLIC_SUPPORT_EMAIL : undefined) ?? "";

const DEFAULT_BRAND: BrandBootstrapConfig = {
  product_name: "SocionAI",
  short_name: "Socion",
  tagline: "Enterprise Agentic AI for Social Marketing & Revenue Growth",
  description:
    "Autonomous multi-agent social marketing, omnichannel CRM, cloud telephony, and revenue operations platform.",
  support_email: DEFAULT_SUPPORT_EMAIL,
  palette_tokens: {
    primary: "#0F766E",
    primary_dark: "#0D9488",
    secondary: "#0F172A",
    accent: "#2DD4BF",
    canvas_light: "#F8FAFC",
    canvas_dark: "#090D16",
    surface_light: "#FFFFFF",
    surface_dark: "#111827",
  },
  typography_tokens: {
    heading_font: "Plus Jakarta Sans",
    body_font: "Inter",
    mono_font: "JetBrains Mono",
  },
  component_styles: {
    button_radius: "8px",
    card_radius: "12px",
    sidebar_style: "slate-navy",
    default_theme: "system",
  },
  navigation_schema: {},
  is_white_labeled: false,
  brand_version: 1,
};

export const BRAND_SYNC_CHANNEL = "socionai-brand-sync";
const BRAND_SYNC_STORAGE_KEY = "socionai:brand-sync-ts";

/**
 * Broadcasts that Admin published or rolled back brand/footer configuration so
 * other open tabs on the same origin refresh `/api/v1/public/bootstrap`.
 */
export function notifyBrandConfigUpdated(version?: number): void {
  if (typeof window === "undefined") return;
  const payload = { version: version ?? Date.now(), updatedAt: Date.now() };
  try {
    if (typeof BroadcastChannel !== "undefined") {
      const channel = new BroadcastChannel(BRAND_SYNC_CHANNEL);
      channel.postMessage(payload);
      channel.close();
    }
  } catch {
    // BroadcastChannel unavailable in older browsers or test sandboxes
  }
  try {
    window.localStorage.setItem(BRAND_SYNC_STORAGE_KEY, JSON.stringify(payload));
  } catch {
    // Storage may be disabled in private contexts
  }
}

interface BrandContextValue {
  brand: BrandBootstrapConfig;
  refreshBrand: () => Promise<void>;
  brandLoading: boolean;
  lastSyncedAt: string | null;
}

const BrandContext = createContext<BrandContextValue>({
  brand: DEFAULT_BRAND,
  refreshBrand: async () => {},
  brandLoading: false,
  lastSyncedAt: null,
});

export function BrandProvider({
  children,
  initialBrand,
}: {
  children: React.ReactNode;
  initialBrand?: Partial<BrandBootstrapConfig>;
}): React.ReactElement {
  const [brand, setBrand] = useState<BrandBootstrapConfig>({
    ...DEFAULT_BRAND,
    ...initialBrand,
  });
  const [brandLoading, setBrandLoading] = useState(false);
  const [lastSyncedAt, setLastSyncedAt] = useState<string | null>(null);

  const refreshBrand = useCallback(async () => {
    setBrandLoading(true);
    try {
      const res = await apiRequest<BrandBootstrapConfig>("/api/v1/public/bootstrap", {
        cache: "no-store",
      });
      if (res?.data?.product_name) {
        setBrand({ ...DEFAULT_BRAND, ...res.data });
        setLastSyncedAt(new Date().toISOString());
      }
    } catch {
      // Fall back to default SocionAI tokens when backend bootstrap is unavailable
    } finally {
      setBrandLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshBrand();
  }, [refreshBrand]);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const onFocus = (): void => {
      void refreshBrand();
    };
    const onVisibility = (): void => {
      if (document.visibilityState === "visible") {
        void refreshBrand();
      }
    };
    const onStorage = (event: StorageEvent): void => {
      if (event.key === BRAND_SYNC_STORAGE_KEY) {
        void refreshBrand();
      }
    };
    window.addEventListener("focus", onFocus);
    document.addEventListener("visibilitychange", onVisibility);
    window.addEventListener("storage", onStorage);

    let channel: BroadcastChannel | null = null;
    try {
      if (typeof BroadcastChannel !== "undefined") {
        channel = new BroadcastChannel(BRAND_SYNC_CHANNEL);
        channel.onmessage = () => {
          void refreshBrand();
        };
      }
    } catch {
      channel = null;
    }

    return () => {
      window.removeEventListener("focus", onFocus);
      document.removeEventListener("visibilitychange", onVisibility);
      window.removeEventListener("storage", onStorage);
      channel?.close();
    };
  }, [refreshBrand]);

  useEffect(() => {
    if (typeof document === "undefined") return;
    const root = document.documentElement;
    const p = brand.palette_tokens || {};
    const rawPrimary = p.primary?.trim();
    const isLegacyIndigo =
      rawPrimary?.toUpperCase() === "#4F46E5" || rawPrimary?.toUpperCase() === "#6366F1";
    if (rawPrimary && (!isLegacyIndigo || brand.is_white_labeled)) {
      root.style.setProperty("--socion-primary", rawPrimary);
    }
    const rawAccent = p.accent?.trim();
    if (rawAccent && (rawAccent.toUpperCase() !== "#0D9488" || brand.is_white_labeled)) {
      root.style.setProperty("--socion-accent", rawAccent);
    }
    if (p.secondary) root.style.setProperty("--socion-secondary", p.secondary);
  }, [brand]);

  return (
    <BrandContext.Provider value={{ brand, refreshBrand, brandLoading, lastSyncedAt }}>
      {children}
    </BrandContext.Provider>
  );
}

export function useBrand(): BrandContextValue {
  return useContext(BrandContext);
}
