// Expo public environment values are read without depending on Node typings, matching
// the app entry modules in this package.
const env = (globalThis as { process?: { env?: Record<string, string | undefined> } })
  .process?.env;

export default {
  name: "SocionAI for Partners",
  slug: "partner-ios-app",
  scheme: "socionai-partner",
  version: "1.0.0",
  icon: "./assets/icon.png",
  splash: { image: "./assets/splash-icon.png", resizeMode: "contain", backgroundColor: "#0F172A" },
  plugins: ["expo-notifications"],
  ios: {
    bundleIdentifier: "com.socionai.partner",
    supportsTablet: true,
    associatedDomains: ["applinks:partner.socionai.com"],
    infoPlist: {
      NSCameraUsageDescription: "Capture client onboarding and brand media assets.",
      NSPhotoLibraryUsageDescription: "Upload agency brand assets and campaign media.",
    },
  },
  extra: {
    eas: {
      projectId:
        env?.EXPO_PUBLIC_EAS_PARTNER_IOS_PROJECT_ID ||
        "0dc2c2a0-18e6-4839-ab56-7e348cb7b86a",
    },
    persona: "partner",
    platformTarget: "ios",
  },
};
