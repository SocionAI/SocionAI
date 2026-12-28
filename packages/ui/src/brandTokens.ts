/**
 * Central 3-tier palette and semantic tokens for the SocionAI commercial identity.
 * Light/Dark tokens preserve WCAG 2.2 AA contrast ratios (>= 4.5:1 text, >= 3:1 UI/focus).
 */
export const brandTokens = {
  light: {
    ink: "#0F172A",
    inkMuted: "#475569",
    accent: "#0F766E",
    accentHover: "#115E59",
    accentSoft: "#F0FDFA",
    secondary: "#0D9488",
    canvas: "#F8FAFC",
    surface: "#FFFFFF",
    surfaceMuted: "#F1F5F9",
    surfaceHover: "#E2E8F0",
    border: "#CBD5E1",
    borderStrong: "#94A3B8",
    success: "#059669",
    warning: "#D97706",
    danger: "#DC2626",
    focusRing: "#0F766E",
  },
  dark: {
    ink: "#F8FAFC",
    inkMuted: "#94A3B8",
    accent: "#14B8A6",
    accentHover: "#2DD4BF",
    accentSoft: "#042F2E",
    secondary: "#0D9488",
    canvas: "#090D16",
    surface: "#111827",
    surfaceMuted: "#1E293B",
    surfaceHover: "#334155",
    border: "#334155",
    borderStrong: "#475569",
    success: "#10B981",
    warning: "#F59E0B",
    danger: "#EF4444",
    focusRing: "#2DD4BF",
  },
} as const;

export type BrandThemeMode = keyof typeof brandTokens;
