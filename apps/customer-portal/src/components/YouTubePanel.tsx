"use client";

import type {
  Business,
  ProviderCapability,
  YouTubeAnalyticsRecord,
  YouTubeBusinessMapping,
  YouTubeChannel,
  YouTubeComment,
  YouTubePlaylist,
  YouTubePlaylistItem,
  YouTubeStatusSummary,
  YouTubeSyncLog,
  YouTubeUploadSession,
  YouTubeVideo,
} from "@socion/ts-types";
import { ApiClientError, DataTable, PulseCard, StatusBadge, apiRequest, ProviderBrandIcon } from "@socion/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
import { useCustomerSessionStore } from "@/store/session";

function formatShortLabel(ratio: string, durationSec: number): boolean {
  const norm = ratio.trim().toLowerCase();
  return (norm === "9:16" || norm === "1:1") && durationSec > 0 && durationSec <= 180;
}

export function YouTubePanel(): React.ReactElement {
  const { user, accessToken, activeOrgId } = useCustomerSessionStore();
  const queryClient = useQueryClient();

  const [includeAnalyticsScope, setIncludeAnalyticsScope] = useState(true);
  const [selectedChannelDbId, setSelectedChannelDbId] = useState<string>("");
  const [mapBusinessId, setMapBusinessId] = useState<string>("");
  const [mapDefaultPublish, setMapDefaultPublish] = useState(true);

  // Media pre-sign + upload session state
  const [mediaFilename, setMediaFilename] = useState("launch-overview.mp4");
  const [mediaMimeType, setMediaMimeType] = useState("video/mp4");
  const [mediaSizeBytes, setMediaSizeBytes] = useState(524288);
  const [activeUploadSessionId, setActiveUploadSessionId] = useState<string>("");
  const [activeMediaRefToken, setActiveMediaRefToken] = useState<string>("");

  // Video composer state
  const [videoBusinessId, setVideoBusinessId] = useState<string>("");
  const [videoTitle, setVideoTitle] = useState("SocionAI Marketing Automation Launch");
  const [videoDescription, setVideoDescription] = useState(
    "Unified omnichannel publishing, YouTube analytics, and brand governance walkthrough."
  );
  const [videoTagsText, setVideoTagsText] = useState("socionai,marketing,youtube");
  const [videoCategory, setVideoCategory] = useState("22");
  const [videoPrivacy, setVideoPrivacy] = useState<"private" | "unlisted" | "public">("public");
  const [videoAspectRatio, setVideoAspectRatio] = useState("16:9");
  const [videoDurationSec, setVideoDurationSec] = useState(95);
  const [scheduledAtInput, setScheduledAtInput] = useState("");
  const [useNativePublishAt, setUseNativePublishAt] = useState(true);
  const [publishMode, setPublishMode] = useState<"PUBLISH_NOW" | "SCHEDULE" | "DRAFT" | "APPROVAL">(
    "PUBLISH_NOW"
  );

  // Video confirm deletion & inline metadata edit
  const [confirmDeleteVideoId, setConfirmDeleteVideoId] = useState<string | null>(null);
  const [captionVideoId, setCaptionVideoId] = useState<string>("");
  const [captionText, setCaptionText] = useState("1\n00:00:00,000 --> 00:00:03,000\nWelcome to SocionAI.");

  // Comments & replies
  const [replyDrafts, setReplyDrafts] = useState<Record<string, string>>({});

  // Playlists
  const [playlistTitle, setPlaylistTitle] = useState("Product Walkthroughs");
  const [playlistPrivacy, setPlaylistPrivacy] = useState<"private" | "unlisted" | "public">("public");
  const [selectedPlaylistId, setSelectedPlaylistId] = useState<string>("");
  const [playlistVideoIdInput, setPlaylistVideoIdInput] = useState("");

  // Analytics query
  const [analyticsStartDate, setAnalyticsStartDate] = useState("2026-11-01");
  const [analyticsEndDate, setAnalyticsEndDate] = useState("2026-11-26");
  const [analyticsVideoDbId, setAnalyticsVideoDbId] = useState<string>("");
  const [comparisonResults, setComparisonResults] = useState<
    Array<{
      video_db_id: string;
      title: string;
      total_views: number;
      total_minutes_watched: number;
      total_likes: number;
      total_comments: number;
    }>
  >([]);

  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const invalidateYouTubeQueries = async (): Promise<void> => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ["youtube-status"] }),
      queryClient.invalidateQueries({ queryKey: ["youtube-channels"] }),
      queryClient.invalidateQueries({ queryKey: ["youtube-mappings"] }),
      queryClient.invalidateQueries({ queryKey: ["youtube-upload-sessions"] }),
      queryClient.invalidateQueries({ queryKey: ["youtube-videos"] }),
      queryClient.invalidateQueries({ queryKey: ["youtube-comments"] }),
      queryClient.invalidateQueries({ queryKey: ["youtube-playlists"] }),
      queryClient.invalidateQueries({ queryKey: ["youtube-analytics"] }),
      queryClient.invalidateQueries({ queryKey: ["youtube-sync-logs"] }),
      queryClient.invalidateQueries({ queryKey: ["unified-calendar"] }),
    ]);
  };

  const statusQuery = useQuery({
    queryKey: ["youtube-status", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<YouTubeStatusSummary>("/api/v1/integrations/youtube/status", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const capabilitiesQuery = useQuery({
    queryKey: ["youtube-capabilities", user?.id],
    enabled: Boolean(user),
    queryFn: async () =>
      (
        await apiRequest<ProviderCapability[]>("/api/v1/integrations/youtube/capabilities", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const businessesQuery = useQuery({
    queryKey: ["customer-businesses-for-yt", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<Business[]>("/api/v1/businesses", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const channelsQuery = useQuery({
    queryKey: ["youtube-channels", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<YouTubeChannel[]>("/api/v1/integrations/youtube/channels", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const mappingsQuery = useQuery({
    queryKey: ["youtube-mappings", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<YouTubeBusinessMapping[]>("/api/v1/integrations/youtube/mappings", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const uploadSessionsQuery = useQuery({
    queryKey: ["youtube-upload-sessions", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<YouTubeUploadSession[]>("/api/v1/integrations/youtube/media/sessions", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const videosQuery = useQuery({
    queryKey: ["youtube-videos", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<YouTubeVideo[]>("/api/v1/integrations/youtube/videos", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const commentsQuery = useQuery({
    queryKey: ["youtube-comments", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<YouTubeComment[]>("/api/v1/integrations/youtube/comments", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const playlistsQuery = useQuery({
    queryKey: ["youtube-playlists", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<YouTubePlaylist[]>("/api/v1/integrations/youtube/playlists", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const activeChannelId = selectedChannelDbId || channelsQuery.data?.[0]?.id || "";
  const activePlaylistId = selectedPlaylistId || playlistsQuery.data?.[0]?.id || "";
  const activeMapBizId = mapBusinessId || businessesQuery.data?.[0]?.id || "";
  const activeVideoBizId = videoBusinessId || businessesQuery.data?.[0]?.id || "";

  const playlistItemsQuery = useQuery({
    queryKey: ["youtube-playlist-items", activeOrgId, activePlaylistId, user?.id],
    enabled: Boolean(user && activeOrgId && activePlaylistId),
    queryFn: async () =>
      (
        await apiRequest<YouTubePlaylistItem[]>(
          `/api/v1/integrations/youtube/playlists/${activePlaylistId}/items`,
          { accessToken, organizationId: activeOrgId }
        )
      ).data,
  });

  const analyticsQuery = useQuery({
    queryKey: ["youtube-analytics", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<YouTubeAnalyticsRecord[]>(
          "/api/v1/integrations/youtube/analytics/records",
          { accessToken, organizationId: activeOrgId }
        )
      ).data,
  });

  const syncLogsQuery = useQuery({
    queryKey: ["youtube-sync-logs", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<YouTubeSyncLog[]>("/api/v1/integrations/youtube/sync-logs", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const handleOAuthConnect = async (): Promise<void> => {
    setErrorMsg(null);
    setFeedback(null);
    try {
      const authRes = await apiRequest<{ state: string; authorization_url: string }>(
        "/api/v1/integrations/youtube/oauth/authorize",
        {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          body: {
            redirect_uri: "http://localhost:3001/integrations/callback",
            include_analytics: includeAnalyticsScope,
          },
        }
      );
      let isSandbox = statusQuery.data?.sandbox_mode;
      if (isSandbox === undefined) {
        const fresh = await apiRequest<YouTubeStatusSummary>(
          "/api/v1/integrations/youtube/status",
          { accessToken, organizationId: activeOrgId }
        );
        isSandbox = fresh.data.sandbox_mode;
      }
      if (isSandbox) {
        await apiRequest("/api/v1/integrations/youtube/oauth/callback", {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          body: {
            state: authRes.data.state,
            code: `sandbox_yt_code_${Date.now()}`,
            redirect_uri: "http://localhost:3001/integrations/callback",
          },
        });
        await invalidateYouTubeQueries();
        setFeedback(
          "Connected Google OAuth (select_account + PKCE) and discovered YouTube channel(s)."
        );
      } else {
        setFeedback(`Google OAuth URL ready: ${authRes.data.authorization_url}`);
      }
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to connect YouTube.");
    }
  };

  const handleSyncAll = async (): Promise<void> => {
    setErrorMsg(null);
    setFeedback(null);
    try {
      const res = await apiRequest<{
        channels_synced: number;
        comments_synced: number;
        playlists_synced: number;
      }>("/api/v1/integrations/youtube/sync", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          channel_db_id: activeChannelId || null,
          sync_comments: true,
          sync_playlists: true,
          subscribe_websub: true,
        },
      });
      await invalidateYouTubeQueries();
      setFeedback(
        `Synced ${res.data.channels_synced} channel(s), ${res.data.comments_synced} comment(s), ${res.data.playlists_synced} playlist(s).`
      );
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "YouTube full sync failed.");
    }
  };

  const handleMapChannel = async (): Promise<void> => {
    if (!activeChannelId || !activeMapBizId) {
      setErrorMsg("Select both a YouTube channel and a SocionAI Business to map.");
      return;
    }
    setErrorMsg(null);
    try {
      await apiRequest("/api/v1/integrations/youtube/mappings", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          channel_db_id: activeChannelId,
          business_id: activeMapBizId,
          is_default_for_publishing: mapDefaultPublish,
        },
      });
      await invalidateYouTubeQueries();
      setFeedback("Mapped YouTube channel to SocionAI Business.");
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to map channel.");
    }
  };

  const handlePresignAndReadyMedia = async (): Promise<void> => {
    if (!activeChannelId) {
      setErrorMsg("Connect and select a YouTube channel before preparing media.");
      return;
    }
    setErrorMsg(null);
    try {
      const pre = await apiRequest<{
        upload_session_id: string;
        media_ref_token: string;
        presigned_upload_url: string;
      }>("/api/v1/integrations/youtube/media/presign", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          channel_db_id: activeChannelId,
          original_filename: mediaFilename,
          mime_type: mediaMimeType,
          file_size_bytes: Number(mediaSizeBytes),
          chunk_size_bytes: 262144,
        },
      });
      await apiRequest(`/api/v1/integrations/youtube/media/${pre.data.upload_session_id}/complete`, {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
      });
      setActiveUploadSessionId(pre.data.upload_session_id);
      setActiveMediaRefToken(pre.data.media_ref_token);
      await invalidateYouTubeQueries();
      setFeedback(`Media upload session ${pre.data.media_ref_token} ready (256 KB aligned).`);
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to prepare upload media.");
    }
  };

  const handleCreateVideo = async (): Promise<void> => {
    if (!activeChannelId || !activeVideoBizId) {
      setErrorMsg("Channel and SocionAI Business are required to create a video.");
      return;
    }
    setErrorMsg(null);
    try {
      let sessionIdToUse = activeUploadSessionId;
      if (!sessionIdToUse && publishMode === "PUBLISH_NOW") {
        // Automatically pre-sign a sandbox-ready session if user clicks Publish immediately
        const pre = await apiRequest<{
          upload_session_id: string;
          media_ref_token: string;
        }>("/api/v1/integrations/youtube/media/presign", {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          body: {
            channel_db_id: activeChannelId,
            original_filename: mediaFilename,
            mime_type: mediaMimeType,
            file_size_bytes: Number(mediaSizeBytes),
            chunk_size_bytes: 262144,
          },
        });
        await apiRequest(
          `/api/v1/integrations/youtube/media/${pre.data.upload_session_id}/complete`,
          { method: "POST", accessToken, organizationId: activeOrgId }
        );
        sessionIdToUse = pre.data.upload_session_id;
        setActiveUploadSessionId(sessionIdToUse);
        setActiveMediaRefToken(pre.data.media_ref_token);
      }

      const tags = videoTagsText
        .split(",")
        .map((t) => t.trim())
        .filter(Boolean);

      const scheduledIso =
        publishMode === "SCHEDULE" && scheduledAtInput
          ? new Date(scheduledAtInput).toISOString()
          : null;

      await apiRequest("/api/v1/integrations/youtube/videos", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        headers: {
          "Idempotency-Key": `yt-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
        },
        body: {
          channel_db_id: activeChannelId,
          business_id: activeVideoBizId,
          upload_session_id: sessionIdToUse || null,
          title: videoTitle,
          description: videoDescription,
          tags,
          category_id: videoCategory,
          privacy_status: videoPrivacy,
          aspect_ratio: videoAspectRatio,
          duration_seconds: Number(videoDurationSec),
          scheduled_at: scheduledIso,
          use_native_publish_at: useNativePublishAt,
          submit_for_approval: publishMode === "APPROVAL",
          publish_immediately: publishMode === "PUBLISH_NOW",
          auto_upload: true,
        },
      });
      await invalidateYouTubeQueries();
      setFeedback(`YouTube video created (${publishMode}).`);
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to create YouTube video.");
    }
  };

  const handleVideoAction = async (
    videoId: string,
    actionPath: string,
    method: "POST" | "DELETE" = "POST",
    body?: unknown
  ): Promise<void> => {
    setErrorMsg(null);
    try {
      await apiRequest(`/api/v1/integrations/youtube/videos/${videoId}${actionPath}`, {
        method,
        accessToken,
        organizationId: activeOrgId,
        body,
      });
      setConfirmDeleteVideoId(null);
      await invalidateYouTubeQueries();
      setFeedback(`Video action '${actionPath}' completed.`);
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Video action failed.");
    }
  };

  const handleUploadCaption = async (videoId: string): Promise<void> => {
    setErrorMsg(null);
    try {
      await apiRequest(`/api/v1/integrations/youtube/videos/${videoId}/captions`, {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          language: "en",
          name: "English Subtitles",
          is_draft: false,
          mime_type: "text/plain",
          content_text: captionText,
        },
      });
      setCaptionVideoId("");
      await invalidateYouTubeQueries();
      setFeedback("Uploaded subtitle/caption track to YouTube video.");
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Caption upload failed.");
    }
  };

  const handleCreatePlaylist = async (): Promise<void> => {
    if (!activeChannelId) return;
    setErrorMsg(null);
    try {
      const res = await apiRequest<YouTubePlaylist>("/api/v1/integrations/youtube/playlists", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          channel_db_id: activeChannelId,
          title: playlistTitle,
          privacy_status: playlistPrivacy,
        },
      });
      setSelectedPlaylistId(res.data.id);
      await invalidateYouTubeQueries();
      setFeedback(`Created playlist '${res.data.title}'.`);
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to create playlist.");
    }
  };

  const handleAddPlaylistItem = async (): Promise<void> => {
    if (!activePlaylistId || !playlistVideoIdInput.trim()) return;
    setErrorMsg(null);
    try {
      await apiRequest(`/api/v1/integrations/youtube/playlists/${activePlaylistId}/items`, {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: { youtube_video_id: playlistVideoIdInput.trim() },
      });
      setPlaylistVideoIdInput("");
      await queryClient.invalidateQueries({ queryKey: ["youtube-playlist-items"] });
      await invalidateYouTubeQueries();
      setFeedback("Added video to playlist.");
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to add video to playlist.");
    }
  };

  const handleQueryAnalytics = async (): Promise<void> => {
    if (!activeChannelId) return;
    setErrorMsg(null);
    try {
      await apiRequest("/api/v1/integrations/youtube/analytics/query", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          channel_db_id: activeChannelId,
          video_db_id: analyticsVideoDbId || null,
          start_date: analyticsStartDate,
          end_date: analyticsEndDate,
          dimensions: ["day"],
          persist_snapshot: true,
        },
      });
      await invalidateYouTubeQueries();
      setFeedback("YouTube Analytics API v2 report refreshed.");
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Analytics query failed.");
    }
  };

  const handleCompareVideos = async (): Promise<void> => {
    const uploadedVids = (videosQuery.data ?? []).filter((v) => v.youtube_video_id).slice(0, 5);
    if (!activeChannelId || uploadedVids.length === 0) {
      setErrorMsg("Upload at least one YouTube video before running comparison.");
      return;
    }
    setErrorMsg(null);
    try {
      const res = await apiRequest<
        Array<{
          video_db_id: string;
          title: string;
          total_views: number;
          total_minutes_watched: number;
          total_likes: number;
          total_comments: number;
        }>
      >("/api/v1/integrations/youtube/analytics/compare", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          channel_db_id: activeChannelId,
          video_db_ids: uploadedVids.map((v) => v.id),
          start_date: analyticsStartDate,
          end_date: analyticsEndDate,
        },
      });
      setComparisonResults(res.data);
      setFeedback(`Compared ${res.data.length} YouTube video(s).`);
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Video comparison failed.");
    }
  };

  const statusData = statusQuery.data;
  const channels = channelsQuery.data ?? [];
  const mappings = mappingsQuery.data ?? [];
  const uploadSessions = uploadSessionsQuery.data ?? [];
  const videos = videosQuery.data ?? [];
  const comments = commentsQuery.data ?? [];
  const playlists = playlistsQuery.data ?? [];
  const playlistItems = playlistItemsQuery.data ?? [];
  const analyticsRows = analyticsQuery.data ?? [];
  const syncLogs = syncLogsQuery.data ?? [];
  const capabilities = capabilitiesQuery.data ?? [];
  const shortPreview = formatShortLabel(videoAspectRatio, Number(videoDurationSec));

  return (
    <div className="space-y-6" data-testid="youtube-panel">
      {/* 1. Command Center Status & Quota Overview */}
      <PulseCard
        title="YouTube Data API v3 & Analytics Studio"
        icon={<ProviderBrandIcon providerKey="youtube" size="md" />}
        hint={{
          what: "YouTube channel uploads, metadata management, and Data API v3 quota tracking.",
          when: "Recalculated after every video upload or channel analytics sync.",
          why: "Prevents exceeding the daily 10,000-unit YouTube Data API quota.",
          formula: "Quota Used % = (Quota Units Used Today / Daily Quota Limit) * 100",
        }}
        eyebrow={`Daily Quota ${statusData?.quota_units_used_today ?? 0}/${statusData?.quota_daily_limit ?? 10000} units • Uploads ${statusData?.upload_calls_used_today ?? 0}/${statusData?.upload_daily_limit ?? 100}`}
      >
        <div className="mb-4 flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge status={statusData?.connected ? "CONNECTED" : "DISCONNECTED"} />
            {statusData?.sandbox_mode && <StatusBadge status="SANDBOX_MODE" />}
            {statusData && !statusData.app_verified && (
              <StatusBadge status="UNVERIFIED_APP_PRIVATE_ONLY" />
            )}
            <span className="text-xs font-semibold opacity-75">
              {statusData?.channels_count ?? 0} Channels • {statusData?.videos_count ?? 0} Videos (
              {statusData?.published_videos_count ?? 0} Published) •{" "}
              {statusData?.playlists_count ?? 0} Playlists
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <label className="flex items-center gap-1.5 text-xs font-semibold">
              <input
                type="checkbox"
                data-testid="youtube-analytics-scope-toggle"
                checked={includeAnalyticsScope}
                onChange={(e) => setIncludeAnalyticsScope(e.target.checked)}
              />
              Include Analytics API Scope (`yt-analytics.readonly`)
            </label>
            <button
              type="button"
              data-testid="youtube-connect-btn"
              onClick={() => void handleOAuthConnect()}
              className="rounded-[6px] bg-[var(--brand-primary)] px-4 py-1.5 text-xs font-bold uppercase tracking-wider text-white hover:opacity-90"
            >
              Connect YouTube
            </button>
            <button
              type="button"
              data-testid="youtube-sync-all-btn"
              onClick={() => void handleSyncAll()}
              className="rounded-[6px] bg-[var(--brand-ink)] px-4 py-1.5 text-xs font-bold uppercase tracking-wider text-white hover:bg-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)]"
            >
              Sync All
            </button>
          </div>
        </div>

        <p className="rounded-[6px] border border-[var(--brand-ink)]/10 bg-[#F0FDFA]/50 p-3 text-xs dark:border-white/10 dark:bg-[#1E293B]">
          <strong>API Governance & Verification:</strong> Google OAuth uses PKCE +{" "}
          <code>prompt=consent select_account</code> for Brand Account channel selection. Unverified
          Google Cloud API projects have uploaded videos locked to <code>private</code> by YouTube
          until audit completion. Live streaming & Brand Account manager rosters are unsupported via
          official APIs.
        </p>

        {feedback && (
          <div
            data-testid="youtube-feedback-banner"
            className="mt-3 rounded-[6px] border border-emerald-500/40 bg-emerald-500/10 px-4 py-2 text-xs font-semibold text-emerald-700 dark:text-emerald-300"
          >
            {feedback}
          </div>
        )}
        {errorMsg && (
          <div
            data-testid="youtube-error-banner"
            className="mt-3 rounded-[6px] border border-red-500/40 bg-red-500/10 px-4 py-2 text-xs font-semibold text-red-700 dark:text-red-300"
          >
            {errorMsg}
          </div>
        )}
      </PulseCard>

      {/* 2. Connected Channels (Separate Google Identity) & Business Mapping */}
      <div className="grid gap-6 md:grid-cols-2">
        <PulseCard
          title="YouTube Channels & Google OIDC Identity"
          eyebrow="Channels discovered via channels.list(mine=true)"
        
        hint={{
          what: "Displays and manages youtube channels & google oidc identity controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes youtube channels & google oidc identity governance and day-to-day workflow execution.",
        }}
      >
          {channels.length === 0 ? (
            <p className="text-xs opacity-70" data-testid="youtube-no-channels-msg">
              No YouTube channels discovered yet. Connect a Google account that owns or manages a
              YouTube channel.
            </p>
          ) : (
            <div className="space-y-3">
              {channels.map((ch) => (
                <div
                  key={ch.id}
                  data-testid={`youtube-channel-card-${ch.channel_id}`}
                  className="rounded-[6px] border border-[var(--brand-ink)]/15 p-3 dark:border-white/15"
                >
                  <div className="flex items-center justify-between gap-2">
                    <div>
                      <p className="text-sm font-bold">{ch.title}</p>
                      <p className="text-xs opacity-75">
                        {ch.custom_url ?? ch.channel_id} • {ch.country ?? "N/A"} •{" "}
                        {ch.is_linked_brand_account ? "Brand Account" : "Personal Channel"}
                      </p>
                    </div>
                    <StatusBadge
                      status={ch.websub_subscribed ? "WEBSUB_ACTIVE" : "POLLING_ONLY"}
                    />
                  </div>
                  <p className="mt-2 text-xs opacity-80">
                    Google Identity: <strong>{ch.google_email ?? "N/A"}</strong> (
                    <code>{ch.google_account_sub ?? "N/A"}</code>)
                  </p>
                  <p className="mt-1 text-xs font-semibold">
                    {ch.subscriber_count.toLocaleString()} Subscribers • {ch.video_count} Videos •{" "}
                    {ch.view_count.toLocaleString()} Public Data v3 Views
                  </p>
                  <div className="mt-3 flex flex-wrap gap-2">
                    <button
                      type="button"
                      onClick={() => setSelectedChannelDbId(ch.id)}
                      className="rounded-[6px] border border-[var(--brand-ink)]/20 px-2.5 py-1 text-[11px] font-bold hover:border-[var(--brand-primary)] dark:border-white/20"
                    >
                      {activeChannelId === ch.id ? "Selected" : "Select"}
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        void apiRequest(`/api/v1/integrations/youtube/channels/${ch.id}/sync-metadata`, {
                          method: "POST",
                          accessToken,
                          organizationId: activeOrgId,
                        }).then(() => invalidateYouTubeQueries());
                      }}
                      className="rounded-[6px] border border-[var(--brand-ink)]/20 px-2.5 py-1 text-[11px] font-bold dark:border-white/20"
                    >
                      Sync Metadata
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        void apiRequest(
                          `/api/v1/integrations/youtube/channels/${ch.id}/websub/subscribe`,
                          { method: "POST", accessToken, organizationId: activeOrgId }
                        ).then(() => invalidateYouTubeQueries());
                      }}
                      className="rounded-[6px] border border-[var(--brand-ink)]/20 px-2.5 py-1 text-[11px] font-bold dark:border-white/20"
                    >
                      Subscribe WebSub
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </PulseCard>

        <PulseCard title="Channel-to-Business Mapping" eyebrow="Tenant & Branch Assignment"
        hint={{
          what: "Displays and manages channel-to-business mapping controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes channel-to-business mapping governance and day-to-day workflow execution.",
        }}
      >
          <div className="space-y-3">
            <select
              aria-label="YouTube Channel to Map"
              value={activeChannelId}
              onChange={(e) => setSelectedChannelDbId(e.target.value)}
              className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs font-semibold dark:border-white/20 dark:bg-[#1E293B]"
            >
              <option value="">Select YouTube Channel...</option>
              {channels.map((ch) => (
                <option key={ch.id} value={ch.id}>
                  {ch.title} ({ch.custom_url ?? ch.channel_id})
                </option>
              ))}
            </select>
            <select
              aria-label="SocionAI Business to Map"
              value={activeMapBizId}
              onChange={(e) => setMapBusinessId(e.target.value)}
              className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs font-semibold dark:border-white/20 dark:bg-[#1E293B]"
            >
              <option value="">Select SocionAI Business...</option>
              {(businessesQuery.data ?? []).map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name}
                </option>
              ))}
            </select>
            <label className="flex items-center gap-2 text-xs font-semibold">
              <input
                type="checkbox"
                checked={mapDefaultPublish}
                onChange={(e) => setMapDefaultPublish(e.target.checked)}
              />
              Default publishing channel for business
            </label>
            <button
              type="button"
              data-testid="youtube-map-channel-btn"
              onClick={() => void handleMapChannel()}
              className="rounded-[6px] bg-[var(--brand-ink)] px-4 py-2 text-xs font-bold uppercase tracking-wider text-white hover:bg-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)]"
            >
              Map Channel to Business
            </button>

            <div className="mt-3 space-y-2">
              {mappings.map((m) => (
                <div
                  key={m.id}
                  className="flex items-center justify-between rounded-[6px] border border-[var(--brand-ink)]/10 px-3 py-2 text-xs dark:border-white/10"
                >
                  <span>
                    Business <code>{m.business_id.slice(0, 8)}</code> → Channel{" "}
                    <code>{m.channel_db_id.slice(0, 8)}</code>
                    {m.is_default_for_publishing ? " (Default)" : ""}
                  </span>
                  <button
                    type="button"
                    onClick={() => {
                      void apiRequest(`/api/v1/integrations/youtube/mappings/${m.id}`, {
                        method: "DELETE",
                        accessToken,
                        organizationId: activeOrgId,
                      }).then(() => invalidateYouTubeQueries());
                    }}
                    className="font-bold text-[#134E4A] hover:underline"
                  >
                    Unmap
                  </button>
                </div>
              ))}
            </div>
          </div>
        </PulseCard>
      </div>

      {/* 3. Resumable Video Upload & 9-State Publishing Workbench */}
      <PulseCard
        title="Video Upload, Resumable Sessions & Scheduling Workbench"
        eyebrow="Direct-to-S3 Pre-sign • 256 KB Chunk Alignment • Shorts Auto-Classification"
      
        hint={{
          what: "Displays and manages video upload, resumable sessions & scheduling workbench controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes video upload, resumable sessions & scheduling workbench governance and day-to-day workflow execution.",
        }}
      >
        <div className="grid gap-6 md:grid-cols-2">
          {/* Media Pre-sign */}
          <div className="space-y-3 rounded-[6px] border border-[var(--brand-ink)]/15 p-4 dark:border-white/15">
            <h4 className="text-xs font-bold uppercase tracking-wider">
              1. Media Validation & S3 Upload Session
            </h4>
            <div className="grid gap-2 sm:grid-cols-2">
              <input
                type="text"
                value={mediaFilename}
                onChange={(e) => setMediaFilename(e.target.value)}
                placeholder="video.mp4"
                className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-1.5 text-xs dark:border-white/20 dark:bg-[#1E293B]"
              />
              <input
                type="number"
                value={mediaSizeBytes}
                onChange={(e) => setMediaSizeBytes(Number(e.target.value))}
                placeholder="Size bytes"
                className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-1.5 text-xs dark:border-white/20 dark:bg-[#1E293B]"
              />
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <select
                value={mediaMimeType}
                onChange={(e) => setMediaMimeType(e.target.value)}
                className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-1.5 text-xs dark:border-white/20 dark:bg-[#1E293B]"
              >
                <option value="video/mp4">video/mp4</option>
                <option value="video/quicktime">video/quicktime</option>
                <option value="video/webm">video/webm</option>
              </select>
              <button
                type="button"
                data-testid="youtube-presign-media-btn"
                onClick={() => void handlePresignAndReadyMedia()}
                className="rounded-[6px] bg-[#CA3F16] px-3 py-1.5 text-xs font-bold text-white hover:opacity-90"
              >
                Prepare Media Session
              </button>
            </div>
            {activeMediaRefToken && (
              <p className="text-xs font-semibold text-emerald-700 dark:text-emerald-300">
                Active Media Token: <code>{activeMediaRefToken}</code> (S3 key redacted)
              </p>
            )}
            {uploadSessions.length > 0 && (
              <div className="space-y-1 text-[11px] opacity-80">
                {uploadSessions.slice(0, 3).map((s) => (
                  <div key={s.id}>
                    {s.original_filename} — <StatusBadge status={s.upload_state} /> (
                    {s.bytes_uploaded}/{s.total_bytes} B)
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Video Composer */}
          <div className="space-y-3 rounded-[6px] border border-[var(--brand-ink)]/15 p-4 dark:border-white/15">
            <div className="flex items-center justify-between">
              <h4 className="text-xs font-bold uppercase tracking-wider">
                2. Video Metadata & Publish Lifecycle
              </h4>
              {shortPreview && <StatusBadge status="YOUTUBE_SHORT_CANDIDATE" />}
            </div>
            <input
              type="text"
              data-testid="youtube-video-title-input"
              value={videoTitle}
              onChange={(e) => setVideoTitle(e.target.value)}
              maxLength={100}
              placeholder="Video title (max 100 chars)"
              className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-1.5 text-xs font-semibold dark:border-white/20 dark:bg-[#1E293B]"
            />
            <textarea
              data-testid="youtube-video-description-input"
              value={videoDescription}
              onChange={(e) => setVideoDescription(e.target.value)}
              rows={2}
              placeholder="Video description"
              className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-1.5 text-xs dark:border-white/20 dark:bg-[#1E293B]"
            />
            <div className="grid gap-2 sm:grid-cols-3">
              <select
                value={activeVideoBizId}
                onChange={(e) => setVideoBusinessId(e.target.value)}
                className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2 py-1.5 text-xs dark:border-white/20 dark:bg-[#1E293B]"
              >
                {(businessesQuery.data ?? []).map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name}
                  </option>
                ))}
              </select>
              <select
                aria-label="YouTube Video Category"
                value={videoCategory}
                onChange={(e) => setVideoCategory(e.target.value)}
                className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2 py-1.5 text-xs dark:border-white/20 dark:bg-[#1E293B]"
              >
                <option value="22">Category 22: People & Blogs</option>
                <option value="28">Category 28: Science & Tech</option>
                <option value="27">Category 27: Education</option>
                <option value="26">Category 26: Howto & Style</option>
              </select>
              <select
                value={videoPrivacy}
                onChange={(e) =>
                  setVideoPrivacy(e.target.value as "private" | "unlisted" | "public")
                }
                className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2 py-1.5 text-xs dark:border-white/20 dark:bg-[#1E293B]"
              >
                <option value="public">Public</option>
                <option value="unlisted">Unlisted</option>
                <option value="private">Private</option>
              </select>
              <select
                value={publishMode}
                onChange={(e) =>
                  setPublishMode(
                    e.target.value as "PUBLISH_NOW" | "SCHEDULE" | "DRAFT" | "APPROVAL"
                  )
                }
                className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2 py-1.5 text-xs dark:border-white/20 dark:bg-[#1E293B]"
              >
                <option value="PUBLISH_NOW">Upload & Verify Now</option>
                <option value="SCHEDULE">Schedule Release</option>
                <option value="APPROVAL">Submit for Approval</option>
                <option value="DRAFT">Save Draft</option>
              </select>
            </div>
            <div className="grid gap-2 sm:grid-cols-3">
              <select
                value={videoAspectRatio}
                onChange={(e) => setVideoAspectRatio(e.target.value)}
                className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2 py-1.5 text-xs dark:border-white/20 dark:bg-[#1E293B]"
              >
                <option value="16:9">16:9 Landscape</option>
                <option value="9:16">9:16 Vertical (Short)</option>
                <option value="1:1">1:1 Square (Short)</option>
              </select>
              <input
                type="number"
                min={1}
                value={videoDurationSec}
                onChange={(e) => setVideoDurationSec(Number(e.target.value))}
                placeholder="Duration sec"
                className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2 py-1.5 text-xs dark:border-white/20 dark:bg-[#1E293B]"
              />
              <input
                type="text"
                value={videoTagsText}
                onChange={(e) => setVideoTagsText(e.target.value)}
                placeholder="Tags CSV"
                className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2 py-1.5 text-xs dark:border-white/20 dark:bg-[#1E293B]"
              />
            </div>
            {publishMode === "SCHEDULE" && (
              <div className="space-y-2 rounded-[6px] border border-[var(--brand-ink)]/10 p-2 text-xs dark:border-white/10">
                <input
                  type="datetime-local"
                  value={scheduledAtInput}
                  onChange={(e) => setScheduledAtInput(e.target.value)}
                  className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2 py-1 text-xs dark:border-white/20 dark:bg-[#1E293B]"
                />
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={useNativePublishAt}
                    onChange={(e) => setUseNativePublishAt(e.target.checked)}
                  />
                  Use YouTube native <code>publishAt</code> (requires initial <code>private</code>{" "}
                  status; uncheck for SocionAI Celery worker release)
                </label>
              </div>
            )}
            <button
              type="button"
              data-testid="youtube-create-video-btn"
              onClick={() => void handleCreateVideo()}
              className="rounded-[6px] bg-[var(--brand-primary)] px-4 py-2 text-xs font-bold uppercase tracking-wider text-white hover:opacity-90"
            >
              Execute Video Workflow
            </button>
          </div>
        </div>

        {/* Uploaded / Scheduled Videos Table */}
        <div className="mt-6 space-y-3" data-testid="youtube-videos-list">
          {videos.length === 0 ? (
            <p className="text-xs opacity-70">No YouTube videos queued or published yet.</p>
          ) : (
            videos.map((v) => (
              <div
                key={v.id}
                data-testid={`youtube-video-row-${v.id}`}
                className="rounded-[6px] border border-[var(--brand-ink)]/15 p-3 dark:border-white/15"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <p className="text-sm font-bold">{v.title}</p>
                    <p className="text-xs opacity-75">
                      Privacy: <strong>{v.privacy_status}</strong> (requested:{" "}
                      {v.requested_privacy_status}) • Upload {v.upload_progress_pct}% • Processing:{" "}
                      <strong>{v.processing_status}</strong>
                      {v.youtube_video_id ? ` • YouTube ID: ${v.youtube_video_id}` : ""}
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    {v.is_short_candidate && <StatusBadge status="SHORT_CANDIDATE" />}
                    <StatusBadge status={v.lifecycle_status} />
                  </div>
                </div>
                <div className="mt-3 flex flex-wrap gap-2 text-[11px]">
                  {v.lifecycle_status === "DRAFT" && (
                    <button
                      type="button"
                      onClick={() => void handleVideoAction(v.id, "/submit-approval")}
                      className="rounded-[6px] border border-[var(--brand-ink)]/20 px-2.5 py-1 font-bold dark:border-white/20"
                    >
                      Submit Approval
                    </button>
                  )}
                  {(v.lifecycle_status === "DRAFT" || v.lifecycle_status === "PENDING_APPROVAL") && (
                    <button
                      type="button"
                      onClick={() => void handleVideoAction(v.id, "/approve")}
                      className="rounded-[6px] border border-[var(--brand-ink)]/20 px-2.5 py-1 font-bold dark:border-white/20"
                    >
                      Approve
                    </button>
                  )}
                  {v.lifecycle_status !== "PUBLISHED" && v.lifecycle_status !== "CANCELLED" && (
                    <button
                      type="button"
                      onClick={() => void handleVideoAction(v.id, "/publish-now")}
                      className="rounded-[6px] bg-[var(--brand-ink)] px-2.5 py-1 font-bold text-white dark:bg-white dark:text-[var(--brand-ink)]"
                    >
                      Publish Now
                    </button>
                  )}
                  {v.youtube_video_id && (
                    <>
                      <button
                        type="button"
                        onClick={() => void handleVideoAction(v.id, "/refresh-status")}
                        className="rounded-[6px] border border-[var(--brand-ink)]/20 px-2.5 py-1 font-bold dark:border-white/20"
                      >
                        Verify Processing
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          void handleVideoAction(v.id, "/thumbnail", "POST", {
                            mime_type: "image/jpeg",
                            file_size_bytes: 120000,
                          })
                        }
                        className="rounded-[6px] border border-[var(--brand-ink)]/20 px-2.5 py-1 font-bold dark:border-white/20"
                      >
                        Upload Thumbnail
                      </button>
                      <button
                        type="button"
                        onClick={() => setCaptionVideoId(captionVideoId === v.id ? "" : v.id)}
                        className="rounded-[6px] border border-[var(--brand-ink)]/20 px-2.5 py-1 font-bold dark:border-white/20"
                      >
                        Attach Captions
                      </button>
                    </>
                  )}
                  {v.lifecycle_status === "FAILED" && (
                    <button
                      type="button"
                      onClick={() => void handleVideoAction(v.id, "/retry")}
                      className="rounded-[6px] bg-[#F59E0B] px-2.5 py-1 font-bold text-[var(--brand-ink)]"
                    >
                      Retry Upload
                    </button>
                  )}
                  {confirmDeleteVideoId === v.id ? (
                    <button
                      type="button"
                      data-testid={`youtube-confirm-delete-${v.id}`}
                      onClick={() => void handleVideoAction(v.id, "?confirm=true", "DELETE")}
                      className="rounded-[6px] bg-[#134E4A] px-2.5 py-1 font-bold text-white"
                    >
                      Confirm Permanent Delete
                    </button>
                  ) : (
                    <button
                      type="button"
                      onClick={() => setConfirmDeleteVideoId(v.id)}
                      className="rounded-[6px] border border-[#134E4A]/40 px-2.5 py-1 font-bold text-[#134E4A]"
                    >
                      Delete Video...
                    </button>
                  )}
                </div>
                {captionVideoId === v.id && (
                  <div className="mt-2 flex flex-wrap items-center gap-2">
                    <input
                      type="text"
                      value={captionText}
                      onChange={(e) => setCaptionText(e.target.value)}
                      className="flex-1 rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2 py-1 text-xs dark:border-white/20 dark:bg-[#1E293B]"
                    />
                    <button
                      type="button"
                      onClick={() => void handleUploadCaption(v.id)}
                      className="rounded-[6px] bg-[var(--brand-primary)] px-3 py-1 text-xs font-bold text-white"
                    >
                      Save EN Caption
                    </button>
                  </div>
                )}
              </div>
            ))
          )}
        </div>
      </PulseCard>

      {/* 4. Comments & Manual Moderation + Playlists */}
      <div className="grid gap-6 md:grid-cols-2">
        <PulseCard
          title="YouTube Comments & Manual Moderation"
          eyebrow="Zero AI Auto-Publishing • Explicit Operator Approval"
        
        hint={{
          what: "Displays and manages youtube comments & manual moderation controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes youtube comments & manual moderation governance and day-to-day workflow execution.",
        }}
      >
          <div className="mb-3 flex justify-end">
            <button
              type="button"
              onClick={() => {
                if (!activeChannelId) return;
                void apiRequest("/api/v1/integrations/youtube/comments/sync", {
                  method: "POST",
                  accessToken,
                  organizationId: activeOrgId,
                  body: { channel_db_id: activeChannelId },
                }).then(() => invalidateYouTubeQueries());
              }}
              className="rounded-[6px] border border-[var(--brand-ink)]/20 px-3 py-1 text-xs font-bold dark:border-white/20"
            >
              Sync Comments
            </button>
          </div>
          <div className="space-y-3">
            {comments.length === 0 ? (
              <p className="text-xs opacity-70">No synchronized comments yet.</p>
            ) : (
              comments.slice(0, 6).map((c) => (
                <div
                  key={c.id}
                  className="rounded-[6px] border border-[var(--brand-ink)]/15 p-3 text-xs dark:border-white/15"
                >
                  <div className="flex items-center justify-between gap-2">
                    <strong>{c.author_display_name}</strong>
                    <StatusBadge status={c.moderation_status.toUpperCase()} />
                  </div>
                  <p className="mt-1">{c.text_original}</p>
                  {c.ai_suggested_reply && (
                    <p className="mt-1 rounded bg-[#F0FDFA] p-2 text-[11px] text-[var(--brand-ink)]">
                      AI Draft (Pending Approval): {c.ai_suggested_reply}
                    </p>
                  )}
                  {c.is_top_level && c.can_reply && (
                    <div className="mt-2 space-y-2">
                      <div className="flex gap-2">
                        <input
                          type="text"
                          value={replyDrafts[c.id] ?? ""}
                          onChange={(e) =>
                            setReplyDrafts((prev) => ({ ...prev, [c.id]: e.target.value }))
                          }
                          placeholder="Write manual operator reply..."
                          className="flex-1 rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2 py-1 text-xs dark:border-white/20 dark:bg-[#1E293B]"
                        />
                        <button
                          type="button"
                          onClick={() => {
                            const txt = replyDrafts[c.id] ?? "";
                            if (!txt.trim()) return;
                            void apiRequest(`/api/v1/integrations/youtube/comments/${c.id}/reply`, {
                              method: "POST",
                              accessToken,
                              organizationId: activeOrgId,
                              body: { reply_text: txt, manual_confirm: true },
                            }).then(() => invalidateYouTubeQueries());
                          }}
                          className="rounded-[6px] bg-[var(--brand-primary)] px-2.5 py-1 font-bold text-white"
                        >
                          Reply
                        </button>
                      </div>
                      <div className="flex flex-wrap gap-2 text-[11px]">
                        <button
                          type="button"
                          onClick={() => {
                            void apiRequest(
                              `/api/v1/integrations/youtube/comments/${c.id}/ai-suggest`,
                              {
                                method: "POST",
                                accessToken,
                                organizationId: activeOrgId,
                                body: { tone: "friendly" },
                              }
                            ).then(() => invalidateYouTubeQueries());
                          }}
                          className="font-bold text-[#CA3F16] hover:underline"
                        >
                          Draft AI Suggestion (No Auto-Send)
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            void apiRequest(
                              `/api/v1/integrations/youtube/comments/${c.id}/moderate`,
                              {
                                method: "POST",
                                accessToken,
                                organizationId: activeOrgId,
                                body: { moderation_status: "heldForReview", ban_author: false },
                              }
                            ).then(() => invalidateYouTubeQueries());
                          }}
                          className="font-bold text-[#134E4A] hover:underline"
                        >
                          Hold for Review
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              ))
            )}
          </div>
        </PulseCard>

        <PulseCard title="YouTube Playlist Management" eyebrow="playlists & playlistItems"
        hint={{
          what: "Displays and manages youtube playlist management controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes youtube playlist management governance and day-to-day workflow execution.",
        }}
      >
          <div className="mb-3 flex flex-wrap gap-2">
            <input
              type="text"
              value={playlistTitle}
              onChange={(e) => setPlaylistTitle(e.target.value)}
              placeholder="New playlist title"
              className="flex-1 rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2 py-1.5 text-xs dark:border-white/20 dark:bg-[#1E293B]"
            />
            <select
              value={playlistPrivacy}
              onChange={(e) =>
                setPlaylistPrivacy(e.target.value as "private" | "unlisted" | "public")
              }
              className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2 py-1.5 text-xs dark:border-white/20 dark:bg-[#1E293B]"
            >
              <option value="public">Public</option>
              <option value="unlisted">Unlisted</option>
              <option value="private">Private</option>
            </select>
            <button
              type="button"
              data-testid="youtube-create-playlist-btn"
              onClick={() => void handleCreatePlaylist()}
              className="rounded-[6px] bg-[var(--brand-ink)] px-3 py-1.5 text-xs font-bold text-white dark:bg-white dark:text-[var(--brand-ink)]"
            >
              Create Playlist
            </button>
          </div>
          <div className="space-y-2 text-xs">
            {playlists.map((pl) => (
              <div
                key={pl.id}
                className="flex items-center justify-between rounded-[6px] border border-[var(--brand-ink)]/10 px-3 py-2 dark:border-white/10"
              >
                <div>
                  <strong>{pl.title}</strong> ({pl.privacy_status}, {pl.item_count} videos)
                </div>
                <button
                  type="button"
                  onClick={() => setSelectedPlaylistId(pl.id)}
                  className="font-bold text-[var(--brand-primary)] hover:underline"
                >
                  {activePlaylistId === pl.id ? "Viewing" : "Inspect Items"}
                </button>
              </div>
            ))}
          </div>
          {activePlaylistId && (
            <div className="mt-4 space-y-2 border-t border-[var(--brand-ink)]/10 pt-3 dark:border-white/10">
              <div className="flex gap-2">
                <input
                  type="text"
                  value={playlistVideoIdInput}
                  onChange={(e) => setPlaylistVideoIdInput(e.target.value)}
                  placeholder="YouTube Video ID (e.g. yt_...)"
                  className="flex-1 rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2 py-1 text-xs dark:border-white/20 dark:bg-[#1E293B]"
                />
                <button
                  type="button"
                  onClick={() => void handleAddPlaylistItem()}
                  className="rounded-[6px] bg-[#CA3F16] px-3 py-1 text-xs font-bold text-white"
                >
                  Add Video
                </button>
              </div>
              {playlistItems.map((pi) => (
                <div
                  key={pi.id}
                  className="flex items-center justify-between rounded border border-[var(--brand-ink)]/10 px-2.5 py-1.5 text-[11px] dark:border-white/10"
                >
                  <span>
                    #{pi.position + 1}: {pi.title ?? pi.youtube_video_id}
                  </span>
                  <button
                    type="button"
                    onClick={() => {
                      void apiRequest(
                        `/api/v1/integrations/youtube/playlists/${activePlaylistId}/items/${pi.id}?confirm=true`,
                        { method: "DELETE", accessToken, organizationId: activeOrgId }
                      ).then(() => {
                        void queryClient.invalidateQueries({ queryKey: ["youtube-playlist-items"] });
                        void invalidateYouTubeQueries();
                      });
                    }}
                    className="font-bold text-[#134E4A] hover:underline"
                  >
                    Remove
                  </button>
                </div>
              ))}
            </div>
          )}
        </PulseCard>
      </div>

      {/* 5. YouTube Analytics API v2 Reporting & Video Comparison */}
      <PulseCard
        title="YouTube Analytics API v2 & Multi-Video Comparison"
        eyebrow="Time-Series Watch Time, Retention, Subscribers & Engagement (48–72h Latency)"
      
        hint={{
          what: "Displays and manages youtube analytics api v2 & multi-video comparison controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes youtube analytics api v2 & multi-video comparison governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
        <div className="mb-4 flex flex-wrap items-center gap-2">
          <input
            type="date"
            value={analyticsStartDate}
            onChange={(e) => setAnalyticsStartDate(e.target.value)}
            className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2 py-1.5 text-xs dark:border-white/20 dark:bg-[#1E293B]"
          />
          <input
            type="date"
            value={analyticsEndDate}
            onChange={(e) => setAnalyticsEndDate(e.target.value)}
            className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2 py-1.5 text-xs dark:border-white/20 dark:bg-[#1E293B]"
          />
          <select
            value={analyticsVideoDbId}
            onChange={(e) => setAnalyticsVideoDbId(e.target.value)}
            className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2 py-1.5 text-xs dark:border-white/20 dark:bg-[#1E293B]"
          >
            <option value="">Channel-Wide Report</option>
            {videos
              .filter((v) => v.youtube_video_id)
              .map((v) => (
                <option key={v.id} value={v.id}>
                  {v.title} ({v.youtube_video_id})
                </option>
              ))}
          </select>
          <button
            type="button"
            data-testid="youtube-query-analytics-btn"
            onClick={() => void handleQueryAnalytics()}
            className="rounded-[6px] bg-[var(--brand-primary)] px-3 py-1.5 text-xs font-bold text-white"
          >
            Query Analytics
          </button>
          <button
            type="button"
            onClick={() => void handleCompareVideos()}
            className="rounded-[6px] bg-[var(--brand-ink)] px-3 py-1.5 text-xs font-bold text-white dark:bg-white dark:text-[var(--brand-ink)]"
          >
            Compare Uploaded Videos
          </button>
        </div>

        <p className="mb-3 rounded-[6px] border border-[#F59E0B]/40 bg-[#F59E0B]/10 p-2.5 text-xs">
          <strong>Unavailable Metrics Notice:</strong>{" "}
          <code>videoThumbnailImpressions</code> and{" "}
          <code>videoThumbnailImpressionsClickRate</code> are unavailable via YouTube Analytics API
          v2 targeted reports (only exported in YouTube Reporting API bulk CSV job{" "}
          <code>channel_reach_basic_a1</code>).
        </p>

        {analyticsRows.length > 0 && (
          <div className="grid gap-3 md:grid-cols-3">
            {analyticsRows.slice(0, 6).map((row) => (
              <div
                key={row.id}
                className="rounded-[6px] border border-[var(--brand-ink)]/15 p-3 text-xs dark:border-white/15"
              >
                <div className="flex justify-between font-bold">
                  <span>
                    {row.report_scope} • {row.dimension_value}
                  </span>
                  <span>{row.views} views</span>
                </div>
                <p className="mt-1 opacity-80">
                  Watch Time: {row.estimated_minutes_watched.toFixed(1)} min • Avg Duration:{" "}
                  {row.average_view_duration.toFixed(0)}s ({row.average_view_percentage ?? 0}%)
                </p>
                <p className="opacity-80">
                  Subs +{row.subscribers_gained}/-{row.subscribers_lost} • Likes {row.likes} •
                  Comments {row.comments} • Shares {row.shares}
                </p>
              </div>
            ))}
          </div>
        )}

        {comparisonResults.length > 0 && (
          <div className="mt-4 space-y-2 rounded-[6px] border border-[var(--brand-ink)]/15 p-3 text-xs dark:border-white/15">
            <h4 className="font-bold uppercase tracking-wider">Video Comparison Matrix</h4>
            <DataTable
              testId="youtube-comparison-table"
              exportFilename="youtube-video-comparison"
              rows={comparisonResults}
              rowKey={(c) => c.video_db_id}
              columns={[
                {
                  key: "title",
                  header: "Video Title",
                  exportValue: (c) => c.title,
                  render: (c) => <span className="font-semibold">{c.title}</span>,
                },
                {
                  key: "total_views",
                  header: "Views",
                  exportValue: (c) => c.total_views,
                  render: (c) => c.total_views,
                },
                {
                  key: "total_minutes_watched",
                  header: "Watch Min",
                  exportValue: (c) => c.total_minutes_watched.toFixed(1),
                  render: (c) => c.total_minutes_watched.toFixed(1),
                },
                {
                  key: "total_likes",
                  header: "Likes",
                  exportValue: (c) => c.total_likes,
                  render: (c) => c.total_likes,
                },
                {
                  key: "total_comments",
                  header: "Comments",
                  exportValue: (c) => c.total_comments,
                  render: (c) => c.total_comments,
                },
              ]}
            />
          </div>
        )}
      </PulseCard>

      {/* 6. Capability Matrix & Quota Telemetry Footer */}
      <div className="grid gap-6 md:grid-cols-2">
        <PulseCard title="Verified Provider Capabilities" eyebrow="youtube & youtube_analytics"
        hint={{
          what: "Displays and manages verified provider capabilities controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes verified provider capabilities governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
          <div className="flex flex-wrap gap-2 text-[11px]">
            {capabilities.map((cap) => (
              <span
                key={cap.capability_key}
                className={`rounded-full px-2.5 py-1 font-bold ${
                  cap.is_supported
                    ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300"
                    : "bg-amber-500/15 text-amber-800 dark:text-amber-300"
                }`}
              >
                {cap.capability_key}: {cap.is_supported ? "Supported" : "Unsupported"}
              </span>
            ))}
          </div>
        </PulseCard>

        <PulseCard title="Quota & Sync Telemetry" eyebrow="Latest API Units & Uploads"
        hint={{
          what: "Displays and manages quota & sync telemetry controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes quota & sync telemetry governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
          <div className="space-y-1.5 text-xs">
            {syncLogs.slice(0, 6).map((log) => (
              <div key={log.id} className="flex items-center justify-between">
                <span>
                  {log.sync_type} ({log.items_processed} items)
                </span>
                <span className="font-semibold">
                  {log.quota_units_consumed} units • {log.status}
                </span>
              </div>
            ))}
          </div>
        </PulseCard>
      </div>
    </div>
  );
}
