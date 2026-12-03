/**
 * Mobile SEO & SMO Summary Screen (Prompt 36).
 */
import type { SeoDashboardDTO } from "@damco/ts-types";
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

export default function MobileSeoScreen() {
  const [preset, setPreset] = useState<"last_7d" | "last_30d" | "last_90d">("last_30d");
  const [data, setData] = useState<SeoDashboardDTO | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  async function loadSeo(selectedPreset: "last_7d" | "last_30d" | "last_90d") {
    setLoading(true);
    try {
      const payload = await apiGet<SeoDashboardDTO>(
        `/api/v1/seo/dashboard?preset=${selectedPreset}&timezone_name=UTC`,
      );
      setData(payload);
    } catch {
      Alert.alert("SEO & SMO", "Could not load SEO & SMO summary.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadSeo(preset);
  }, [preset]);

  const k = data?.kpis;

  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.content}>
      <View style={styles.headerRow}>
        <Text style={styles.heading}>SEO & SMO</Text>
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
      ) : k ? (
        <View style={styles.grid}>
          <View style={styles.card}>
            <Text style={styles.cardLabel}>Websites Monitored</Text>
            <Text style={styles.cardValue}>{k.websites_monitored}</Text>
          </View>
          <View style={styles.card}>
            <Text style={styles.cardLabel}>Heuristic Site Health</Text>
            <Text style={styles.cardValue}>
              {k.avg_site_health_score !== null ? `${k.avg_site_health_score}/100` : "Not Audited"}
            </Text>
          </View>
          <View style={styles.card}>
            <Text style={styles.cardLabel}>Critical Issues / Open Recs</Text>
            <Text style={styles.cardValue}>
              {k.critical_issues} / {k.open_recommendations}
            </Text>
          </View>
          <View style={styles.card}>
            <Text style={styles.cardLabel}>Search Clicks ({k.search_availability_status})</Text>
            <Text style={styles.cardValue}>
              {k.search_clicks !== null ? String(k.search_clicks) : "Unavailable"}
            </Text>
          </View>
          <View style={styles.card}>
            <Text style={styles.cardLabel}>SMO Health ({k.social_availability_status})</Text>
            <Text style={styles.cardValue}>
              {k.social_profile_health_score !== null
                ? `${k.social_profile_health_score}/100`
                : "Unavailable"}
            </Text>
          </View>
        </View>
      ) : (
        <Text style={styles.empty}>No SEO & SMO data available yet.</Text>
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
  empty: { fontSize: 14, color: "#5C5147" },
});
