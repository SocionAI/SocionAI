/**
 * Mobile Analytics & BI Summary Screen (Prompt 34).
 */
import type { UnifiedDashboardResponse } from "@damco/ts-types";
import React, { useEffect, useState } from "react";
import {
  ActivityIndicator,
  Alert,
  ScrollView,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from "react-native";
import { apiGet } from "../../src/services/apiClient";

export default function MobileAnalyticsScreen() {
  const [preset, setPreset] = useState<"last_7d" | "last_30d" | "last_90d">("last_30d");
  const [data, setData] = useState<UnifiedDashboardResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  async function loadAnalytics(selectedPreset: "last_7d" | "last_30d" | "last_90d") {
    setLoading(true);
    try {
      const payload = await apiGet<UnifiedDashboardResponse>(
        `/api/v1/analytics/dashboard?preset=${selectedPreset}&timezone_name=UTC`,
      );
      setData(payload);
    } catch {
      Alert.alert("Analytics", "Could not load consolidated analytics.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadAnalytics(preset);
  }, [preset]);

  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.content}>
      <View style={styles.headerRow}>
        <Text style={styles.heading}>Analytics & BI</Text>
        <View style={styles.presetRow}>
          {(["last_7d", "last_30d", "last_90d"] as const).map((p) => (
            <TouchableOpacity
              key={p}
              style={[styles.presetBtn, preset === p && styles.presetBtnActive]}
              onPress={() => setPreset(p)}
            >
              <Text style={[styles.presetText, preset === p && styles.presetTextActive]}>
                {p.replace("last_", "").toUpperCase()}
              </Text>
            </TouchableOpacity>
          ))}
        </View>
      </View>

      {loading ? (
        <ActivityIndicator size="large" color="#E32200" style={styles.loader} />
      ) : data ? (
        <View style={styles.grid}>
          {data.cards.slice(0, 10).map((card) => (
            <View key={card.metric_key} style={styles.card}>
              <Text style={styles.cardLabel}>{card.display_name}</Text>
              <Text style={styles.cardValue}>
                {card.value !== null && card.value !== undefined
                  ? String(card.value)
                  : card.availability_status}
              </Text>
              {card.status_reason ? (
                <Text style={styles.cardNote}>{card.status_reason}</Text>
              ) : null}
            </View>
          ))}
        </View>
      ) : (
        <Text style={styles.empty}>No analytics telemetry available yet.</Text>
      )}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#FAF8F5" },
  content: { padding: 16 },
  headerRow: { marginBottom: 14 },
  heading: { fontSize: 22, fontWeight: "700", color: "#100D08", marginBottom: 8 },
  presetRow: { flexDirection: "row", gap: 8 },
  presetBtn: {
    borderWidth: 1,
    borderColor: "#E5DDD2",
    backgroundColor: "#FFFFFF",
    paddingHorizontal: 10,
    paddingVertical: 6,
    borderRadius: 6,
  },
  presetBtnActive: { backgroundColor: "#E32200", borderColor: "#E32200" },
  presetText: { fontSize: 12, fontWeight: "700", color: "#100D08" },
  presetTextActive: { color: "#FFFFFF" },
  loader: { marginTop: 32 },
  grid: { gap: 10 },
  card: {
    borderWidth: 1,
    borderColor: "#E5DDD2",
    backgroundColor: "#FFFFFF",
    borderRadius: 10,
    padding: 12,
  },
  cardLabel: { fontSize: 12, fontWeight: "700", color: "#5C5147", textTransform: "uppercase" },
  cardValue: { fontSize: 20, fontWeight: "800", color: "#100D08", marginTop: 4 },
  cardNote: { fontSize: 11, color: "#6E6256", marginTop: 4 },
  empty: { fontSize: 14, color: "#5C5147" },
});
