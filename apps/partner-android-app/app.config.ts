const env = (globalThis as { process?: { env?: Record<string, string | undefined> } })
  .process?.env;

export default {
  name: "SocionAI for Partners",
  slug: "partner-android-app",
  scheme: "socionai-partner",
  version: "1.0.0",
  icon: "./assets/icon.png",
  splash: { image: "./assets/splash-icon.png", resizeMode: "contain", backgroundColor: "#0F172A" },
  plugins: ["expo-notifications"],
  android: {
    package: "com.socionai.partner",
    adaptiveIcon: { foregroundImage: "./assets/adaptive-icon.png", backgroundColor: "#0F766E" },
    permissions: [
      "android.permission.POST_NOTIFICATIONS",
      "android.permission.CAMERA",
      "android.permission.READ_MEDIA_IMAGES",
    ],
    intentFilters: [
      {
        action: "VIEW",
        autoVerify: true,
        data: [{ scheme: "https", host: "partner.socionai.com", pathPrefix: "/" }],
        category: ["BROWSABLE", "DEFAULT"],
      },
    ],
  },
  extra: {
    eas: {
      projectId:
        env?.EXPO_PUBLIC_EAS_PARTNER_ANDROID_PROJECT_ID ||
        "0dc2c2a0-18e6-4839-ab56-7e348cb7b86a",
    },
    persona: "partner",
    platformTarget: "android",
  },
};
