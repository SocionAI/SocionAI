import React, { useCallback, useEffect, useState } from "react";
import { Alert, Linking, ScrollView, StyleSheet, Text, View } from "react-native";
import { MobileApiError, mobileApiRequest } from "../../apiClient";
import {
  SocionBadge,
  SocionButton,
  SocionCard,
  SocionChipGroup,
  SocionEmptyState,
  SocionInput,
  SocionSectionHeader,
  SocionStatCard,
  SocionStatusBanner,
} from "../../components/MobileUiPrimitives";
import { useCustomerMobile } from "../../customerSession";

type GrowthSubTab = "approvals" | "campaigns" | "analytics" | "channels";

type ApprovalCategory =
  | "pending_my_approval"
  | "revision_requests"
  | "completed"
  | "rejected";

interface ApprovalTask {
  id: string;
  instance_id: string;
  content_title?: string;
  content_type?: string;
  platform?: string;
  target_platforms?: string[];
  status?: string;
  approval_status?: string;
}

interface CampaignItem {
  id: string;
  name?: string;
  objective?: string;
  status?: string;
  approval_status?: string;
  planned_budget_cents?: number;
  actual_spend_cents?: number;
  currency?: string;
}

interface ProviderOverview {
  provider_key: string;
  name: string;
  category?: string;
  connections: Array<{ id: string; status: string; display_label?: string }>;
}

interface IntegrationsSummary {
  total_providers?: number;
  connected_accounts_count?: number;
  expiring_soon_count?: number;
  attention_required_count?: number;
}

interface SeoDashboardSnapshot {
  kpis?: {
    websites_monitored?: number;
    avg_site_health_score?: number | null;
    critical_issues?: number;
    resolved_issues?: number;
    keywords_tracked?: number;
    search_clicks?: number | null;
  };
}

interface AnalyticsInsightItem {
  id: string;
  period_start?: string;
  period_end?: string;
  summary_text?: string;
  provider_key?: string | null;
  ai_provider_key?: string;
}

