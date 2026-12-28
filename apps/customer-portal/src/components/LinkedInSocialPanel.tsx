"use client";

import type {
  Business,
  BusinessLocation,
  LinkedInAnalyticsSnapshot,
  LinkedInBusinessMapping,
  LinkedInComment,
  LinkedInMemberProfile,
  LinkedInOrganization,
  LinkedInPost,
  LinkedInStatusSummary,
} from "@socion/ts-types";
import { ApiClientError, PulseCard, StatusBadge, apiRequest, ProviderBrandIcon } from "@socion/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
import { useCustomerSessionStore } from "@/store/session";

export function LinkedInSocialPanel(): React.ReactElement {
  const { user, accessToken, activeOrgId } = useCustomerSessionStore();
  const queryClient = useQueryClient();

  const [authProfile, setAuthProfile] = useState<"COMMUNITY_MANAGEMENT" | "MEMBER_SHARE_OIDC">(
    "COMMUNITY_MANAGEMENT"
  );
  const [mapBusinessId, setMapBusinessId] = useState("");
  const [mapBranchId, setMapBranchId] = useState("");
  const [mapTargetType, setMapTargetType] = useState<"ORGANIZATION" | "MEMBER">("ORGANIZATION");
  const [selectedOrgDbId, setSelectedOrgDbId] = useState("");
  const [selectedMemberDbId, setSelectedMemberDbId] = useState("");

  const [postBusinessId, setPostBusinessId] = useState("");
  const [postTargetType, setPostTargetType] = useState<"ORGANIZATION" | "MEMBER">("ORGANIZATION");
  const [contentFormat, setContentFormat] = useState<
    "TEXT" | "ARTICLE" | "IMAGE" | "MULTI_IMAGE" | "VIDEO" | "DOCUMENT" | "POLL"
  >("TEXT");
  const [commentary, setCommentary] = useState("");
  const [articleUrl, setArticleUrl] = useState("https://socionai.com/insights");
  const [articleTitle, setArticleTitle] = useState("SocionAI AI Marketing Insights");
  const [mediaUrl, setMediaUrl] = useState("https://cdn.socionai.com/linkedin-deck.pdf");
  const [pollOptionsCsv, setPollOptionsCsv] = useState("AI Automation,Analytics,Reputation");
  const [publishNow, setPublishNow] = useState(true);
  const [scheduledFor, setScheduledFor] = useState("");
  const [replyDrafts, setReplyDrafts] = useState<Record<string, string>>({});

  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const invalidateLinkedInQueries = async (): Promise<void> => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ["linkedin-status"] }),
      queryClient.invalidateQueries({ queryKey: ["linkedin-members"] }),
      queryClient.invalidateQueries({ queryKey: ["linkedin-orgs"] }),
      queryClient.invalidateQueries({ queryKey: ["linkedin-mappings"] }),
      queryClient.invalidateQueries({ queryKey: ["linkedin-posts"] }),
      queryClient.invalidateQueries({ queryKey: ["linkedin-comments"] }),
      queryClient.invalidateQueries({ queryKey: ["linkedin-analytics"] }),
    ]);
  };

  const statusQuery = useQuery({
    queryKey: ["linkedin-status", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<LinkedInStatusSummary>("/api/v1/integrations/linkedin/status", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const membersQuery = useQuery({
    queryKey: ["linkedin-members", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<LinkedInMemberProfile[]>("/api/v1/integrations/linkedin/members", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const orgsQuery = useQuery({
    queryKey: ["linkedin-orgs", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<LinkedInOrganization[]>("/api/v1/integrations/linkedin/organizations", {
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
    queryKey: ["linkedin-mappings", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<LinkedInBusinessMapping[]>("/api/v1/integrations/linkedin/mappings", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const postsQuery = useQuery({
    queryKey: ["linkedin-posts", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<LinkedInPost[]>("/api/v1/integrations/linkedin/posts", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const commentsQuery = useQuery({
    queryKey: ["linkedin-comments", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<LinkedInComment[]>("/api/v1/integrations/linkedin/comments", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const analyticsQuery = useQuery({
    queryKey: ["linkedin-analytics", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<LinkedInAnalyticsSnapshot[]>(
          "/api/v1/integrations/linkedin/analytics/snapshots",
          {
            accessToken,
            organizationId: activeOrgId,
          }
        )
      ).data,
  });

  const activeLiOrgId = selectedOrgDbId || orgsQuery.data?.[0]?.id || "";
  const activeMemberId = selectedMemberDbId || membersQuery.data?.[0]?.id || "";
  const activeMapBusinessId = mapBusinessId || businessesQuery.data?.[0]?.id || "";
  const activePostBusinessId = postBusinessId || businessesQuery.data?.[0]?.id || "";

  const handleOAuthConnect = async (): Promise<void> => {
    setErrorMsg(null);
    setFeedback(null);
    try {
      const authRes = await apiRequest<{ state: string; authorization_url: string }>(
        "/api/v1/integrations/linkedin/oauth/authorize",
        {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          body: {
            auth_profile: authProfile,
            redirect_uri:
              typeof window !== "undefined"
                ? `${window.location.origin}/integrations/callback`
                : "http://localhost:3000/integrations/callback",
          },
        }
      );
      let isSandbox = statusQuery.data?.sandbox_mode;
      if (isSandbox === undefined) {
        const fresh = await apiRequest<LinkedInStatusSummary>(
          "/api/v1/integrations/linkedin/status",
          { accessToken, organizationId: activeOrgId }
        );
        isSandbox = fresh.data.sandbox_mode;
      }
      if (isSandbox) {
        await apiRequest("/api/v1/integrations/linkedin/oauth/callback", {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          body: {
            state: authRes.data.state,
            code: `sandbox_linkedin_code_${Date.now()}`,
            redirect_uri:
              typeof window !== "undefined"
                ? `${window.location.origin}/integrations/callback`
                : "http://localhost:3000/integrations/callback",
          },
        });
        await invalidateLinkedInQueries();
        setFeedback(`Connected LinkedIn (${authProfile}) and discovered Member & Organization Pages.`);
      } else {
        setFeedback(`LinkedIn OAuth URL ready: ${authRes.data.authorization_url}`);
      }
    } catch (err) {
      setErrorMsg(
        err instanceof ApiClientError ? err.message : "Failed to connect LinkedIn integration."
      );
    }
  };

  const handleSyncAll = async (): Promise<void> => {
    setErrorMsg(null);
    setFeedback(null);
    try {
      const res = await apiRequest<{
        member_profiles: number;
        organizations: number;
        comments_synced: number;
        analytics_synced: number;
      }>("/api/v1/integrations/linkedin/sync", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: { include_comments: true, include_analytics: true },
      });
      await invalidateLinkedInQueries();
      setFeedback(
        `Synced ${res.data.organizations} organization(s), ${res.data.comments_synced} comment(s), and ${res.data.analytics_synced} analytics snapshot(s).`
      );
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to sync LinkedIn data.");
    }
  };

  const handleCreateMapping = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    setErrorMsg(null);
    setFeedback(null);
    if (!activeMapBusinessId) {
      setErrorMsg("Create or select a SocionAI Business first before mapping LinkedIn accounts.");
      return;
    }
    try {
      await apiRequest("/api/v1/integrations/linkedin/mappings", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          business_id: activeMapBusinessId,
          location_id: mapBranchId || null,
          target_type: mapTargetType,
          linkedin_organization_db_id:
            mapTargetType === "ORGANIZATION" ? activeLiOrgId || null : null,
          linkedin_member_profile_db_id:
            mapTargetType === "MEMBER" ? activeMemberId || null : null,
        },
      });
      await invalidateLinkedInQueries();
      setFeedback("Mapped LinkedIn entity to SocionAI Business/Branch cleanly.");
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to save mapping.");
    }
  };

  const handleCreatePost = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    setErrorMsg(null);
    setFeedback(null);
    if (!activePostBusinessId) {
      setErrorMsg("Select a Business to author a LinkedIn post.");
      return;
    }

    const mediaItems: Array<Record<string, unknown>> = [];
    if (contentFormat === "IMAGE") {
      mediaItems.push({ url: mediaUrl, media_kind: "IMAGE", mime_type: "image/jpeg", file_size_bytes: 512000 });
    } else if (contentFormat === "MULTI_IMAGE") {
      mediaItems.push(
        { url: mediaUrl, media_kind: "IMAGE", mime_type: "image/jpeg", file_size_bytes: 400000 },
        { url: `${mediaUrl}?slide=2`, media_kind: "IMAGE", mime_type: "image/png", file_size_bytes: 420000 }
      );
    } else if (contentFormat === "VIDEO") {
      mediaItems.push({
        url: mediaUrl,
        media_kind: "VIDEO",
        mime_type: "video/mp4",
        file_size_bytes: 2048000,
        duration_seconds: 30,
      });
    } else if (contentFormat === "DOCUMENT") {
      mediaItems.push({
        url: mediaUrl,
        media_kind: "DOCUMENT",
        mime_type: "application/pdf",
        file_size_bytes: 1024000,
        page_count: 12,
      });
    }

    const pollOptions =
      contentFormat === "POLL"
        ? {
            question: commentary || "Which marketing channel drives your best B2B ROI?",
            options: pollOptionsCsv
              .split(",")
              .map((s) => s.trim())
              .filter(Boolean)
              .slice(0, 4),
            duration: "ONE_WEEK",
          }
        : null;

    try {
      const idemKey =
        typeof crypto !== "undefined" && crypto.randomUUID
          ? crypto.randomUUID()
          : `li-post-${Date.now()}`;
      const res = await apiRequest<LinkedInPost>("/api/v1/integrations/linkedin/posts", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        headers: { "Idempotency-Key": idemKey },
        body: {
          business_id: activePostBusinessId,
          target_type: postTargetType,
          linkedin_organization_db_id:
            postTargetType === "ORGANIZATION" ? activeLiOrgId || null : null,
          linkedin_member_profile_db_id:
            postTargetType === "MEMBER" ? activeMemberId || null : null,
          content_format: contentFormat,
          commentary,
          visibility: "PUBLIC",
          article_url: contentFormat === "ARTICLE" ? articleUrl : null,
          article_title: contentFormat === "ARTICLE" ? articleTitle : null,
          media_items: mediaItems,
          poll_options: pollOptions,
          publish_now: publishNow,
          scheduled_for: !publishNow && scheduledFor ? new Date(scheduledFor).toISOString() : null,
        },
      });
      await invalidateLinkedInQueries();
      setCommentary("");
      setFeedback(
        res.data.workflow_status === "PUBLISHED"
          ? `Published LinkedIn post (${res.data.external_post_urn ?? res.data.id}).`
          : `Saved LinkedIn post as ${res.data.workflow_status} in SocionAI scheduler.`
      );
    } catch (err) {
      setErrorMsg(
        err instanceof ApiClientError ? err.message : "Failed to publish/schedule LinkedIn post."
      );
    }
  };

  const handleReplyComment = async (commentId: string): Promise<void> => {
    const text = (replyDrafts[commentId] ?? "").trim();
    if (!text) {
      setErrorMsg("Enter a manual operator reply before submitting.");
      return;
    }
    setErrorMsg(null);
    try {
      await apiRequest(`/api/v1/integrations/linkedin/comments/${commentId}/reply`, {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: { text },
      });
      await invalidateLinkedInQueries();
      setFeedback("Published manual LinkedIn comment reply.");
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to reply to comment.");
    }
  };

  const handleDeleteComment = async (commentId: string): Promise<void> => {
    setErrorMsg(null);
    try {
      await apiRequest(`/api/v1/integrations/linkedin/comments/${commentId}`, {
        method: "DELETE",
        accessToken,
        organizationId: activeOrgId,
      });
      await invalidateLinkedInQueries();
      setFeedback("Deleted LinkedIn comment cleanly.");
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to delete comment.");
    }
  };

  const statusData = statusQuery.data;
  const members = membersQuery.data ?? [];
  const orgs = orgsQuery.data ?? [];
  const mappings = mappingsQuery.data ?? [];
  const posts = postsQuery.data ?? [];
  const comments = commentsQuery.data ?? [];
  const snapshots = analyticsQuery.data ?? [];

  return (
    <div className="space-y-6" data-testid="linkedin-social-panel">
      {/* Header & Connection Status */}
      <PulseCard
        title="LinkedIn Professional & Organization Command Center"
        icon={<ProviderBrandIcon providerKey="linkedin" size="md" />}
        hint={{
          what: "LinkedIn organization page publishing, member profile sync, and engagement analytics.",
          when: "Refreshes on scheduled 900s sync intervals or manual publish.",
          why: "Maintains B2B thought-leadership cadence and lead engagement.",
        }}
        eyebrow={`API v${statusData?.api_version ?? "202611"} • Default sync ${statusData?.default_sync_interval_seconds ?? 900}s`}
      >
        <div className="mb-4 flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge status={statusData?.connected ? "CONNECTED" : "DISCONNECTED"} />
            {statusData?.sandbox_mode && <StatusBadge status="SANDBOX_MODE" />}
            <span className="text-xs font-semibold opacity-75">
              {statusData?.organizations_count ?? 0} Organizations •{" "}
              {statusData?.member_profiles_count ?? 0} Members • {statusData?.posts_count ?? 0} Posts
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="LinkedIn OAuth Product Profile"
              data-testid="linkedin-auth-profile-select"
              value={authProfile}
              onChange={(e) =>
                setAuthProfile(e.target.value as "COMMUNITY_MANAGEMENT" | "MEMBER_SHARE_OIDC")
              }
              className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-1.5 text-xs font-bold dark:border-white/20 dark:bg-[#1E293B]"
            >
              <option value="COMMUNITY_MANAGEMENT">Community Management API (Company Pages)</option>
              <option value="MEMBER_SHARE_OIDC">OIDC + Share on LinkedIn (Member Only)</option>
            </select>
            <button
              type="button"
              data-testid="linkedin-connect-btn"
              onClick={() => void handleOAuthConnect()}
              className="rounded-[6px] bg-[var(--brand-primary)] px-4 py-1.5 text-xs font-bold uppercase tracking-wider text-white hover:opacity-90"
            >
              Connect LinkedIn
            </button>
            <button
              type="button"
              data-testid="linkedin-sync-all-btn"
              onClick={() => void handleSyncAll()}
              className="rounded-[6px] bg-[var(--brand-ink)] px-4 py-1.5 text-xs font-bold uppercase tracking-wider text-white hover:bg-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)]"
            >
              Sync All
            </button>
          </div>
        </div>

        <p className="rounded-[6px] border border-[var(--brand-ink)]/10 bg-[#F0FDFA]/50 p-3 text-xs dark:border-white/10 dark:bg-[#1E293B]">
          <strong>Platform Policy & Capabilities:</strong>{" "}
          {statusData?.app_review_notice ??
            "Community Management API requires Development -> Standard Tier review. Native scheduled_at and private InMail are unsupported; SocionAI Celery handles scheduled publishing."}
        </p>

        {feedback && (
          <div
            data-testid="linkedin-feedback-banner"
            className="mt-3 rounded-[6px] border border-emerald-500/40 bg-emerald-500/10 px-4 py-2 text-xs font-semibold text-emerald-700 dark:text-emerald-300"
          >
            {feedback}
          </div>
        )}
        {errorMsg && (
          <div
            data-testid="linkedin-error-banner"
            className="mt-3 rounded-[6px] border border-red-500/40 bg-red-500/10 px-4 py-2 text-xs font-semibold text-red-700 dark:text-red-300"
          >
            {errorMsg}
          </div>
        )}
      </PulseCard>

      {/* Discovered Company Pages & Member Profiles */}
      <div className="grid gap-6 md:grid-cols-2">
        <PulseCard title="Administered LinkedIn Company Pages" eyebrow="/rest/organizationAcls"
        hint={{
          what: "Displays and manages administered linkedin company pages controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes administered linkedin company pages governance and day-to-day workflow execution.",
        }}
      >
          {orgs.length === 0 ? (
            <p className="text-xs opacity-70">No Company Pages discovered yet.</p>
          ) : (
            <div className="space-y-3">
              {orgs.map((org) => (
                <div
                  key={org.id}
                  data-testid={`linkedin-org-card-${org.linkedin_org_id}`}
                  className="rounded-[6px] border border-[var(--brand-ink)]/15 p-3 dark:border-white/15"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-bold">{org.localized_name}</span>
                    <StatusBadge status={org.api_tier} />
                  </div>
                  <p className="mt-1 text-xs opacity-75">
                    {org.organization_urn} • {(org.followers_count ?? 0).toLocaleString()} followers
                  </p>
                  <div className="mt-2 flex flex-wrap gap-1.5 text-[11px] font-semibold">
                    <span className="rounded bg-[#F0FDFA] px-2 py-0.5 text-[var(--brand-ink)] dark:bg-[#1E293B] dark:text-white">
                      ACL: {org.acl_roles_json.join(", ") || "NONE"}
                    </span>
                    {org.can_publish_org_posts && <StatusBadge status="PUBLISH_READY" />}
                    {org.can_moderate_org_comments && <StatusBadge status="MODERATE_READY" />}
                  </div>
                </div>
              ))}
            </div>
          )}
        </PulseCard>

        <PulseCard title="Connected Member Profiles" eyebrow="OpenID Connect (/v2/userinfo)"
        hint={{
          what: "Displays and manages connected member profiles controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes connected member profiles governance and day-to-day workflow execution.",
        }}
      >
          {members.length === 0 ? (
            <p className="text-xs opacity-70">No Member identities discovered yet.</p>
          ) : (
            <div className="space-y-3">
              {members.map((m) => (
                <div
                  key={m.id}
                  className="rounded-[6px] border border-[var(--brand-ink)]/15 p-3 dark:border-white/15"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-bold">{m.full_name}</span>
                    <StatusBadge status={m.can_publish_member_posts ? "SHARE_ENABLED" : "READ_ONLY"} />
                  </div>
                  <p className="mt-1 text-xs opacity-75">
                    {m.person_urn} {m.email ? `• ${m.email}` : ""}
                  </p>
                  <p className="mt-1 text-[11px] opacity-70">
                    Member Analytics:{" "}
                    {m.can_read_member_analytics
                      ? "r_member_postAnalytics granted"
                      : "Unavailable without restricted r_member_postAnalytics scope"}
                  </p>
                </div>
              ))}
            </div>
          )}
        </PulseCard>
      </div>

      {/* Business & Branch Mapping */}
      <PulseCard title="Business & Branch Account Mapping" eyebrow="Bind LinkedIn entities to SocionAI hierarchy"
        hint={{
          what: "Displays and manages business & branch account mapping controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes business & branch account mapping governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
        <form onSubmit={(e) => void handleCreateMapping(e)} className="grid gap-3 md:grid-cols-5">
          <select
            aria-label="Mapping Business"
            value={activeMapBusinessId}
            onChange={(e) => setMapBusinessId(e.target.value)}
            className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs dark:border-white/20 dark:bg-[#1E293B]"
          >
            {(businessesQuery.data ?? []).map((b) => (
              <option key={b.id} value={b.id}>
                {b.name}
              </option>
            ))}
          </select>

          <select
            aria-label="Mapping Branch"
            value={mapBranchId}
            onChange={(e) => setMapBranchId(e.target.value)}
            className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs dark:border-white/20 dark:bg-[#1E293B]"
          >
            <option value="">All Branches (Brand Root)</option>
            {(branchesQuery.data ?? []).map((loc) => (
              <option key={loc.id} value={loc.id}>
                {loc.name}
              </option>
            ))}
          </select>

          <select
            aria-label="Mapping Target Type"
            value={mapTargetType}
            onChange={(e) => setMapTargetType(e.target.value as "ORGANIZATION" | "MEMBER")}
            className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs dark:border-white/20 dark:bg-[#1E293B]"
          >
            <option value="ORGANIZATION">Organization Page</option>
            <option value="MEMBER">Member Profile</option>
          </select>

          <select
            aria-label="Mapping LinkedIn Entity"
            value={mapTargetType === "ORGANIZATION" ? activeLiOrgId : activeMemberId}
            onChange={(e) =>
              mapTargetType === "ORGANIZATION"
                ? setSelectedOrgDbId(e.target.value)
                : setSelectedMemberDbId(e.target.value)
            }
            className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs dark:border-white/20 dark:bg-[#1E293B]"
          >
            {mapTargetType === "ORGANIZATION"
              ? orgs.map((o) => (
                  <option key={o.id} value={o.id}>
                    {o.localized_name}
                  </option>
                ))
              : members.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.full_name}
                  </option>
                ))}
          </select>

          <button
            type="submit"
            data-testid="linkedin-save-mapping-btn"
            className="rounded-[6px] bg-[var(--brand-ink)] px-4 py-2 text-xs font-bold uppercase tracking-wider text-white hover:bg-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)]"
          >
            Bind Account
          </button>
        </form>

        {mappings.length > 0 && (
          <div className="mt-3 flex flex-wrap gap-2 text-xs">
            {mappings.map((m) => (
              <span
                key={m.id}
                className="rounded-[6px] border border-[var(--brand-ink)]/15 px-2.5 py-1 font-semibold dark:border-white/15"
              >
                {m.target_type} mapped ({m.is_active ? "Active" : "Inactive"})
              </span>
            ))}
          </div>
        )}
      </PulseCard>

      {/* Multi-Format Post Composer (/rest/posts) */}
      <PulseCard
        title="LinkedIn Post Composer & SocionAI Scheduler"
        eyebrow="Publishes via modern /rest/posts (text, article, single/multi-image, video, PDF/PPT document, poll)"
      
        hint={{
          what: "Displays and manages LinkedIn post composer & SocionAI scheduler controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes LinkedIn post composer & SocionAI scheduler governance and day-to-day workflow execution.",
        }}
      >
        <form onSubmit={(e) => void handleCreatePost(e)} className="space-y-4">
          <div className="grid gap-3 md:grid-cols-4">
            <select
              aria-label="Post Business"
              value={activePostBusinessId}
              onChange={(e) => setPostBusinessId(e.target.value)}
              className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs dark:border-white/20 dark:bg-[#1E293B]"
            >
              {(businessesQuery.data ?? []).map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name}
                </option>
              ))}
            </select>

            <select
              aria-label="Post Author Type"
              value={postTargetType}
              onChange={(e) => setPostTargetType(e.target.value as "ORGANIZATION" | "MEMBER")}
              className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs dark:border-white/20 dark:bg-[#1E293B]"
            >
              <option value="ORGANIZATION">Publish as Company Page</option>
              <option value="MEMBER">Publish as Member Profile</option>
            </select>

            <select
              aria-label="Post Target Entity"
              value={postTargetType === "ORGANIZATION" ? activeLiOrgId : activeMemberId}
              onChange={(e) =>
                postTargetType === "ORGANIZATION"
                  ? setSelectedOrgDbId(e.target.value)
                  : setSelectedMemberDbId(e.target.value)
              }
              className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs dark:border-white/20 dark:bg-[#1E293B]"
            >
              {postTargetType === "ORGANIZATION"
                ? orgs.map((o) => (
                    <option key={o.id} value={o.id}>
                      {o.localized_name}
                    </option>
                  ))
                : members.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.full_name}
                    </option>
                  ))}
            </select>

            <select
              aria-label="Content Format"
              data-testid="linkedin-post-format-select"
              value={contentFormat}
              onChange={(e) =>
                setContentFormat(
                  e.target.value as
                    | "TEXT"
                    | "ARTICLE"
                    | "IMAGE"
                    | "MULTI_IMAGE"
                    | "VIDEO"
                    | "DOCUMENT"
                    | "POLL"
                )
              }
              className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs dark:border-white/20 dark:bg-[#1E293B]"
            >
              <option value="TEXT">Text Commentary</option>
              <option value="ARTICLE">Article / Link Card</option>
              <option value="IMAGE">Single Image (&lt;= 5 MB)</option>
              <option value="MULTI_IMAGE">Multi-Image Carousel (2-20)</option>
              <option value="VIDEO">MP4 Video (&lt;= 500 MB)</option>
              <option value="DOCUMENT">PDF / PPT Document (&lt;= 100 MB)</option>
              <option value="POLL">Poll (2-4 Options)</option>
            </select>
          </div>

          <textarea
            aria-label="Post Commentary"
            data-testid="linkedin-post-commentary-input"
            value={commentary}
            onChange={(e) => setCommentary(e.target.value)}
            rows={3}
            maxLength={3000}
            placeholder="Write executive or brand LinkedIn commentary (max 3,000 characters)..."
            className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-sm dark:border-white/20 dark:bg-[#1E293B]"
          />

          {contentFormat === "ARTICLE" && (
            <div className="grid gap-3 md:grid-cols-2">
              <input
                type="url"
                value={articleUrl}
                onChange={(e) => setArticleUrl(e.target.value)}
                placeholder="https://example.com/article"
                className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs dark:border-white/20 dark:bg-[#1E293B]"
              />
              <input
                type="text"
                value={articleTitle}
                onChange={(e) => setArticleTitle(e.target.value)}
                placeholder="Article preview headline"
                className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs dark:border-white/20 dark:bg-[#1E293B]"
              />
            </div>
          )}

          {(contentFormat === "IMAGE" ||
            contentFormat === "MULTI_IMAGE" ||
            contentFormat === "VIDEO" ||
            contentFormat === "DOCUMENT") && (
            <input
              type="url"
              value={mediaUrl}
              onChange={(e) => setMediaUrl(e.target.value)}
              placeholder="HTTPS asset or S3 pre-signed URL"
              className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs dark:border-white/20 dark:bg-[#1E293B]"
            />
          )}

          {contentFormat === "POLL" && (
            <input
              type="text"
              value={pollOptionsCsv}
              onChange={(e) => setPollOptionsCsv(e.target.value)}
              placeholder="Comma-separated poll options (2 to 4)"
              className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs dark:border-white/20 dark:bg-[#1E293B]"
            />
          )}

          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-4 text-xs font-semibold">
              <label className="flex items-center gap-1.5">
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
                  className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2.5 py-1 text-xs dark:border-white/20 dark:bg-[#1E293B]"
                />
              )}
            </div>
            <button
              type="submit"
              data-testid="linkedin-publish-post-btn"
              className="rounded-[6px] bg-[var(--brand-primary)] px-5 py-2 text-xs font-bold uppercase tracking-wider text-white hover:opacity-90"
            >
              {publishNow ? "Publish to LinkedIn" : "Schedule via SocionAI Celery"}
            </button>
          </div>
        </form>

        {posts.length > 0 && (
          <div className="mt-5 space-y-2 border-t border-[var(--brand-ink)]/10 pt-4 dark:border-white/10">
            {posts.slice(0, 6).map((p) => (
              <div
                key={p.id}
                data-testid={`linkedin-post-row-${p.id}`}
                className="flex flex-wrap items-center justify-between gap-2 rounded-[6px] border border-[var(--brand-ink)]/10 p-3 text-xs dark:border-white/10"
              >
                <div>
                  <span className="font-bold">[{p.content_format}]</span> {p.commentary || p.article_title}
                  <p className="mt-0.5 text-[11px] opacity-70">
                    Author: {p.author_urn} {p.external_post_urn ? `• ${p.external_post_urn}` : ""}
                  </p>
                </div>
                <StatusBadge status={p.workflow_status} />
              </div>
            ))}
          </div>
        )}
      </PulseCard>

      {/* Organization Comments (Manual Moderation Only) & Analytics */}
      <div className="grid gap-6 md:grid-cols-2">
        <PulseCard
          title="Comments & Manual Moderation"
          eyebrow="Operator-confirmed replies only (no automatic AI replies)"
        
        hint={{
          what: "Displays and manages comments & manual moderation controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes comments & manual moderation governance and day-to-day workflow execution.",
        }}
      >
          {comments.length === 0 ? (
            <p className="text-xs opacity-70">No synced LinkedIn comments yet.</p>
          ) : (
            <div className="space-y-3">
              {comments.slice(0, 8).map((c) => (
                <div
                  key={c.id}
                  className="rounded-[6px] border border-[var(--brand-ink)]/15 p-3 text-xs dark:border-white/15"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold">{c.author_name}</span>
                    <StatusBadge status={c.moderation_status} />
                  </div>
                  <p className="mt-1">{c.message_text}</p>
                  {c.replied_text && (
                    <p className="mt-1.5 rounded bg-[#F0FDFA]/60 p-2 text-[11px] dark:bg-[#1E293B]">
                      Reply: {c.replied_text}
                    </p>
                  )}
                  <div className="mt-2 flex gap-2">
                    <input
                      type="text"
                      value={replyDrafts[c.id] ?? ""}
                      onChange={(e) =>
                        setReplyDrafts((prev) => ({ ...prev, [c.id]: e.target.value }))
                      }
                      placeholder="Write operator reply..."
                      className="flex-1 rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2.5 py-1 text-xs dark:border-white/20 dark:bg-[#1E293B]"
                    />
                    <button
                      type="button"
                      onClick={() => void handleReplyComment(c.id)}
                      className="rounded-[6px] bg-[var(--brand-ink)] px-3 py-1 font-bold text-white hover:bg-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)]"
                    >
                      Reply
                    </button>
                    <button
                      type="button"
                      onClick={() => void handleDeleteComment(c.id)}
                      className="rounded-[6px] border border-red-500/40 px-2.5 py-1 font-bold text-red-600 dark:text-red-400"
                    >
                      Delete
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </PulseCard>

        <PulseCard
          title="Organization Share, Follower & Page Analytics"
          eyebrow="Organic 12-month rolling window metrics"
        
        hint={{
          what: "Displays and manages organization share, follower & page analytics controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes organization share, follower & page analytics governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
          {snapshots.length === 0 ? (
            <p className="text-xs opacity-70">Run Sync All to load organization analytics snapshots.</p>
          ) : (
            <div className="space-y-3">
              {snapshots.slice(0, 6).map((snap) => (
                <div
                  key={snap.id}
                  className="rounded-[6px] border border-[var(--brand-ink)]/15 p-3 text-xs dark:border-white/15"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold">{snap.metric_scope}</span>
                    <StatusBadge status={snap.period_type} />
                  </div>
                  <div className="mt-2 grid grid-cols-3 gap-2 text-[11px]">
                    <div>Impressions: {snap.impressions.toLocaleString()}</div>
                    <div>Clicks: {snap.clicks.toLocaleString()}</div>
                    <div>Page Views: {snap.page_views.toLocaleString()}</div>
                    <div>Followers: {snap.followers_total.toLocaleString()}</div>
                    <div>Engagement: {(snap.engagement_rate * 100).toFixed(1)}%</div>
                    <div>Reactions/Likes: {snap.likes.toLocaleString()}</div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </PulseCard>
      </div>
    </div>
  );
}
