/**
 * Root layout — Expo Router entry point.
 * Handles session rehydration and routes unauthenticated users to login.
 */
import { useEffect } from "react";
import { Stack, useRouter, useSegments } from "expo-router";
import { useMobileSessionStore } from "../src/store/session";
import { useNativeThemeStore } from "../src/theme/nativeTheme";

export default function RootLayout() {
  const { accessToken, hydrated, rehydrate } = useMobileSessionStore();
  const router = useRouter();
  const segments = useSegments();
  const hydrateTheme = useNativeThemeStore((state) => state.hydrate);

  useEffect(() => {
    void rehydrate();
    void hydrateTheme();
  }, [rehydrate, hydrateTheme]);

  useEffect(() => {
    if (!hydrated) return;
    const inAuthGroup = segments[0] === "(auth)";
    if (!accessToken && !inAuthGroup) {
      router.replace("/(auth)/login");
    } else if (accessToken && inAuthGroup) {
      router.replace("/(tabs)/");
    }
  }, [accessToken, hydrated, segments, router]);

  return (
    <Stack screenOptions={{ headerShown: false }}>
      <Stack.Screen name="(auth)/login" />
      <Stack.Screen name="(tabs)" />
      <Stack.Screen name="automations" />
    </Stack>
  );
}
