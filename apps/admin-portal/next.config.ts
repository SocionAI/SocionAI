import path from "node:path";
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // "standalone" output is for Docker production deployment.
  // On Windows dev machines, pnpm symlinks cause EPERM during standalone copy.
  // Enable via NEXT_OUTPUT=standalone in CI / Docker build contexts.
  ...(process.env.NEXT_OUTPUT === "standalone" ? { output: "standalone" } : {}),
  outputFileTracingRoot: path.join(__dirname, "../../"),
  transpilePackages: ["@socion/ui", "@socion/ts-types"],
};

export default nextConfig;
