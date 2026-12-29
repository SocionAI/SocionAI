const env = (globalThis as { process?: { env?: Record<string, string | undefined> } })
  .process?.env;

export default {
  name: "SocionAI Admin",
  slug: "admin-android-app",
  scheme: "socionai-admin",
  version: "1.0.0",
  icon: "./assets/icon.png",
  splash: { image: "./assets/splash-icon.png", resizeMode: "contain", backgroundColor: "#0F172A" },
  plugins: ["expo-notifications"],
  android: {
    package: "com.socionai.admin",
    adaptiveIcon: { foregroundImage: "./assets/adaptive-icon.png", backgroundColor: "#0F766E" },
    permissions: [
      "android.permission.POST_NOTIFICATIONS",
      "android.permission.CAMERA",
    ],
    intentFilters: [
      {
        action: "VIEW",
        autoVerify: true,
        data: [{ scheme: "https", host: "admin.socionai.com", pathPrefix: "/" }],
        category: ["BROWSABLE", "DEFAULT"],
      },
    ],
  },
  extra: {
    persona: "admin",
    platformTarget: "android",
    eas: {
      projectId:
        env?.EXPO_PUBLIC_EAS_ADMIN_ANDROID_PROJECT_ID ||
        "9a214b19-f113-4f60-b5be-19fe6768f25d",
    },
  },
};
