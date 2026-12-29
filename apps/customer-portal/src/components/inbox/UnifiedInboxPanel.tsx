"use client";

import type {
  Business,
  InboxAiDraftDTO,
  InboxAuditLogDTO,
  InboxCapabilityMatrixItemDTO,
  InboxContactSummaryDTO,
  InboxConversationDetailDTO,
  InboxConversationListResponseDTO,
  InboxLabelDTO,
  InboxReputationAnalyticsDTO,
  InboxSavedReplyDTO,
  InboxSavedViewDTO,
  InboxSlaPolicyDTO,
  InboxSyncSummaryDTO,
  OrganizationMember,
  Team,
} from "@socion/ts-types";
import { ApiClientError, Button, PulseCard, apiRequest, createIdempotencyKey } from "@socion/ui";
import { RefreshCw, ShieldCheck } from "lucide-react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useMemo, useState } from "react";
import { useCustomerSessionStore } from "@/store/session";
import { InboxContextInspector } from "./InboxContextInspector";
import { InboxQueueRail, type QueuePreset } from "./InboxQueueRail";
import { InboxThreadWorkspace } from "./InboxThreadWorkspace";
import { ReviewsReputationView } from "./ReviewsReputationView";

type InboxSubView = "inbox" | "reputation" | "capabilities" | "sla" | "audit";

