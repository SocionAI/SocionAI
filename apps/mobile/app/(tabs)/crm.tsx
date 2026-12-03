/**
 * Mobile CRM Summary, Leads, Contacts & Activities Screen (Prompt 35).
 */
import type { CrmActivityDTO, CrmAnalyticsDTO, CrmLeadDTO } from "@damco/ts-types";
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

export default function MobileCrmScreen() {
  const [section, setSection] = useState<"leads" | "activities">("leads");
  const [analytics, setAnalytics] = useState<CrmAnalyticsDTO | null>(null);
  const [leads, setLeads] = useState<CrmLeadDTO[]>([]);
  const [activities, setActivities] = useState<CrmActivityDTO[]>([]);
  const [loading, setLoading] = useState(true);

  async function loadCrm() {
    setLoading(true);
    try {
      const [stats, leadRows, actRows] = await Promise.all([
        apiGet<CrmAnalyticsDTO>("/api/v1/crm/analytics"),
        apiGet<CrmLeadDTO[]>("/api/v1/crm/leads?page=1&page_size=10&sort_by=created_at&sort_order=desc"),
        apiGet<CrmActivityDTO[]>("/api/v1/crm/activities?page=1&page_size=10&sort_by=created_at&sort_order=desc"),
      ]);
      setAnalytics(stats);
      setLeads(Array.isArray(leadRows) ? leadRows : []);
      setActivities(Array.isArray(actRows) ? actRows : []);
    } catch {
      Alert.alert("CRM", "Could not load CRM data.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadCrm();
  }, []);

  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.content}>
      <View style={styles.headerRow}>
        <Text style={styles.heading}>CRM & Pipeline</Text>
        <TouchableOpacity style={styles.refreshBtn} onPress={() => void loadCrm()}>
          <Text style={styles.refreshText}>Refresh</Text>
        </TouchableOpacity>
      </View>

      {analytics ? (
        <View style={styles.kpiRow}>
          <View style={styles.kpiCard}>
            <Text style={styles.kpiLabel}>Contacts</Text>
            <Text style={styles.kpiVal}>{analytics.total_contacts}</Text>
          </View>
          <View style={styles.kpiCard}>
            <Text style={styles.kpiLabel}>Leads</Text>
            <Text style={styles.kpiVal}>{analytics.total_leads}</Text>
          </View>
          <View style={styles.kpiCard}>
            <Text style={styles.kpiLabel}>Pipeline</Text>
            <Text style={styles.kpiVal}>${(analytics.pipeline_value_cents / 100).toFixed(0)}</Text>
          </View>
        </View>
      ) : null}

      <View style={styles.switchRow}>
        {(["leads", "activities"] as const).map((tab) => (
          <TouchableOpacity
            key={tab}
            style={[styles.switchBtn, section === tab && styles.switchBtnActive]}
            onPress={() => setSection(tab)}
          >
            <Text style={[styles.switchText, section === tab && styles.switchTextActive]}>
              {tab === "leads" ? "Leads" : "Tasks & Activities"}
            </Text>
          </TouchableOpacity>
        ))}
      </View>

      {loading ? (
        <ActivityIndicator size="large" color="#E32200" style={styles.loader} />
      ) : section === "leads" ? (
        leads.length > 0 ? (
          leads.map((ld) => (
            <View key={ld.id} style={styles.card}>
              <Text style={styles.cardTitle}>{ld.full_name}</Text>
              <Text style={styles.cardMeta}>
                {ld.source_key} · Score: {ld.lead_score}/100 · {ld.status}
              </Text>
            </View>
          ))
        ) : (
          <Text style={styles.empty}>No leads captured yet.</Text>
        )
      ) : activities.length > 0 ? (
        activities.map((act) => (
          <View key={act.id} style={styles.card}>
            <Text style={styles.cardTitle}>{act.title}</Text>
            <Text style={styles.cardMeta}>
              {act.activity_type} · {act.priority} · {act.status}
            </Text>
          </View>
        ))
      ) : (
        <Text style={styles.empty}>No CRM tasks scheduled.</Text>
      )}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#100D08" },
  content: { padding: 16, gap: 12 },
  headerRow: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  heading: { color: "#FFFFFF", fontSize: 20, fontWeight: "700" },
  refreshBtn: { backgroundColor: "#E32200", paddingHorizontal: 12, paddingVertical: 6, borderRadius: 6 },
  refreshText: { color: "#FFFFFF", fontSize: 12, fontWeight: "700" },
  kpiRow: { flexDirection: "row", gap: 8 },
  kpiCard: { flex: 1, backgroundColor: "#1C1712", borderRadius: 8, padding: 10, borderWidth: 1, borderColor: "#332B24" },
  kpiLabel: { color: "#FBEEDB", fontSize: 11 },
  kpiVal: { color: "#FFFFFF", fontSize: 16, fontWeight: "800", marginTop: 2 },
  switchRow: { flexDirection: "row", gap: 8 },
  switchBtn: { flex: 1, paddingVertical: 8, borderRadius: 6, borderWidth: 1, borderColor: "#332B24", alignItems: "center" },
  switchBtnActive: { backgroundColor: "#E32200", borderColor: "#E32200" },
  switchText: { color: "#FBEEDB", fontSize: 12, fontWeight: "700" },
  switchTextActive: { color: "#FFFFFF" },
  loader: { marginTop: 24 },
  card: { backgroundColor: "#1C1712", borderRadius: 8, padding: 12, borderWidth: 1, borderColor: "#332B24" },
  cardTitle: { color: "#FFFFFF", fontSize: 14, fontWeight: "700" },
  cardMeta: { color: "#FBEEDB", fontSize: 12, marginTop: 4 },
  empty: { color: "#FBEEDB", textAlign: "center", marginTop: 24 },
});
