/** Customer-only presentation contracts shared by web, Android and iOS. */
export type CustomerThemePreference = "light" | "dark" | "system";

export const CUSTOMER_PRIMARY_NAVIGATION = [
  { id: "home", label: "Home", webTab: "dashboard", mobileTab: "dashboard" },
  { id: "studio", label: "Studio", webTab: "ai_studio", mobileTab: "studio" },
  { id: "inbox", label: "Inbox", webTab: "inbox", mobileTab: "inbox" },
  { id: "calendar", label: "Calendar", webTab: "calendar", mobileTab: "calendar" },
  { id: "more", label: "More", webTab: null, mobileTab: "more" },
] as const;

export type CustomerPrimaryDestination = (typeof CUSTOMER_PRIMARY_NAVIGATION)[number]["id"];

export const CUSTOMER_EXPERIENCE_TOKENS = {
  light: {
    scheme: "light", primary: "#0F766E", primaryHover: "#115E59",
    primarySoft: "#F0FDFA", onPrimary: "#FFFFFF", secondary: "#0D9488",
    secondarySoft: "#CCFBF1", canvas: "#F8FAFC", surface: "#FFFFFF",
    surfaceMuted: "#F1F5F9", surfaceHover: "#E2E8F0", border: "#CBD5E1",
    borderStrong: "#94A3B8", textPrimary: "#0F172A", textSecondary: "#334155",
    textMuted: "#475569", success: "#047857", successSoft: "#D1FAE5",
    warning: "#92400E", warningSoft: "#FEF3C7", danger: "#B91C1C",
    dangerSoft: "#FEE2E2", white: "#FFFFFF", focusRing: "#0F766E",
  },
  dark: {
    scheme: "dark", primary: "#14B8A6", primaryHover: "#2DD4BF",
    primarySoft: "#042F2E", onPrimary: "#042F2E", secondary: "#2DD4BF",
    secondarySoft: "#134E4A", canvas: "#090D16", surface: "#111827",
    surfaceMuted: "#1E293B", surfaceHover: "#334155", border: "#334155",
    borderStrong: "#64748B", textPrimary: "#F8FAFC", textSecondary: "#CBD5E1",
    textMuted: "#94A3B8", success: "#6EE7B7", successSoft: "#064E3B",
    warning: "#FCD34D", warningSoft: "#78350F", danger: "#FCA5A5",
    dangerSoft: "#7F1D1D", white: "#FFFFFF", focusRing: "#2DD4BF",
  },
  spacing: { xs: 4, sm: 8, md: 12, lg: 16, xl: 24, xxl: 32, section: 40 },
  radii: { sm: 4, md: 8, lg: 12, xl: 16, pill: 9999 },
  layout: {
    minTouchTarget: 48, footerHeight: 64, sidebarWidth: 248,
    sidebarCollapsedWidth: 72, contentMaxWidth: 1600,
    desktopBreakpoint: 1024, desktopMinHeight: 512,
  },
} as const;