export function CustomerGrowthOpsScreen(): React.ReactElement {
  const { apiBaseUrl, session, activeOrgId, theme, requestWithOfflineSupport } =
    useCustomerMobile();

  const activeOrg =
    session?.organizations?.find((o) => o.organization_id === activeOrgId) ??
    session?.organizations?.[0];
  const canManageIntegrations =
    !activeOrg || activeOrg.role === "OWNER" || activeOrg.role === "ADMIN";
  const isViewer = activeOrg?.role === "VIEWER";

  const [subTab, setSubTab] = useState<GrowthSubTab>("approvals");
  const [approvalCategory, setApprovalCategory] =
    useState<ApprovalCategory>("pending_my_approval");
  const [approvals, setApprovals] = useState<ApprovalTask[]>([]);
  const [comment, setComment] = useState("");
  const [campaigns, setCampaigns] = useState<CampaignItem[]>([]);
  const [providers, setProviders] = useState<ProviderOverview[]>([]);
  const [integrationSummary, setIntegrationSummary] = useState<IntegrationsSummary | null>(null);
  const [categoryFilter, setCategoryFilter] = useState<string>("ALL");
  const [score, setScore] = useState<number | null>(null);
  const [seoSnapshot, setSeoSnapshot] = useState<SeoDashboardSnapshot["kpis"] | null>(null);
  const [insights, setInsights] = useState<AnalyticsInsightItem[]>([]);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    if (!session?.access_token) return;
    setErr(null);
    const opts = { accessToken: session.access_token, organizationId: activeOrgId };
    const [ap, cp, ov, sc, seo, ins] = await Promise.allSettled([
      mobileApiRequest<ApprovalTask[]>(
        apiBaseUrl,
        `/api/v1/approvals/tasks?category=${approvalCategory}`,
        opts,
      ),
      mobileApiRequest<CampaignItem[]>(apiBaseUrl, "/api/v1/campaigns", opts),
      mobileApiRequest<{ providers?: ProviderOverview[]; summary?: IntegrationsSummary }>(
        apiBaseUrl,
        "/api/v1/integrations/overview",
        opts,
      ),
      mobileApiRequest<{ overall_score?: number }>(
        apiBaseUrl,
        "/api/v1/analytics/marketing-score",
        opts,
      ),
      mobileApiRequest<SeoDashboardSnapshot>(
        apiBaseUrl,
        "/api/v1/seo/dashboard?preset=last_30d",
        opts,
      ),
      mobileApiRequest<AnalyticsInsightItem[]>(
        apiBaseUrl,
        "/api/v1/analytics/insights?limit=3",
        opts,
      ),
    ]);
    if (ap.status === "fulfilled" && Array.isArray(ap.value)) setApprovals(ap.value);
    if (cp.status === "fulfilled" && Array.isArray(cp.value)) setCampaigns(cp.value);
    if (ov.status === "fulfilled" && Array.isArray(ov.value?.providers)) {
      setProviders(ov.value.providers);
      setIntegrationSummary(ov.value.summary ?? null);
    }
    if (sc.status === "fulfilled" && typeof sc.value?.overall_score === "number") {
      setScore(sc.value.overall_score);
    }
    if (seo.status === "fulfilled" && seo.value?.kpis) {
      setSeoSnapshot(seo.value.kpis);
    }
    if (ins.status === "fulfilled" && Array.isArray(ins.value)) {
      setInsights(ins.value);
    }
  }, [apiBaseUrl, session?.access_token, activeOrgId, approvalCategory]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleApprovalDecision = async (
    task: ApprovalTask,
    action: "APPROVE" | "REJECT" | "REQUEST_REVISION",
  ) => {
    if (isViewer) return;
    setBusyId(task.id);
    setErr(null);
    setInfo(null);
    try {
      const res = await requestWithOfflineSupport(
        `/api/v1/approvals/instances/${task.instance_id}/act`,
        {
          method: "POST",
          label: `${action} approval`,
          body: {
            action,
            task_id: task.id,
            ...(comment.trim() ? { comment: comment.trim() } : {}),
          },
        },
      );
      setComment("");
      const doneLabel =
        action === "REQUEST_REVISION"
          ? "Revision requested."
          : `Item ${action.toLowerCase()}d.`;
      setInfo(res.queued ? `${action} queued offline.` : doneLabel);
      if (!res.queued) await loadAll();
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Approval action failed.");
    } finally {
      setBusyId(null);
    }
  };

  const handleCampaignTransition = async (
    campaign: CampaignItem,
    targetStatus: "PAUSED" | "ACTIVE",
  ) => {
    if (isViewer || !session?.access_token) return;
    setBusyId(campaign.id);
    setErr(null);
    setInfo(null);
    try {
      await mobileApiRequest(
        apiBaseUrl,
        `/api/v1/campaigns/${campaign.id}/transition`,
        {
          method: "POST",
          accessToken: session.access_token,
          organizationId: activeOrgId,
          body: { target_status: targetStatus },
        },
      );
      setInfo(`Campaign moved to ${targetStatus}.`);
      await loadAll();
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to update campaign status.");
    } finally {
      setBusyId(null);
    }
  };

  const handleCampaignSubmitApproval = async (campaign: CampaignItem) => {
    if (isViewer || !session?.access_token) return;
    setBusyId(campaign.id);
    setErr(null);
    setInfo(null);
    try {
      await mobileApiRequest(
        apiBaseUrl,
        `/api/v1/campaigns/${campaign.id}/submit-approval`,
        {
          method: "POST",
          accessToken: session.access_token,
          organizationId: activeOrgId,
          body: {},
        },
      );
      setInfo("Campaign submitted for approval.");
      await loadAll();
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to submit campaign for approval.");
    } finally {
      setBusyId(null);
    }
  };

  const handleConnectProvider = async (providerKey: string) => {
    if (!session?.access_token) return;
    setBusyId(providerKey);
    setErr(null);
    setInfo(null);
    try {
      const res = await mobileApiRequest<{ authorization_url?: string }>(
        apiBaseUrl,
        `/api/v1/integrations/providers/${encodeURIComponent(providerKey)}/authorize`,
        {
          method: "POST",
          accessToken: session.access_token,
          organizationId: activeOrgId,
          body: { redirect_uri: "socionai-customer://integrations/callback" },
        },
      );
      if (res.authorization_url) {
        await Linking.openURL(res.authorization_url);
        setInfo(`Opened OAuth authorization for ${providerKey}.`);
      }
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "OAuth authorization failed.");
    } finally {
      setBusyId(null);
    }
  };

  const handleHealthCheck = async (connectionId: string) => {
    if (!session?.access_token) return;
    setBusyId(connectionId);
    setErr(null);
    setInfo(null);
    try {
      await mobileApiRequest(
        apiBaseUrl,
        `/api/v1/integrations/connections/${encodeURIComponent(connectionId)}/health-check`,
        {
          method: "POST",
          accessToken: session.access_token,
          organizationId: activeOrgId,
        },
      );
      setInfo("Connection health check completed.");
      await loadAll();
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Health check failed.");
    } finally {
      setBusyId(null);
    }
  };

  const executeDisconnect = async (connectionId: string, label: string) => {
    if (!session?.access_token) return;
    setBusyId(connectionId);
    setErr(null);
    setInfo(null);
    try {
      await mobileApiRequest(
        apiBaseUrl,
        `/api/v1/integrations/connections/${encodeURIComponent(connectionId)}/disconnect`,
        {
          method: "POST",
          accessToken: session.access_token,
          organizationId: activeOrgId,
          body: { reason: "Disconnected via Customer Mobile App" },
        },
      );
      setInfo(`Disconnected ${label}.`);
      await loadAll();
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Disconnect failed.");
    } finally {
      setBusyId(null);
    }
  };

  const confirmDisconnect = (connectionId: string, label: string) => {
    if (typeof Alert?.alert === "function") {
      Alert.alert(
        "Disconnect Channel?",
        `Disconnect ${label} and revoke stored credentials?`,
        [
          { text: "Cancel", style: "cancel" },
          {
            text: "Disconnect",
            style: "destructive",
            onPress: () => void executeDisconnect(connectionId, label),
          },
        ],
      );
    } else {
      void executeDisconnect(connectionId, label);
    }
  };

  return (
    <ScrollView contentContainerStyle={styles.container}>
      <SocionChipGroup
        theme={theme}
        value={subTab}
        onChange={setSubTab}
        options={[
          { value: "approvals", label: `Approvals (${approvals.length})` },
          { value: "campaigns", label: `Campaigns (${campaigns.length})` },
          { value: "analytics", label: "Analytics" },
          { value: "channels", label: "Channels" },
        ]}
      />

      <SocionStatusBanner theme={theme} message={err} tone="error" />
      <SocionStatusBanner theme={theme} message={info} tone="success" />

      {subTab === "approvals" ? (
        <SocionCard theme={theme}>
          <SocionSectionHeader
            theme={theme}
            title="Content Approvals"
            subtitle="Review posts, campaigns, and <3-star review replies"
            actionLabel="Refresh"
            onAction={() => void loadAll()}
          />
          <SocionChipGroup
            theme={theme}
            value={approvalCategory}
            onChange={setApprovalCategory}
            options={[
              { value: "pending_my_approval", label: "Pending Mine" },
              { value: "revision_requests", label: "Revisions" },
              { value: "completed", label: "Completed" },
              { value: "rejected", label: "Rejected" },
            ]}
          />
          {isViewer ? (
            <SocionStatusBanner
              theme={theme}
              tone="info"
              message="Read-only Viewer role: approval decisions and reviewer comments are disabled."
            />
          ) : (
            <SocionInput
              theme={theme}
              value={comment}
              onChangeText={setComment}
              placeholder="Optional reviewer note..."
            />
          )}
          {approvals.length === 0 ? (
            <SocionEmptyState
              theme={theme}
              title="No matching approvals"
              description="No approval items found in this category."
            />
          ) : (
            approvals.map((t) => {
              const platformLabel = t.target_platforms?.length
                ? t.target_platforms.join(", ").toUpperCase()
                : (t.platform || t.content_type || "CHANNEL").toUpperCase();
              const canAct =
                !isViewer &&
                (approvalCategory === "pending_my_approval" || t.status === "PENDING");
              return (
                <View
                  key={t.id}
                  style={[styles.listItem, { borderColor: theme.border, backgroundColor: theme.surfaceMuted }]}
                >
                  <Text style={[styles.itemTitle, { color: theme.textPrimary }]}>
                    {t.content_title || "Approval Request"}
                  </Text>
                  <Text style={[styles.itemSub, { color: theme.textMuted }]}>
                    {platformLabel} · {t.status || t.approval_status || "PENDING"}
                  </Text>
                  {canAct ? (
                    <View style={styles.rowGap}>
                      <View style={{ flex: 1 }}>
                        <SocionButton
                          theme={theme}
                          disabled={busyId === t.id}
                          loading={busyId === t.id}
                          label="Approve"
                          onPress={() => void handleApprovalDecision(t, "APPROVE")}
                        />
                      </View>
                      <View style={{ flex: 1 }}>
                        <SocionButton
                          theme={theme}
                          variant="outline"
                          disabled={busyId === t.id}
                          label="Revise"
                          onPress={() => void handleApprovalDecision(t, "REQUEST_REVISION")}
                        />
                      </View>
                      <View style={{ flex: 1 }}>
                        <SocionButton
                          theme={theme}
                          variant="danger"
                          disabled={busyId === t.id}
                          label="Reject"
                          onPress={() => void handleApprovalDecision(t, "REJECT")}
                        />
                      </View>
                    </View>
                  ) : null}
                </View>
              );
            })
          )}
        </SocionCard>
      ) : null}

      {subTab === "campaigns" ? (
        <SocionCard theme={theme}>
          <SocionSectionHeader
            theme={theme}
            title={`Campaigns (${campaigns.length})`}
            subtitle="Multi-channel campaign status & budgets"
            actionLabel="Refresh"
            onAction={() => void loadAll()}
          />
          {campaigns.length === 0 ? (
            <SocionEmptyState
              theme={theme}
              title="No active campaigns"
              description="Launch a campaign from the Customer Web Portal or AI Studio."
            />
          ) : (
            campaigns.map((c) => {
              const statusUpper = (c.status || "DRAFT").toUpperCase();
              const currencyCode = c.currency || "USD";
              const planned = typeof c.planned_budget_cents === "number" ? c.planned_budget_cents : 0;
              const spent = typeof c.actual_spend_cents === "number" ? c.actual_spend_cents : 0;
              const isBusyRow = busyId === c.id;
              return (
                <View
                  key={c.id}
                  style={[styles.listItem, { borderColor: theme.border, backgroundColor: theme.surfaceMuted }]}
                >
                  <View style={styles.rowBetween}>
                    <Text style={[styles.itemTitle, { color: theme.textPrimary }]}>
                      {c.name || "Untitled Campaign"}
                    </Text>
                    <SocionBadge theme={theme} label={statusUpper} tone="primary" />
                  </View>
                  {c.objective ? (
                    <Text style={[styles.itemSub, { color: theme.textMuted }]}>
                      Objective: {c.objective}
                    </Text>
                  ) : null}
                  <Text style={[styles.itemSub, { color: theme.textMuted }]}>
                    Planned: {currencyCode} {(planned / 100).toLocaleString()} · Spent: {currencyCode}{" "}
                    {(spent / 100).toLocaleString()}
                  </Text>
                  {!isViewer && statusUpper !== "COMPLETED" && statusUpper !== "ARCHIVED" ? (
                    <View style={[styles.rowGap, { marginTop: 4 }]}>
                      {statusUpper === "ACTIVE" ? (
                        <View style={{ flex: 1 }}>
                          <SocionButton
                            theme={theme}
                            variant="outline"
                            disabled={isBusyRow}
                            loading={isBusyRow}
                            label="Pause"
                            onPress={() => void handleCampaignTransition(c, "PAUSED")}
                          />
                        </View>
                      ) : statusUpper === "PAUSED" ? (
                        <View style={{ flex: 1 }}>
                          <SocionButton
                            theme={theme}
                            variant="outline"
                            disabled={isBusyRow}
                            loading={isBusyRow}
                            label="Resume"
                            onPress={() => void handleCampaignTransition(c, "ACTIVE")}
                          />
                        </View>
                      ) : (
                        <View style={{ flex: 1 }}>
                          <SocionButton
                            theme={theme}
                            variant="outline"
                            disabled={isBusyRow}
                            loading={isBusyRow}
                            label="Submit Approval"
                            onPress={() => void handleCampaignSubmitApproval(c)}
                          />
                        </View>
                      )}
                    </View>
                  ) : null}
                </View>
              );
            })
          )}
        </SocionCard>
      ) : null}

      {subTab === "analytics" ? (
        <SocionCard theme={theme}>
          <SocionSectionHeader
            theme={theme}
            title="Analytics & Marketing Score"
            subtitle="Cross-channel performance & readiness"
          />
          <View style={styles.rowGap}>
            <SocionStatCard
              theme={theme}
              label="Marketing Score"
              value={score !== null ? `${score}/100` : "—"}
            />
            <SocionStatCard
              theme={theme}
              label="Active Campaigns"
              value={`${campaigns.length}`}
            />
          </View>
          <SocionSectionHeader
            theme={theme}
            title="SEO Snapshot (Last 30 Days)"
            subtitle="Read-only visibility; full audits and domain verification live on Web"
          />
          <View style={styles.rowGap}>
            <SocionStatCard
              theme={theme}
              label="Site Health"
              value={
                typeof seoSnapshot?.avg_site_health_score === "number"
                  ? `${seoSnapshot.avg_site_health_score}/100`
                  : "Not Audited"
              }
            />
            <SocionStatCard
              theme={theme}
              label="Websites"
              value={`${seoSnapshot?.websites_monitored ?? 0}`}
            />
          </View>
          <View style={styles.rowGap}>
            <SocionStatCard
              theme={theme}
              label="Critical Issues"
              value={`${seoSnapshot?.critical_issues ?? 0}`}
            />
            <SocionStatCard
              theme={theme}
              label="Tracked Keywords"
              value={`${seoSnapshot?.keywords_tracked ?? 0}`}
            />
          </View>
          <SocionSectionHeader
            theme={theme}
            title="Recent AI Insights"
            subtitle="Read-only analytics summaries; full BI & exports live on Web"
          />
          {insights.length === 0 ? (
            <SocionEmptyState
              theme={theme}
              title="No AI insights yet"
              description="Generate cross-channel AI insights from the Web Analytics workspace."
            />
          ) : (
            insights.slice(0, 3).map((item) => (
              <View
                key={item.id}
                style={[styles.listItem, { borderColor: theme.border, backgroundColor: theme.surfaceMuted }]}
              >
                <View style={styles.rowBetween}>
                  <SocionBadge
                    theme={theme}
                    label={(item.provider_key || item.ai_provider_key || "AI").toUpperCase()}
                    tone="primary"
                  />
                  {item.period_start && item.period_end ? (
                    <Text style={[styles.itemSub, { color: theme.textMuted }]}>
                      {item.period_start} → {item.period_end}
                    </Text>
                  ) : null}
                </View>
                <Text style={[styles.itemSub, { color: theme.textPrimary }]}>
                  {item.summary_text || "Analytics insight summary available on Web."}
                </Text>
              </View>
            ))
          )}
        </SocionCard>
      ) : null}

      {subTab === "channels" ? (
        <SocionCard theme={theme}>
          <SocionSectionHeader
            theme={theme}
            title="Connected Channels (OAuth)"
            subtitle="Connect, probe health, or disconnect integrations"
            actionLabel="Refresh"
            onAction={() => void loadAll()}
          />
          <View style={styles.rowGap}>
            <SocionStatCard
              theme={theme}
              label="Providers"
              value={`${integrationSummary?.total_providers ?? providers.length}`}
            />
            <SocionStatCard
              theme={theme}
              label="Active"
              value={`${integrationSummary?.connected_accounts_count ?? 0}`}
            />
          </View>
          <View style={styles.rowGap}>
            <SocionStatCard
              theme={theme}
              label="Expiring (<7d)"
              value={`${integrationSummary?.expiring_soon_count ?? 0}`}
            />
            <SocionStatCard
              theme={theme}
              label="Attention"
              value={`${integrationSummary?.attention_required_count ?? 0}`}
            />
          </View>
          <SocionChipGroup
            theme={theme}
            value={categoryFilter}
            onChange={setCategoryFilter}
            options={[
              "ALL",
              ...Array.from(
                new Set(providers.map((p) => p.category).filter((c): c is string => Boolean(c))),
              ),
            ].map((cat) => ({ value: cat, label: cat }))}
          />
          {providers
            .filter((p) => categoryFilter === "ALL" || p.category === categoryFilter)
            .map((p) => {
              const activeConn = p.connections?.find((c) => c.status === "CONNECTED");
              const connected = Boolean(activeConn);
              return (
                <View
                  key={p.provider_key}
                  style={[styles.listItem, { borderColor: theme.border, backgroundColor: theme.surfaceMuted }]}
                >
                  <View style={styles.rowBetween}>
                    <Text style={[styles.itemTitle, { color: theme.textPrimary }]}>{p.name}</Text>
                    <SocionBadge
                      theme={theme}
                      label={connected ? "CONNECTED" : "NOT CONNECTED"}
                      tone={connected ? "success" : "neutral"}
                    />
                  </View>
                  {!connected && canManageIntegrations ? (
                    <SocionButton
                      theme={theme}
                      variant="outline"
                      loading={busyId === p.provider_key}
                      label={`Connect ${p.name}`}
                      onPress={() => void handleConnectProvider(p.provider_key)}
                    />
                  ) : null}
                  {activeConn && canManageIntegrations ? (
                    <View style={styles.rowGap}>
                      <View style={{ flex: 1 }}>
                        <SocionButton
                          theme={theme}
                          variant="outline"
                          loading={busyId === activeConn.id}
                          label="Health"
                          onPress={() => void handleHealthCheck(activeConn.id)}
                        />
                      </View>
                      <View style={{ flex: 1 }}>
                        <SocionButton
                          theme={theme}
                          variant="danger"
                          onPress={() =>
                            confirmDisconnect(activeConn.id, activeConn.display_label ?? p.name)
                          }
                          label="Disconnect"
                        />
                      </View>
                    </View>
                  ) : null}
                </View>
              );
            })}
        </SocionCard>
      ) : null}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: 16, gap: 14 },
  rowGap: { flexDirection: "row", gap: 10 },
  rowBetween: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  listItem: { borderWidth: 1, borderRadius: 10, padding: 12, gap: 6 },
  itemTitle: { fontSize: 14, fontWeight: "700" },
  itemSub: { fontSize: 12 },
});
