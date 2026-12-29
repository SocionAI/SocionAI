// Expo public environment values are read without depending on Node typings, matching
// the app entry modules in this package.
const env = (globalThis as { process?: { env?: Record<string, string | undefined> } })
  .process?.env;

export default {
  name: "SocionAI Admin",
  slug: "admin-ios-app",
  scheme: "socionai-admin",
  version: "1.0.0",
  icon: "./assets/icon.png",
  splash: { image: "./assets/splash-icon.png", resizeMode: "contain", backgroundColor: "#0F172A" },
  plugins: ["expo-notifications"],
  ios: {
    bundleIdentifier: "com.socionai.admin",
    supportsTablet: true,
    associatedDomains: ["applinks:admin.socionai.com"],
    infoPlist: {
      NSCameraUsageDescription: "Scan verification QR codes and capture incident evidence.",
      NSPhotoLibraryUsageDescription: "Attach screenshots to platform support incidents.",
    },
  },
  extra: {
    eas: {
      projectId:
        env?.EXPO_PUBLIC_EAS_ADMIN_IOS_PROJECT_ID ||
        "9a214b19-f113-4f60-b5be-19fe6768f25d",
    },
    persona: "admin",
    platformTarget: "ios",
  },
};
