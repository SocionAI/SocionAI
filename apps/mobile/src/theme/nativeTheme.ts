import { useColorScheme } from "react-native";
import * as SecureStore from "expo-secure-store";
import { create } from "zustand";

/** Shared native semantic tokens mirror the GBS AI web theme, without DOM imports. */
export const nativeTokens = {
  space: { xs: 4, sm: 8, md: 12, lg: 16, xl: 24, xxl: 32 },
  radius: { control: 8, surface: 12 },
  font: { caption: 12, body: 14, section: 18, title: 24 },
  weight: { regular: "400", medium: "600", strong: "700" },
  controlHeight: 48,
  borderWidth: 1,
  opacityDisabled: 0.5,
  light: {
    background: "#f0f4f9",
    surface: "#ffffff",
    surfaceSecondary: "#e2eaf5",
    text: "#172b47",
    textSecondary: "#425874",
    border: "#a9b9cc",
    primary: "#185ec9",
    onPrimary: "#ffffff",
    error: "#9f251c",
    warning: "#7d5300",
    success: "#12633a",
  },
  dark: {
    background: "#142035",
    surface: "#1d2d46",
    surfaceSecondary: "#293e5d",
    text: "#f0f5fd",
    textSecondary: "#b9cbe2",
    border: "#7188a6",
    primary: "#88b9ff",
    onPrimary: "#142035",
    error: "#ffb4a9",
    warning: "#f6ce7a",
    success: "#8adbb0",
  },
} as const;
export type NativeThemePreference = "light" | "dark" | "system";
export type NativeThemeColors = {
  [Key in keyof typeof nativeTokens.light]: string;
};
const THEME_KEY = "gbs_ai_native_theme";
let themeRevision = 0;
export const useNativeThemeStore = create<{
  preference: NativeThemePreference;
  hydrate: () => Promise<void>;
  setPreference: (preference: NativeThemePreference) => Promise<void>;
}>((set) => ({
  preference: "system",
  hydrate: async () => {
    const revision = themeRevision;
    try {
      const stored = await SecureStore.getItemAsync(THEME_KEY);
      if (
        revision === themeRevision &&
        ["light", "dark", "system"].includes(stored ?? "")
      )
        set({ preference: stored as NativeThemePreference });
    } catch {
      /* The current system theme remains usable if preferences are unavailable. */
    }
  },
  setPreference: async (preference) => {
    themeRevision += 1;
    set({ preference });
    try {
      await SecureStore.setItemAsync(THEME_KEY, preference);
    } catch {
      /* Theme changes remain immediate even if persistence is unavailable. */
    }
  },
}));
export function useNativeTheme() {
  const system = useColorScheme();
  const preference = useNativeThemeStore((state) => state.preference);
  const dark =
    preference === "dark" || (preference === "system" && system === "dark");
  return {
    colors: dark ? nativeTokens.dark : nativeTokens.light,
    dark,
    preference,
  };
}
