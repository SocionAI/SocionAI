export interface ExpoConfigInput {
  config?: Record<string, unknown>;
}

const rawEnv = (process.env.EXPO_PUBLIC_APP_ENV || "DEV").toUpperCase();
const envTier = rawEnv === "PROD" || rawEnv === "PRODUCTION" ? "PROD" : rawEnv === "QA" ? "QA" : "DEV";

const apiDefaults: Record<"DEV" | "QA" | "PROD", string> = {
  DEV: "http://localhost:8000",
  QA: "https://qa-api.damco-platform.example.com",
  PROD: "https://api.damco-platform.example.com",
};

const bundleSuffix = envTier === "PROD" ? "" : `.${envTier.toLowerCase()}`;

export default ({ config = {} }: ExpoConfigInput = {}): Record<string, unknown> => ({
  ...config,
  name: envTier === "PROD" ? "GBS AI" : `GBS AI (${envTier})`,
  slug: "damco-growth-mobile",
  version: process.env.EXPO_PUBLIC_APP_VERSION || "1.31.0",
  scheme: "damco-growth",
  orientation: "portrait",
  userInterfaceStyle: "automatic",
  ios: {
    supportsTablet: true,
    bundleIdentifier: `com.damcogroup.growth${bundleSuffix}`,
  },
  android: {
    package: `com.damcogroup.growth${bundleSuffix}`,
  },
  web: {
    bundler: "metro",
    output: "single",
    name: envTier === "PROD" ? "GBS AI" : `GBS AI (${envTier})`,
    shortName: "GBS AI",
    themeColor: "#E32200",
    backgroundColor: "#FFFFFF",
    display: "standalone",
  },
  plugins: ["expo-router", "expo-secure-store"],
  experiments: {
    typedRoutes: true,
  },
  extra: {
    envTier,
    apiBaseUrl: process.env.EXPO_PUBLIC_API_URL || apiDefaults[envTier],
    releaseChannel: envTier.toLowerCase(),
  },
});
