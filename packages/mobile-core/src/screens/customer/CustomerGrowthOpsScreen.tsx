import React, { useCallback, useEffect, useState } from "react";
import { Linking, ScrollView, StyleSheet, Text, View } from "react-native";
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

interface ApprovalTask {
  id: string;
  instance_id: string;
  content_title?: string;
  platform?: string;
  status?: string;
}

interface CampaignItem {
  id: string;
  name?: string;
  status?: string;
  budget_cents?: number;
}

interface ProviderOverview {
  provider_key: string;
  name: string;
  connections: Array<{ id: string; status: string; display_label?: string }>;
}

export function CustomerGrowthOpsScreen(): React.ReactElement {
  const { apiBaseUrl, session, activeOrgId, theme, requestWithOfflineSupport } =
    useCustomerMobile();

  const [subTab, setSubTab] = useState<GrowthSubTab>("approvals");
  const [approvals, setApprovals] = useState<ApprovalTask[]>([]);
  const [comment, setComment] = useState("");
  const [campaigns, setCampaigns] = useState<CampaignItem[]>([]);
  const [providers, setProviders] = useState<ProviderOverview[]>([]);
  const [score, setScore] = useState<number | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    if (!session?.access_token) return;
    setErr(null);
    const opts = { accessToken: session.access_token, organizationId: activeOrgId };
    const [ap, cp, ov, sc] = await Promise.allSettled([
      mobileApiRequest<ApprovalTask[]>(
        apiBaseUrl,
        "/api/v1/approvals/tasks?category=pending_my_approval",
        opts,
      ),
      mobileApiRequest<CampaignItem[]>(apiBaseUrl, "/api/v1/campaigns", opts),
      mobileApiRequest<{ providers?: ProviderOverview[] }>(
        apiBaseUrl,
        "/api/v1/integrations/overview",
        opts,
      ),
      mobileApiRequest<{ overall_score?: number }>(
        apiBaseUrl,
        "/api/v1/analytics/marketing-score",
        opts,
      ),
    ]);
    if (ap.status === "fulfilled" && Array.isArray(ap.value)) setApprovals(ap.value);
    if (cp.status === "fulfilled" && Array.isArray(cp.value)) setCampaigns(cp.value);
    if (ov.status === "fulfilled" && Array.isArray(ov.value?.providers)) {
      setProviders(ov.value.providers);
    }
    if (sc.status === "fulfilled" && typeof sc.value?.overall_score === "number") {
      setScore(sc.value.overall_score);
    }
  }, [apiBaseUrl, session?.access_token, activeOrgId]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleApprovalDecision = async (task: ApprovalTask, action: "APPROVE" | "REJECT") => {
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
      setInfo(res.queued ? `${action} queued offline.` : `Item ${action.toLowerCase()}d.`);
      if (!res.queued) await loadAll();
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Approval action failed.");
    } finally {
      setBusyId(null);
    }
  };

  const handleConnectProvider = async (providerKey: string) => {
    if (!session?.access_token) return;
    setBusyId(providerKey);
    setErr(null);
    try {
      const res = await mobileApiRequest<{ authorization_url?: string }>(
        apiBaseUrl,
        `/api/v1/integrations/${providerKey}/authorize`,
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
            title="Pending Content Approvals"
            subtitle="Review posts, campaigns, and <3-star review replies"
            actionLabel="Refresh"
            onAction={() => void loadAll()}
          />
          <SocionInput
            theme={theme}
            value={comment}
            onChangeText={setComment}
            placeholder="Optional reviewer note..."
          />
          {approvals.length === 0 ? (
            <SocionEmptyState
              theme={theme}
              title="No pending approvals"
              description="All submitted content has been reviewed."
            />
          ) : (
            approvals.map((t) => (
              <View
                key={t.id}
                style={[styles.listItem, { borderColor: theme.border, backgroundColor: theme.surfaceMuted }]}
              >
                <Text style={[styles.itemTitle, { color: theme.textPrimary }]}>
                  {t.content_title || "Approval Request"}
                </Text>
                <Text style={[styles.itemSub, { color: theme.textMuted }]}>
                  {(t.platform || "CHANNEL").toUpperCase()} · {t.status || "PENDING"}
                </Text>
                <View style={styles.rowGap}>
                  <View style={{ flex: 1 }}>
                    <SocionButton
                      theme={theme}
                      loading={busyId === t.id}
                      label="Approve"
                      onPress={() => void handleApprovalDecision(t, "APPROVE")}
                    />
                  </View>
                  <View style={{ flex: 1 }}>
                    <SocionButton
                      theme={theme}
                      variant="danger"
                      loading={busyId === t.id}
                      label="Reject"
                      onPress={() => void handleApprovalDecision(t, "REJECT")}
                    />
                  </View>
                </View>
              </View>
            ))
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
            campaigns.map((c) => (
              <View
                key={c.id}
                style={[styles.listItem, { borderColor: theme.border, backgroundColor: theme.surfaceMuted }]}
              >
                <View style={styles.rowBetween}>
                  <Text style={[styles.itemTitle, { color: theme.textPrimary }]}>
                    {c.name || "Untitled Campaign"}
                  </Text>
                  <SocionBadge theme={theme} label={c.status || "ACTIVE"} tone="primary" />
                </View>
                {typeof c.budget_cents === "number" ? (
                  <Text style={[styles.itemSub, { color: theme.textMuted }]}>
                    Budget: ${(c.budget_cents / 100).toLocaleString()}
                  </Text>
                ) : null}
              </View>
            ))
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
        </SocionCard>
      ) : null}

      {subTab === "channels" ? (
        <SocionCard theme={theme}>
          <SocionSectionHeader
            theme={theme}
            title="Connected Channels (OAuth)"
            subtitle="Connect or monitor social & analytics integrations"
          />
          {providers.map((p) => {
            const connected = p.connections?.some((c) => c.status === "CONNECTED");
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
                {!connected ? (
                  <SocionButton
                    theme={theme}
                    variant="outline"
                    loading={busyId === p.provider_key}
                    label={`Connect ${p.name}`}
                    onPress={() => void handleConnectProvider(p.provider_key)}
                  />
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
