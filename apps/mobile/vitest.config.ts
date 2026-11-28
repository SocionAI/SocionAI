import path from "node:path";
import { defineConfig } from "vitest/config";

export default defineConfig({
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
      "react-native": path.resolve(__dirname, "./src/__tests__/mocks/react-native.ts"),
      "expo-secure-store": path.resolve(__dirname, "./src/__tests__/mocks/expo-secure-store.ts"),
      "expo-constants": path.resolve(__dirname, "./src/__tests__/mocks/expo-constants.ts"),
      "expo-router": path.resolve(__dirname, "./src/__tests__/mocks/expo-router.ts"),
      "expo-status-bar": path.resolve(__dirname, "./src/__tests__/mocks/expo-status-bar.ts"),
      "expo-linking": path.resolve(__dirname, "./src/__tests__/mocks/expo-linking.ts"),
    },
  },
  test: {
    environment: "node",
    globals: true,
  },
});
