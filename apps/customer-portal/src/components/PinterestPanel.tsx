"use client";

/**
 * PinterestPanel — Pinterest API v5 Integration Studio.
 * Manages OAuth 2.0 PKCE connection, Account Discovery, Business/Branch mapping,
 * Boards CRUD, S3 Media Staging + 3-step /v5/media video registration, 8-state Pin Lifecycle
 * (Image URL, Image Base64, Carousel, Video, SocionAI Celery Scheduling & Approval),
 * Business Analytics (Account, Pin, Derived Board Rollup), and Polling Sync telemetry.
 */

import type {
  Business,
  BusinessLocation,
  PinterestAccount,
  PinterestAnalyticsQueryResult,
  PinterestAnalyticsRecord,
  PinterestBoard,
  PinterestBusinessMapping,
  PinterestMediaPresignResult,
  PinterestMediaUpload,
  PinterestPin,
  PinterestStatus,
  PinterestSyncLog,
  ProviderCapability,
} from "@socion/ts-types";
import { ApiClientError, DataTable, PulseCard, StatusBadge, apiRequest, ProviderBrandIcon } from "@socion/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
import { useCustomerSessionStore } from "@/store/session";
import {
  DEFAULT_PINTEREST_LOOKBACK_DAYS,
  type PinterestBoardPrivacy,
  type PinterestMediaKind,
  type PinterestMediaSourceOption,
  type PinterestPublishMode,
} from "./pinterest/constants";

