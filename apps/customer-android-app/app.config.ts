const env = (globalThis as { process?: { env?: Record<string, string | undefined> } })
  .process?.env;

export default {
  name: "SocionAI Workspace",
  slug: "customer-android-app",
  scheme: "socionai-customer",
  version: "1.0.0",
  icon: "./assets/icon.png",
  splash: { image: "./assets/splash-icon.png", resizeMode: "contain", backgroundColor: "#0F172A" },
  plugins: ["expo-notifications"],
  android: {
    package: "com.socionai.customer",
    adaptiveIcon: { foregroundImage: "./assets/adaptive-icon.png", backgroundColor: "#0F766E" },
    permissions: [
      "android.permission.CAMERA",
      "android.permission.READ_MEDIA_IMAGES",
      "android.permission.POST_NOTIFICATIONS",
    ],
    intentFilters: [
      {
        action: "VIEW",
        autoVerify: true,
        data: [{ scheme: "https", host: "app.socionai.com", pathPrefix: "/integrations/callback" }],
        category: ["BROWSABLE", "DEFAULT"],
      },
    ],
  },
  extra: {
    eas: {
      projectId:
        env?.EXPO_PUBLIC_EAS_CUSTOMER_ANDROID_PROJECT_ID ||
        "e7f2e9af-6ae1-4ef8-bef4-d254e33776e9",
    },
    persona: "customer",
    platformTarget: "android",
  },
};
