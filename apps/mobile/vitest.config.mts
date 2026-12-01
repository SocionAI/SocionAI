import { fileURLToPath } from "node:url";
import path from "node:path";
import { defineConfig } from "vitest/config";

export default defineConfig({
  resolve: {
    alias: {
      "@": path.resolve(fileURLToPath(new URL(".", import.meta.url)), "./src"),
      "react-native": path.resolve(fileURLToPath(new URL(".", import.meta.url)), "./src/__tests__/mocks/react-native.ts"),
      "expo-secure-store": path.resolve(fileURLToPath(new URL(".", import.meta.url)), "./src/__tests__/mocks/expo-secure-store.ts"),
      "expo-crypto": path.resolve(fileURLToPath(new URL(".", import.meta.url)), "./src/__tests__/mocks/expo-crypto.ts"),
      "expo-constants": path.resolve(fileURLToPath(new URL(".", import.meta.url)), "./src/__tests__/mocks/expo-constants.ts"),
      "expo-router": path.resolve(fileURLToPath(new URL(".", import.meta.url)), "./src/__tests__/mocks/expo-router.ts"),
      "expo-status-bar": path.resolve(fileURLToPath(new URL(".", import.meta.url)), "./src/__tests__/mocks/expo-status-bar.ts"),
      "expo-linking": path.resolve(fileURLToPath(new URL(".", import.meta.url)), "./src/__tests__/mocks/expo-linking.ts"),
    },
  },
  test: {
    environment: "node",
    globals: true,
  },
});
