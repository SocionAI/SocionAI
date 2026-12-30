import React, { useCallback, useEffect, useState } from "react";
import { ScrollView, StyleSheet, Text, TouchableOpacity, View } from "react-native";
import { MobileApiError, mobileApiRequest } from "../../apiClient";
import {
  SocionBadge,
  SocionButton,
  SocionCard,
  SocionSectionHeader,
  SocionStatCard,
  SocionStatusBanner,
} from "../../components/MobileUiPrimitives";
import { useCustomerMobile } from "../../customerSession";

interface OverviewData {
  summary?: {
    connected_accounts_count?: number;
    healthy_connections_count?: number;
    attention_required_count?: number;
  };
}

interface MarketingScoreData {
  overall_score?: number;
  grade?: string;
}

interface ReadinessData {
  readiness_pct?: number;
  completed_steps?: number;
  total_steps?: number;
  next_recommended_action?: string;
}

interface AgentStatusSnapshot {
  mode?: string;
  status?: string;
  last_run_at?: string | null;
  attention_items?: Array<{ id?: string; title?: string }>;
}

interface ConsolidatedDashboardSummary {
  connections_summary?: {
    connected_accounts_count?: number;
    healthy_connections_count?: number;
  };
  publishing?: {
    scheduled_count?: number;
    upcoming_schedules?: Array<{
      id: string;
      title: string;
      status?: string;
      scheduled_at_utc?: string | null;
    }>;
  };
  approvals?: {
    my_pending_tasks?: number;
  };
  inbox?: {
    open_conversations?: number;
    unread_messages?: number;
    urgent_items?: Array<{
      id: string;
      subject: string;
      platform?: string;
      unread_count?: number;
    }>;
  };
}