export function UnifiedInboxPanel(): React.ReactElement {
  const { user, accessToken, activeOrgId } = useCustomerSessionStore();
  const queryClient = useQueryClient();
  const authOpts = { accessToken, organizationId: activeOrgId };

  const [subView, setSubView] = useState<InboxSubView>("inbox");
  const [preset, setPreset] = useState<QueuePreset>("all");
  const [platformFilter, setPlatformFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [businessFilter, setBusinessFilter] = useState("");
  const [labelFilter, setLabelFilter] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedConversationId, setSelectedConversationId] = useState<string | null>(null);

  const [bannerMsg, setBannerMsg] = useState<string | null>(null);
  const [bannerError, setBannerError] = useState<string | null>(null);
  const [busyFlag, setBusyFlag] = useState<Record<string, boolean>>({});

  // SLA Policy form
  const [slaName, setSlaName] = useState("Standard Business-Hours SLA");
  const [slaFirstMins, setSlaFirstMins] = useState(60);
  const [slaResMins, setSlaResMins] = useState(480);
  const [slaBusinessHours, setSlaBusinessHours] = useState(true);

  const setBusy = (key: string, val: boolean) =>
    setBusyFlag((prev) => ({ ...prev, [key]: val }));

  const invalidateInbox = async () => {
    await queryClient.invalidateQueries({ queryKey: ["inbox-conversations"] });
    await queryClient.invalidateQueries({ queryKey: ["inbox-detail"] });
    await queryClient.invalidateQueries({ queryKey: ["inbox-reputation"] });
    await queryClient.invalidateQueries({ queryKey: ["inbox-contacts"] });
    await queryClient.invalidateQueries({ queryKey: ["inbox-audit"] });
  };

  const capabilitiesQuery = useQuery({
    queryKey: ["inbox-capabilities", activeOrgId],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (await apiRequest<InboxCapabilityMatrixItemDTO[]>("/api/v1/inbox/capabilities", authOpts))
        .data,
  });

  const businessesQuery = useQuery({
    queryKey: ["inbox-businesses", activeOrgId],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (await apiRequest<Business[]>("/api/v1/businesses", authOpts)).data || [],
  });

  const membersQuery = useQuery({
    queryKey: ["inbox-org-members", activeOrgId],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<OrganizationMember[]>(
          `/api/v1/organizations/${activeOrgId}/members`,
          authOpts
        )
      ).data || [],
  });

  const teamsQuery = useQuery({
    queryKey: ["inbox-org-teams", activeOrgId],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (await apiRequest<Team[]>(`/api/v1/organizations/${activeOrgId}/teams`, authOpts)).data ||
      [],
  });

  const labelsQuery = useQuery({
    queryKey: ["inbox-labels", activeOrgId],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (await apiRequest<InboxLabelDTO[]>("/api/v1/inbox/labels", authOpts)).data || [],
  });

  const savedViewsQuery = useQuery({
    queryKey: ["inbox-saved-views", activeOrgId],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (await apiRequest<InboxSavedViewDTO[]>("/api/v1/inbox/saved-views", authOpts)).data || [],
  });

  const savedRepliesQuery = useQuery({
    queryKey: ["inbox-saved-replies", activeOrgId],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (await apiRequest<InboxSavedReplyDTO[]>("/api/v1/inbox/saved-replies", authOpts)).data || [],
  });

  const contactsQuery = useQuery({
    queryKey: ["inbox-contacts", activeOrgId],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (await apiRequest<InboxContactSummaryDTO[]>("/api/v1/inbox/contacts", authOpts)).data || [],
  });

  const convListQuery = useQuery({
    queryKey: [
      "inbox-conversations",
      activeOrgId,
      preset,
      platformFilter,
      statusFilter,
      businessFilter,
      labelFilter,
      searchQuery,
    ],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () => {
      const qs = new URLSearchParams();
      if (platformFilter) qs.set("platform", platformFilter);
      if (statusFilter) qs.set("status", statusFilter);
      if (businessFilter) qs.set("business_id", businessFilter);
      if (labelFilter) qs.set("label_id", labelFilter);
      if (searchQuery.trim()) qs.set("q", searchQuery.trim());
      if (preset === "unassigned") qs.set("unassigned_only", "true");
      if (preset === "mine") qs.set("mine_only", "true");
      if (preset === "team") qs.set("team_queue", "true");
      if (preset === "reviews") qs.set("platform", "google_business_profile");
      if (preset === "mentions") qs.set("platform", "x");
      if (preset === "sla_risk") qs.set("sla_status", "BREACHED");
      if (preset === "leads") qs.set("potential_leads_only", "true");
      if (preset === "pinned") qs.set("pinned_only", "true");

      return (
        await apiRequest<InboxConversationListResponseDTO>(
          `/api/v1/inbox/conversations?${qs.toString()}`,
          authOpts
        )
      ).data;
    },
  });

  const detailQuery = useQuery({
    queryKey: ["inbox-detail", activeOrgId, selectedConversationId],
    enabled: Boolean(user && activeOrgId && selectedConversationId),
    queryFn: async () =>
      (
        await apiRequest<InboxConversationDetailDTO>(
          `/api/v1/inbox/conversations/${selectedConversationId}?mark_read=true`,
          authOpts
        )
      ).data,
  });

  const reputationQuery = useQuery({
    queryKey: ["inbox-reputation", activeOrgId, businessFilter],
    enabled: Boolean(user && activeOrgId && subView === "reputation"),
    queryFn: async () => {
      const qs = businessFilter ? `?business_id=${encodeURIComponent(businessFilter)}` : "";
      return (
        await apiRequest<InboxReputationAnalyticsDTO>(
          `/api/v1/inbox/reputation/analytics${qs}`,
          authOpts
        )
      ).data;
    },
  });

  const slaQuery = useQuery({
    queryKey: ["inbox-sla-policies", activeOrgId],
    enabled: Boolean(user && activeOrgId && subView === "sla"),
    queryFn: async () =>
      (await apiRequest<InboxSlaPolicyDTO[]>("/api/v1/inbox/sla-policies", authOpts)).data || [],
  });

  const auditQuery = useQuery({
    queryKey: ["inbox-audit", activeOrgId],
    enabled: Boolean(user && activeOrgId && subView === "audit"),
    queryFn: async () =>
      (await apiRequest<InboxAuditLogDTO[]>("/api/v1/inbox/audit-logs", authOpts)).data || [],
  });

  const activeCapability = useMemo(() => {
    const plat = detailQuery.data?.platform;
    if (!plat || !capabilitiesQuery.data) return null;
    return capabilitiesQuery.data.find((c) => c.platform === plat) || null;
  }, [detailQuery.data?.platform, capabilitiesQuery.data]);

  const handleSyncChannels = async () => {
    setBusy("sync", true);
    setBannerError(null);
    setBannerMsg(null);
    try {
      const res = await apiRequest<InboxSyncSummaryDTO>("/api/v1/inbox/sync", {
        ...authOpts,
        method: "POST",
        body: {},
      });
      setBannerMsg(
        `Synchronized ${res.data.synced_conversations} interactions across connected channels.`
      );
      await invalidateInbox();
    } catch (err) {
      setBannerError(err instanceof ApiClientError ? err.message : "Sync failed.");
    } finally {
      setBusy("sync", false);
    }
  };

  const handleSlaScan = async () => {
    setBusy("slaScan", true);
    setBannerError(null);
    try {
      const res = await apiRequest<Record<string, number>>("/api/v1/inbox/sla/scan", {
        ...authOpts,
        method: "POST",
      });
      setBannerMsg(
        `SLA scan complete: evaluated ${res.data.evaluated ?? 0}, warnings ${
          res.data.warnings_emitted ?? 0
        }, breaches ${res.data.breaches_recorded ?? 0}.`
      );
      await invalidateInbox();
    } catch (err) {
      setBannerError(err instanceof ApiClientError ? err.message : "SLA scan failed.");
    } finally {
      setBusy("slaScan", false);
    }
  };

  const handleCreateSlaPolicy = async (e: React.FormEvent) => {
    e.preventDefault();
    setBannerError(null);
    try {
      await apiRequest("/api/v1/inbox/sla-policies", {
        ...authOpts,
        method: "POST",
        body: {
          name: slaName,
          first_response_target_minutes: slaFirstMins,
          resolution_target_minutes: slaResMins,
          respect_business_hours: slaBusinessHours,
          is_default: true,
        },
      });
      setBannerMsg(`Created SLA policy "${slaName}".`);
      await queryClient.invalidateQueries({ queryKey: ["inbox-sla-policies"] });
    } catch (err) {
      setBannerError(err instanceof ApiClientError ? err.message : "Failed to create SLA policy.");
    }
  };

  return (
    <div data-testid="unified-inbox-panel" className="space-y-4">
      {/* Top Command Header */}
      <PulseCard className="p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-extrabold uppercase tracking-tight text-[var(--brand-ink)] dark:text-white">
              Unified Social Inbox & Customer Engagement
            </h2>
            <p className="text-xs opacity-75">
              Centralized triage for WhatsApp, Facebook, Instagram, GBP Reviews, LinkedIn, X, and
              YouTube within verified API permissions.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Button
              data-testid="inbox-sync-btn"
              loading={busyFlag.sync}
              loadingLabel="Syncing"
              onClick={() => void handleSyncChannels()}
              icon={<RefreshCw />}
              size="sm"
            >
              {busyFlag.sync ? "Syncing..." : "Sync Channels"}
            </Button>
            <Button
              loading={busyFlag.slaScan}
              loadingLabel="Scanning"
              onClick={() => void handleSlaScan()}
              icon={<ShieldCheck />}
              variant="outline"
              size="sm"
            >
              {busyFlag.slaScan ? "Scanning..." : "Run SLA Check"}
            </Button>
          </div>
        </div>

        <div className="mt-3 flex flex-wrap gap-2 border-t border-[var(--brand-ink)]/10 pt-3 dark:border-white/10">
          {(
            [
              ["inbox", "3-Panel Inbox"],
              ["reputation", "Reviews & Reputation"],
              ["capabilities", "Platform Coverage"],
              ["sla", "SLA Policies"],
              ["audit", "Engagement Audit"],
            ] as Array<[InboxSubView, string]>
          ).map(([id, label]) => (
            <button
              key={id}
              type="button"
              data-testid={`inbox-subview-${id}`}
              onClick={() => setSubView(id)}
              className={`rounded-[6px] px-3 py-1.5 text-xs font-bold uppercase ${
                subView === id
                  ? "bg-[var(--brand-ink)] text-white dark:bg-white dark:text-[var(--brand-ink)]"
                  : "bg-[#F0FDFA] text-[var(--brand-ink)] dark:bg-[#1E293B] dark:text-white"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </PulseCard>

      {bannerMsg && (
        <div
          data-testid="inbox-banner-info"
          className="rounded-[6px] border border-emerald-600/30 bg-emerald-50 px-4 py-2 text-xs font-bold text-emerald-900 dark:bg-emerald-950/30 dark:text-emerald-200"
        >
          {bannerMsg}
        </div>
      )}
      {bannerError && (
        <div
          data-testid="inbox-banner-error"
          className="rounded-[6px] border border-red-600/40 bg-red-50 px-4 py-2 text-xs font-bold text-red-900 dark:bg-red-950/30 dark:text-red-200"
        >
          {bannerError}
        </div>
      )}

      {/* Subview 1: 3-Panel Unified Inbox */}
      {subView === "inbox" && (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          <div className="lg:col-span-3">
            <InboxQueueRail
              activePreset={preset}
              onSelectPreset={setPreset}
              platformFilter={platformFilter}
              onPlatformChange={setPlatformFilter}
              statusFilter={statusFilter}
              onStatusChange={setStatusFilter}
              businessFilter={businessFilter}
              onBusinessChange={setBusinessFilter}
              labelFilter={labelFilter}
              onLabelChange={setLabelFilter}
              searchQuery={searchQuery}
              onSearchChange={setSearchQuery}
              businesses={businessesQuery.data || []}
              labels={labelsQuery.data || []}
              savedViews={savedViewsQuery.data || []}
              onApplySavedView={(sv) => {
                setPlatformFilter(String(sv.filters_json?.platform || ""));
                setStatusFilter(String(sv.filters_json?.status || ""));
                setBannerMsg(`Applied saved view "${sv.name}".`);
              }}
              onSaveCurrentView={(name) => {
                void apiRequest("/api/v1/inbox/saved-views", {
                  ...authOpts,
                  method: "POST",
                  body: {
                    name,
                    filters_json: {
                      platform: platformFilter || null,
                      status: statusFilter || null,
                      preset,
                    },
                  },
                }).then(() => {
                  setBannerMsg(`Saved view "${name}".`);
                  void queryClient.invalidateQueries({ queryKey: ["inbox-saved-views"] });
                });
              }}
              conversations={convListQuery.data?.items || []}
              totalCount={convListQuery.data?.total || 0}
              unreadTotal={convListQuery.data?.unread_total || 0}
              selectedConversationId={selectedConversationId}
              onSelectConversation={(id) => {
                setSelectedConversationId(id);
                setBannerError(null);
              }}
              onTogglePin={(id, nextPinned) => {
                void apiRequest(`/api/v1/inbox/conversations/${id}`, {
                  ...authOpts,
                  method: "PATCH",
                  body: { is_pinned: nextPinned },
                }).then(() => {
                  setBannerMsg(nextPinned ? "Conversation pinned." : "Conversation unpinned.");
                  void queryClient.invalidateQueries({ queryKey: ["inbox-conversations"] });
                  void queryClient.invalidateQueries({ queryKey: ["inbox-detail", id] });
                });
              }}
            />
          </div>

          <div className="lg:col-span-6">
            <InboxThreadWorkspace
              detail={detailQuery.data || null}
              capability={activeCapability}
              members={membersQuery.data || []}
              savedReplies={savedRepliesQuery.data || []}
              onCreateSavedReply={async (payload) => {
                await apiRequest("/api/v1/inbox/saved-replies", {
                  ...authOpts,
                  method: "POST",
                  body: payload,
                });
                setBannerMsg(`Saved Quick Reply "${payload.title}".`);
                await queryClient.invalidateQueries({ queryKey: ["inbox-saved-replies"] });
              }}
              onDeleteSavedReply={async (replyId) => {
                await apiRequest(`/api/v1/inbox/saved-replies/${replyId}`, {
                  ...authOpts,
                  method: "DELETE",
                });
                setBannerMsg("Deleted Quick Reply.");
                await queryClient.invalidateQueries({ queryKey: ["inbox-saved-replies"] });
              }}
              onUpdateTranslationSettings={async (payload) => {
                if (!selectedConversationId) return;
                await apiRequest(`/api/v1/inbox/conversations/${selectedConversationId}`, {
                  ...authOpts,
                  method: "PATCH",
                  body: payload,
                });
                setBannerMsg(
                  payload.auto_translate_enabled
                    ? `Live auto-translation enabled (${payload.customer_language || "auto"} ↔ ${payload.agent_language || "en"}).`
                    : "Live auto-translation disabled."
                );
                await queryClient.invalidateQueries({
                  queryKey: ["inbox-detail", selectedConversationId],
                });
                await queryClient.invalidateQueries({ queryKey: ["inbox-conversations"] });
              }}
              isSendingReply={Boolean(busyFlag.reply)}
              isGeneratingAi={Boolean(busyFlag.ai)}
              isAddingNote={Boolean(busyFlag.note)}
              onSendReply={async (payload) => {
                if (!selectedConversationId) return;
                setBusy("reply", true);
                setBannerError(null);
                try {
                  await apiRequest(`/api/v1/inbox/conversations/${selectedConversationId}/reply`, {
                    ...authOpts,
                    method: "POST",
                    headers: { "Idempotency-Key": createIdempotencyKey() },
                    body: payload,
                  });
                  setBannerMsg(
                    payload.require_approval
                      ? "Reply queued for approval."
                      : "Reply sent through connected provider."
                  );
                  await invalidateInbox();
                } catch (err) {
                  setBannerError(err instanceof ApiClientError ? err.message : "Failed to send.");
                  await invalidateInbox();
                } finally {
                  setBusy("reply", false);
                }
              }}
              onModerateItem={async (itemId, action) => {
                if (!selectedConversationId) return;
                setBannerError(null);
                try {
                  await apiRequest(
                    `/api/v1/inbox/conversations/${selectedConversationId}/items/${itemId}/moderate?action=${encodeURIComponent(
                      action
                    )}`,
                    { ...authOpts, method: "POST" }
                  );
                  setBannerMsg(`Executed moderation action: ${action}.`);
                  await invalidateInbox();
                } catch (err) {
                  setBannerError(err instanceof ApiClientError ? err.message : "Moderation failed.");
                }
              }}
              onAddInternalNote={async (payload) => {
                if (!selectedConversationId) return;
                setBusy("note", true);
                setBannerError(null);
                try {
                  await apiRequest(`/api/v1/inbox/conversations/${selectedConversationId}/notes`, {
                    ...authOpts,
                    method: "POST",
                    body: payload,
                  });
                  setBannerMsg("Private internal note saved.");
                  await invalidateInbox();
                } catch (err) {
                  setBannerError(err instanceof ApiClientError ? err.message : "Failed saving note.");
                } finally {
                  setBusy("note", false);
                }
              }}
              onGenerateAiAssist={async (payload) => {
                if (!selectedConversationId) return;
                setBusy("ai", true);
                setBannerError(null);
                try {
                  const res = await apiRequest<InboxAiDraftDTO>(
                    `/api/v1/inbox/conversations/${selectedConversationId}/ai-assist`,
                    {
                      ...authOpts,
                      method: "POST",
                      body: payload,
                    }
                  );
                  await invalidateInbox();
                  return res.data;
                } catch (err) {
                  setBannerError(err instanceof ApiClientError ? err.message : "AI assist failed.");
                } finally {
                  setBusy("ai", false);
                }
              }}
            />
          </div>

          <div className="lg:col-span-3">
            <InboxContextInspector
              detail={detailQuery.data || null}
              members={membersQuery.data || []}
              teams={teamsQuery.data || []}
              labels={labelsQuery.data || []}
              allContacts={contactsQuery.data || []}
              onAssign={async (payload) => {
                if (!selectedConversationId) return;
                setBannerError(null);
                try {
                  await apiRequest(`/api/v1/inbox/conversations/${selectedConversationId}/assign`, {
                    ...authOpts,
                    method: "POST",
                    body: payload,
                  });
                  await invalidateInbox();
                } catch (err) {
                  setBannerError(err instanceof ApiClientError ? err.message : "Assignment failed.");
                }
              }}
              onUpdateTriage={async (payload) => {
                if (!selectedConversationId) return;
                setBannerError(null);
                try {
                  await apiRequest(`/api/v1/inbox/conversations/${selectedConversationId}`, {
                    ...authOpts,
                    method: "PATCH",
                    body: payload,
                  });
                  await invalidateInbox();
                } catch (err) {
                  setBannerError(err instanceof ApiClientError ? err.message : "Update failed.");
                }
              }}
              onAttachLabel={async (labelId) => {
                if (!selectedConversationId) return;
                await apiRequest(
                  `/api/v1/inbox/conversations/${selectedConversationId}/labels/${labelId}`,
                  { ...authOpts, method: "POST" }
                );
                await invalidateInbox();
              }}
              onDetachLabel={async (labelId) => {
                if (!selectedConversationId) return;
                await apiRequest(
                  `/api/v1/inbox/conversations/${selectedConversationId}/labels/${labelId}`,
                  { ...authOpts, method: "DELETE" }
                );
                await invalidateInbox();
              }}
              onCreateLabel={async (payload) => {
                await apiRequest("/api/v1/inbox/labels", {
                  ...authOpts,
                  method: "POST",
                  body: payload,
                });
                await queryClient.invalidateQueries({ queryKey: ["inbox-labels"] });
              }}
              onLinkContact={async (contactId, targetPrimaryId) => {
                await apiRequest(`/api/v1/inbox/contacts/${contactId}/link`, {
                  ...authOpts,
                  method: "POST",
                  body: { target_primary_contact_id: targetPrimaryId },
                });
                setBannerMsg("Customer contact identities linked.");
                await invalidateInbox();
              }}
            />
          </div>
        </div>
      )}

      {/* Subview 2: Reviews & Reputation Analytics */}
      {subView === "reputation" && (
        <ReviewsReputationView
          analytics={reputationQuery.data || null}
          onFilterPendingReviews={() => {
            setPreset("reviews");
            setPlatformFilter("google_business_profile");
            setSubView("inbox");
          }}
        />
      )}

      {/* Subview 3: Verified Platform Capability Coverage */}
      {subView === "capabilities" && (
        <div data-testid="inbox-capabilities-view" className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {(capabilitiesQuery.data || []).map((cap) => (
            <PulseCard key={cap.platform} className="p-4 text-xs">
              <div className="flex items-center justify-between">
                <h4 className="text-sm font-extrabold">{cap.display_name}</h4>
                <span className="rounded bg-[var(--brand-ink)]/10 px-2 py-0.5 text-[10px] font-bold dark:bg-white/10">
                  {cap.connected_accounts_count} Connected
                </span>
              </div>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {cap.supports_direct_messages && (
                  <span className="rounded bg-emerald-100 px-2 py-0.5 text-[10px] font-bold text-emerald-900 dark:bg-emerald-950 dark:text-emerald-200">
                    Direct Messages
                  </span>
                )}
                {cap.supports_comments && (
                  <span className="rounded bg-blue-100 px-2 py-0.5 text-[10px] font-bold text-blue-900 dark:bg-blue-950 dark:text-blue-200">
                    Comments
                  </span>
                )}
                {cap.supports_reviews && (
                  <span className="rounded bg-amber-100 px-2 py-0.5 text-[10px] font-bold text-amber-900 dark:bg-amber-950 dark:text-amber-200">
                    Reviews
                  </span>
                )}
                {cap.supported_interaction_types.length === 0 && (
                  <span className="rounded bg-red-100 px-2 py-0.5 text-[10px] font-bold text-red-900 dark:bg-red-950 dark:text-red-200">
                    Unsupported for Inbox API
                  </span>
                )}
              </div>
              <ul className="mt-2 list-disc space-y-1 pl-4 text-[11px] opacity-80">
                {cap.unsupported_reasons.map((r) => (
                  <li key={r}>{r}</li>
                ))}
              </ul>
            </PulseCard>
          ))}
        </div>
      )}

      {/* Subview 4: SLA Policy Configuration */}
      {subView === "sla" && (
        <div data-testid="inbox-sla-view" className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <PulseCard className="p-4">
            <h4 className="mb-3 text-sm font-extrabold uppercase">Create SLA Policy</h4>
            <form onSubmit={(e) => void handleCreateSlaPolicy(e)} className="space-y-3 text-xs">
              <div>
                <label className="block font-bold">Policy Name</label>
                <input
                  type="text"
                  value={slaName}
                  onChange={(e) => setSlaName(e.target.value)}
                  className="mt-1 w-full rounded border border-[var(--brand-ink)]/20 bg-white px-2.5 py-1.5 dark:border-white/20 dark:bg-[#1E293B]"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-bold">First Response (minutes)</label>
                  <input
                    type="number"
                    min={1}
                    value={slaFirstMins}
                    onChange={(e) => setSlaFirstMins(Number(e.target.value))}
                    className="mt-1 w-full rounded border border-[var(--brand-ink)]/20 bg-white px-2.5 py-1.5 dark:border-white/20 dark:bg-[#1E293B]"
                  />
                </div>
                <div>
                  <label className="block font-bold">Resolution Target (minutes)</label>
                  <input
                    type="number"
                    min={1}
                    value={slaResMins}
                    onChange={(e) => setSlaResMins(Number(e.target.value))}
                    className="mt-1 w-full rounded border border-[var(--brand-ink)]/20 bg-white px-2.5 py-1.5 dark:border-white/20 dark:bg-[#1E293B]"
                  />
                </div>
              </div>
              <label className="flex items-center gap-2 font-semibold">
                <input
                  type="checkbox"
                  checked={slaBusinessHours}
                  onChange={(e) => setSlaBusinessHours(e.target.checked)}
                />
                Respect configured Business Operating Hours & Special Holidays
              </label>
              <button
                type="submit"
                className="rounded-[6px] bg-[var(--brand-primary)] px-4 py-1.5 font-bold uppercase text-white"
              >
                Save SLA Policy
              </button>
            </form>
          </PulseCard>

          <PulseCard className="p-4">
            <h4 className="mb-3 text-sm font-extrabold uppercase">Active SLA Policies</h4>
            <div className="space-y-2 text-xs">
              {(slaQuery.data || []).map((p) => (
                <div
                  key={p.id}
                  className="rounded border border-[var(--brand-ink)]/15 p-2.5 dark:border-white/15"
                >
                  <p className="font-bold">{p.name}</p>
                  <p className="opacity-75">
                    First Response: {p.first_response_target_minutes}m • Resolution:{" "}
                    {p.resolution_target_minutes}m •{" "}
                    {p.respect_business_hours ? "Business Hours Aware" : "24/7"}
                  </p>
                </div>
              ))}
            </div>
          </PulseCard>
        </div>
      )}

      {/* Subview 5: Audit Logs */}
      {subView === "audit" && (
        <PulseCard className="p-4" data-testid="inbox-audit-view">
          <h4 className="mb-3 text-sm font-extrabold uppercase">Inbox Engagement Audit Trail</h4>
          <div className="max-h-[420px] space-y-1.5 overflow-y-auto text-xs">
            {(auditQuery.data || []).map((row) => (
              <div
                key={row.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded border border-[var(--brand-ink)]/10 px-3 py-2 dark:border-white/10"
              >
                <div>
                  <span className="font-extrabold">{row.action}</span>{" "}
                  <span className="opacity-70">
                    ({row.resource_type} {row.resource_id})
                  </span>
                </div>
                <span className="text-[11px] opacity-70">
                  {new Date(row.created_at).toLocaleString()}
                </span>
              </div>
            ))}
          </div>
        </PulseCard>
      )}
    </div>
  );
}