export function PinterestPanel(): React.ReactElement {
  const { user, accessToken, activeOrgId } = useCustomerSessionStore();
  const queryClient = useQueryClient();

  // Selection & Mapping
  const [selectedAccountId, setSelectedAccountId] = useState("");
  const [mapBusinessId, setMapBusinessId] = useState("");
  const [mapLocationId, setMapLocationId] = useState("");
  const [mapDefaultPublish, setMapDefaultPublish] = useState(true);
  const [includeSecretScopes, setIncludeSecretScopes] = useState(false);

  // Boards CRUD
  const [boardName, setBoardName] = useState("Seasonal Brand Lookbook");
  const [boardDescription, setBoardDescription] = useState(
    "Curated campaign inspiration and product launches."
  );
  const [boardPrivacy, setBoardPrivacy] = useState<PinterestBoardPrivacy>("PUBLIC");
  const [boardBusinessId, setBoardBusinessId] = useState("");

  // Media Staging (3-step /v5/media for Video or JPEG/PNG S3 for Base64)
  const [mediaKind, setMediaKind] = useState<PinterestMediaKind>("IMAGE");
  const [mediaFilename, setMediaFilename] = useState("spring-campaign.jpg");
  const [mediaMimeType, setMediaMimeType] = useState("image/jpeg");
  const [mediaSizeBytes, setMediaSizeBytes] = useState(327680);
  const [activeMediaRefToken, setActiveMediaRefToken] = useState("");

  // Pin Composer
  const [pinBoardId, setPinBoardId] = useState("");
  const [pinBusinessId, setPinBusinessId] = useState("");
  const [pinTitle, setPinTitle] = useState("SocionAI Visual Brand Guide");
  const [pinDescription, setPinDescription] = useState(
    "High-converting visual creative orchestrated via SocionAI Pinterest v5 integration."
  );
  const [pinLinkUrl, setPinLinkUrl] = useState("https://example.com/socionai-lookbook");
  const [pinAltText, setPinAltText] = useState("SocionAI visual marketing guide");
  const [pinMediaSourceType, setPinMediaSourceType] =
    useState<PinterestMediaSourceOption>("image_url");
  const [pinMediaUrl, setPinMediaUrl] = useState(
    "https://images.unsplash.com/photo-1557804506-669a67965ba0"
  );
  const [carouselUrlsText, setCarouselUrlsText] = useState(
    "https://images.unsplash.com/photo-1557804506-669a67965ba0\nhttps://images.unsplash.com/photo-1522202176988-66273c2fd55f"
  );
  const [pinPublishMode, setPinPublishMode] = useState<PinterestPublishMode>("PUBLISH_NOW");
  const [pinScheduledAt, setPinScheduledAt] = useState("");
  const [confirmDeletePinId, setConfirmDeletePinId] = useState<string | null>(null);

  // Analytics Query
  const [analyticsStart, setAnalyticsStart] = useState(() => {
    const d = new Date();
    d.setDate(d.getDate() - DEFAULT_PINTEREST_LOOKBACK_DAYS);
    return d.toISOString().split("T")[0] ?? "";
  });
  const [analyticsEnd, setAnalyticsEnd] = useState(
    () => new Date().toISOString().split("T")[0] ?? ""
  );
  const [analyticsBoardId, setAnalyticsBoardId] = useState("");
  const [analyticsPinId, setAnalyticsPinId] = useState("");
  const [analyticsQueryResult, setAnalyticsQueryResult] =
    useState<PinterestAnalyticsQueryResult | null>(null);

  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const invalidatePinterestQueries = async (): Promise<void> => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ["pinterest-status"] }),
      queryClient.invalidateQueries({ queryKey: ["pinterest-accounts"] }),
      queryClient.invalidateQueries({ queryKey: ["pinterest-mappings"] }),
      queryClient.invalidateQueries({ queryKey: ["pinterest-boards"] }),
      queryClient.invalidateQueries({ queryKey: ["pinterest-media"] }),
      queryClient.invalidateQueries({ queryKey: ["pinterest-pins"] }),
      queryClient.invalidateQueries({ queryKey: ["pinterest-analytics"] }),
      queryClient.invalidateQueries({ queryKey: ["pinterest-sync-logs"] }),
      queryClient.invalidateQueries({ queryKey: ["unified-calendar"] }),
    ]);
  };

  // ── Queries ─────────────────────────────────────────────────────────────────

  const statusQuery = useQuery({
    queryKey: ["pinterest-status", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<PinterestStatus>("/api/v1/integrations/pinterest/status", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const capabilitiesQuery = useQuery({
    queryKey: ["pinterest-capabilities", user?.id],
    enabled: Boolean(user),
    queryFn: async () =>
      (
        await apiRequest<ProviderCapability[]>("/api/v1/integrations/pinterest/capabilities", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const businessesQuery = useQuery({
    queryKey: ["customer-businesses-for-pinterest", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<Business[]>("/api/v1/businesses", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const accountsQuery = useQuery({
    queryKey: ["pinterest-accounts", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<PinterestAccount[]>("/api/v1/integrations/pinterest/accounts", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const activeMapBizId = mapBusinessId || businessesQuery.data?.[0]?.id || "";

  const locationsQuery = useQuery({
    queryKey: ["pinterest-map-locations", activeMapBizId, activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId && activeMapBizId),
    queryFn: async () =>
      (
        await apiRequest<BusinessLocation[]>(
          `/api/v1/businesses/${activeMapBizId}/locations`,
          { accessToken, organizationId: activeOrgId }
        )
      ).data,
  });

  const mappingsQuery = useQuery({
    queryKey: ["pinterest-mappings", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<PinterestBusinessMapping[]>("/api/v1/integrations/pinterest/mappings", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const boardsQuery = useQuery({
    queryKey: ["pinterest-boards", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<PinterestBoard[]>("/api/v1/integrations/pinterest/boards", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const mediaQuery = useQuery({
    queryKey: ["pinterest-media", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<PinterestMediaUpload[]>("/api/v1/integrations/pinterest/media", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const pinsQuery = useQuery({
    queryKey: ["pinterest-pins", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<PinterestPin[]>("/api/v1/integrations/pinterest/pins", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const analyticsRecordsQuery = useQuery({
    queryKey: ["pinterest-analytics", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<PinterestAnalyticsRecord[]>(
          "/api/v1/integrations/pinterest/analytics",
          { accessToken, organizationId: activeOrgId }
        )
      ).data,
  });

  const syncLogsQuery = useQuery({
    queryKey: ["pinterest-sync-logs", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<PinterestSyncLog[]>("/api/v1/integrations/pinterest/sync/logs", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const activeAccount =
    accountsQuery.data?.find((a) => a.id === selectedAccountId) ?? accountsQuery.data?.[0];
  const activeAccountId = activeAccount?.id ?? "";
  const activeBoardId = pinBoardId || boardsQuery.data?.[0]?.id || "";
  const activeBoardBizId = boardBusinessId || businessesQuery.data?.[0]?.id || "";
  const activePinBizId = pinBusinessId || businessesQuery.data?.[0]?.id || "";

  // ── Action Handlers ─────────────────────────────────────────────────────────

  const handleOAuthConnect = async (): Promise<void> => {
    setErrorMsg(null);
    setFeedback(null);
    try {
      const scopes = [
        "user_accounts:read",
        "boards:read",
        "boards:write",
        "pins:read",
        "pins:write",
        ...(includeSecretScopes
          ? ["boards:read_secret", "boards:write_secret", "pins:read_secret", "pins:write_secret"]
          : []),
      ];
      const origin = typeof window !== "undefined" ? window.location.origin : "http://localhost:3000";
      const redirectUri = `${origin}/integrations/callback`;
      const authRes = await apiRequest<{ state: string; authorization_url: string }>(
        "/api/v1/integrations/pinterest/oauth/authorize",
        {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          body: {
            redirect_uri: redirectUri,
            scopes,
          },
        }
      );

      let isSandbox = statusQuery.data?.sandbox_mode;
      if (isSandbox === undefined) {
        const fresh = await apiRequest<PinterestStatus>(
          "/api/v1/integrations/pinterest/status",
          { accessToken, organizationId: activeOrgId }
        );
        isSandbox = fresh.data.sandbox_mode;
      }

      if (isSandbox) {
        await apiRequest("/api/v1/integrations/pinterest/oauth/callback", {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          body: {
            state: authRes.data.state,
            code: `sandbox_pin_code_${Date.now()}`,
            redirect_uri: redirectUri,
          },
        });
        await invalidatePinterestQueries();
        setFeedback("Connected Pinterest OAuth 2.0 (PKCE + continuous_refresh) and discovered account.");
      } else if (typeof window !== "undefined" && authRes.data.authorization_url) {
        window.location.assign(authRes.data.authorization_url);
      } else {
        setFeedback(`Pinterest OAuth URL ready: ${authRes.data.authorization_url}`);
      }
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to connect Pinterest.");
    }
  };

  const handleSyncAll = async (): Promise<void> => {
    setErrorMsg(null);
    setFeedback(null);
    try {
      const res = await apiRequest<PinterestSyncLog[]>(
        "/api/v1/integrations/pinterest/sync",
        {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          body: {
            pinterest_account_db_id: activeAccountId || null,
            sync_boards: true,
            sync_pins: true,
            sync_analytics: activeAccount?.account_type === "BUSINESS",
          },
        }
      );
      await invalidatePinterestQueries();
      setFeedback(`Completed Pinterest polling sync (${res.data.length} sync log entries recorded).`);
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Pinterest sync failed.");
    }
  };

  const handleCheckHealth = async (accountId: string): Promise<void> => {
    setErrorMsg(null);
    try {
      const res = await apiRequest<{ status: string; sanitized_message: string }>(
        `/api/v1/integrations/pinterest/accounts/${accountId}/health`,
        { accessToken, organizationId: activeOrgId }
      );
      setFeedback(`Account Health (${res.data.status}): ${res.data.sanitized_message}`);
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Health check failed.");
    }
  };

  const handleDisconnectAccount = async (accountId: string): Promise<void> => {
    setErrorMsg(null);
    try {
      await apiRequest(`/api/v1/integrations/pinterest/accounts/${accountId}/disconnect`, {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
      });
      await invalidatePinterestQueries();
      setFeedback("Disconnected Pinterest account and revoked OAuth token.");
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Disconnect failed.");
    }
  };

  const handleMapAccount = async (): Promise<void> => {
    if (!activeAccountId || !activeMapBizId) {
      setErrorMsg("Select both a Pinterest account and a SocionAI Business to map.");
      return;
    }
    setErrorMsg(null);
    try {
      await apiRequest("/api/v1/integrations/pinterest/mappings", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          pinterest_account_db_id: activeAccountId,
          business_id: activeMapBizId,
          location_id: mapLocationId || null,
          is_default_for_publishing: mapDefaultPublish,
        },
      });
      await invalidatePinterestQueries();
      setFeedback("Mapped Pinterest account to SocionAI Business.");
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to map account.");
    }
  };

  const handleSyncBoards = async (): Promise<void> => {
    if (!activeAccountId) {
      setErrorMsg("Connect a Pinterest account before syncing boards.");
      return;
    }
    setErrorMsg(null);
    try {
      const res = await apiRequest<PinterestBoard[]>(
        `/api/v1/integrations/pinterest/boards/sync?pinterest_account_db_id=${activeAccountId}`,
        { method: "POST", accessToken, organizationId: activeOrgId }
      );
      await invalidatePinterestQueries();
      setFeedback(`Synchronized ${res.data.length} Pinterest board(s).`);
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Board sync failed.");
    }
  };

  const handleCreateBoard = async (): Promise<void> => {
    if (!activeAccountId || !boardName.trim()) {
      setErrorMsg("Account and Board name are required.");
      return;
    }
    setErrorMsg(null);
    try {
      const res = await apiRequest<PinterestBoard>("/api/v1/integrations/pinterest/boards", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        includeIdempotencyKey: true,
        body: {
          pinterest_account_db_id: activeAccountId,
          name: boardName.trim(),
          description: boardDescription.trim() || null,
          privacy: boardPrivacy,
          business_id: activeBoardBizId || null,
        },
      });
      setPinBoardId(res.data.id);
      await invalidatePinterestQueries();
      setFeedback(`Created Pinterest board '${res.data.name}' (${res.data.privacy}).`);
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to create board.");
    }
  };

  const handlePresignAndStageMedia = async (): Promise<void> => {
    if (!activeAccountId) {
      setErrorMsg("Connect a Pinterest account before staging media.");
      return;
    }
    setErrorMsg(null);
    try {
      const pre = await apiRequest<PinterestMediaPresignResult>(
        "/api/v1/integrations/pinterest/media/presign",
        {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          body: {
            pinterest_account_db_id: activeAccountId,
            media_kind: mediaKind,
            filename: mediaFilename,
            mime_type: mediaMimeType,
            file_size_bytes: Number(mediaSizeBytes),
          },
        }
      );
      await apiRequest(`/api/v1/integrations/pinterest/media/${pre.data.media_upload_id}/complete`, {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: { register_with_pinterest: mediaKind === "VIDEO" },
      });
      setActiveMediaRefToken(pre.data.media_ref_token);
      await invalidatePinterestQueries();
      setFeedback(
        `Staged ${mediaKind} media upload (${pre.data.media_ref_token}); internal S3 keys remain server-side.`
      );
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Media staging failed.");
    }
  };

  const handleCreatePin = async (): Promise<void> => {
    if (!activeAccountId || !activeBoardId || !activePinBizId) {
      setErrorMsg("Connected Pinterest account, target Board, and SocionAI Business are required.");
      return;
    }
    setErrorMsg(null);
    try {
      let mediaRefToUse = activeMediaRefToken;
      if (
        (pinMediaSourceType === "image_base64" || pinMediaSourceType === "video_id") &&
        !mediaRefToUse
      ) {
        const isVideo = pinMediaSourceType === "video_id";
        const pre = await apiRequest<PinterestMediaPresignResult>(
          "/api/v1/integrations/pinterest/media/presign",
          {
            method: "POST",
            accessToken,
            organizationId: activeOrgId,
            body: {
              pinterest_account_db_id: activeAccountId,
              media_kind: isVideo ? "VIDEO" : "IMAGE",
              filename: isVideo ? "pin-video.mp4" : "pin-image.jpg",
              mime_type: isVideo ? "video/mp4" : "image/jpeg",
              file_size_bytes: 327680,
            },
          }
        );
        await apiRequest(
          `/api/v1/integrations/pinterest/media/${pre.data.media_upload_id}/complete`,
          {
            method: "POST",
            accessToken,
            organizationId: activeOrgId,
            body: { register_with_pinterest: isVideo },
          }
        );
        mediaRefToUse = pre.data.media_ref_token;
        setActiveMediaRefToken(mediaRefToUse);
      }

      const carouselItems =
        pinMediaSourceType === "multiple_image_urls"
          ? carouselUrlsText
              .split(/\r?\n/)
              .map((u) => u.trim())
              .filter(Boolean)
              .map((url, idx) => ({
                url,
                title: `${pinTitle} #${idx + 1}`.slice(0, 100),
              }))
          : null;

      const scheduledIso =
        pinPublishMode === "SCHEDULE" && pinScheduledAt
          ? new Date(pinScheduledAt).toISOString()
          : null;

      await apiRequest("/api/v1/integrations/pinterest/pins", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        includeIdempotencyKey: true,
        body: {
          pinterest_account_db_id: activeAccountId,
          board_db_id: activeBoardId,
          business_id: activePinBizId,
          title: pinTitle,
          description: pinDescription,
          link_url: pinLinkUrl || null,
          alt_text: pinAltText || null,
          media_source_type: pinMediaSourceType,
          media_url: pinMediaSourceType === "image_url" ? pinMediaUrl : null,
          media_ref_token:
            pinMediaSourceType === "image_base64" || pinMediaSourceType === "video_id"
              ? mediaRefToUse
              : null,
          carousel_items: carouselItems,
          scheduled_at: scheduledIso,
          publish_immediately: pinPublishMode === "PUBLISH_NOW",
          require_approval: pinPublishMode === "APPROVAL",
        },
      });
      await invalidatePinterestQueries();
      setFeedback(`Pinterest Pin created (${pinPublishMode}).`);
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to create Pin.");
    }
  };

  const handlePinAction = async (
    pinId: string,
    actionPath: string,
    method: "POST" | "DELETE" = "POST",
    body?: unknown
  ): Promise<void> => {
    setErrorMsg(null);
    try {
      await apiRequest(`/api/v1/integrations/pinterest/pins/${pinId}${actionPath}`, {
        method,
        accessToken,
        organizationId: activeOrgId,
        body,
      });
      setConfirmDeletePinId(null);
      await invalidatePinterestQueries();
      setFeedback(`Pin action '${actionPath}' completed.`);
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Pin action failed.");
    }
  };

  const handleQueryAnalytics = async (): Promise<void> => {
    if (!activeAccountId) {
      setErrorMsg("Connect a Pinterest account before querying analytics.");
      return;
    }
    setErrorMsg(null);
    try {
      const res = await apiRequest<PinterestAnalyticsQueryResult>(
        "/api/v1/integrations/pinterest/analytics",
        {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          body: {
            pinterest_account_db_id: activeAccountId,
            start_date: analyticsStart,
            end_date: analyticsEnd,
            pin_db_id: analyticsPinId || null,
            board_db_id: analyticsBoardId && !analyticsPinId ? analyticsBoardId : null,
          },
        }
      );
      setAnalyticsQueryResult(res.data);
      await invalidatePinterestQueries();
      setFeedback(
        `Pinterest ${res.data.scope} analytics refreshed${res.data.derived_rollup ? " (derived Board rollup across Pins)" : ""}.`
      );
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Analytics query failed.");
    }
  };

  const statusData = statusQuery.data;
  const accounts = accountsQuery.data ?? [];
  const mappings = mappingsQuery.data ?? [];
  const boards = boardsQuery.data ?? [];
  const mediaUploads = mediaQuery.data ?? [];
  const pins = pinsQuery.data ?? [];
  const analyticsRecords = analyticsQueryResult?.records ?? analyticsRecordsQuery.data ?? [];
  const syncLogs = syncLogsQuery.data ?? [];
  const capabilities = capabilitiesQuery.data ?? [];

  return (
    <div className="space-y-6" data-testid="pinterest-panel">
      {/* 1. Command Center Header & Access Tier Governance */}
      <PulseCard
        title="Pinterest API v5 Studio"
        icon={<ProviderBrandIcon providerKey="pinterest" size="md" />}
        hint={{
          what: "Pinterest boards, pin publishing, and API v5 analytics.",
          when: "Polls every 600s when continuous refresh is enabled.",
          why: "Drives visual discovery traffic and tracks pin saves/clicks.",
        }}
        eyebrow={`Tier: ${statusData?.access_tier ?? "TRIAL"} • Polling Interval: 600s • Continuous Refresh: ${statusData?.continuous_refresh ? "ON" : "OFF"}`}
      >
        <div className="mb-4 flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge status={statusData?.connected ? "CONNECTED" : "DISCONNECTED"} />
            {statusData?.sandbox_mode && <StatusBadge status="SANDBOX_MODE" />}
            {statusData?.access_tier === "TRIAL" && <StatusBadge status="TRIAL_ACCESS_TIER" />}
            <span className="text-xs font-semibold opacity-75">
              {statusData?.accounts_count ?? 0} Accounts • {statusData?.boards_count ?? 0} Boards •{" "}
              {statusData?.pins_count ?? 0} Pins ({statusData?.published_pins_count ?? 0} Published)
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <label className="flex items-center gap-1.5 text-xs font-semibold">
              <input
                type="checkbox"
                data-testid="pinterest-secret-scopes-toggle"
                checked={includeSecretScopes}
                onChange={(e) => setIncludeSecretScopes(e.target.checked)}
              />
              Include Secret Board Scopes
            </label>
            <button
              type="button"
              data-testid="pinterest-connect-btn"
              onClick={() => void handleOAuthConnect()}
              className="rounded-[6px] bg-[var(--brand-primary)] px-4 py-1.5 text-xs font-bold uppercase tracking-wider text-white hover:opacity-90"
            >
              Connect Pinterest
            </button>
            <button
              type="button"
              data-testid="pinterest-sync-btn"
              onClick={() => void handleSyncAll()}
              className="rounded-[6px] bg-[var(--brand-ink)] px-4 py-1.5 text-xs font-bold uppercase tracking-wider text-white hover:bg-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)]"
            >
              Sync Now
            </button>
          </div>
        </div>

        <p className="rounded-[6px] border border-[var(--brand-ink)]/10 bg-[#F0FDFA]/50 p-3 text-xs dark:border-white/10 dark:bg-[#1E293B]">
          <strong>Pinterest API v5 Constraints:</strong> Organic push webhooks are unsupported
          (Lead Ads only); SocionAI polls every 600s with bookmark cursors. Rotating refresh tokens
          (<code>continuous_refresh=true</code>) are encrypted &amp; rotated on every refresh. Comments,
          DM inbox, native post scheduling, and native <code>/boards/&#123;id&#125;/analytics</code>{" "}
          endpoints are unavailable via official v5 APIs.
        </p>

        {feedback && (
          <div
            data-testid="pinterest-feedback-banner"
            className="mt-3 rounded-[6px] border border-emerald-500/40 bg-emerald-500/10 px-4 py-2 text-xs font-semibold text-emerald-700 dark:text-emerald-300"
          >
            {feedback}
          </div>
        )}
        {errorMsg && (
          <div
            data-testid="pinterest-error-banner"
            className="mt-3 rounded-[6px] border border-red-500/40 bg-red-500/10 px-4 py-2 text-xs font-semibold text-red-700 dark:text-red-300"
          >
            {errorMsg}
          </div>
        )}
      </PulseCard>

      {/* 2. Connected Accounts & Business Mapping */}
      <div className="grid gap-6 md:grid-cols-2">
        <PulseCard title="Connected Pinterest Accounts" eyebrow="GET /v5/user_account"
        hint={{
          what: "Displays and manages connected pinterest accounts controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes connected pinterest accounts governance and day-to-day workflow execution.",
        }}
      >
          {accounts.length === 0 ? (
            <p className="text-xs opacity-70" data-testid="pinterest-no-accounts-msg">
              No Pinterest accounts connected yet. Click &ldquo;Connect Pinterest&rdquo; above.
            </p>
          ) : (
            <div className="space-y-3">
              {accounts.map((acct) => (
                <div
                  key={acct.id}
                  data-testid={`pinterest-account-${acct.pinterest_user_id}`}
                  className="rounded-[6px] border border-[var(--brand-ink)]/15 p-3 dark:border-white/15"
                >
                  <div className="flex items-center justify-between gap-2">
                    <div>
                      <p className="text-sm font-bold">
                        @{acct.username}{" "}
                        {acct.business_name ? `(${acct.business_name})` : ""}
                      </p>
                      <p className="text-xs opacity-75">
                        Type: {acct.account_type} • Tier: {acct.access_tier}
                      </p>
                    </div>
                    <StatusBadge
                      status={acct.account_type === "BUSINESS" ? "ACTIVE" : "TRIALING"}
                    />
                  </div>
                  <p className="mt-1 text-xs font-semibold">
                    {acct.follower_count.toLocaleString()} Followers • {acct.board_count} Boards •{" "}
                    {acct.pin_count} Pins • {acct.monthly_views.toLocaleString()} Monthly Views
                  </p>
                  <div className="mt-3 flex flex-wrap gap-2">
                    <button
                      type="button"
                      onClick={() => setSelectedAccountId(acct.id)}
                      className="rounded-[6px] border border-[var(--brand-ink)]/20 px-2.5 py-1 text-[11px] font-bold hover:border-[var(--brand-primary)] dark:border-white/20"
                    >
                      {activeAccountId === acct.id ? "Selected" : "Select"}
                    </button>
                    <button
                      type="button"
                      onClick={() => void handleCheckHealth(acct.id)}
                      className="rounded-[6px] border border-[var(--brand-ink)]/20 px-2.5 py-1 text-[11px] font-bold dark:border-white/20"
                    >
                      Check Health
                    </button>
                    <button
                      type="button"
                      onClick={() => void handleSyncBoards()}
                      className="rounded-[6px] border border-[var(--brand-ink)]/20 px-2.5 py-1 text-[11px] font-bold dark:border-white/20"
                    >
                      Sync Boards
                    </button>
                    <button
                      type="button"
                      onClick={() => void handleDisconnectAccount(acct.id)}
                      className="rounded-[6px] border border-red-500/40 px-2.5 py-1 text-[11px] font-bold text-red-700 dark:text-red-300"
                    >
                      Disconnect
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </PulseCard>

        <PulseCard title="Account-to-Business Mapping" eyebrow="Tenant & Branch Assignment"
        hint={{
          what: "Displays and manages account-to-business mapping controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes account-to-business mapping governance and day-to-day workflow execution.",
        }}
      >
          <div className="space-y-3">
            <select
              aria-label="Pinterest Account to Map"
              value={activeAccountId}
              onChange={(e) => setSelectedAccountId(e.target.value)}
              className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs font-semibold dark:border-white/20 dark:bg-[#1E293B]"
            >
              <option value="">Select Pinterest Account...</option>
              {accounts.map((a) => (
                <option key={a.id} value={a.id}>
                  @{a.username} ({a.account_type})
                </option>
              ))}
            </select>
            <select
              aria-label="SocionAI Business to Map"
              value={activeMapBizId}
              onChange={(e) => {
                setMapBusinessId(e.target.value);
                setMapLocationId("");
              }}
              className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs font-semibold dark:border-white/20 dark:bg-[#1E293B]"
            >
              <option value="">Select SocionAI Business...</option>
              {(businessesQuery.data ?? []).map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name}
                </option>
              ))}
            </select>
            <select
              aria-label="Optional Branch Location"
              value={mapLocationId}
              onChange={(e) => setMapLocationId(e.target.value)}
              className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs font-semibold dark:border-white/20 dark:bg-[#1E293B]"
            >
              <option value="">Organization-Wide / No Specific Branch</option>
              {(locationsQuery.data ?? []).map((loc) => (
                <option key={loc.id} value={loc.id}>
                  {loc.name}
                </option>
              ))}
            </select>
            <label className="flex items-center gap-2 text-xs font-semibold">
              <input
                type="checkbox"
                checked={mapDefaultPublish}
                onChange={(e) => setMapDefaultPublish(e.target.checked)}
              />
              Set as default Pinterest account for this business
            </label>
            <button
              type="button"
              data-testid="pinterest-map-btn"
              onClick={() => void handleMapAccount()}
              className="rounded-[6px] bg-[var(--brand-ink)] px-4 py-1.5 text-xs font-bold uppercase tracking-wider text-white hover:bg-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)]"
            >
              Save Mapping
            </button>
            <div className="pt-2 text-xs opacity-80">
              Active mappings: <strong>{mappings.length}</strong>
            </div>
          </div>
        </PulseCard>
      </div>

      {/* 3. Boards CRUD & Media Staging */}
      <div className="grid gap-6 md:grid-cols-2">
        <PulseCard title="Boards Management" eyebrow="GET/POST/PATCH /v5/boards"
        hint={{
          what: "Displays and manages boards management controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes boards management governance and day-to-day workflow execution.",
        }}
      >
          <div className="space-y-3">
            <input
              type="text"
              data-testid="pinterest-board-name-input"
              value={boardName}
              onChange={(e) => setBoardName(e.target.value)}
              placeholder="Board Name (max 180 chars)"
              className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs font-semibold dark:border-white/20 dark:bg-[#1E293B]"
            />
            <input
              type="text"
              value={boardDescription}
              onChange={(e) => setBoardDescription(e.target.value)}
              placeholder="Board Description (max 500 chars)"
              className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs font-semibold dark:border-white/20 dark:bg-[#1E293B]"
            />
            <div className="grid grid-cols-2 gap-2">
              <select
                value={boardPrivacy}
                onChange={(e) =>
                  setBoardPrivacy(e.target.value as "PUBLIC" | "PROTECTED" | "SECRET")
                }
                className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs font-semibold dark:border-white/20 dark:bg-[#1E293B]"
              >
                <option value="PUBLIC">PUBLIC</option>
                <option value="PROTECTED">PROTECTED</option>
                <option value="SECRET">SECRET (boards:write_secret)</option>
              </select>
              <select
                value={activeBoardBizId}
                onChange={(e) => setBoardBusinessId(e.target.value)}
                className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs font-semibold dark:border-white/20 dark:bg-[#1E293B]"
              >
                <option value="">Optional Business...</option>
                {(businessesQuery.data ?? []).map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="flex gap-2">
              <button
                type="button"
                data-testid="pinterest-create-board-btn"
                onClick={() => void handleCreateBoard()}
                className="rounded-[6px] bg-[var(--brand-primary)] px-4 py-1.5 text-xs font-bold uppercase tracking-wider text-white hover:opacity-90"
              >
                Create Board
              </button>
              <button
                type="button"
                onClick={() => void handleSyncBoards()}
                className="rounded-[6px] border border-[var(--brand-ink)]/20 px-4 py-1.5 text-xs font-bold dark:border-white/20"
              >
                Sync Boards
              </button>
            </div>

            <div className="space-y-2 pt-2">
              {boards.map((b) => (
                <div
                  key={b.id}
                  data-testid={`pinterest-board-${b.board_id}`}
                  className="flex items-center justify-between rounded-[6px] border border-[var(--brand-ink)]/10 px-3 py-2 text-xs dark:border-white/10"
                >
                  <div>
                    <p className="font-bold">{b.name}</p>
                    <p className="opacity-70">
                      {b.pin_count} Pins • {b.privacy}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => setPinBoardId(b.id)}
                    className="rounded-[6px] border border-[var(--brand-ink)]/20 px-2.5 py-1 text-[11px] font-bold dark:border-white/20"
                  >
                    {activeBoardId === b.id ? "Selected" : "Use in Composer"}
                  </button>
                </div>
              ))}
            </div>
          </div>
        </PulseCard>

        <PulseCard title="Media Staging & 3-Step /v5/media Upload" eyebrow="JPEG/PNG & MP4/MOV"
        hint={{
          what: "Displays and manages media staging & 3-step /v5/media upload controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes media staging & 3-step /v5/media upload governance and day-to-day workflow execution.",
        }}
      >
          <div className="space-y-3">
            <div className="grid grid-cols-2 gap-2">
              <select
                value={mediaKind}
                onChange={(e) => {
                  const kind = e.target.value as "IMAGE" | "VIDEO";
                  setMediaKind(kind);
                  if (kind === "VIDEO") {
                    setMediaFilename("campaign-reel.mp4");
                    setMediaMimeType("video/mp4");
                  } else {
                    setMediaFilename("spring-campaign.jpg");
                    setMediaMimeType("image/jpeg");
                  }
                }}
                className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs font-semibold dark:border-white/20 dark:bg-[#1E293B]"
              >
                <option value="IMAGE">IMAGE (image_base64 via S3)</option>
                <option value="VIDEO">VIDEO (3-step /v5/media → S3)</option>
              </select>
              <input
                type="number"
                min={1024}
                value={mediaSizeBytes}
                onChange={(e) => setMediaSizeBytes(Number(e.target.value))}
                className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs font-semibold dark:border-white/20 dark:bg-[#1E293B]"
              />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <input
                type="text"
                value={mediaFilename}
                onChange={(e) => setMediaFilename(e.target.value)}
                placeholder="Filename"
                className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs font-semibold dark:border-white/20 dark:bg-[#1E293B]"
              />
              <input
                type="text"
                value={mediaMimeType}
                onChange={(e) => setMediaMimeType(e.target.value)}
                placeholder="MIME type"
                className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs font-semibold dark:border-white/20 dark:bg-[#1E293B]"
              />
            </div>
            <button
              type="button"
              data-testid="pinterest-stage-media-btn"
              onClick={() => void handlePresignAndStageMedia()}
              className="rounded-[6px] bg-[var(--brand-ink)] px-4 py-1.5 text-xs font-bold uppercase tracking-wider text-white hover:bg-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)]"
            >
              Pre-Sign &amp; Complete Staging
            </button>
            <div className="space-y-1.5 pt-1 text-xs">
              <p className="opacity-75">
                Active token: <code>{activeMediaRefToken || "none"}</code> • Staged assets:{" "}
                <strong>{mediaUploads.length}</strong>
              </p>
              {mediaUploads.slice(0, 3).map((m) => (
                <div
                  key={m.id}
                  className="flex items-center justify-between rounded-[6px] border border-[var(--brand-ink)]/10 px-2.5 py-1.5 dark:border-white/10"
                >
                  <span className="truncate">
                    {m.original_filename} ({m.media_kind})
                  </span>
                  <StatusBadge status={m.upload_state} />
                </div>
              ))}
            </div>
          </div>
        </PulseCard>
      </div>

      {/* 4. Pin Composer & Lifecycle Table */}
      <PulseCard
        title="Pin Composer & 8-State Publishing Lifecycle"
        eyebrow="image_url • image_base64 • multiple_image_urls (2-5) • video_id"
      
        hint={{
          what: "Displays and manages pin composer & 8-state publishing lifecycle controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes pin composer & 8-state publishing lifecycle governance and day-to-day workflow execution.",
        }}
      >
        <div className="grid gap-3 md:grid-cols-3">
          <select
            aria-label="Target Board"
            data-testid="pinterest-pin-board-select"
            value={activeBoardId}
            onChange={(e) => setPinBoardId(e.target.value)}
            className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs font-semibold dark:border-white/20 dark:bg-[#1E293B]"
          >
            <option value="">Select Board...</option>
            {boards.map((b) => (
              <option key={b.id} value={b.id}>
                {b.name} ({b.privacy})
              </option>
            ))}
          </select>
          <select
            aria-label="Pin Business"
            value={activePinBizId}
            onChange={(e) => setPinBusinessId(e.target.value)}
            className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs font-semibold dark:border-white/20 dark:bg-[#1E293B]"
          >
            <option value="">Select Business...</option>
            {(businessesQuery.data ?? []).map((b) => (
              <option key={b.id} value={b.id}>
                {b.name}
              </option>
            ))}
          </select>
          <select
            aria-label="Media Source Type"
            value={pinMediaSourceType}
            onChange={(e) => setPinMediaSourceType(e.target.value as PinterestMediaSourceOption)}
            className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs font-semibold dark:border-white/20 dark:bg-[#1E293B]"
          >
            <option value="image_url">Image URL (HTTPS)</option>
            <option value="image_base64">Staged Image (Base64)</option>
            <option value="multiple_image_urls">Carousel (2-5 URLs)</option>
            <option value="video_id">Video Pin (/v5/media)</option>
          </select>
        </div>

        <div className="mt-3 grid gap-3 md:grid-cols-2">
          <input
            type="text"
            data-testid="pinterest-pin-title-input"
            value={pinTitle}
            onChange={(e) => setPinTitle(e.target.value)}
            placeholder="Pin Title (max 100 chars)"
            className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs font-semibold dark:border-white/20 dark:bg-[#1E293B]"
          />
          <input
            type="url"
            value={pinLinkUrl}
            onChange={(e) => setPinLinkUrl(e.target.value)}
            placeholder="Destination HTTPS link (optional)"
            className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs font-semibold dark:border-white/20 dark:bg-[#1E293B]"
          />
        </div>

        <div className="mt-3 grid gap-3 md:grid-cols-2">
          <textarea
            rows={2}
            value={pinDescription}
            onChange={(e) => setPinDescription(e.target.value)}
            placeholder="Pin Description (max 800 chars)"
            className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs font-semibold dark:border-white/20 dark:bg-[#1E293B]"
          />
          {pinMediaSourceType === "multiple_image_urls" ? (
            <textarea
              rows={2}
              value={carouselUrlsText}
              onChange={(e) => setCarouselUrlsText(e.target.value)}
              placeholder="2 to 5 HTTPS Image URLs (one per line)"
              className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs font-semibold dark:border-white/20 dark:bg-[#1E293B]"
            />
          ) : (
            <input
              type="text"
              value={pinMediaSourceType === "image_url" ? pinMediaUrl : activeMediaRefToken}
              onChange={(e) =>
                pinMediaSourceType === "image_url"
                  ? setPinMediaUrl(e.target.value)
                  : setActiveMediaRefToken(e.target.value)
              }
              placeholder={
                pinMediaSourceType === "image_url"
                  ? "HTTPS Image URL"
                  : "Staged media_ref_token (auto-staged on Publish Now if empty)"
              }
              className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs font-semibold dark:border-white/20 dark:bg-[#1E293B]"
            />
          )}
        </div>

        <div className="mt-3 flex flex-wrap items-center gap-3">
          <input
            type="text"
            value={pinAltText}
            onChange={(e) => setPinAltText(e.target.value)}
            placeholder="Alt Text (max 500 chars)"
            className="flex-1 rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs font-semibold dark:border-white/20 dark:bg-[#1E293B]"
          />
          <select
            value={pinPublishMode}
            onChange={(e) => setPinPublishMode(e.target.value as PinterestPublishMode)}
            className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs font-semibold dark:border-white/20 dark:bg-[#1E293B]"
          >
            <option value="PUBLISH_NOW">Publish Immediately</option>
            <option value="SCHEDULE">Schedule via SocionAI Celery</option>
            <option value="APPROVAL">Submit for Approval</option>
            <option value="DRAFT">Save as Draft</option>
          </select>
          {pinPublishMode === "SCHEDULE" && (
            <input
              type="datetime-local"
              value={pinScheduledAt}
              onChange={(e) => setPinScheduledAt(e.target.value)}
              className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs font-semibold dark:border-white/20 dark:bg-[#1E293B]"
            />
          )}
          <button
            type="button"
            data-testid="pinterest-create-pin-btn"
            onClick={() => void handleCreatePin()}
            className="rounded-[6px] bg-[var(--brand-primary)] px-4 py-2 text-xs font-bold uppercase tracking-wider text-white hover:opacity-90"
          >
            Create Pin
          </button>
        </div>

        {/* Pins List */}
        <div className="mt-6 space-y-2.5">
          {pins.length === 0 ? (
            <p className="text-xs opacity-70">No Pinterest Pins created yet.</p>
          ) : (
            pins.map((pin) => (
              <div
                key={pin.id}
                data-testid={`pinterest-pin-card-${pin.id}`}
                className="flex flex-wrap items-center justify-between gap-3 rounded-[6px] border border-[var(--brand-ink)]/15 p-3 dark:border-white/15"
              >
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-bold">{pin.title ?? "(untitled pin)"}</span>
                    <StatusBadge status={pin.lifecycle_status} />
                    {pin.is_trial_restricted && <StatusBadge status="TRIAL_RESTRICTED" />}
                  </div>
                  <p className="mt-0.5 text-xs opacity-75">
                    Source: <code>{pin.media_source_type}</code>
                    {pin.pinterest_pin_id ? ` • Pin ID: ${pin.pinterest_pin_id}` : ""}
                    {pin.scheduled_at
                      ? ` • Scheduled: ${new Date(pin.scheduled_at).toLocaleString()}`
                      : ""}
                  </p>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {pin.lifecycle_status === "DRAFT" && (
                    <button
                      type="button"
                      onClick={() => void handlePinAction(pin.id, "/submit")}
                      className="rounded-[6px] border border-[var(--brand-ink)]/20 px-2.5 py-1 text-[11px] font-bold dark:border-white/20"
                    >
                      Submit
                    </button>
                  )}
                  {(pin.lifecycle_status === "PENDING_APPROVAL" ||
                    pin.lifecycle_status === "DRAFT") && (
                    <button
                      type="button"
                      onClick={() => void handlePinAction(pin.id, "/approve")}
                      className="rounded-[6px] border border-[var(--brand-ink)]/20 px-2.5 py-1 text-[11px] font-bold dark:border-white/20"
                    >
                      Approve
                    </button>
                  )}
                  {(pin.lifecycle_status === "APPROVED" || pin.lifecycle_status === "DRAFT") && (
                    <button
                      type="button"
                      onClick={() => void handlePinAction(pin.id, "/publish-now")}
                      className="rounded-[6px] bg-[var(--brand-ink)] px-2.5 py-1 text-[11px] font-bold text-white dark:bg-white dark:text-[var(--brand-ink)]"
                    >
                      Publish Now
                    </button>
                  )}
                  {pin.lifecycle_status === "FAILED" && (
                    <button
                      type="button"
                      onClick={() => void handlePinAction(pin.id, "/retry")}
                      className="rounded-[6px] border border-[var(--brand-ink)]/20 px-2.5 py-1 text-[11px] font-bold dark:border-white/20"
                    >
                      Retry
                    </button>
                  )}
                  {confirmDeletePinId === pin.id ? (
                    <button
                      type="button"
                      onClick={() => void handlePinAction(pin.id, "?confirm=true", "DELETE")}
                      className="rounded-[6px] bg-red-600 px-2.5 py-1 text-[11px] font-bold text-white"
                    >
                      Confirm Delete
                    </button>
                  ) : (
                    <button
                      type="button"
                      onClick={() =>
                        pin.lifecycle_status === "PUBLISHED"
                          ? setConfirmDeletePinId(pin.id)
                          : void handlePinAction(pin.id, "?confirm=true", "DELETE")
                      }
                      className="rounded-[6px] border border-red-500/40 px-2.5 py-1 text-[11px] font-bold text-red-700 dark:text-red-300"
                    >
                      Delete
                    </button>
                  )}
                </div>
              </div>
            ))
          )}
        </div>
      </PulseCard>

      {/* 5. Analytics & Sync Telemetry */}
      <div className="grid gap-6 md:grid-cols-2">
        <PulseCard
          title="Pinterest Business Analytics"
          eyebrow="Business Account Required • <= 90-Day Window • Derived Board Rollup"
        
        hint={{
          what: "Displays and manages pinterest business analytics controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes pinterest business analytics governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
          <div className="space-y-3">
            <div className="grid grid-cols-2 gap-2">
              <input
                type="date"
                value={analyticsStart}
                onChange={(e) => setAnalyticsStart(e.target.value)}
                className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-1.5 text-xs font-semibold dark:border-white/20 dark:bg-[#1E293B]"
              />
              <input
                type="date"
                value={analyticsEnd}
                onChange={(e) => setAnalyticsEnd(e.target.value)}
                className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-1.5 text-xs font-semibold dark:border-white/20 dark:bg-[#1E293B]"
              />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <select
                value={analyticsBoardId}
                onChange={(e) => setAnalyticsBoardId(e.target.value)}
                className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-1.5 text-xs font-semibold dark:border-white/20 dark:bg-[#1E293B]"
              >
                <option value="">Account-Wide (or select Board rollup)</option>
                {boards.map((b) => (
                  <option key={b.id} value={b.id}>
                    Board Rollup: {b.name}
                  </option>
                ))}
              </select>
              <select
                value={analyticsPinId}
                onChange={(e) => setAnalyticsPinId(e.target.value)}
                className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-1.5 text-xs font-semibold dark:border-white/20 dark:bg-[#1E293B]"
              >
                <option value="">All Pins (or select specific Pin)</option>
                {pins
                  .filter((p) => p.pinterest_pin_id)
                  .map((p) => (
                    <option key={p.id} value={p.id}>
                      Pin: {p.title ?? p.pinterest_pin_id}
                    </option>
                  ))}
              </select>
            </div>
            <button
              type="button"
              data-testid="pinterest-analytics-btn"
              onClick={() => void handleQueryAnalytics()}
              className="rounded-[6px] bg-[var(--brand-ink)] px-4 py-1.5 text-xs font-bold uppercase tracking-wider text-white hover:bg-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)]"
            >
              Run Analytics Report
            </button>

            {analyticsQueryResult?.derived_rollup && (
              <p className="rounded-[6px] border border-amber-500/40 bg-amber-500/10 p-2 text-xs">
                Board analytics derived from Pin-level aggregation (no native{" "}
                <code>/boards/&#123;id&#125;/analytics</code> API endpoint).
              </p>
            )}

            {analyticsRecords.length > 0 && (
              <DataTable
                testId="pinterest-analytics-table"
                exportFilename="pinterest-analytics"
                rows={analyticsRecords.slice(0, 7)}
                rowKey={(r) => r.id}
                columns={[
                  {
                    key: "date_key",
                    header: "Date",
                    exportValue: (r) => r.date_key,
                    render: (r) => r.date_key,
                  },
                  {
                    key: "report_scope",
                    header: "Scope",
                    exportValue: (r) => r.report_scope,
                    render: (r) => r.report_scope,
                  },
                  {
                    key: "impressions",
                    header: "Impressions",
                    exportValue: (r) => r.impressions,
                    render: (r) => r.impressions.toLocaleString(),
                  },
                  {
                    key: "pin_clicks",
                    header: "Clicks",
                    exportValue: (r) => r.pin_clicks,
                    render: (r) => r.pin_clicks.toLocaleString(),
                  },
                  {
                    key: "saves",
                    header: "Saves",
                    exportValue: (r) => r.saves,
                    render: (r) => r.saves.toLocaleString(),
                  },
                ]}
              />
            )}
          </div>
        </PulseCard>

        <PulseCard title="Polling Sync Audit & Unsupported Capabilities" eyebrow="600s Cadence"
        hint={{
          what: "Displays and manages polling sync audit & unsupported capabilities controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes polling sync audit & unsupported capabilities governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
          <div className="space-y-3">
            <div className="space-y-1.5">
              {syncLogs.slice(0, 5).map((log) => (
                <div
                  key={log.id}
                  className="flex items-center justify-between rounded-[6px] border border-[var(--brand-ink)]/10 px-3 py-1.5 text-xs dark:border-white/10"
                >
                  <div>
                    <span className="font-bold">{log.sync_type}</span> • {log.items_processed}{" "}
                    items ({log.rate_limit_category})
                  </div>
                  <StatusBadge status={log.status} />
                </div>
              ))}
              {syncLogs.length === 0 && (
                <p className="text-xs opacity-70">No polling sync logs recorded yet.</p>
              )}
            </div>

            <div className="rounded-[6px] border border-[var(--brand-ink)]/10 bg-[#F0FDFA]/40 p-3 text-xs dark:border-white/10 dark:bg-[#1E293B]">
              <p className="font-bold mb-1">Verified Unsupported Pinterest v5 Capabilities:</p>
              <ul className="list-disc list-inside space-y-0.5 opacity-80">
                {capabilities
                  .filter((c) => !c.is_supported)
                  .map((c) => (
                    <li key={c.capability_key}>
                      <code>{c.capability_key}</code>: {c.access_restrictions}
                    </li>
                  ))}
                {capabilities.filter((c) => !c.is_supported).length === 0 && (
                  <>
                    <li>Comments read/reply &amp; Direct Messaging (not in v5 API)</li>
                    <li>Organic Push Webhooks (Lead Ads webhooks only; polling 600s)</li>
                    <li>Native Board Analytics route (derived from Pin rollup)</li>
                  </>
                )}
              </ul>
            </div>
          </div>
        </PulseCard>
      </div>
    </div>
  );
}
