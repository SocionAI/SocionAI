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
export function EnvironmentBanner({
  className = "",
}: EnvironmentBannerProps): React.ReactElement {
  const [envInfo, setEnvInfo] = useState<PublicEnvironmentBannerDTO | null>(
    null,
  );
  const [checking, setChecking] = useState(true);

  useEffect(() => {
    let active = true;
    void apiRequest<PublicEnvironmentBannerDTO>("/api/v1/platform/environment")
      .then((res) => {
        if (
          active &&
          res.data &&
          ["DEV", "QA", "PROD", "SANDBOX"].includes(
            res.data.environment_tier,
          ) &&
          typeof res.data.sandbox_mode === "boolean" &&
          typeof res.data.app_version === "string" &&
          typeof res.data.commit_sha === "string"
        ) {
          setEnvInfo(res.data);
        }
      })
      .catch(() => {
        // Build configuration does not establish the actual runtime's safety mode.
      })
      .finally(() => {
        if (active) setChecking(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const fallbackTier = (process.env.NEXT_PUBLIC_APP_ENV || "DEV").toUpperCase();
  const tier = envInfo?.environment_tier ?? fallbackTier;
  const version = envInfo?.app_version ?? "1.31.0";
  const commitSha = envInfo?.commit_sha ?? "local";
  const sandbox = envInfo?.sandbox_mode;
  const environmentLabel =
    tier === "PROD"
      ? "Production Environment"
      : tier === "QA"
        ? "QA Validation Environment"
        : tier === "SANDBOX"
          ? "Sandbox Environment"
          : "Development Environment";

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
      data-env-verified={envInfo ? "true" : "false"}
      className={`border-b px-4 py-1.5 text-xs font-bold tracking-wide ${style} ${className}`}
    >
      <div className="flex w-full flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="rounded bg-black/20 px-2 py-0.5 uppercase">
            {envInfo ? "ENV" : "CONFIG"}: {tier}
          </span>
          <span role="status">
            {!envInfo
              ? checking
                ? "Checking environment..."
                : "Environment could not be verified. Refresh to retry."
              : `${environmentLabel} — ${sandbox ? "Safe Mock Adapters Active" : "Sandbox disabled"}`}
          </span>
        </div>
        <div className="flex items-center gap-3 font-mono text-[11px] opacity-90">
          {envInfo && <span>v{version}</span>}
          {envInfo && <span>SHA:{commitSha.slice(0, 10)}</span>}
          {envInfo && sandbox && (
            <span className="rounded bg-black/15 px-1.5 py-0.5">SANDBOX</span>
          )}
        </div>
      </div>
    </div>
  );
}
