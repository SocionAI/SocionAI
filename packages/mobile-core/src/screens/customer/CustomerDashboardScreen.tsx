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
  const [score, setScore] = useState<MarketingScoreData | null>(null);
  const [readiness, setReadiness] = useState<ReadinessData | null>(null);
  const [pendingApprovals, setPendingApprovals] = useState<number>(0);
  const [postCount, setPostCount] = useState<number>(0);
  const [err, setErr] = useState<string | null>(null);
  const [verifyMsg, setVerifyMsg] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!session?.access_token) return;
    setErr(null);
    const opts = { accessToken: session.access_token, organizationId: activeOrgId };
    try {
      const [ov, sc, rd, ap, ps] = await Promise.allSettled([
        mobileApiRequest<OverviewData>(apiBaseUrl, "/api/v1/integrations/overview", opts),
        mobileApiRequest<MarketingScoreData>(apiBaseUrl, "/api/v1/analytics/marketing-score", opts),
        mobileApiRequest<ReadinessData>(apiBaseUrl, "/api/v1/integrations/setup-readiness", opts),
        mobileApiRequest<unknown[]>(
          apiBaseUrl,
          "/api/v1/approvals/tasks?category=pending_my_approval",
          opts,
        ),
        mobileApiRequest<unknown[]>(apiBaseUrl, "/api/v1/publishing/posts", opts),
      ]);
      if (ov.status === "fulfilled") setOverview(ov.value);
      if (sc.status === "fulfilled") setScore(sc.value);
      if (rd.status === "fulfilled") setReadiness(rd.value);
      if (ap.status === "fulfilled") setPendingApprovals(Array.isArray(ap.value) ? ap.value.length : 0);
      if (ps.status === "fulfilled") setPostCount(Array.isArray(ps.value) ? ps.value.length : 0);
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
      await mobileApiRequest(apiBaseUrl, "/api/v1/auth/resend-verification", {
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
      </View>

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
});