export function CustomerDashboardScreen({
  onNavigateTab,
}: {
  onNavigateTab?: (tab: "dashboard" | "studio" | "inbox" | "growth" | "account") => void;
}): React.ReactElement {
  const {
    apiBaseUrl,
    session,
    activeOrgId,
    setActiveOrgId,
    theme,
    pendingMutations,
    syncStatusMessage,
    syncOfflineQueue,
  } = useCustomerMobile();

  const [overview, setOverview] = useState<OverviewData | null>(null);
  const [summary, setSummary] = useState<ConsolidatedDashboardSummary | null>(null);
  const [score, setScore] = useState<MarketingScoreData | null>(null);
  const [readiness, setReadiness] = useState<ReadinessData | null>(null);
  const [agentState, setAgentState] = useState<AgentStatusSnapshot | null>(null);
  const [pendingApprovals, setPendingApprovals] = useState<number>(0);
  const [postCount, setPostCount] = useState<number>(0);
  const [err, setErr] = useState<string | null>(null);
  const [verifyMsg, setVerifyMsg] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!session?.access_token) return;
    setErr(null);
    const opts = { accessToken: session.access_token, organizationId: activeOrgId };
    try {
      const [sum, sc, rd, ag] = await Promise.allSettled([
        mobileApiRequest<ConsolidatedDashboardSummary>(
          apiBaseUrl,
          "/api/v1/platform/dashboard/customer",
          opts,
        ),
        mobileApiRequest<MarketingScoreData>(apiBaseUrl, "/api/v1/analytics/marketing-score", opts),
        mobileApiRequest<ReadinessData>(apiBaseUrl, "/api/v1/integrations/setup-readiness", opts),
        mobileApiRequest<AgentStatusSnapshot>(apiBaseUrl, "/api/v1/automations/agent/state", opts),
      ]);
      if (sum.status === "fulfilled" && sum.value) {
        setSummary(sum.value);
        setOverview({ summary: sum.value.connections_summary });
        setPendingApprovals(sum.value.approvals?.my_pending_tasks ?? 0);
        setPostCount(sum.value.publishing?.scheduled_count ?? 0);
      }
      if (sc.status === "fulfilled") setScore(sc.value);
      if (rd.status === "fulfilled") setReadiness(rd.value);
      if (ag.status === "fulfilled" && ag.value) setAgentState(ag.value);
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Unable to refresh dashboard.");
    }
  }, [apiBaseUrl, session?.access_token, activeOrgId]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleResendVerification = async () => {
    if (!session?.access_token) return;
    try {
      await mobileApiRequest(apiBaseUrl, "/api/v1/auth/verify-email/send", {
        method: "POST",
        accessToken: session.access_token,
      });
      setVerifyMsg("Verification email sent. Check your inbox.");
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Could not resend verification email.");
    }
  };

  const orgs = session?.organizations ?? [];
  const activeOrg = orgs.find((o) => o.organization_id === activeOrgId) ?? orgs[0];

  return (
    <ScrollView contentContainerStyle={styles.container}>
      {pendingMutations.length > 0 || syncStatusMessage ? (
        <SocionStatusBanner
          theme={theme}
          tone="warning"
          message={
            syncStatusMessage ??
            `${pendingMutations.length} offline action(s) waiting to sync.`
          }
          actionLabel={pendingMutations.length > 0 ? "Sync Now" : undefined}
          onAction={() => void syncOfflineQueue()}
        />
      ) : null}

      {session?.user && !session.user.is_verified ? (
        <SocionStatusBanner
          theme={theme}
          tone="info"
          message={verifyMsg ?? "Your email address is not yet verified."}
          actionLabel="Resend Verification"
          onAction={() => void handleResendVerification()}
        />
      ) : null}

      <SocionStatusBanner theme={theme} message={err} tone="error" />

      <SocionCard theme={theme}>
        <SocionSectionHeader
          theme={theme}
          title={activeOrg?.organization_name ?? "Customer Workspace"}
          subtitle={`${session?.user.full_name ?? ""} · ${activeOrg?.role ?? "MEMBER"}`}
          actionLabel="Refresh"
          onAction={() => void load()}
        />
        {orgs.length > 1 ? (
          <View style={styles.orgRow}>
            {orgs.map((org) => {
              const selected = org.organization_id === activeOrgId;
              return (
                <TouchableOpacity
                  key={org.organization_id}
                  onPress={() => setActiveOrgId(org.organization_id)}
                  style={[
                    styles.orgChip,
                    {
                      backgroundColor: selected ? theme.primarySoft : theme.surfaceMuted,
                      borderColor: selected ? theme.primary : theme.border,
                    },
                  ]}
                >
                  <Text
                    style={{
                      fontSize: 12,
                      fontWeight: "700",
                      color: selected ? theme.primary : theme.textSecondary,
                    }}
                  >
                    {org.organization_name}
                  </Text>
                </TouchableOpacity>
              );
            })}
          </View>
        ) : null}
      </SocionCard>

      <View style={styles.kpiGrid}>
        <SocionStatCard
          theme={theme}
          label="Marketing Score"
          value={score?.overall_score !== undefined ? `${score.overall_score}` : "—"}
          hint={score?.grade ? `Grade ${score.grade}` : "Live readiness"}
        />
        <SocionStatCard
          theme={theme}
          label="Connected Channels"
          value={`${overview?.summary?.connected_accounts_count ?? 0}`}
          hint={`${overview?.summary?.healthy_connections_count ?? 0} healthy`}
        />
        <SocionStatCard
          theme={theme}
          label="Scheduled & Draft Posts"
          value={`${postCount}`}
          hint="Publishing queue"
        />
        <SocionStatCard
          theme={theme}
          label="Pending Approvals"
          value={`${pendingApprovals}`}
          hint="Awaiting decision"
        />
        <SocionStatCard
          theme={theme}
          label="Unified Inbox"
          value={`${summary?.inbox?.open_conversations ?? 0}`}
          hint={`${summary?.inbox?.unread_messages ?? 0} unread`}
        />
      </View>

      <SocionCard theme={theme}>
        <SocionSectionHeader
          theme={theme}
          title="Upcoming Scheduled Posts"
          actionLabel="Studio"
          onAction={() => onNavigateTab?.("studio")}
        />
        {(summary?.publishing?.upcoming_schedules ?? []).length === 0 ? (
          <Text style={[styles.bodyText, { color: theme.textMuted }]}>
            No scheduled posts queued right now.
          </Text>
        ) : (
          (summary?.publishing?.upcoming_schedules ?? []).slice(0, 3).map((post) => (
            <View
              key={post.id}
              style={[
                styles.listRow,
                { borderColor: theme.border, backgroundColor: theme.surfaceMuted },
              ]}
            >
              <Text style={[styles.listTitle, { color: theme.textPrimary }]}>{post.title}</Text>
              <SocionBadge theme={theme} label={post.status ?? "SCHEDULED"} tone="primary" />
            </View>
          ))
        )}
      </SocionCard>

      <SocionCard theme={theme}>
        <SocionSectionHeader
          theme={theme}
          title="Priority Inbox Alerts"
          actionLabel="Inbox"
          onAction={() => onNavigateTab?.("inbox")}
        />
        {(summary?.inbox?.urgent_items ?? []).length === 0 ? (
          <Text style={[styles.bodyText, { color: theme.textMuted }]}>
            Inbox triage clear — zero open urgent threads.
          </Text>
        ) : (
          (summary?.inbox?.urgent_items ?? []).slice(0, 3).map((item) => (
            <View
              key={item.id}
              style={[
                styles.listRow,
                { borderColor: theme.border, backgroundColor: theme.surfaceMuted },
              ]}
            >
              <Text style={[styles.listTitle, { color: theme.textPrimary }]}>
                {item.subject}
              </Text>
              <SocionBadge
                theme={theme}
                label={`${item.unread_count ?? 0} unread`}
                tone="warning"
              />
            </View>
          ))
        )}
      </SocionCard>

      <SocionCard theme={theme}>
        <View style={styles.rowBetween}>
          <Text style={[styles.sectionTitle, { color: theme.textPrimary }]}>
            Marketing Agent Status (Read-Only)
          </Text>
          <SocionBadge
            theme={theme}
            tone={agentState?.status === "RUNNING" ? "success" : "neutral"}
            label={agentState?.status ?? "UNAVAILABLE"}
          />
        </View>
        <Text style={[styles.bodyText, { color: theme.textSecondary }]}>
          Mode: {agentState?.mode ?? "—"} · Attention items:{" "}
          {agentState?.attention_items?.length ?? 0}
          {agentState?.last_run_at ? ` · Last run: ${agentState.last_run_at}` : ""}
        </Text>
        <Text style={[styles.bodyText, { color: theme.textMuted }]}>
          Execution controls remain gated behind the Prompt 33 critical-finding audit.
        </Text>
      </SocionCard>

      <SocionCard theme={theme}>
        <View style={styles.rowBetween}>
          <Text style={[styles.sectionTitle, { color: theme.textPrimary }]}>
            Workspace Readiness
          </Text>
          <SocionBadge
            theme={theme}
            tone={(readiness?.readiness_pct ?? 0) >= 80 ? "success" : "primary"}
            label={`${readiness?.readiness_pct ?? 0}% Complete`}
          />
        </View>
        <Text style={[styles.bodyText, { color: theme.textSecondary }]}>
          {readiness?.next_recommended_action ??
            "Connect your social accounts, configure brand voice, and schedule your first campaign."}
        </Text>
        <View style={styles.quickActions}>
          <View style={{ flex: 1 }}>
            <SocionButton
              theme={theme}
              label="Open AI Studio & Publish"
              onPress={() => onNavigateTab?.("studio")}
            />
          </View>
          <View style={{ flex: 1 }}>
            <SocionButton
              theme={theme}
              variant="outline"
              label={`Approvals (${pendingApprovals})`}
              onPress={() => onNavigateTab?.("growth")}
            />
          </View>
        </View>
      </SocionCard>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: 16, gap: 14 },
  orgRow: { flexDirection: "row", flexWrap: "wrap", gap: 8, marginTop: 4 },
  orgChip: { borderWidth: 1, borderRadius: 999, paddingHorizontal: 12, paddingVertical: 6 },
  kpiGrid: { flexDirection: "row", flexWrap: "wrap", gap: 10 },
  rowBetween: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  sectionTitle: { fontSize: 15, fontWeight: "700" },
  bodyText: { fontSize: 13, lineHeight: 19 },
  quickActions: { flexDirection: "row", gap: 10, marginTop: 6 },
  listRow: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    borderWidth: 1,
    borderRadius: 8,
    paddingHorizontal: 10,
    paddingVertical: 8,
    gap: 8,
  },
  listTitle: { fontSize: 13, fontWeight: "600", flex: 1 },
});
