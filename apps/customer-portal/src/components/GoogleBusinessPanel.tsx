"use client";

import type {
  Business,
  BusinessLocation,
  GBPLocation,
  GBPLocationDiff,
  GBPPost,
  GBPReview,
  GBPStatusSummary,
  GBPSyncLog,
} from "@socion/ts-types";
import { ApiClientError, DataTable, PulseCard, StatusBadge, apiRequest, ProviderBrandIcon } from "@socion/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
import { useCustomerSessionStore } from "@/store/session";

export function GoogleBusinessPanel(): React.ReactElement {
  const { user, accessToken, activeOrgId } = useCustomerSessionStore();
  const queryClient = useQueryClient();

  const [selectedGbpLocId, setSelectedGbpLocId] = useState<string>("");
  const [mapBusinessId, setMapBusinessId] = useState<string>("");
  const [mapBranchId, setMapBranchId] = useState<string>("");
  const [unrepliedOnly, setUnrepliedOnly] = useState(false);

  const [replyDrafts, setReplyDrafts] = useState<Record<string, string>>({});
  const [postTopic, setPostTopic] = useState("STANDARD");
  const [postSummary, setPostSummary] = useState("");
  const [postCtaUrl, setPostCtaUrl] = useState("https://example.com/offer");
  const [postScheduledFor, setPostScheduledFor] = useState("");
  const [publishNowFlag, setPublishNowFlag] = useState(true);

  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const statusQuery = useQuery({
    queryKey: ["gbp-status", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<GBPStatusSummary>("/api/v1/integrations/google-business-profile/status", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const locationsQuery = useQuery({
    queryKey: ["gbp-locations", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<GBPLocation[]>("/api/v1/integrations/google-business-profile/locations", {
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

  const activeGbpLoc =
    locationsQuery.data?.find((l) => l.id === selectedGbpLocId) ?? locationsQuery.data?.[0] ?? null;

  const diffQuery = useQuery({
    queryKey: ["gbp-location-diff", activeGbpLoc?.id, activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId && activeGbpLoc?.active_mapping),
    queryFn: async () => {
      const data = (
        await apiRequest<GBPLocationDiff>(
          `/api/v1/integrations/google-business-profile/locations/${activeGbpLoc?.id}/diff`,
          { accessToken, organizationId: activeOrgId }
        )
      ).data;
      return {
        ...data,
        diffs: data.diffs.map((item) => ({
          ...item,
          socionai_value:
            item.socionai_value ??
            (item as unknown as { socionai_value?: unknown }).socionai_value,
        })),
      };
    },
  });

  const reviewsQuery = useQuery({
    queryKey: ["gbp-reviews", activeGbpLoc?.id, unrepliedOnly, activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId && activeGbpLoc?.id),
    queryFn: async () =>
      (
        await apiRequest<GBPReview[]>(
          `/api/v1/integrations/google-business-profile/reviews?gbp_location_id=${activeGbpLoc?.id}&unreplied_only=${unrepliedOnly}`,
          { accessToken, organizationId: activeOrgId }
        )
      ).data,
  });

  const postsQuery = useQuery({
    queryKey: ["gbp-posts", activeGbpLoc?.id, activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId && activeGbpLoc?.id),
    queryFn: async () =>
      (
        await apiRequest<GBPPost[]>(
          `/api/v1/integrations/google-business-profile/posts?gbp_location_id=${activeGbpLoc?.id}`,
          { accessToken, organizationId: activeOrgId }
        )
      ).data,
  });

  const syncLogsQuery = useQuery({
    queryKey: ["gbp-sync-logs", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<GBPSyncLog[]>("/api/v1/integrations/google-business-profile/sync-logs", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const refreshAll = (): void => {
    void queryClient.invalidateQueries({ queryKey: ["gbp-status"] });
    void queryClient.invalidateQueries({ queryKey: ["gbp-locations"] });
    void queryClient.invalidateQueries({ queryKey: ["gbp-location-diff"] });
    void queryClient.invalidateQueries({ queryKey: ["gbp-reviews"] });
    void queryClient.invalidateQueries({ queryKey: ["gbp-posts"] });
    void queryClient.invalidateQueries({ queryKey: ["gbp-sync-logs"] });
  };

  const handleSandboxConnect = async (): Promise<void> => {
    if (!activeOrgId) return;
    setFeedback(null);
    setErrorMsg(null);
    try {
      const authRes = await apiRequest<{
        state: string;
        redirect_uri: string;
      }>("/api/v1/integrations/providers/google_business_profile/authorize", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          redirect_uri:
            typeof window !== "undefined"
              ? `${window.location.origin}/integrations/callback`
              : "http://localhost:3000/integrations/callback",
          display_label: "SocionAI Google Business Profile",
        },
      });
      const cbRes = await apiRequest<{
        connection: { id: string } | null;
        message: string;
      }>(
        `/api/v1/integrations/oauth/callback/google_business_profile?state=${encodeURIComponent(
          authRes.data.state
        )}&code=sandbox_gbp_code`,
        {
          method: "GET",
          accessToken,
          organizationId: activeOrgId,
        }
      );
      if (cbRes.data.connection?.id) {
        await apiRequest("/api/v1/integrations/google-business-profile/accounts/discover", {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          body: { connection_id: cbRes.data.connection.id },
        });
      }
      setFeedback("Connected Google Business Profile and discovered locations.");
      refreshAll();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to connect GBP.");
    }
  };

  const handleMapLocation = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    if (!activeOrgId || !activeGbpLoc || !mapBusinessId) return;
    setFeedback(null);
    setErrorMsg(null);
    try {
      await apiRequest(
        `/api/v1/integrations/google-business-profile/locations/${activeGbpLoc.id}/map`,
        {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          body: {
            business_id: mapBusinessId,
            location_id: mapBranchId || null,
            sync_direction: "BIDIRECTIONAL",
          },
        }
      );
      setFeedback(`Mapped '${activeGbpLoc.title}' to selected SocionAI business.`);
      refreshAll();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to map GBP location.");
    }
  };

  const handleSyncInfo = async (mode: "import_to_socionai" | "push_to_google", validateOnly = false): Promise<void> => {
    if (!activeOrgId || !activeGbpLoc) return;
    setFeedback(null);
    setErrorMsg(null);
    try {
      const res = await apiRequest<{ message: string }>(
        `/api/v1/integrations/google-business-profile/locations/${activeGbpLoc.id}/sync-info`,
        {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          body: { mode, validate_only: validateOnly },
        }
      );
      setFeedback(res.data.message);
      refreshAll();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to synchronize profile info.");
    }
  };

  const handleSyncReviews = async (): Promise<void> => {
    if (!activeOrgId || !activeGbpLoc) return;
    setFeedback(null);
    setErrorMsg(null);
    try {
      const res = await apiRequest<GBPReview[]>(
        "/api/v1/integrations/google-business-profile/reviews/sync",
        {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          body: { gbp_location_id: activeGbpLoc.id },
        }
      );
      setFeedback(`Synchronized ${res.data.length} reviews from Google Business Profile.`);
      refreshAll();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to sync reviews.");
    }
  };

  const handleSaveReply = async (reviewId: string): Promise<void> => {
    if (!activeOrgId) return;
    const comment = (replyDrafts[reviewId] || "").trim();
    if (!comment) return;
    setFeedback(null);
    setErrorMsg(null);
    try {
      await apiRequest(`/api/v1/integrations/google-business-profile/reviews/${reviewId}/reply`, {
        method: "PUT",
        accessToken,
        organizationId: activeOrgId,
        body: { comment },
      });
      setFeedback("Published reply to Google customer review.");
      refreshAll();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to publish review reply.");
    }
  };

  const handleDeleteReply = async (reviewId: string): Promise<void> => {
    if (!activeOrgId) return;
    setFeedback(null);
    setErrorMsg(null);
    try {
      await apiRequest(`/api/v1/integrations/google-business-profile/reviews/${reviewId}/reply`, {
        method: "DELETE",
        accessToken,
        organizationId: activeOrgId,
      });
      setFeedback("Deleted owner reply from review.");
      refreshAll();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to delete review reply.");
    }
  };

  const handleCreatePost = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    if (!activeOrgId || !activeGbpLoc || !postSummary.trim()) return;
    setFeedback(null);
    setErrorMsg(null);
    try {
      await apiRequest("/api/v1/integrations/google-business-profile/posts", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          gbp_location_id: activeGbpLoc.id,
          topic_type: postTopic,
          summary: postSummary.trim(),
          call_to_action: postCtaUrl
            ? { actionType: "LEARN_MORE", url: postCtaUrl.trim() }
            : null,
          scheduled_for: postScheduledFor ? new Date(postScheduledFor).toISOString() : null,
          publish_immediately: publishNowFlag,
        },
      });
      setPostSummary("");
      setFeedback(publishNowFlag ? "Published Google Local Post." : "Saved/scheduled Local Post.");
      refreshAll();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to create local post.");
    }
  };

  const statusData = statusQuery.data;

  return (
    <div className="space-y-6">
      {(feedback || errorMsg) && (
        <div
          className={`rounded-lg border p-3 text-sm ${
            errorMsg
              ? "border-red-300 bg-red-50 text-red-900 dark:border-red-900 dark:bg-red-950/30 dark:text-red-200"
              : "border-emerald-300 bg-emerald-50 text-emerald-900 dark:border-emerald-900 dark:bg-emerald-950/30 dark:text-emerald-200"
          }`}
        >
          {errorMsg || feedback}
        </div>
      )}

      {/* 1. Connection Health & Capabilities Summary */}
      <div data-testid="gbp-command-center">
        <PulseCard
        title="Google Business Profile"
        icon={<ProviderBrandIcon providerKey="google_business" size="md" />}
        hint={{
          what: "Manage verified Google Business Profile locations, local posts, and customer reviews.",
          when: "Syncs via Cloud Pub/Sub notifications and manual location refresh.",
          why: "Drives local search visibility and protects review SLA.",
        }}>
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-lg font-semibold text-neutral-900 dark:text-white">
                  Google Business Profile Command Center
                </h2>
                <StatusBadge
                  status={statusData?.sandbox_mode_active ? "SANDBOX" : "ACTIVE"}
                />
              </div>
              <p className="mt-1 text-sm text-neutral-600 dark:text-neutral-300">
                Connect Google Business accounts, map verified locations to SocionAI branches, sync profile data,
                reply to customer reviews, and schedule local posts.
              </p>
            </div>
            <button
              type="button"
              data-testid="gbp-connect-btn"
              onClick={() => void handleSandboxConnect()}
              className="rounded-lg bg-[var(--brand-primary)] px-4 py-2 text-sm font-medium text-white shadow-sm hover:bg-[#c51e00]"
            >
              Connect Google Business & Discover
            </button>
          </div>

        {statusData && (
          <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-5">
            <div className="rounded-lg border border-neutral-200 p-3 dark:border-neutral-800">
              <p className="text-xs text-neutral-500">Locations</p>
              <p className="mt-1 text-xl font-semibold text-neutral-900 dark:text-white">
                {statusData.discovered_locations_count}
              </p>
            </div>
            <div className="rounded-lg border border-neutral-200 p-3 dark:border-neutral-800">
              <p className="text-xs text-neutral-500">Verified</p>
              <p className="mt-1 text-xl font-semibold text-neutral-900 dark:text-white">
                {statusData.verified_locations_count}
              </p>
            </div>
            <div className="rounded-lg border border-neutral-200 p-3 dark:border-neutral-800">
              <p className="text-xs text-neutral-500">Mapped</p>
              <p className="mt-1 text-xl font-semibold text-neutral-900 dark:text-white">
                {statusData.mapped_locations_count}
              </p>
            </div>
            <div className="rounded-lg border border-neutral-200 p-3 dark:border-neutral-800">
              <p className="text-xs text-neutral-500">Unreplied Reviews</p>
              <p className="mt-1 text-xl font-semibold text-[var(--brand-primary)]">
                {statusData.unreplied_reviews_count}
              </p>
            </div>
            <div className="rounded-lg border border-neutral-200 p-3 dark:border-neutral-800">
              <p className="text-xs text-neutral-500">Scheduled Posts</p>
              <p className="mt-1 text-xl font-semibold text-neutral-900 dark:text-white">
                {statusData.scheduled_posts_count}
              </p>
            </div>
          </div>
        )}

        <div className="mt-4 rounded-lg border border-amber-200 bg-[#F0FDFA]/70 p-3 text-xs text-[var(--brand-ink)]">
          <p className="font-semibold">Google API Policy & Verified Limitations:</p>
          <ul className="mt-1 list-disc space-y-0.5 pl-4">
            <li>Customer reviews cannot be deleted via API; you can create, update, or remove your owner replies.</li>
            <li>Google My Business Q&A API was discontinued Nov 3, 2025; SocionAI blocks Q&A calls cleanly.</li>
            <li>Unverified locations are read-only until verified inside Google Business Profile.</li>
          </ul>
        </div>
        </PulseCard>
      </div>

      {/* 2. Locations & Business Mapping */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <PulseCard>
          <h3 className="text-base font-semibold text-neutral-900 dark:text-white">
            Discovered GBP Locations
          </h3>
          <div className="mt-3 space-y-2">
            {(locationsQuery.data || []).length === 0 ? (
              <p className="text-sm text-neutral-500">
                No GBP locations discovered yet. Connect a Google Business account above.
              </p>
            ) : (
              (locationsQuery.data || []).map((loc) => (
                <button
                  key={loc.id}
                  type="button"
                  onClick={() => setSelectedGbpLocId(loc.id)}
                  className={`w-full cursor-pointer rounded-lg border p-3 text-left transition ${
                    activeGbpLoc?.id === loc.id
                      ? "border-[var(--brand-primary)] bg-red-50/40 dark:bg-red-950/20"
                      : "border-neutral-200 dark:border-neutral-800"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-medium text-neutral-900 dark:text-white">{loc.title}</span>
                    <StatusBadge status={loc.verification_status} />
                  </div>
                  <p className="mt-1 text-xs text-neutral-500">
                    {loc.google_location_name} {loc.primary_phone ? `· ${loc.primary_phone}` : ""}
                  </p>
                  {loc.active_mapping && (
                    <p className="mt-1 text-xs font-medium text-emerald-700 dark:text-emerald-400">
                      Mapped to Business {loc.active_mapping.business_id.slice(0, 8)}...
                    </p>
                  )}
                </button>
              ))
            )}
          </div>
        </PulseCard>

        <PulseCard>
          <h3 className="text-base font-semibold text-neutral-900 dark:text-white">
            Map Selected Location to SocionAI Business / Branch
          </h3>
          <form onSubmit={(e) => void handleMapLocation(e)} className="mt-3 space-y-3">
            <div>
              <label className="block text-xs font-medium text-neutral-700 dark:text-neutral-300">
                Target Business
              </label>
              <select
                value={mapBusinessId}
                onChange={(e) => {
                  setMapBusinessId(e.target.value);
                  setMapBranchId("");
                }}
                className="mt-1 w-full rounded-md border border-neutral-300 bg-white px-3 py-2 text-sm dark:border-neutral-700 dark:bg-neutral-900"
              >
                <option value="">Select SocionAI Business...</option>
                {(businessesQuery.data || []).map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-neutral-700 dark:text-neutral-300">
                Branch Location (Optional)
              </label>
              <select
                value={mapBranchId}
                onChange={(e) => setMapBranchId(e.target.value)}
                disabled={!mapBusinessId}
                className="mt-1 w-full rounded-md border border-neutral-300 bg-white px-3 py-2 text-sm dark:border-neutral-700 dark:bg-neutral-900"
              >
                <option value="">Business-level mapping (all/primary)</option>
                {(branchesQuery.data || []).map((br) => (
                  <option key={br.id} value={br.id}>
                    {br.name} ({br.city})
                  </option>
                ))}
              </select>
            </div>
            <button
              type="submit"
              disabled={!activeGbpLoc || !mapBusinessId}
              className="rounded-lg bg-[var(--brand-ink)] px-4 py-2 text-sm font-medium text-white disabled:opacity-50 dark:bg-white dark:text-[var(--brand-ink)]"
            >
              Link GBP Location
            </button>
          </form>
        </PulseCard>
      </div>

      {/* 3. Field Diff & Bidirectional Sync */}
      {activeGbpLoc?.active_mapping && diffQuery.data && (
        <PulseCard>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="text-base font-semibold text-neutral-900 dark:text-white">
                Business Profile Diff & Sync ({diffQuery.data.conflict_count} conflicts)
              </h3>
              <p className="text-xs text-neutral-500">
                Inspect differences before importing from Google or pushing SocionAI edits with updateMask.
              </p>
            </div>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => void handleSyncInfo("import_to_socionai")}
                className="rounded-md border border-neutral-300 px-3 py-1.5 text-xs font-medium hover:bg-neutral-100 dark:border-neutral-700 dark:hover:bg-neutral-800"
              >
                Import from Google
              </button>
              <button
                type="button"
                disabled={!activeGbpLoc.is_verified}
                onClick={() => void handleSyncInfo("push_to_google", false)}
                className="rounded-md bg-[var(--brand-primary)] px-3 py-1.5 text-xs font-medium text-white disabled:opacity-50"
              >
                Push SocionAI Info to Google
              </button>
            </div>
          </div>

          <div className="mt-4">
            <DataTable
              testId="gbp-sync-diffs-table"
              exportFilename="gbp-sync-diffs"
              rows={diffQuery.data.diffs}
              rowKey={(item) => item.field_key}
              columns={[
                {
                  key: "label",
                  header: "Field",
                  exportValue: (item) => item.label,
                  render: (item) => <span className="font-medium">{item.label}</span>,
                },
                {
                  key: "socionai_value",
                  header: "SocionAI Value",
                  exportValue: (item) =>
                    typeof item.socionai_value === "string"
                      ? item.socionai_value || "—"
                      : JSON.stringify(item.socionai_value),
                  render: (item) => (
                    <span className="text-neutral-600 dark:text-neutral-300">
                      {typeof item.socionai_value === "string"
                        ? item.socionai_value || "—"
                        : JSON.stringify(item.socionai_value)}
                    </span>
                  ),
                },
                {
                  key: "gbp_value",
                  header: "Google Value",
                  exportValue: (item) =>
                    typeof item.gbp_value === "string"
                      ? item.gbp_value || "—"
                      : JSON.stringify(item.gbp_value),
                  render: (item) => (
                    <span className="text-neutral-600 dark:text-neutral-300">
                      {typeof item.gbp_value === "string"
                        ? item.gbp_value || "—"
                        : JSON.stringify(item.gbp_value)}
                    </span>
                  ),
                },
                {
                  key: "status",
                  header: "Status",
                  exportValue: (item) => (item.has_conflict ? "CONFLICT" : "IN_SYNC"),
                  render: (item) => (
                    <StatusBadge status={item.has_conflict ? "CONFLICT" : "IN_SYNC"} />
                  ),
                },
              ]}
            />
          </div>
        </PulseCard>
      )}

      {/* 4. Reviews & Local Posts */}
      {activeGbpLoc && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <PulseCard>
            <div className="flex items-center justify-between gap-2">
              <h3 className="text-base font-semibold text-neutral-900 dark:text-white">
                Customer Reviews
              </h3>
              <div className="flex items-center gap-2">
                <label className="flex items-center gap-1 text-xs text-neutral-600 dark:text-neutral-300">
                  <input
                    type="checkbox"
                    checked={unrepliedOnly}
                    onChange={(e) => setUnrepliedOnly(e.target.checked)}
                  />
                  Unreplied only
                </label>
                <button
                  type="button"
                  onClick={() => void handleSyncReviews()}
                  className="rounded-md border border-neutral-300 px-3 py-1 text-xs font-medium dark:border-neutral-700"
                >
                  Sync Reviews
                </button>
              </div>
            </div>
            <div className="mt-4 space-y-3">
              {(reviewsQuery.data || []).length === 0 ? (
                <p className="text-sm text-neutral-500">
                  No synchronized reviews yet. Click &ldquo;Sync Reviews&rdquo; above.
                </p>
              ) : (
                (reviewsQuery.data || []).map((rev) => (
                  <div
                    key={rev.id}
                    className="rounded-lg border border-neutral-200 p-3 dark:border-neutral-800"
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-sm font-medium text-neutral-900 dark:text-white">
                        {rev.reviewer_display_name || "Google User"} ({rev.numeric_rating}★)
                      </span>
                      <StatusBadge status={rev.reply_status} />
                    </div>
                    <p className="mt-1 text-xs text-neutral-700 dark:text-neutral-300">
                      {rev.comment || "No review text."}
                    </p>
                    {rev.reply_comment && (
                      <div className="mt-2 rounded bg-neutral-100 p-2 text-xs dark:bg-neutral-900">
                        <span className="font-semibold">Owner Reply:</span> {rev.reply_comment}
                      </div>
                    )}
                    <div className="mt-2 flex gap-2">
                      <input
                        type="text"
                        placeholder="Write manual owner reply..."
                        value={replyDrafts[rev.id] ?? rev.reply_comment ?? ""}
                        onChange={(e) =>
                          setReplyDrafts((prev) => ({ ...prev, [rev.id]: e.target.value }))
                        }
                        className="flex-1 rounded border border-neutral-300 px-2 py-1 text-xs dark:border-neutral-700 dark:bg-neutral-900"
                      />
                      <button
                        type="button"
                        disabled={!activeGbpLoc.can_reply_reviews}
                        onClick={() => void handleSaveReply(rev.id)}
                        className="rounded bg-[var(--brand-ink)] px-2.5 py-1 text-xs font-medium text-white disabled:opacity-50 dark:bg-white dark:text-[var(--brand-ink)]"
                      >
                        {rev.has_reply ? "Update" : "Reply"}
                      </button>
                      {rev.has_reply && (
                        <button
                          type="button"
                          onClick={() => void handleDeleteReply(rev.id)}
                          className="rounded border border-red-300 px-2.5 py-1 text-xs text-red-700"
                        >
                          Remove
                        </button>
                      )}
                    </div>
                  </div>
                ))
              )}
            </div>
          </PulseCard>

          <PulseCard>
            <h3 className="text-base font-semibold text-neutral-900 dark:text-white">
              Local Posts & Scheduler
            </h3>
            <form onSubmit={(e) => void handleCreatePost(e)} className="mt-3 space-y-2.5">
              <div className="flex gap-2">
                <select
                  value={postTopic}
                  onChange={(e) => setPostTopic(e.target.value)}
                  className="rounded border border-neutral-300 px-2 py-1.5 text-xs dark:border-neutral-700 dark:bg-neutral-900"
                >
                  <option value="STANDARD">STANDARD</option>
                  <option value="EVENT">EVENT</option>
                  <option value="OFFER">OFFER</option>
                  <option value="ALERT">ALERT</option>
                </select>
                <input
                  type="url"
                  value={postCtaUrl}
                  onChange={(e) => setPostCtaUrl(e.target.value)}
                  placeholder="Optional CTA HTTPS URL"
                  className="flex-1 rounded border border-neutral-300 px-2.5 py-1.5 text-xs dark:border-neutral-700 dark:bg-neutral-900"
                />
              </div>
              <textarea
                rows={3}
                value={postSummary}
                onChange={(e) => setPostSummary(e.target.value)}
                placeholder="Write Google Business Profile local post update (max 1500 chars)..."
                className="w-full rounded border border-neutral-300 p-2 text-xs dark:border-neutral-700 dark:bg-neutral-900"
              />
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                <label className="flex items-center gap-1.5">
                  <input
                    type="checkbox"
                    checked={publishNowFlag}
                    onChange={(e) => setPublishNowFlag(e.target.checked)}
                  />
                  Publish immediately
                </label>
                {!publishNowFlag && (
                  <input
                    type="datetime-local"
                    value={postScheduledFor}
                    onChange={(e) => setPostScheduledFor(e.target.value)}
                    className="rounded border border-neutral-300 px-2 py-1 text-xs dark:border-neutral-700 dark:bg-neutral-900"
                  />
                )}
                <button
                  type="submit"
                  className="rounded bg-[var(--brand-primary)] px-3 py-1.5 text-xs font-medium text-white"
                >
                  {publishNowFlag ? "Publish to GBP" : "Schedule / Save Draft"}
                </button>
              </div>
            </form>

            <div className="mt-4 space-y-2">
              {(postsQuery.data || []).map((post) => (
                <div
                  key={post.id}
                  className="rounded-lg border border-neutral-200 p-2.5 text-xs dark:border-neutral-800"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-semibold">{post.topic_type}</span>
                    <StatusBadge status={post.status} />
                  </div>
                  <p className="mt-1 text-neutral-700 dark:text-neutral-300">{post.summary}</p>
                </div>
              ))}
            </div>
          </PulseCard>
        </div>
      )}

      {/* 5. Sync History Logs */}
      <PulseCard>
        <h3 className="text-base font-semibold text-neutral-900 dark:text-white">
          Recent GBP Synchronization Logs
        </h3>
        <div className="mt-3 space-y-1.5 text-xs">
          {(syncLogsQuery.data || []).length === 0 ? (
            <p className="text-neutral-500">No synchronization events logged yet.</p>
          ) : (
            (syncLogsQuery.data || []).slice(0, 8).map((log) => (
              <div
                key={log.id}
                className="flex items-center justify-between rounded border border-neutral-200 px-3 py-2 dark:border-neutral-800"
              >
                <span>
                  <strong>{log.sync_type}</strong> · Discovered: {log.items_discovered} · Updated:{" "}
                  {log.items_updated}
                </span>
                <StatusBadge status={log.status} />
              </div>
            ))
          )}
        </div>
      </PulseCard>
    </div>
  );
}
