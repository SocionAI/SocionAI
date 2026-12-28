import path from "node:path";
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  ...(process.env.NEXT_OUTPUT === "standalone" ? { output: "standalone" } : {}),
  outputFileTracingRoot: path.join(__dirname, "../../"),
  transpilePackages: ["@socion/ui", "@socion/ts-types"],
};

export default nextConfig;
