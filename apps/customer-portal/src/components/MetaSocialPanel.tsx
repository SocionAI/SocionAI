"use client";

import type {
  Business,
  BusinessLocation,
  MetaBusinessMapping,
  MetaComment,
  MetaFacebookPage,
  MetaInsightSnapshot,
  MetaInstagramAccount,
  MetaSocialPost,
  MetaStatusSummary,
} from "@socion/ts-types";
import { ApiClientError, PulseCard, StatusBadge, apiRequest, ProviderBrandIcon } from "@socion/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
import { useCustomerSessionStore } from "@/store/session";

export function MetaSocialPanel(): React.ReactElement {
  const { user, accessToken, activeOrgId } = useCustomerSessionStore();
  const queryClient = useQueryClient();

  const [authFlow, setAuthFlow] = useState<"FACEBOOK_LOGIN" | "INSTAGRAM_LOGIN">(
    "FACEBOOK_LOGIN"
  );
  const [mapBusinessId, setMapBusinessId] = useState("");
  const [mapBranchId, setMapBranchId] = useState("");
  const [selectedFbPageId, setSelectedFbPageId] = useState("");
  const [selectedIgId, setSelectedIgId] = useState("");

  const [postBusinessId, setPostBusinessId] = useState("");
  const [postCaption, setPostCaption] = useState("");
  const [postLinkUrl, setPostLinkUrl] = useState("");
  const [mediaUrl, setMediaUrl] = useState("https://cdn.example.com/socionai-campaign.jpg");
  const [mediaKind, setMediaKind] = useState<"IMAGE" | "VIDEO">("IMAGE");
  const [fbMediaType, setFbMediaType] = useState("PHOTO");
  const [igMediaType, setIgMediaType] = useState("PHOTO");
  const [targetFacebook, setTargetFacebook] = useState(true);
  const [targetInstagram, setTargetInstagram] = useState(true);
  const [publishNow, setPublishNow] = useState(true);
  const [scheduledFor, setScheduledFor] = useState("");
  const [replyDrafts, setReplyDrafts] = useState<Record<string, string>>({});

  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const invalidateMetaQueries = async (): Promise<void> => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ["meta-status"] }),
      queryClient.invalidateQueries({ queryKey: ["meta-fb-pages"] }),
      queryClient.invalidateQueries({ queryKey: ["meta-ig-accounts"] }),
      queryClient.invalidateQueries({ queryKey: ["meta-mappings"] }),
      queryClient.invalidateQueries({ queryKey: ["meta-posts"] }),
      queryClient.invalidateQueries({ queryKey: ["meta-comments"] }),
      queryClient.invalidateQueries({ queryKey: ["meta-insights"] }),
    ]);
  };

  const statusQuery = useQuery({
    queryKey: ["meta-status", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<MetaStatusSummary>("/api/v1/integrations/meta/status", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const fbPagesQuery = useQuery({
    queryKey: ["meta-fb-pages", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<MetaFacebookPage[]>("/api/v1/integrations/meta/facebook/pages", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const igAccountsQuery = useQuery({
    queryKey: ["meta-ig-accounts", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<MetaInstagramAccount[]>("/api/v1/integrations/meta/instagram/accounts", {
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
    queryKey: ["customer-business-locations", mapBusinessId, activeOrgId, user?.id],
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
    queryKey: ["meta-mappings", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<MetaBusinessMapping[]>("/api/v1/integrations/meta/mappings", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const postsQuery = useQuery({
    queryKey: ["meta-posts", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<MetaSocialPost[]>("/api/v1/integrations/meta/posts", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const commentsQuery = useQuery({
    queryKey: ["meta-comments", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<MetaComment[]>("/api/v1/integrations/meta/comments", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const insightsQuery = useQuery({
    queryKey: ["meta-insights", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<MetaInsightSnapshot[]>("/api/v1/integrations/meta/insights", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const activeFbId = selectedFbPageId || fbPagesQuery.data?.[0]?.id || "";
  const activeIgId = selectedIgId || igAccountsQuery.data?.[0]?.id || "";
  const activePostBusinessId = postBusinessId || businessesQuery.data?.[0]?.id || "";
  const activeMapBusinessId = mapBusinessId || businessesQuery.data?.[0]?.id || "";

  const handleSandboxConnect = async (): Promise<void> => {
    setErrorMsg(null);
    setFeedback(null);
    try {
      const providerKey = authFlow === "INSTAGRAM_LOGIN" ? "meta_instagram" : "meta_facebook";
      const authRes = await apiRequest<{ state: string; authorization_url: string }>(
        "/api/v1/integrations/meta/oauth/authorize",
        {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          body: {
            provider_key: providerKey,
            auth_flow: authFlow,
            redirect_uri:
              typeof window !== "undefined"
                ? `${window.location.origin}/integrations/callback`
                : "http://localhost:3000/integrations/callback",
          },
        }
      );
      let isSandbox = statusQuery.data?.sandbox_mode;
      if (isSandbox === undefined) {
        const freshStatus = await apiRequest<MetaStatusSummary>("/api/v1/integrations/meta/status", {
          accessToken,
          organizationId: activeOrgId,
        });
        isSandbox = freshStatus.data.sandbox_mode;
      }
      if (isSandbox) {
        await apiRequest("/api/v1/integrations/meta/oauth/callback", {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          body: {
            provider_key: providerKey,
            state: authRes.data.state,
            code: `sandbox_meta_code_${Date.now()}`,
            redirect_uri:
              typeof window !== "undefined"
                ? `${window.location.origin}/integrations/callback`
                : "http://localhost:3000/integrations/callback",
          },
        });
        await invalidateMetaQueries();
        setFeedback(`Connected Meta (${authFlow}) and discovered Pages & Instagram accounts.`);
      } else {
        setFeedback(`OAuth URL ready: ${authRes.data.authorization_url}`);
      }
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to connect Meta account.");
    }
  };

  const handleDiscover = async (): Promise<void> => {
    setErrorMsg(null);
    setFeedback(null);
    try {
      await apiRequest("/api/v1/integrations/meta/discover", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
      });
      await invalidateMetaQueries();
      setFeedback("Discovered Facebook Pages and eligible Instagram Professional accounts.");
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to discover Meta assets.");
    }
  };

  const handleMapAsset = async (platform: "FACEBOOK_PAGE" | "INSTAGRAM"): Promise<void> => {
    if (!activeMapBusinessId) {
      setErrorMsg("Select a Business first to create a mapping.");
      return;
    }
    setErrorMsg(null);
    setFeedback(null);
    try {
      await apiRequest("/api/v1/integrations/meta/mappings", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          business_id: activeMapBusinessId,
          location_id: mapBranchId || null,
          platform,
          facebook_page_db_id: platform === "FACEBOOK_PAGE" ? activeFbId : null,
          instagram_account_db_id: platform === "INSTAGRAM" ? activeIgId : null,
        },
      });
      await invalidateMetaQueries();
      setFeedback(`Mapped ${platform} asset to selected Business.`);
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to map Meta asset.");
    }
  };

  const handleCreatePost = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    setErrorMsg(null);
    setFeedback(null);
    const destinations: Array<Record<string, unknown>> = [];
    if (targetFacebook && activeFbId) {
      destinations.push({
        platform: "FACEBOOK_PAGE",
        facebook_page_db_id: activeFbId,
        media_type: fbMediaType,
      });
    }
    if (targetInstagram && activeIgId) {
      destinations.push({
        platform: "INSTAGRAM",
        instagram_account_db_id: activeIgId,
        media_type: igMediaType,
      });
    }
    if (!activePostBusinessId || destinations.length === 0) {
      setErrorMsg("Select a Business and at least one discovered Facebook Page or IG account.");
      return;
    }
    const needsMedia =
      (targetFacebook && !["TEXT", "LINK"].includes(fbMediaType)) || targetInstagram;

    try {
      await apiRequest("/api/v1/integrations/meta/posts", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          business_id: activePostBusinessId,
          caption: postCaption,
          link_url: postLinkUrl || null,
          media_items:
            needsMedia && mediaUrl
              ? [{ url: mediaUrl, media_kind: mediaKind, aspect_ratio: mediaKind === "IMAGE" ? 1.0 : 0.5625 }]
              : [],
          destinations,
          publish_now: publishNow,
          scheduled_for: !publishNow && scheduledFor ? new Date(scheduledFor).toISOString() : null,
        },
      });
      setPostCaption("");
      await invalidateMetaQueries();
      setFeedback(publishNow ? "Meta post published across selected targets." : "Meta post saved.");
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to create Meta post.");
    }
  };

  const handleSyncComments = async (): Promise<void> => {
    setErrorMsg(null);
    setFeedback(null);
    try {
      await apiRequest("/api/v1/integrations/meta/comments/sync", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {},
      });
      await invalidateMetaQueries();
      setFeedback("Synchronized Facebook & Instagram comments.");
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to sync comments.");
    }
  };

  const handleReplyComment = async (commentId: string): Promise<void> => {
    const draft = (replyDrafts[commentId] || "").trim();
    if (!draft) return;
    setErrorMsg(null);
    try {
      await apiRequest(`/api/v1/integrations/meta/comments/${commentId}/reply`, {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: { message: draft },
      });
      setReplyDrafts((prev) => ({ ...prev, [commentId]: "" }));
      await invalidateMetaQueries();
      setFeedback("Manual comment reply submitted.");
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to reply to comment.");
    }
  };

  const handleToggleHide = async (comment: MetaComment): Promise<void> => {
    setErrorMsg(null);
    const action = comment.is_hidden ? "unhide" : "hide";
    try {
      await apiRequest(`/api/v1/integrations/meta/comments/${comment.id}/${action}`, {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
      });
      await invalidateMetaQueries();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Moderation update failed.");
    }
  };

  const handleSyncInsights = async (): Promise<void> => {
    setErrorMsg(null);
    setFeedback(null);
    try {
      await apiRequest("/api/v1/integrations/meta/insights/sync", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: { period: "day" },
      });
      await invalidateMetaQueries();
      setFeedback("Synchronized verified Meta Insights (views, reach, follows, engagement).");
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to sync insights.");
    }
  };

  return (
    <div className="space-y-6" data-testid="meta-social-panel">
      {feedback && (
        <div className="rounded-[6px] border border-emerald-700/30 bg-emerald-50 px-4 py-2.5 text-sm font-bold text-emerald-900 dark:bg-emerald-950/60 dark:text-emerald-200">
          {feedback}
        </div>
      )}
      {errorMsg && (
        <div className="rounded-[6px] border border-[var(--brand-primary)] bg-red-50 px-4 py-2.5 text-sm font-bold text-[#B31B00] dark:bg-red-950/50 dark:text-red-200">
          {errorMsg}
        </div>
      )}

      {/* 1. Connection & Overview */}
      <PulseCard
        title="Meta (Facebook Pages & Instagram Professional)"
        icon={<ProviderBrandIcon providerKey="meta" size="md" />}
        hint={{
          what: "Facebook Pages & Instagram Professional publishing, container status polling, and insights.",
          when: "Updates on OAuth sync, media container completion, and 24h rate-cap checks.",
          why: "Enforces Meta 50 posts/24h quota and prevents failed IG container publishes.",
          formula: "Remaining 24h Quota = 50 - Published_Posts_Last_24h",
        }}
        actions={
          <StatusBadge status={statusQuery.data?.connected ? "CONNECTED" : "PENDING"} />
        }
      >
        <div className="grid grid-cols-2 gap-4 md:grid-cols-5">
          <div className="rounded-[6px] bg-[#F0FDFA]/70 p-3 dark:bg-[#1E293B]">
            <p className="text-xs uppercase opacity-75">Graph API</p>
            <p className="text-lg font-bold">{statusQuery.data?.graph_api_version ?? "v27.0"}</p>
          </div>
          <div className="rounded-[6px] bg-[#F0FDFA]/70 p-3 dark:bg-[#1E293B]">
            <p className="text-xs uppercase opacity-75">FB Pages</p>
            <p className="text-lg font-bold">{statusQuery.data?.facebook_pages_count ?? 0}</p>
          </div>
          <div className="rounded-[6px] bg-[#F0FDFA]/70 p-3 dark:bg-[#1E293B]">
            <p className="text-xs uppercase opacity-75">IG Pro Accounts</p>
            <p className="text-lg font-bold">{statusQuery.data?.instagram_accounts_count ?? 0}</p>
          </div>
          <div className="rounded-[6px] bg-[#F0FDFA]/70 p-3 dark:bg-[#1E293B]">
            <p className="text-xs uppercase opacity-75">Posts</p>
            <p className="text-lg font-bold">{statusQuery.data?.posts_count ?? 0}</p>
          </div>
          <div className="rounded-[6px] bg-[#F0FDFA]/70 p-3 dark:bg-[#1E293B]">
            <p className="text-xs uppercase opacity-75">Comments</p>
            <p className="text-lg font-bold">{statusQuery.data?.comments_count ?? 0}</p>
          </div>
        </div>

        <p className="mt-3 text-xs opacity-75">{statusQuery.data?.app_review_notice}</p>

        <div className="mt-4 flex flex-wrap items-center gap-3">
          <select
            aria-label="Meta Auth Flow"
            value={authFlow}
            onChange={(e) => setAuthFlow(e.target.value as "FACEBOOK_LOGIN" | "INSTAGRAM_LOGIN")}
            className="rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-xs font-bold dark:border-white/25 dark:bg-[#1E293B]"
          >
            <option value="FACEBOOK_LOGIN">Facebook Login (Pages + Linked IG)</option>
            <option value="INSTAGRAM_LOGIN">Instagram Professional Direct Login</option>
          </select>
          <button
            type="button"
            data-testid="meta-connect-btn"
            onClick={() => void handleSandboxConnect()}
            className="rounded-[6px] bg-[var(--brand-primary)] px-4 py-2 text-xs font-bold uppercase tracking-wider text-white hover:bg-[var(--brand-ink)]"
          >
            Connect Meta Account
          </button>
          <button
            type="button"
            data-testid="meta-discover-btn"
            onClick={() => void handleDiscover()}
            className="rounded-[6px] bg-[var(--brand-ink)] px-4 py-2 text-xs font-bold uppercase tracking-wider text-white hover:bg-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)]"
          >
            Refresh Discovery
          </button>
        </div>
      </PulseCard>

      {/* 2. Discovered Pages & IG Accounts + Business Mapping */}
      <PulseCard title="Discovered Pages, Instagram Accounts & Business Mappings"
        hint={{
          what: "Displays and manages discovered pages, instagram accounts & business mappings controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes discovered pages, instagram accounts & business mappings governance and day-to-day workflow execution.",
        }}
      >
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <div className="space-y-2">
            <label className="block text-xs font-bold uppercase">Facebook Page</label>
            <select
              value={activeFbId}
              onChange={(e) => setSelectedFbPageId(e.target.value)}
              className="w-full rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm dark:border-white/25 dark:bg-[#1E293B]"
            >
              {(fbPagesQuery.data ?? []).map((p) => (
                <option key={p.id} value={p.id}>
                  {p.page_name} ({p.category ?? "Page"} | Tasks: {p.tasks_json.join(", ")})
                </option>
              ))}
            </select>
            <button
              type="button"
              onClick={() => void handleMapAsset("FACEBOOK_PAGE")}
              className="rounded-[6px] bg-[var(--brand-ink)] px-3 py-1.5 text-xs font-bold text-white hover:bg-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)]"
            >
              Map Selected FB Page
            </button>
          </div>

          <div className="space-y-2">
            <label className="block text-xs font-bold uppercase">
              Instagram Professional Account
            </label>
            <select
              value={activeIgId}
              onChange={(e) => setSelectedIgId(e.target.value)}
              className="w-full rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm dark:border-white/25 dark:bg-[#1E293B]"
            >
              {(igAccountsQuery.data ?? []).map((ig) => (
                <option key={ig.id} value={ig.id}>
                  @{ig.username} ({ig.account_type} | Quota {ig.daily_publish_quota_used}/
                  {ig.daily_publish_quota_total})
                </option>
              ))}
            </select>
            <button
              type="button"
              onClick={() => void handleMapAsset("INSTAGRAM")}
              className="rounded-[6px] bg-[var(--brand-ink)] px-3 py-1.5 text-xs font-bold text-white hover:bg-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)]"
            >
              Map Selected IG Account
            </button>
          </div>
        </div>

        {((fbPagesQuery.data?.length ?? 0) > 0 || (igAccountsQuery.data?.length ?? 0) > 0) && (
          <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-2">
            {(fbPagesQuery.data ?? []).map((p) => (
              <div
                key={p.id}
                className="rounded-[6px] border border-[var(--brand-ink)]/15 bg-[#F0FDFA]/50 p-3 dark:border-white/15 dark:bg-[#1E293B]"
              >
                <p className="text-sm font-bold">{p.page_name}</p>
                <p className="text-xs opacity-75">
                  FB Page · {p.category ?? "General"} · Tasks: {p.tasks_json.join(", ")}
                </p>
              </div>
            ))}
            {(igAccountsQuery.data ?? []).map((ig) => (
              <div
                key={ig.id}
                className="rounded-[6px] border border-[var(--brand-ink)]/15 bg-[#F0FDFA]/50 p-3 dark:border-white/15 dark:bg-[#1E293B]"
              >
                <p className="text-sm font-bold">@{ig.username}</p>
                <p className="text-xs opacity-75">
                  Instagram {ig.account_type} ({ig.auth_flow_type}) · Quota{" "}
                  {ig.daily_publish_quota_used}/{ig.daily_publish_quota_total}
                </p>
              </div>
            ))}
          </div>
        )}

        <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2">
          <div>
            <label className="block text-xs font-bold uppercase">Target SocionAI Business</label>
            <select
              value={activeMapBusinessId}
              onChange={(e) => {
                setMapBusinessId(e.target.value);
                setMapBranchId("");
              }}
              className="mt-1 w-full rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm dark:border-white/25 dark:bg-[#1E293B]"
            >
              {(businessesQuery.data ?? []).map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-bold uppercase">Optional Branch</label>
            <select
              value={mapBranchId}
              onChange={(e) => setMapBranchId(e.target.value)}
              className="mt-1 w-full rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm dark:border-white/25 dark:bg-[#1E293B]"
            >
              <option value="">All / Business Root</option>
              {(branchesQuery.data ?? []).map((br) => (
                <option key={br.id} value={br.id}>
                  {br.name}
                </option>
              ))}
            </select>
          </div>
        </div>

        {(mappingsQuery.data?.length ?? 0) > 0 && (
          <p className="mt-3 text-xs font-bold opacity-80">
            Active Mappings: {mappingsQuery.data?.length} linked business destination(s).
          </p>
        )}
      </PulseCard>

      {/* 3. Social Publishing Composer */}
      <PulseCard title="Meta Social Post Composer (Single & Cross-Platform)"
        hint={{
          what: "Displays and manages meta social post composer (single & cross-platform) controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes meta social post composer (single & cross-platform) governance and day-to-day workflow execution.",
        }}
      >
        <form onSubmit={(e) => void handleCreatePost(e)} className="space-y-4">
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <div>
              <label className="block text-xs font-bold uppercase">Business</label>
              <select
                value={activePostBusinessId}
                onChange={(e) => setPostBusinessId(e.target.value)}
                className="mt-1 w-full rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm dark:border-white/25 dark:bg-[#1E293B]"
              >
                {(businessesQuery.data ?? []).map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="flex flex-wrap items-center gap-4 pt-5">
              <label className="flex items-center gap-2 text-xs font-bold">
                <input
                  type="checkbox"
                  checked={targetFacebook}
                  onChange={(e) => setTargetFacebook(e.target.checked)}
                />
                Facebook Page ({fbMediaType})
              </label>
              <select
                value={fbMediaType}
                onChange={(e) => setFbMediaType(e.target.value)}
                className="rounded-[6px] border border-[var(--brand-ink)]/25 px-2 py-1 text-xs dark:bg-[#1E293B]"
              >
                <option value="PHOTO">FB PHOTO</option>
                <option value="TEXT">FB TEXT</option>
                <option value="LINK">FB LINK</option>
                <option value="VIDEO">FB VIDEO</option>
                <option value="REELS">FB REELS</option>
              </select>
              <label className="flex items-center gap-2 text-xs font-bold">
                <input
                  type="checkbox"
                  checked={targetInstagram}
                  onChange={(e) => setTargetInstagram(e.target.checked)}
                />
                Instagram ({igMediaType})
              </label>
              <select
                value={igMediaType}
                onChange={(e) => setIgMediaType(e.target.value)}
                className="rounded-[6px] border border-[var(--brand-ink)]/25 px-2 py-1 text-xs dark:bg-[#1E293B]"
              >
                <option value="PHOTO">IG PHOTO</option>
                <option value="REELS">IG REELS</option>
                <option value="STORIES">IG STORIES</option>
              </select>
            </div>
          </div>

          <textarea
            value={postCaption}
            onChange={(e) => setPostCaption(e.target.value)}
            rows={3}
            placeholder="Write campaign caption..."
            className="w-full rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm dark:border-white/25 dark:bg-[#1E293B]"
          />

          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            <input
              type="url"
              value={mediaUrl}
              onChange={(e) => setMediaUrl(e.target.value)}
              placeholder="Public HTTPS Media URL"
              className="rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm dark:border-white/25 dark:bg-[#1E293B]"
            />
            <select
              value={mediaKind}
              onChange={(e) => setMediaKind(e.target.value as "IMAGE" | "VIDEO")}
              className="rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm dark:border-white/25 dark:bg-[#1E293B]"
            >
              <option value="IMAGE">IMAGE (JPEG/PNG/WebP)</option>
              <option value="VIDEO">VIDEO (MP4/MOV)</option>
            </select>
            <input
              type="url"
              value={postLinkUrl}
              onChange={(e) => setPostLinkUrl(e.target.value)}
              placeholder="Optional Link URL (FB Link Posts)"
              className="rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm dark:border-white/25 dark:bg-[#1E293B]"
            />
          </div>

          <div className="flex flex-wrap items-center gap-4">
            <label className="flex items-center gap-2 text-xs font-bold">
              <input
                type="checkbox"
                checked={publishNow}
                onChange={(e) => setPublishNow(e.target.checked)}
              />
              Publish Immediately
            </label>
            {!publishNow && (
              <input
                type="datetime-local"
                value={scheduledFor}
                onChange={(e) => setScheduledFor(e.target.value)}
                className="rounded-[6px] border border-[var(--brand-ink)]/25 px-3 py-1.5 text-xs dark:bg-[#1E293B]"
              />
            )}
            <button
              type="submit"
              data-testid="meta-publish-btn"
              className="rounded-[6px] bg-[var(--brand-primary)] px-5 py-2 text-xs font-bold uppercase tracking-wider text-white hover:bg-[var(--brand-ink)]"
            >
              {publishNow ? "Publish Meta Post" : "Schedule / Save Post"}
            </button>
          </div>
        </form>

        {(postsQuery.data?.length ?? 0) > 0 && (
          <div className="mt-5 space-y-2">
            {(postsQuery.data ?? []).map((post) => (
              <div
                key={post.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-[6px] border border-[var(--brand-ink)]/15 p-3 dark:border-white/15"
              >
                <div>
                  <p className="text-sm font-bold">{post.caption || "(Media-only post)"}</p>
                  <p className="text-xs opacity-75">
                    Targets:{" "}
                    {post.targets
                      .map((t) => `${t.target_platform}:${t.workflow_status}`)
                      .join(" | ")}
                  </p>
                </div>
                <StatusBadge status={post.workflow_status} />
              </div>
            ))}
          </div>
        )}
      </PulseCard>

      {/* 4. Comments Moderation (Manual Only) & Verified Insights */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <PulseCard
          title="Comments Moderation (Manual Only)"
          actions={
            <button
              type="button"
              onClick={() => void handleSyncComments()}
              className="rounded-[6px] bg-[var(--brand-ink)] px-3 py-1 text-xs font-bold text-white hover:bg-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)]"
            >
              Sync Comments
            </button>
          }
        
        hint={{
          what: "Displays and manages comments moderation (manual only) controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes comments moderation (manual only) governance and day-to-day workflow execution.",
        }}
      >
          <div className="space-y-3">
            {(commentsQuery.data ?? []).map((cmt) => (
              <div
                key={cmt.id}
                className="rounded-[6px] border border-[var(--brand-ink)]/15 p-3 dark:border-white/15"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-bold">
                    {cmt.author_name ?? cmt.author_username ?? "User"} ({cmt.platform})
                  </span>
                  <button
                    type="button"
                    onClick={() => void handleToggleHide(cmt)}
                    className="rounded bg-[#F0FDFA] px-2 py-0.5 text-xs font-bold text-[var(--brand-ink)] dark:bg-[#1E293B] dark:text-white"
                  >
                    {cmt.is_hidden ? "Unhide" : "Hide"}
                  </button>
                </div>
                <p className="mt-1 text-sm">{cmt.message}</p>
                {cmt.replied_message && (
                  <p className="mt-1 text-xs font-bold text-emerald-700 dark:text-emerald-300">
                    Reply: {cmt.replied_message}
                  </p>
                )}
                <div className="mt-2 flex gap-2">
                  <input
                    type="text"
                    value={replyDrafts[cmt.id] ?? ""}
                    onChange={(e) =>
                      setReplyDrafts((prev) => ({ ...prev, [cmt.id]: e.target.value }))
                    }
                    placeholder="Manual reply..."
                    className="flex-1 rounded-[6px] border border-[var(--brand-ink)]/20 px-2.5 py-1 text-xs dark:bg-[#1E293B]"
                  />
                  <button
                    type="button"
                    onClick={() => void handleReplyComment(cmt.id)}
                    className="rounded-[6px] bg-[var(--brand-primary)] px-3 py-1 text-xs font-bold text-white"
                  >
                    Reply
                  </button>
                </div>
              </div>
            ))}
          </div>
        </PulseCard>

        <PulseCard
          title="Verified Meta Insights (Views & Engagement)"
          actions={
            <button
              type="button"
              onClick={() => void handleSyncInsights()}
              className="rounded-[6px] bg-[var(--brand-ink)] px-3 py-1 text-xs font-bold text-white hover:bg-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)]"
            >
              Sync Insights
            </button>
          }
        
        hint={{
          what: "Displays and manages verified meta insights (views & engagement) controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes verified meta insights (views & engagement) governance and day-to-day workflow execution.",
        }}
      >
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
            {(insightsQuery.data ?? []).map((snap) => (
              <div
                key={snap.id}
                className="rounded-[6px] bg-[#F0FDFA]/60 p-3 dark:bg-[#1E293B]"
              >
                <p className="text-xs font-bold uppercase opacity-75">
                  {snap.platform} · {snap.metric_name}
                </p>
                <p className="text-xl font-bold">{snap.metric_value.toLocaleString()}</p>
                <p className="text-[11px] opacity-70">{snap.snapshot_date_key}</p>
              </div>
            ))}
          </div>
        </PulseCard>
      </div>
    </div>
  );
}
