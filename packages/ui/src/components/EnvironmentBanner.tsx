"use client";

import type { PublicEnvironmentBannerDTO } from "@damco/ts-types";
import React, { useEffect, useState } from "react";
import { apiRequest } from "../api-client";

export interface EnvironmentBannerProps {
  className?: string;
}

/**
 * Displays active runtime environment tier (DEV / QA / PROD / SANDBOX) and release metadata
 * fetched directly from `/api/v1/platform/environment` (strictly non-secret descriptor).
 */
export function EnvironmentBanner({ className = "" }: EnvironmentBannerProps): React.ReactElement {
  const [envInfo, setEnvInfo] = useState<PublicEnvironmentBannerDTO | null>(null);

  useEffect(() => {
    let active = true;
    void apiRequest<PublicEnvironmentBannerDTO>("/api/v1/platform/environment")
      .then((res) => {
        if (active && res.data) {
          setEnvInfo(res.data);
        }
      })
      .catch(() => {
        // Fallback to NEXT_PUBLIC_APP_ENV when backend probe is unreachable during SSR/boot
      });
    return () => {
      active = false;
    };
  }, []);

  const fallbackTier = (process.env.NEXT_PUBLIC_APP_ENV || "DEV").toUpperCase();
  const tier = envInfo?.environment_tier ?? fallbackTier;
  const version = envInfo?.app_version ?? "1.31.0";
  const commitSha = envInfo?.commit_sha ?? "local";
  const sandbox = envInfo?.sandbox_mode ?? tier !== "PROD";

  let style = "bg-[#100D08] text-[#FBEEDB] border-[#3A2E25]";
  if (tier === "PROD") {
    style = "bg-[#E32200] text-white border-[#94122C]";
  } else if (tier === "QA") {
    style = "bg-[#FF9408] text-[#100D08] border-[#C97300]";
  }

  return (
    <div
      data-testid="environment-banner"
      data-env-tier={tier}
      className={`border-b px-4 py-1.5 text-xs font-bold tracking-wide ${style} ${className}`}
    >
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="rounded bg-black/20 px-2 py-0.5 uppercase">ENV: {tier}</span>
          <span>
            {tier === "PROD"
              ? "Production Environment — Live Tenant Workloads Enforced"
              : tier === "QA"
                ? "QA Validation Environment — Isolated Release Testing"
                : "Development / Sandbox Environment — Safe Mock Adapters Active"}
          </span>
        </div>
        <div className="flex items-center gap-3 font-mono text-[11px] opacity-90">
          <span>v{version}</span>
          <span>SHA:{commitSha.slice(0, 10)}</span>
          {sandbox && <span className="rounded bg-black/15 px-1.5 py-0.5">SANDBOX</span>}
        </div>
      </div>
    </div>
  );
}
