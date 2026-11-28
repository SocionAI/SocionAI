/**
 * Accounts screen — connected social accounts + profile + notifications.
 */
import React, { useEffect, useState } from "react";
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  ActivityIndicator,
  TouchableOpacity,
  Alert,
} from "react-native";
import { apiGet } from "../../src/services/apiClient";
import { useMobileSessionStore } from "../../src/store/session";

interface ConnectedAccount {
  id: string;
  platform: string;
  account_name: string;
  connection_status: string;
  expires_at: string | null;
}

interface ConnectionsOverview {
  connected: number;
  expired: number;
  error: number;
  accounts: ConnectedAccount[];
}

const STATUS_COLOR: Record<string, string> = {
  active: "#10b981",
  connected: "#10b981",
  expired: "#f59e0b",
  error: "#ef4444",
  revoked: "#ef4444",
};

export default function AccountsScreen() {
  const [overview, setOverview] = useState<ConnectionsOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const { user, logout } = useMobileSessionStore();

  useEffect(() => {
    apiGet<ConnectionsOverview>("/api/v1/integrations/overview")
      .then((data) => setOverview(data))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  async function handleLogout() {
    Alert.alert("Sign Out", "Are you sure you want to sign out?", [
      { text: "Cancel", style: "cancel" },
      { text: "Sign Out", style: "destructive", onPress: () => void logout() },
    ]);
  }

  return (
    <ScrollView style={styles.root} contentContainerStyle={styles.content}>
      {user && (
        <View style={styles.profileCard}>
          <View style={styles.avatar}>
            <Text style={styles.avatarText}>
              {(user.full_name ?? user.email)[0]?.toUpperCase() ?? "U"}
            </Text>
          </View>
          <View style={styles.profileInfo}>
            <Text style={styles.profileName}>{user.full_name}</Text>
            <Text style={styles.profileEmail}>{user.email}</Text>
            {user.platform_role && (
              <Text style={styles.rolePill}>{user.platform_role}</Text>
            )}
          </View>
        </View>
      )}

      <Text style={styles.sectionTitle}>Connected Accounts</Text>
      {loading && <ActivityIndicator color="#3b82f6" style={styles.spinner} />}
      {overview && (
        <>
          <View style={styles.summaryRow}>
            <SumBadge label="Active" value={overview.connected} color="#10b981" />
            <SumBadge label="Expired" value={overview.expired} color="#f59e0b" />
            <SumBadge label="Error" value={overview.error} color="#ef4444" />
          </View>
          {overview.accounts.map((acc) => (
            <View key={acc.id} style={styles.accountCard}>
              <View
                style={[
                  styles.statusDot,
                  {
                    backgroundColor:
                      STATUS_COLOR[acc.connection_status] ?? "#64748b",
                  },
                ]}
              />
              <View style={styles.accountInfo}>
                <Text style={styles.accountName}>{acc.account_name}</Text>
                <Text style={styles.accountPlatform}>
                  {acc.platform.replace(/_/g, " ")}
                </Text>
              </View>
              <Text style={styles.accountStatus}>{acc.connection_status}</Text>
            </View>
          ))}
        </>
      )}

      <TouchableOpacity style={styles.logoutBtn} onPress={handleLogout}>
        <Text style={styles.logoutText}>Sign Out</Text>
      </TouchableOpacity>
    </ScrollView>
  );
}

function SumBadge({
  label,
  value,
  color,
}: {
  label: string;
  value: number;
  color: string;
}) {
  return (
    <View style={[styles.sumBadge, { borderColor: color }]}>
      <Text style={[styles.sumValue, { color }]}>{value}</Text>
      <Text style={styles.sumLabel}>{label}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: "#0f172a" },
  content: { padding: 16, paddingBottom: 40 },
  profileCard: {
    flexDirection: "row",
    backgroundColor: "#1e293b",
    borderRadius: 12,
    padding: 16,
    gap: 14,
    alignItems: "center",
    marginBottom: 24,
  },
  avatar: {
    width: 52,
    height: 52,
    borderRadius: 26,
    backgroundColor: "#1d4ed8",
    justifyContent: "center",
    alignItems: "center",
  },
  avatarText: { color: "#fff", fontSize: 22, fontWeight: "700" },
  profileInfo: { flex: 1, gap: 2 },
  profileName: { fontSize: 16, fontWeight: "700", color: "#f1f5f9" },
  profileEmail: { fontSize: 13, color: "#94a3b8" },
  rolePill: {
    fontSize: 11,
    color: "#60a5fa",
    backgroundColor: "#1e3a5f",
    paddingHorizontal: 8,
    paddingVertical: 2,
    borderRadius: 4,
    alignSelf: "flex-start",
    marginTop: 4,
  },
  sectionTitle: {
    fontSize: 16,
    fontWeight: "700",
    color: "#f1f5f9",
    marginBottom: 12,
  },
  spinner: { marginVertical: 20 },
  summaryRow: { flexDirection: "row", gap: 10, marginBottom: 16 },
  sumBadge: {
    flex: 1,
    borderWidth: 1,
    borderRadius: 8,
    padding: 10,
    alignItems: "center",
  },
  sumValue: { fontSize: 22, fontWeight: "700" },
  sumLabel: { fontSize: 11, color: "#94a3b8", marginTop: 2 },
  accountCard: {
    flexDirection: "row",
    backgroundColor: "#1e293b",
    borderRadius: 8,
    padding: 12,
    gap: 10,
    alignItems: "center",
    marginBottom: 8,
  },
  statusDot: { width: 10, height: 10, borderRadius: 5 },
  accountInfo: { flex: 1 },
  accountName: { fontSize: 14, fontWeight: "600", color: "#f1f5f9" },
  accountPlatform: { fontSize: 12, color: "#64748b", textTransform: "capitalize" },
  accountStatus: { fontSize: 12, color: "#64748b", textTransform: "capitalize" },
  logoutBtn: {
    backgroundColor: "#7f1d1d",
    borderRadius: 8,
    padding: 14,
    alignItems: "center",
    marginTop: 32,
  },
  logoutText: { color: "#fca5a5", fontWeight: "700", fontSize: 15 },
});
