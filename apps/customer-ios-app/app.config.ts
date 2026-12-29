const env = (globalThis as { process?: { env?: Record<string, string | undefined> } })
  .process?.env;

export default {
  name: "SocionAI Workspace",
  slug: "customer-ios-app",
  scheme: "socionai-customer",
  version: "1.0.0",
  icon: "./assets/icon.png",
  splash: { image: "./assets/splash-icon.png", resizeMode: "contain", backgroundColor: "#0F172A" },
  plugins: ["expo-notifications"],
  ios: {
    bundleIdentifier: "com.socionai.customer",
    supportsTablet: true,
    associatedDomains: ["applinks:app.socionai.com"],
    infoPlist: {
      NSCameraUsageDescription: "Capture photos and videos for social media campaigns.",
      NSPhotoLibraryUsageDescription: "Select media assets for publishing and Creative Studio.",
      NSMicrophoneUsageDescription: "Record voice notes and video audio for campaigns.",
    },
  },
  extra: {
    eas: {
      projectId:
        env?.EXPO_PUBLIC_EAS_CUSTOMER_IOS_PROJECT_ID ||
        "e7f2e9af-6ae1-4ef8-bef4-d254e33776e9",
    },
    persona: "customer",
    platformTarget: "ios",
  },
};
