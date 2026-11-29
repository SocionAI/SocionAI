/**
 * Campaigns screen — mobile campaign summary & paginated campaign monitor.
 */
import React, { useEffect, useState } from "react";
import {
  ActivityIndicator,
  Alert,
  FlatList,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from "react-native";
import { apiGet } from "../../src/services/apiClient";

interface MobileCampaignSummary {
  id: string;
  code: string;
  name: string;
  objective: string;
  status: string;
  planned_budget_cents: number;
  actual_spend_cents: number;
  currency: string;
  channels_count: number;
}

export default function CampaignsScreen() {
  const [items, setItems] = useState<MobileCampaignSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [page, setPage] = useState(1);

  async function loadCampaigns(targetPage: number) {
    setLoading(true);
    try {
      const data = await apiGet<MobileCampaignSummary[]>(
        `/api/v1/campaigns?page=${targetPage}&page_size=10&sort_by=created_at&sort_order=desc`,
      );
      setItems(Array.isArray(data) ? data : []);
      setPage(targetPage);
    } catch {
      Alert.alert("Error", "Could not load campaigns.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadCampaigns(1);
  }, []);

  return (
    <View style={styles.container}>
      <View style={styles.headerRow}>
        <Text style={styles.heading}>Campaigns</Text>
        <TouchableOpacity
          style={styles.refreshBtn}
          onPress={() => void loadCampaigns(page)}
        >
          <Text style={styles.refreshText}>Refresh</Text>
        </TouchableOpacity>
      </View>

      {loading ? (
        <ActivityIndicator size="large" color="#E32200" style={styles.loader} />
      ) : (
        <FlatList
          data={items}
          keyExtractor={(item) => item.id}
          ListEmptyComponent={
            <Text style={styles.empty}>No active or planned campaigns found.</Text>
          }
          renderItem={({ item }) => (
            <View style={styles.card}>
              <View style={styles.cardHeader}>
                <Text style={styles.code}>{item.code}</Text>
                <Text style={styles.badge}>{item.status}</Text>
              </View>
              <Text style={styles.title}>{item.name}</Text>
              <Text style={styles.meta}>
                Objective: {item.objective} · Channels: {item.channels_count}
              </Text>
              <Text style={styles.budget}>
                Budget: {(item.actual_spend_cents / 100).toFixed(2)} /{" "}
                {(item.planned_budget_cents / 100).toFixed(2)} {item.currency}
              </Text>
            </View>
          )}
        />
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#100D08", padding: 16 },
  headerRow: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    marginBottom: 12,
  },
  heading: { color: "#FFFFFF", fontSize: 20, fontWeight: "700" },
  refreshBtn: {
    backgroundColor: "#E32200",
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: 6,
  },
  refreshText: { color: "#FFFFFF", fontSize: 12, fontWeight: "700" },
  loader: { marginTop: 32 },
  empty: { color: "#FBEEDB", textAlign: "center", marginTop: 32 },
  card: {
    backgroundColor: "#1C1712",
    borderRadius: 8,
    padding: 14,
    marginBottom: 10,
    borderWidth: 1,
    borderColor: "#332B24",
  },
  cardHeader: {
    flexDirection: "row",
    justifyContent: "space-between",
    marginBottom: 4,
  },
  code: { color: "#FF9408", fontSize: 11, fontWeight: "700" },
  badge: { color: "#FBEEDB", fontSize: 11, fontWeight: "700" },
  title: { color: "#FFFFFF", fontSize: 16, fontWeight: "700", marginBottom: 4 },
  meta: { color: "#CFC4B4", fontSize: 12 },
  budget: { color: "#FF9408", fontSize: 12, marginTop: 6, fontWeight: "600" },
});
