import { CUSTOMER_EXPERIENCE_TOKENS } from "@socion/ts-types";

export type MobileColorScheme = "light" | "dark";

export interface SocionThemePalette {
  scheme: MobileColorScheme;
  primary: string;
  primaryHover: string;
  primarySoft: string;
  secondary: string;
  secondarySoft: string;
  canvas: string;
  surface: string;
  surfaceMuted: string;
  border: string;
  textPrimary: string;
  textSecondary: string;
  textMuted: string;
  success: string;
  successSoft: string;
  warning: string;
  warningSoft: string;
  danger: string;
  dangerSoft: string;
  white: string;
  onPrimary?: string;
}

export const SOCION_LIGHT_PALETTE: SocionThemePalette = {
  scheme: "light",
  primary: "#0F766E",
  primaryHover: "#115E59",
  primarySoft: "#F0FDFA",
  secondary: "#0D9488",
  secondarySoft: "#CCFBF1",
  canvas: "#F8FAFC",
  surface: "#FFFFFF",
  surfaceMuted: "#F1F5F9",
  border: "#CBD5E1",
  textPrimary: "#0F172A",
  textSecondary: "#334155",
  textMuted: "#64748B",
  success: "#059669",
  successSoft: "#D1FAE5",
  warning: "#D97706",
  warningSoft: "#FEF3C7",
  danger: "#DC2626",
  dangerSoft: "#FEE2E2",
  white: "#FFFFFF",
};

export const SOCION_DARK_PALETTE: SocionThemePalette = {
  scheme: "dark",
  primary: "#14B8A6",
  primaryHover: "#2DD4BF",
  primarySoft: "#042F2E",
  secondary: "#0D9488",
  secondarySoft: "#134E4A",
  canvas: "#090D16",
  surface: "#111827",
  surfaceMuted: "#1E293B",
  border: "#334155",
  textPrimary: "#F8FAFC",
  textSecondary: "#CBD5E1",
  textMuted: "#94A3B8",
  success: "#10B981",
  successSoft: "#064E3B",
  warning: "#F59E0B",
  warningSoft: "#78350F",
  danger: "#EF4444",
  dangerSoft: "#7F1D1D",
  white: "#FFFFFF",
};

export function getSocionTheme(scheme: MobileColorScheme = "light"): SocionThemePalette {
  return scheme === "dark" ? SOCION_DARK_PALETTE : SOCION_LIGHT_PALETTE;
}

/** Customer-only tokens; legacy persona themes remain compatible. */
export function getCustomerTheme(scheme: MobileColorScheme): SocionThemePalette {
  return CUSTOMER_EXPERIENCE_TOKENS[scheme];
}

export const SOCION_SPACING = {
  xs: 4,
  sm: 8,
  md: 12,
  lg: 16,
  xl: 24,
} as const;

export const SOCION_RADII = {
  sm: 6,
  md: 8,
  lg: 12,
  xl: 16,
  pill: 999,
} as const;
