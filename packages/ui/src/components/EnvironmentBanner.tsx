"use client";

import type { PublicEnvironmentBannerDTO } from "@damco/ts-types";
import React, { useEffect, useState } from "react";
import { apiRequest } from "../api-client";

export interface EnvironmentBannerProps {
  className?: string;
}

/**
 * Dynamic top banner fetched from `/api/v1/platform/environment`.
 * Supports Environment status (DEV/QA/PROD/SANDBOX) as well as Admin-configured
 * customer notifications and coupon announcements with optional motion-safe animation.
 */
export function EnvironmentBanner({
  className = "",
}: EnvironmentBannerProps): React.ReactElement | null {
  const [envInfo, setEnvInfo] = useState<PublicEnvironmentBannerDTO | null>(null);
  const [checking, setChecking] = useState(true);

  useEffect(() => {
    let active = true;
    void apiRequest<PublicEnvironmentBannerDTO>("/api/v1/platform/environment")
      .then((res) => {
        if (
          active &&
          res.data &&
          ["DEV", "QA", "PROD", "SANDBOX"].includes(res.data.environment_tier) &&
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
  const banner = envInfo?.banner;

  if (banner && banner.banner_enabled === false) {
    return null;
  }

  const mode = banner?.banner_mode ?? "environment";
  const tone = banner?.banner_tone ?? (tier === "PROD" ? "dark" : tier === "QA" ? "warning" : "brand");
  const animated = banner?.banner_animated ?? true;

  const toneClass =
    tone === "warning"
      ? "bg-[#FF9408] text-[#100D08]"
      : tone === "info"
        ? "bg-[#330033] text-white"
        : tone === "dark"
          ? "bg-[#100D08] text-white"
          : "bg-[#E32200] text-white";

  const environmentLabel =
    tier === "PROD"
      ? "Production Environment"
      : tier === "QA"
        ? "QA Validation Environment"
        : tier === "SANDBOX"
          ? "Sandbox Simulation"
          : "Local Development";

  const badgeText =
    banner?.banner_badge ||
    (mode === "coupon" ? "PROMO" : mode === "notification" ? "NOTICE" : `ENV: ${tier}`);

  const sandboxLabel =
    sandbox === true
      ? "Safe Mock Adapters Active (SANDBOX)"
      : sandbox === false
        ? "Sandbox disabled"
        : null;

  const mainMessage =
    banner?.banner_message ||
    (envInfo
      ? `${environmentLabel} · v${version} · SHA:${commitSha.slice(0, 10)}${sandboxLabel ? ` · ${sandboxLabel}` : ""}`
      : checking
        ? `${environmentLabel} · Checking environment...`
        : `${environmentLabel} · Environment could not be verified`);

  const safeHref =
    banner?.banner_cta_href &&
    (banner.banner_cta_href.startsWith("/") || banner.banner_cta_href.startsWith("https://"))
      ? banner.banner_cta_href
      : null;

  return (
    <div
      role="region"
      aria-label="Platform Environment and Announcement Banner"
      data-testid="environment-banner"
      data-env-tier={tier}
      data-env-verified={envInfo ? "true" : "false"}
      data-banner-mode={mode}
      className={`w-full px-4 py-1.5 text-xs font-semibold ${toneClass} ${className}`}
    >
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-center gap-2 text-center">
        <span
          className={`inline-flex items-center gap-1.5 rounded-[4px] bg-black/20 px-2 py-0.5 text-[10px] font-bold tracking-wider uppercase ${
            animated ? "motion-safe:animate-pulse" : ""
          }`}
        >
          {badgeText}
        </span>
        <span className={animated ? "motion-safe:transition-opacity motion-safe:duration-300" : ""}>
          {mainMessage}
        </span>
        {banner?.banner_coupon_code ? (
          <code
            data-testid="environment-banner-coupon"
            className="rounded border border-current/30 bg-black/15 px-2 py-0.5 font-mono text-[11px] font-extrabold tracking-wider uppercase"
          >
            {banner.banner_coupon_code}
          </code>
        ) : null}
        {banner?.banner_cta_label && safeHref ? (
          <a
            href={safeHref}
            className="underline decoration-2 underline-offset-2 hover:opacity-85"
          >
            {banner.banner_cta_label}
          </a>
        ) : null}
      </div>
    </div>
  );
}
