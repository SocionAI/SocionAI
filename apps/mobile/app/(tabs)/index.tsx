/**
 * Mobile Dashboard — KPIs from /api/v1/platform/dashboard/customer.
 */
import React, { useEffect, useState } from "react";
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  ActivityIndicator,
  TouchableOpacity,
} from "react-native";
import { apiGet } from "../../src/services/apiClient";
import { EnvironmentPill } from "../../src/components/EnvironmentPill";
import { useMobileSessionStore } from "../../src/store/session";

interface DashboardKPIs {
  connected_accounts: number;
  scheduled_posts: number;
  pending_approvals: number;
  unread_conversations: number;
  posts_published_this_month: number;
  avg_engagement_rate: number;
}

interface KPICardProps {
  label: string;
  value: string | number;
  accent?: string;
}

function KPICard({ label, value, accent = "#3b82f6" }: KPICardProps) {
  return (
    <View style={[styles.card, { borderTopColor: accent }]}>
      <Text style={styles.cardValue}>{value}</Text>
      <Text style={styles.cardLabel}>{label}</Text>
    </View>
  );
}

export default function DashboardScreen() {
  const accessToken = useMobileSessionStore((s) => s.accessToken);
  const [kpis, setKpis] = useState<DashboardKPIs | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    if (!accessToken) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const data = await apiGet<DashboardKPIs>(
        "/api/v1/platform/dashboard/customer",
      );
      setKpis(data);
    } catch {
      setError("Could not load dashboard. Check your connection.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (accessToken) {
      void load();
    } else {
      setLoading(false);
    }
  }, [accessToken]);

  return (
    <ScrollView style={styles.root} contentContainerStyle={styles.content}>
      <View style={styles.header}>
        <Text style={styles.heading}>Dashboard</Text>
        <EnvironmentPill />
      </View>
      {loading && <ActivityIndicator color="#3b82f6" style={styles.spinner} />}
      {error && (
        <View style={styles.errorBox}>
          <Text style={styles.errorText}>{error}</Text>
          <TouchableOpacity onPress={load} style={styles.retryBtn}>
            <Text style={styles.retryText}>Retry</Text>
          </TouchableOpacity>
        </View>
      )}
      {kpis && (
        <View style={styles.grid}>
          <KPICard
            label="Connected Accounts"
            value={kpis.connected_accounts}
            accent="#10b981"
          />
          <KPICard
            label="Scheduled Posts"
            value={kpis.scheduled_posts}
            accent="#3b82f6"
          />
          <KPICard
            label="Pending Approvals"
            value={kpis.pending_approvals}
            accent="#f59e0b"
          />
          <KPICard
            label="Unread Messages"
            value={kpis.unread_conversations}
            accent="#8b5cf6"
          />
          <KPICard
            label="Published This Month"
            value={kpis.posts_published_this_month}
            accent="#06b6d4"
          />
          <KPICard
            label="Avg. Engagement"
            value={`${(kpis.avg_engagement_rate * 100).toFixed(1)}%`}
            accent="#ec4899"
          />
        </View>
      )}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: "#0f172a" },
  content: { padding: 16, paddingBottom: 32 },
  header: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    marginBottom: 20,
  },
  heading: { fontSize: 22, fontWeight: "700", color: "#f8fafc" },
  spinner: { marginTop: 40 },
  errorBox: {
    backgroundColor: "#1e293b",
    borderRadius: 8,
    padding: 16,
    alignItems: "center",
    gap: 12,
  },
  errorText: { color: "#f87171", textAlign: "center" },
  retryBtn: {
    backgroundColor: "#1d4ed8",
    paddingHorizontal: 20,
    paddingVertical: 8,
    borderRadius: 6,
  },
  retryText: { color: "#fff", fontWeight: "600" },
  grid: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 12,
    justifyContent: "space-between",
  },
  card: {
    backgroundColor: "#1e293b",
    borderTopWidth: 3,
    borderRadius: 8,
    padding: 16,
    width: "47%",
    minHeight: 90,
    justifyContent: "center",
  },
  cardValue: { fontSize: 26, fontWeight: "700", color: "#f1f5f9", marginBottom: 4 },
  cardLabel: { fontSize: 12, color: "#94a3b8" },
});
