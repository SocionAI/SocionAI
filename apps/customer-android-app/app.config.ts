export default {
  name: "GBS AI Customer",
  slug: "customer-android-app",
  scheme: "gbsai-customer",
  version: "1.0.0",
  android: { package: "com.gbsai.customer", adaptiveIcon: { backgroundColor: "#E32200" } },
  extra: {
    eas: { projectId: "e7f2e9af-6ae1-4ef8-bef4-d254e33776e9" },
    persona: "customer",
    platformTarget: "android",
  },
};
