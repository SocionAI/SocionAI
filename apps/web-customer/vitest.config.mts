import { fileURLToPath } from "node:url";
import react from "@vitejs/plugin-react";
import path from "node:path";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      "@": path.resolve(fileURLToPath(new URL(".", import.meta.url)), "./src"),
    },
  },
  test: {
    environment: "jsdom",
    globals: true,
    fileParallelism: false,
    testTimeout: 15000,
  },
});
