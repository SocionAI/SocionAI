"use client";

import type {
  Business,
  BusinessLocation,
  XAccount,
  XAnalyticsSnapshot,
  XBusinessMapping,
  XMentionItem,
  XPost,
  XSearchMonitor,
  XStatusSummary,
} from "@socion/ts-types";
import { ApiClientError, PulseCard, StatusBadge, apiRequest, ProviderBrandIcon } from "@socion/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
import { useCustomerSessionStore } from "@/store/session";

type XPostTypeOption = "SINGLE" | "MEDIA" | "REPLY" | "QUOTE" | "THREAD";
type XMediaCatOption = "tweet_image" | "tweet_gif" | "tweet_video";

export function XSocialPanel(): React.ReactElement {
  const { user, accessToken, activeOrgId } = useCustomerSessionStore();
  const queryClient = useQueryClient();

  const [useByokOnConnect, setUseByokOnConnect] = useState(false);
  const [byokClientId, setByokClientId] = useState("");
  const [byokClientSecret, setByokClientSecret] = useState("");
  const [byokApiTier, setByokApiTier] = useState("PAY_PER_USE");

  const [selectedAccountId, setSelectedAccountId] = useState("");
  const [mapBusinessId, setMapBusinessId] = useState("");
  const [mapBranchId, setMapBranchId] = useState("");

  const [postBusinessId, setPostBusinessId] = useState("");
  const [postType, setPostType] = useState<XPostTypeOption>("SINGLE");
  const [postText, setPostText] = useState("");
  const [replySettings, setReplySettings] = useState("everyone");
  const [replyToId, setReplyToId] = useState("");
  const [quoteTweetId, setQuoteTweetId] = useState("");
  const [threadSegments, setThreadSegments] = useState<string[]>(["", ""]);
  const [mediaCategory, setMediaCategory] = useState<XMediaCatOption>("tweet_image");
  const [mediaSourceUrl, setMediaSourceUrl] = useState("");
  const [attachedMediaIds, setAttachedMediaIds] = useState<string[]>([]);
  const [publishNow, setPublishNow] = useState(true);
  const [scheduledAt, setScheduledAt] = useState("");

  const [replyDrafts, setReplyDrafts] = useState<Record<string, string>>({});
  const [searchQueryText, setSearchQueryText] = useState("SocionAI marketing automation");
  const [monitorLabel, setMonitorLabel] = useState("Brand Mentions 7D");
  const [monitorBudget, setMonitorBudget] = useState("100");
  const [searchResultsPreview, setSearchResultsPreview] = useState<Array<Record<string, unknown>>>([]);

  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const invalidateXQueries = async (): Promise<void> => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ["x-status"] }),
      queryClient.invalidateQueries({ queryKey: ["x-accounts"] }),
      queryClient.invalidateQueries({ queryKey: ["x-mappings"] }),
      queryClient.invalidateQueries({ queryKey: ["x-posts"] }),
      queryClient.invalidateQueries({ queryKey: ["x-mentions"] }),
      queryClient.invalidateQueries({ queryKey: ["x-monitors"] }),
      queryClient.invalidateQueries({ queryKey: ["x-analytics"] }),
    ]);
  };

  const statusQuery = useQuery({
    queryKey: ["x-status", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<XStatusSummary>("/api/v1/integrations/x/status", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const accountsQuery = useQuery({
    queryKey: ["x-accounts", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<XAccount[]>("/api/v1/integrations/x/accounts", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const businessesQuery = useQuery({
    queryKey: ["customer-businesses", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<Business[]>("/api/v1/businesses", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const branchesQuery = useQuery({
    queryKey: ["x-branches", mapBusinessId, activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId && mapBusinessId),
    queryFn: async () =>
      (
        await apiRequest<BusinessLocation[]>(`/api/v1/businesses/${mapBusinessId}/locations`, {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const mappingsQuery = useQuery({
    queryKey: ["x-mappings", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<XBusinessMapping[]>("/api/v1/integrations/x/mappings", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const postsQuery = useQuery({
    queryKey: ["x-posts", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<XPost[]>("/api/v1/integrations/x/posts", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const mentionsQuery = useQuery({
    queryKey: ["x-mentions", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<XMentionItem[]>("/api/v1/integrations/x/mentions", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const monitorsQuery = useQuery({
    queryKey: ["x-monitors", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<XSearchMonitor[]>("/api/v1/integrations/x/search/monitors", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const analyticsQuery = useQuery({
    queryKey: ["x-analytics", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<XAnalyticsSnapshot[]>("/api/v1/integrations/x/analytics", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const activeAccount =
    accountsQuery.data?.find((a) => a.id === selectedAccountId) ?? accountsQuery.data?.[0];
  const activeAccountId = activeAccount?.id ?? "";
  const activeMapBusinessId = mapBusinessId || businessesQuery.data?.[0]?.id || "";
  const activePostBusinessId = postBusinessId || businessesQuery.data?.[0]?.id || "";
  const charCap = activeAccount?.is_premium ? 25000 : 280;

  const handleOAuthConnect = async (): Promise<void> => {
    setErrorMsg(null);
    setFeedback(null);
    try {
      const origin = typeof window !== "undefined" ? window.location.origin : "http://localhost:3000";
      const redirectUri = `${origin}/integrations/callback`;
      const authRes = await apiRequest<{ state: string; authorization_url: string }>(
        "/api/v1/integrations/x/oauth/authorize",
        {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          body: {
            redirect_uri: redirectUri,
            ...(useByokOnConnect && byokClientId.trim()
              ? {
                  byok_client_id: byokClientId.trim(),
                  ...(byokClientSecret.trim()
                    ? { byok_client_secret: byokClientSecret.trim() }
                    : {}),
                }
              : {}),
          },
        }
      );

      let isSandbox = statusQuery.data?.sandbox_mode;
      if (isSandbox === undefined) {
        const fresh = await apiRequest<XStatusSummary>("/api/v1/integrations/x/status", {
          accessToken,
          organizationId: activeOrgId,
        });
        isSandbox = fresh.data.sandbox_mode;
      }

      if (isSandbox) {
        await apiRequest("/api/v1/integrations/x/oauth/callback", {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          body: {
            state: authRes.data.state,
            code: `sandbox_x_code_${Date.now()}`,
            redirect_uri: redirectUri,
          },
        });
        await invalidateXQueries();
        setByokClientSecret("");
        setFeedback(
          useByokOnConnect
            ? "Connected X account via OAuth 2.0 PKCE + encrypted Tenant BYOK credentials."
            : "Connected X account via OAuth 2.0 PKCE and discovered account profile."
        );
      } else if (typeof window !== "undefined" && authRes.data.authorization_url) {
        window.location.assign(authRes.data.authorization_url);
      } else {
        setFeedback(`X OAuth 2.0 PKCE URL ready: ${authRes.data.authorization_url}`);
      }
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to connect X account.");
    }
  };

  const handleSaveByok = async (): Promise<void> => {
    setErrorMsg(null);
    setFeedback(null);
    if (!activeAccount) {
      setErrorMsg("Connect an X account first before rotating BYOK credentials.");
      return;
    }
    try {
      await apiRequest(`/api/v1/integrations/x/connections/${activeAccount.connection_id}/byok`, {
        method: "PUT",
        accessToken,
        organizationId: activeOrgId,
        body: {
          use_byok: true,
          byok_client_id: byokClientId.trim(),
          ...(byokClientSecret.trim() ? { byok_client_secret: byokClientSecret.trim() } : {}),
          api_tier: byokApiTier,
        },
      });
      await invalidateXQueries();
      setByokClientSecret("");
      setFeedback("Updated encrypted Tenant BYOK X App credentials (AES-256-GCM).");
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to update BYOK config.");
    }
  };

  const handleCreateMapping = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    setErrorMsg(null);
    setFeedback(null);
    if (!activeMapBusinessId || !activeAccountId) {
      setErrorMsg("Select a SocionAI Business and connected X account to map.");
      return;
    }
    try {
      await apiRequest("/api/v1/integrations/x/mappings", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          business_id: activeMapBusinessId,
          ...(mapBranchId ? { location_id: mapBranchId } : {}),
          x_account_db_id: activeAccountId,
          is_default_for_publishing: true,
        },
      });
      await invalidateXQueries();
      setFeedback("Mapped X account to SocionAI business cleanly.");
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to map X account.");
    }
  };

  const handleAttachMediaUrl = async (): Promise<void> => {
    setErrorMsg(null);
    setFeedback(null);
    if (!activeAccountId || !mediaSourceUrl.trim()) {
      setErrorMsg("Select an X account and provide a valid HTTPS media URL.");
      return;
    }
    try {
      const mimeMap: Record<XMediaCatOption, string> = {
        tweet_image: "image/png",
        tweet_gif: "image/gif",
        tweet_video: "video/mp4",
      };
      const res = await apiRequest<{ id: string }>("/api/v1/integrations/x/media/register", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          x_account_db_id: activeAccountId,
          media_category: mediaCategory,
          mime_type: mimeMap[mediaCategory],
          size_bytes: 256000,
          source_url: mediaSourceUrl.trim(),
          upload_immediately: true,
        },
      });
      setAttachedMediaIds((prev) => [...prev, res.data.id]);
      setMediaSourceUrl("");
      setFeedback(`Uploaded media via native X API v2 (/2/media/upload/*) -> Asset ${res.data.id}`);
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Media registration failed.");
    }
  };

  const handleCreatePost = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    setErrorMsg(null);
    setFeedback(null);
    if (!activePostBusinessId || !activeAccountId) {
      setErrorMsg("Connect an X account and select a Business first.");
      return;
    }
    try {
      const isoSchedule = scheduledAt ? new Date(scheduledAt).toISOString() : undefined;
      await apiRequest<XPost>("/api/v1/integrations/x/posts", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        headers: { "Idempotency-Key": crypto.randomUUID() },
        body: {
          business_id: activePostBusinessId,
          x_account_db_id: activeAccountId,
          post_type: postType,
          text: postType === "THREAD" ? undefined : postText,
          reply_settings: replySettings === "everyone" ? undefined : replySettings,
          in_reply_to_tweet_id: postType === "REPLY" ? replyToId.trim() : undefined,
          quote_tweet_id: postType === "QUOTE" ? quoteTweetId.trim() : undefined,
          media_asset_ids: postType === "THREAD" ? [] : attachedMediaIds,
          thread_segments:
            postType === "THREAD"
              ? threadSegments.filter((s) => s.trim().length > 0).map((s) => ({ text: s.trim() }))
              : undefined,
          scheduled_at: isoSchedule,
          publish_now: !isoSchedule && publishNow,
        },
      });
      setPostText("");
      setAttachedMediaIds([]);
      setScheduledAt("");
      await invalidateXQueries();
      setFeedback(`Submitted X ${postType} post cleanly.`);
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to submit X post.");
    }
  };

  const handleDeletePost = async (postId: string): Promise<void> => {
    setErrorMsg(null);
    try {
      await apiRequest(`/api/v1/integrations/x/posts/${postId}`, {
        method: "DELETE",
        accessToken,
        organizationId: activeOrgId,
      });
      await invalidateXQueries();
      setFeedback("Deleted post (remote DELETE /2/tweets/:id when published).");
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to delete X post.");
    }
  };

  const handleRetryPost = async (postId: string): Promise<void> => {
    setErrorMsg(null);
    try {
      await apiRequest(`/api/v1/integrations/x/posts/${postId}/retry`, {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
      });
      await invalidateXQueries();
      setFeedback("Retried post/thread cleanly without duplicating published segments.");
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Retry failed.");
    }
  };

  const handleSyncMentions = async (): Promise<void> => {
    setErrorMsg(null);
    try {
      await apiRequest("/api/v1/integrations/x/mentions/sync", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: { x_account_db_id: activeAccountId || undefined, max_results: 20 },
      });
      await invalidateXQueries();
      setFeedback("Synchronized recent @mentions via GET /2/users/:id/mentions.");
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to sync mentions.");
    }
  };

  const handleManualReply = async (mentionId: string): Promise<void> => {
    setErrorMsg(null);
    const replyText = (replyDrafts[mentionId] || "").trim();
    if (!replyText) {
      setErrorMsg("Enter reply copy before sending.");
      return;
    }
    try {
      await apiRequest(`/api/v1/integrations/x/mentions/${mentionId}/reply`, {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: { reply_text: replyText },
      });
      setReplyDrafts((prev) => ({ ...prev, [mentionId]: "" }));
      await invalidateXQueries();
      setFeedback("Sent manual reply cleanly.");
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to send reply.");
    }
  };

  const handleToggleEngage = async (
    tweetId: string,
    action: "like" | "unlike" | "repost" | "unrepost"
  ): Promise<void> => {
    setErrorMsg(null);
    if (!activeAccountId) return;
    try {
      if (action === "like" || action === "repost") {
        await apiRequest(`/api/v1/integrations/x/tweets/${tweetId}/${action}`, {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          body: { x_account_db_id: activeAccountId },
        });
      } else {
        const endpoint = action === "unlike" ? "like" : "repost";
        await apiRequest(
          `/api/v1/integrations/x/tweets/${tweetId}/${endpoint}?x_account_db_id=${activeAccountId}`,
          {
            method: "DELETE",
            accessToken,
            organizationId: activeOrgId,
          }
        );
      }
      await invalidateXQueries();
      setFeedback(`Manual ${action} action completed for tweet ${tweetId}.`);
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Engagement action failed.");
    }
  };

  const handleRunSearch = async (): Promise<void> => {
    setErrorMsg(null);
    if (!activeAccountId) return;
    try {
      const res = await apiRequest<{ data?: Array<Record<string, unknown>> }>(
        "/api/v1/integrations/x/search/recent",
        {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          body: {
            x_account_db_id: activeAccountId,
            query_string: searchQueryText,
            max_results: 10,
          },
        }
      );
      setSearchResultsPreview(res.data.data ?? []);
      setFeedback("Executed 7-day /2/tweets/search/recent query cleanly.");
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Recent search failed.");
    }
  };

  const handleCreateMonitor = async (): Promise<void> => {
    setErrorMsg(null);
    if (!activeAccountId) return;
    try {
      await apiRequest("/api/v1/integrations/x/search/monitors", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          x_account_db_id: activeAccountId,
          label: monitorLabel,
          query_string: searchQueryText,
          max_results_per_run: 10,
          daily_read_budget: Number(monitorBudget) || 100,
        },
      });
      await invalidateXQueries();
      setFeedback("Saved daily-budgeted 7-day search monitor.");
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to save monitor.");
    }
  };

  const handleSyncAnalytics = async (): Promise<void> => {
    setErrorMsg(null);
    try {
      await apiRequest("/api/v1/integrations/x/analytics/sync", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: { x_account_db_id: activeAccountId || undefined, max_results: 20 },
      });
      await invalidateXQueries();
      setFeedback("Synchronized X account & post metrics (30-day author non_public_metrics captured).");
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Analytics sync failed.");
    }
  };

  return (
    <section className="space-y-6" data-testid="x-social-panel">
      <PulseCard
        title="X (Twitter) API v2 Command Center"
        icon={<ProviderBrandIcon providerKey="x" size="md" />}
        hint={{
          what: "X API v2 publishing, thread scheduling, and BYOK credential management.",
          when: "Updates on PKCE authorization, tweet publish, and rate-limit checks.",
          why: "Supports real-time brand updates while isolating BYOK API quotas.",
        }}
        eyebrow="OAuth 2.0 PKCE + BYOK"
        className="p-5"
      >
        <p className="mt-1 text-xs opacity-75">
          {statusQuery.data?.tier_policy_notice ??
            "OAuth 2.0 PKCE + encrypted Tenant BYOK credentials, v2 media upload, threads & 30-min adaptive sync."}
        </p>
        <div className="mt-3 flex flex-wrap items-center gap-3">
          <StatusBadge status={statusQuery.data?.connected ? "CONNECTED" : "DISCONNECTED"} />
          <StatusBadge
            status={`SYNC_FLOOR_${statusQuery.data?.default_sync_interval_seconds ?? 1800}S`}
          />
          <StatusBadge status={statusQuery.data?.sandbox_mode ? "SANDBOX_MODE" : "LIVE_X_API_V2"} />
          <span className="text-xs font-semibold opacity-75">
            Accounts: {statusQuery.data?.accounts_count ?? 0} | BYOK Conns:{" "}
            {statusQuery.data?.byok_connections_count ?? 0} | Posts:{" "}
            {statusQuery.data?.posts_count ?? 0} | Mentions:{" "}
            {statusQuery.data?.mentions_count ?? 0}
          </span>
        </div>

        <div className="mt-4 rounded-[8px] border border-[var(--brand-ink)]/15 bg-[#F0FDFA]/50 p-4 dark:border-white/15 dark:bg-[#1E1914]">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <label className="flex cursor-pointer items-center gap-2 text-xs font-bold">
              <input
                type="checkbox"
                data-testid="x-byok-toggle"
                checked={useByokOnConnect}
                onChange={(e) => setUseByokOnConnect(e.target.checked)}
              />
              Use Tenant Bring-Your-Own-Key (BYOK) X Developer App Credentials
            </label>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                data-testid="x-connect-btn"
                onClick={() => void handleOAuthConnect()}
                className="rounded-[6px] bg-[var(--brand-primary)] px-4 py-2 text-xs font-bold uppercase tracking-wider text-white hover:bg-[var(--brand-ink)]"
              >
                Connect X Account (PKCE)
              </button>
              <button
                type="button"
                data-testid="x-sync-mentions-btn"
                onClick={() => void handleSyncMentions()}
                className="rounded-[6px] border border-[var(--brand-ink)] px-3 py-2 text-xs font-bold uppercase tracking-wider hover:bg-[var(--brand-ink)] hover:text-white dark:border-white dark:hover:bg-white dark:hover:text-[var(--brand-ink)]"
              >
                Sync Mentions
              </button>
              <button
                type="button"
                data-testid="x-sync-analytics-btn"
                onClick={() => void handleSyncAnalytics()}
                className="rounded-[6px] border border-[var(--brand-ink)] px-3 py-2 text-xs font-bold uppercase tracking-wider hover:bg-[var(--brand-ink)] hover:text-white dark:border-white dark:hover:bg-white dark:hover:text-[var(--brand-ink)]"
              >
                Sync Metrics
              </button>
            </div>
          </div>

          {useByokOnConnect && (
            <div className="mt-3 grid gap-3 sm:grid-cols-4">
              <input
                type="text"
                data-testid="x-byok-client-id"
                placeholder="X App Client ID"
                value={byokClientId}
                onChange={(e) => setByokClientId(e.target.value)}
                className="rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-1.5 text-xs dark:border-white/25 dark:bg-[#14100C]"
              />
              <input
                type="password"
                data-testid="x-byok-client-secret"
                placeholder="X App Client Secret (AES-GCM)"
                value={byokClientSecret}
                onChange={(e) => setByokClientSecret(e.target.value)}
                className="rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-1.5 text-xs dark:border-white/25 dark:bg-[#14100C]"
              />
              <select
                aria-label="X API Tier"
                value={byokApiTier}
                onChange={(e) => setByokApiTier(e.target.value)}
                className="rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-1.5 text-xs font-bold dark:border-white/25 dark:bg-[#14100C]"
              >
                <option value="PAY_PER_USE">PAY_PER_USE</option>
                <option value="BASIC">BASIC</option>
                <option value="PRO">PRO</option>
                <option value="ENTERPRISE">ENTERPRISE</option>
              </select>
              <button
                type="button"
                data-testid="x-save-byok-btn"
                onClick={() => void handleSaveByok()}
                className="rounded-[6px] bg-[var(--brand-ink)] px-3 py-1.5 text-xs font-bold text-white hover:bg-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)]"
              >
                Save / Rotate BYOK
              </button>
            </div>
          )}
        </div>

        {feedback && (
          <p className="mt-3 rounded-[6px] border border-emerald-600/30 bg-emerald-50 p-2.5 text-xs font-semibold text-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-200">
            {feedback}
          </p>
        )}
        {errorMsg && (
          <p className="mt-3 rounded-[6px] border border-[var(--brand-primary)]/40 bg-[var(--brand-primary)]/10 p-2.5 text-xs font-semibold text-[var(--brand-primary)]">
            {errorMsg}
          </p>
        )}
      </PulseCard>

      <div className="grid gap-6 lg:grid-cols-2">
        <PulseCard title="Connected X Accounts & Business Mapping" className="p-5"
        hint={{
          what: "Displays and manages connected x accounts & business mapping controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes connected x accounts & business mapping governance and day-to-day workflow execution.",
        }}
      >
          <div className="space-y-3">
            {(accountsQuery.data ?? []).map((acct) => (
              <div
                key={acct.id}
                onClick={() => setSelectedAccountId(acct.id)}
                className={`cursor-pointer rounded-[8px] border p-3 ${
                  activeAccountId === acct.id
                    ? "border-[var(--brand-primary)] bg-[#F0FDFA]/60 dark:bg-[#1E293B]"
                    : "border-[var(--brand-ink)]/15 dark:border-white/15"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <div>
                    <p className="text-sm font-bold">
                      {acct.name} (@{acct.username})
                    </p>
                    <p className="text-xs opacity-75">
                      ID: {acct.x_user_id} | Followers: {acct.followers_count} | Posts:{" "}
                      {acct.tweet_count}
                    </p>
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {acct.is_premium && <StatusBadge status="PREMIUM_25K" />}
                    <StatusBadge status={acct.uses_byok ? "BYOK_ACTIVE" : "PLATFORM_APP"} />
                    <StatusBadge status={`${acct.sync_interval_seconds}S`} />
                  </div>
                </div>
              </div>
            ))}

            <form
              onSubmit={(e) => void handleCreateMapping(e)}
              className="mt-4 grid gap-2 border-t border-[var(--brand-ink)]/10 pt-3 dark:border-white/10"
            >
              <p className="text-xs font-bold uppercase tracking-wider opacity-75">
                Map X Account to SocionAI Business / Branch
              </p>
              <div className="grid gap-2 sm:grid-cols-2">
                <select
                  aria-label="Map Business"
                  data-testid="x-map-business-select"
                  value={activeMapBusinessId}
                  onChange={(e) => setMapBusinessId(e.target.value)}
                  className="rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-1.5 text-xs dark:border-white/25 dark:bg-[#090D16]"
                >
                  {(businessesQuery.data ?? []).map((b) => (
                    <option key={b.id} value={b.id}>
                      {b.name}
                    </option>
                  ))}
                </select>
                <select
                  aria-label="Map Branch"
                  value={mapBranchId}
                  onChange={(e) => setMapBranchId(e.target.value)}
                  className="rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-1.5 text-xs dark:border-white/25 dark:bg-[#090D16]"
                >
                  <option value="">All Branches (Business Default)</option>
                  {(branchesQuery.data ?? []).map((loc) => (
                    <option key={loc.id} value={loc.id}>
                      {loc.name}
                    </option>
                  ))}
                </select>
              </div>
              <button
                type="submit"
                data-testid="x-map-submit-btn"
                className="w-fit rounded-[6px] bg-[var(--brand-ink)] px-3 py-1.5 text-xs font-bold text-white hover:bg-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)]"
              >
                Save Mapping
              </button>
              <p className="text-xs opacity-70">
                Active mappings: {(mappingsQuery.data ?? []).length}
              </p>
            </form>
          </div>
        </PulseCard>

        <PulseCard title="Compose X Post / Thread (Native v2 Media Upload)" className="p-5"
        hint={{
          what: "Displays and manages compose x post / thread (native v2 media upload) controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes compose x post / thread (native v2 media upload) governance and day-to-day workflow execution.",
        }}
      >
          <form onSubmit={(e) => void handleCreatePost(e)} className="space-y-3">
            <div className="grid gap-2 sm:grid-cols-3">
              <select
                aria-label="Post Business"
                data-testid="x-post-business-select"
                value={activePostBusinessId}
                onChange={(e) => setPostBusinessId(e.target.value)}
                className="rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-2.5 py-1.5 text-xs dark:border-white/25 dark:bg-[#090D16]"
              >
                {(businessesQuery.data ?? []).map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name}
                  </option>
                ))}
              </select>
              <select
                aria-label="X Post Format"
                data-testid="x-post-type-select"
                value={postType}
                onChange={(e) => setPostType(e.target.value as XPostTypeOption)}
                className="rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-2.5 py-1.5 text-xs font-bold dark:border-white/25 dark:bg-[#090D16]"
              >
                <option value="SINGLE">SINGLE POST</option>
                <option value="MEDIA">MEDIA POST</option>
                <option value="REPLY">REPLY</option>
                <option value="QUOTE">QUOTE POST</option>
                <option value="THREAD">THREAD (MULTI-TWEET)</option>
              </select>
              <select
                aria-label="Reply Settings"
                value={replySettings}
                onChange={(e) => setReplySettings(e.target.value)}
                className="rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-2.5 py-1.5 text-xs dark:border-white/25 dark:bg-[#090D16]"
              >
                <option value="everyone">Everyone can reply</option>
                <option value="following">Following only</option>
                <option value="mentionedUsers">Mentioned only</option>
                <option value="verified">Verified only</option>
              </select>
            </div>

            {postType === "REPLY" && (
              <input
                type="text"
                placeholder="In-Reply-To Tweet ID"
                value={replyToId}
                onChange={(e) => setReplyToId(e.target.value)}
                className="w-full rounded-[6px] border border-[var(--brand-ink)]/25 px-3 py-1.5 text-xs dark:border-white/25 dark:bg-[#090D16]"
              />
            )}
            {postType === "QUOTE" && (
              <input
                type="text"
                placeholder="Quote Tweet ID"
                value={quoteTweetId}
                onChange={(e) => setQuoteTweetId(e.target.value)}
                className="w-full rounded-[6px] border border-[var(--brand-ink)]/25 px-3 py-1.5 text-xs dark:border-white/25 dark:bg-[#090D16]"
              />
            )}

            {postType === "THREAD" ? (
              <div className="space-y-2">
                {threadSegments.map((seg, idx) => (
                  <div key={idx} className="flex gap-2">
                    <textarea
                      rows={2}
                      data-testid={`x-thread-segment-${idx}`}
                      placeholder={`Thread tweet #${idx + 1} (${seg.length}/${charCap})`}
                      value={seg}
                      onChange={(e) => {
                        const copy = [...threadSegments];
                        copy[idx] = e.target.value;
                        setThreadSegments(copy);
                      }}
                      className="w-full rounded-[6px] border border-[var(--brand-ink)]/25 p-2 text-xs dark:border-white/25 dark:bg-[#090D16]"
                    />
                  </div>
                ))}
                <button
                  type="button"
                  onClick={() => setThreadSegments((prev) => [...prev, ""])}
                  className="text-xs font-bold text-[var(--brand-primary)] hover:underline"
                >
                  + Add Thread Tweet
                </button>
              </div>
            ) : (
              <div>
                <textarea
                  rows={3}
                  data-testid="x-post-text-input"
                  placeholder={`Write X post... (max ${charCap} chars; standard X API v2 cannot edit after publish)`}
                  value={postText}
                  onChange={(e) => setPostText(e.target.value)}
                  className="w-full rounded-[6px] border border-[var(--brand-ink)]/25 p-2.5 text-xs dark:border-white/25 dark:bg-[#090D16]"
                />
                <p className="text-right text-[11px] font-semibold opacity-70">
                  {postText.length} / {charCap} chars
                </p>
              </div>
            )}

            <div className="grid gap-2 sm:grid-cols-4">
              <select
                aria-label="Media Category"
                value={mediaCategory}
                onChange={(e) => setMediaCategory(e.target.value as XMediaCatOption)}
                className="rounded-[6px] border border-[var(--brand-ink)]/25 px-2 py-1 text-xs dark:border-white/25 dark:bg-[#090D16]"
              >
                <option value="tweet_image">{"Image (≤5MB)"}</option>
                <option value="tweet_gif">{"GIF (≤15MB)"}</option>
                <option value="tweet_video">Video (v2 chunk)</option>
              </select>
              <input
                type="url"
                placeholder="https://cdn.example.com/asset.png"
                value={mediaSourceUrl}
                onChange={(e) => setMediaSourceUrl(e.target.value)}
                className="sm:col-span-2 rounded-[6px] border border-[var(--brand-ink)]/25 px-2 py-1 text-xs dark:border-white/25 dark:bg-[#090D16]"
              />
              <button
                type="button"
                data-testid="x-upload-media-btn"
                onClick={() => void handleAttachMediaUrl()}
                className="rounded-[6px] border border-[var(--brand-ink)] px-2 py-1 text-xs font-bold hover:bg-[var(--brand-ink)] hover:text-white dark:border-white"
              >
                Attach v2 Media ({attachedMediaIds.length})
              </button>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2 pt-2">
              <label className="flex items-center gap-2 text-xs font-semibold">
                <input
                  type="checkbox"
                  checked={publishNow}
                  onChange={(e) => setPublishNow(e.target.checked)}
                />
                Publish Immediately
              </label>
              <input
                type="datetime-local"
                aria-label="Schedule At"
                value={scheduledAt}
                onChange={(e) => setScheduledAt(e.target.value)}
                className="rounded-[6px] border border-[var(--brand-ink)]/25 px-2 py-1 text-xs dark:border-white/25 dark:bg-[#090D16]"
              />
              <button
                type="submit"
                data-testid="x-submit-post-btn"
                className="rounded-[6px] bg-[var(--brand-primary)] px-4 py-2 text-xs font-bold uppercase tracking-wider text-white hover:bg-[var(--brand-ink)]"
              >
                Submit Post
              </button>
            </div>
          </form>
        </PulseCard>
      </div>

      <PulseCard title="Published & Scheduled X Posts / Threads" className="p-5"
        hint={{
          what: "Displays and manages published & scheduled x posts / threads controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes published & scheduled x posts / threads governance and day-to-day workflow execution.",
        }}
      >
        <div className="space-y-2">
          {(postsQuery.data ?? []).map((p) => (
            <div
              key={p.id}
              data-testid={`x-post-row-${p.id}`}
              className="flex flex-wrap items-center justify-between gap-3 rounded-[8px] border border-[var(--brand-ink)]/15 p-3 dark:border-white/15"
            >
              <div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={p.post_type} />
                  <StatusBadge status={p.status} />
                  {p.external_tweet_id && (
                    <span className="text-xs font-mono opacity-75">Tweet ID: {p.external_tweet_id}</span>
                  )}
                </div>
                <p className="mt-1 text-xs font-medium">{p.text || "(Media/Thread post)"}</p>
                {p.thread_segments.length > 0 && (
                  <p className="mt-0.5 text-[11px] opacity-70">
                    Thread segments: {p.thread_segments.length} (Published:{" "}
                    {p.thread_segments.filter((s) => s.status === "PUBLISHED").length})
                  </p>
                )}
              </div>
              <div className="flex gap-2">
                {(p.status === "FAILED" || p.status === "PARTIALLY_FAILED") && (
                  <button
                    type="button"
                    onClick={() => void handleRetryPost(p.id)}
                    className="rounded-[6px] bg-[var(--brand-ink)] px-3 py-1 text-xs font-bold text-white"
                  >
                    Retry Thread
                  </button>
                )}
                {p.status !== "DELETED" && p.status !== "CANCELLED" && (
                  <button
                    type="button"
                    onClick={() => void handleDeletePost(p.id)}
                    className="rounded-[6px] border border-[var(--brand-primary)] px-3 py-1 text-xs font-bold text-[var(--brand-primary)] hover:bg-[var(--brand-primary)] hover:text-white"
                  >
                    Delete
                  </button>
                )}
              </div>
            </div>
          ))}
          {(postsQuery.data ?? []).length === 0 && (
            <p className="text-xs opacity-70">No X posts created for this organization yet.</p>
          )}
        </div>
      </PulseCard>

      <div className="grid gap-6 lg:grid-cols-2">
        <PulseCard title="Mentions Inbox & Manual Engagement" className="p-5"
        hint={{
          what: "Displays and manages mentions inbox & manual engagement controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes mentions inbox & manual engagement governance and day-to-day workflow execution.",
        }}
      >
          <p className="mb-3 text-xs opacity-75">
            Operator-triggered replies, likes, and reposts only (zero automated engagement bots).
          </p>
          <div className="space-y-3">
            {(mentionsQuery.data ?? []).map((m) => (
              <div
                key={m.id}
                className="space-y-2 rounded-[8px] border border-[var(--brand-ink)]/15 p-3 dark:border-white/15"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-bold">
                    @{m.author_username} ({m.author_name ?? m.author_x_user_id})
                  </span>
                  <StatusBadge status={m.moderation_status} />
                </div>
                <p className="text-xs">{m.text}</p>
                {m.reply_text && (
                  <p className="rounded bg-[#F0FDFA]/70 p-2 text-xs font-semibold dark:bg-[#1E293B]">
                    Reply sent: {m.reply_text}
                  </p>
                )}
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() =>
                      void handleToggleEngage(
                        m.external_tweet_id,
                        m.liked_by_account ? "unlike" : "like"
                      )
                    }
                    className="rounded-[6px] border border-[var(--brand-ink)]/30 px-2.5 py-1 text-xs font-bold dark:border-white/30"
                  >
                    {m.liked_by_account ? "Unlike" : "Manual Like"}
                  </button>
                  <button
                    type="button"
                    onClick={() =>
                      void handleToggleEngage(
                        m.external_tweet_id,
                        m.reposted_by_account ? "unrepost" : "repost"
                      )
                    }
                    className="rounded-[6px] border border-[var(--brand-ink)]/30 px-2.5 py-1 text-xs font-bold dark:border-white/30"
                  >
                    {m.reposted_by_account ? "Undo Repost" : "Manual Repost"}
                  </button>
                </div>
                <div className="flex gap-2">
                  <input
                    type="text"
                    placeholder="Write manual reply..."
                    value={replyDrafts[m.id] ?? ""}
                    onChange={(e) =>
                      setReplyDrafts((prev) => ({ ...prev, [m.id]: e.target.value }))
                    }
                    className="w-full rounded-[6px] border border-[var(--brand-ink)]/25 px-2.5 py-1 text-xs dark:border-white/25 dark:bg-[#090D16]"
                  />
                  <button
                    type="button"
                    onClick={() => void handleManualReply(m.id)}
                    className="rounded-[6px] bg-[var(--brand-primary)] px-3 py-1 text-xs font-bold text-white"
                  >
                    Reply
                  </button>
                </div>
              </div>
            ))}
          </div>
        </PulseCard>

        <div className="space-y-6">
          <PulseCard title="Scoped 7-Day Search & FinOps Monitors" className="p-5"
        hint={{
          what: "Displays and manages scoped 7-day search & finops monitors controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes scoped 7-day search & finops monitors governance and day-to-day workflow execution.",
          formula: "Net Total = SUM(Settled Line Items) - SUM(Applied Credits / Discounts)",
        }}
      >
            <p className="mb-3 text-xs opacity-75">
              Strictly bounded to /2/tweets/search/recent (7 days max) with daily read caps.
            </p>
            <div className="space-y-2">
              <div className="flex gap-2">
                <input
                  type="text"
                  aria-label="Recent Search Query"
                  value={searchQueryText}
                  onChange={(e) => setSearchQueryText(e.target.value)}
                  className="w-full rounded-[6px] border border-[var(--brand-ink)]/25 px-3 py-1.5 text-xs dark:border-white/25 dark:bg-[#090D16]"
                />
                <button
                  type="button"
                  data-testid="x-run-search-btn"
                  onClick={() => void handleRunSearch()}
                  className="rounded-[6px] bg-[var(--brand-ink)] px-3 py-1.5 text-xs font-bold text-white"
                >
                  Search (7d)
                </button>
              </div>
              <div className="grid gap-2 sm:grid-cols-3">
                <input
                  type="text"
                  placeholder="Monitor label"
                  value={monitorLabel}
                  onChange={(e) => setMonitorLabel(e.target.value)}
                  className="rounded-[6px] border border-[var(--brand-ink)]/25 px-2.5 py-1 text-xs dark:border-white/25 dark:bg-[#090D16]"
                />
                <input
                  type="number"
                  placeholder="Daily read budget"
                  value={monitorBudget}
                  onChange={(e) => setMonitorBudget(e.target.value)}
                  className="rounded-[6px] border border-[var(--brand-ink)]/25 px-2.5 py-1 text-xs dark:border-white/25 dark:bg-[#090D16]"
                />
                <button
                  type="button"
                  onClick={() => void handleCreateMonitor()}
                  className="rounded-[6px] border border-[var(--brand-primary)] px-2.5 py-1 text-xs font-bold text-[var(--brand-primary)]"
                >
                  Save Monitor
                </button>
              </div>
              {(monitorsQuery.data ?? []).map((mon) => (
                <p key={mon.id} className="text-xs opacity-80">
                  • {mon.label}: `{mon.query_string}` ({mon.reads_consumed_today}/
                  {mon.daily_read_budget} daily reads)
                </p>
              ))}
              {searchResultsPreview.length > 0 && (
                <div className="rounded bg-[#F0FDFA]/50 p-2 text-xs dark:bg-[#1E1914]">
                  {searchResultsPreview.map((item, idx) => (
                    <p key={idx}>{String(item.text ?? "")}</p>
                  ))}
                </div>
              )}
            </div>
          </PulseCard>

          <PulseCard title="X Analytics & API Policy Notice" className="p-5"
        hint={{
          what: "Displays and manages x analytics & api policy notice controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes x analytics & api policy notice governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
            <p className="mb-3 text-xs opacity-75">
              Author non_public_metrics (impressions, clicks) expire upstream after 30 days;
              snapshots preserve history.
            </p>
            <div className="space-y-2">
              {(analyticsQuery.data ?? []).slice(0, 4).map((snap) => (
                <div
                  key={snap.id}
                  className="rounded-[6px] border border-[var(--brand-ink)]/15 p-2.5 text-xs dark:border-white/15"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-bold">
                      {snap.snapshot_scope} {snap.external_tweet_id ? `(${snap.external_tweet_id})` : ""}
                    </span>
                    <StatusBadge
                      status={
                        snap.includes_non_public_metrics
                          ? "ACTIVE_30D_METRICS"
                          : "PUBLIC_METRICS_ONLY"
                      }
                    />
                  </div>
                  <p className="mt-1 opacity-80">
                    Impressions: {snap.impressions} | Likes: {snap.likes} | Reposts: {snap.reposts} |
                    Replies: {snap.replies} | URL Clicks: {snap.url_link_clicks}
                  </p>
                </div>
              ))}
              <p className="pt-1 text-[11px] opacity-70">
                Unsupported under X API v2 OAuth 2.0 PKCE: profile bio edits, post text editing after
                publish, and full-archive search without Pro ($5k/mo) or Enterprise contracts.
              </p>
            </div>
          </PulseCard>
        </div>
      </div>
    </section>
  );
}
