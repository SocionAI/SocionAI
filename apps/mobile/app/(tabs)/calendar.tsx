/**
 * Calendar screen — upcoming scheduled posts.
 */
import React, { useEffect, useState } from "react";
import {
  View,
  Text,
  StyleSheet,
  FlatList,
  ActivityIndicator,
} from "react-native";
import { apiGet } from "../../src/services/apiClient";

interface CalendarItem {
  id: string;
  content_title: string;
  scheduled_at: string;
  platforms: string[];
  status: string;
}

interface CalendarResponse {
  items: CalendarItem[];
  total: number;
}

function formatDate(iso: string): string {
  try {
    return new Date(iso).toLocaleString("en-US", {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return iso;
  }
}

export default function CalendarScreen() {
  const [items, setItems] = useState<CalendarItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiGet<CalendarResponse>(
      "/api/v1/publishing/calendar?page=1&page_size=30",
    )
      .then((data) => setItems(data.items))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <View style={styles.center}>
        <ActivityIndicator color="#3b82f6" />
      </View>
    );
  }

  return (
    <View style={styles.root}>
      <FlatList
        data={items}
        keyExtractor={(item) => item.id}
        contentContainerStyle={styles.list}
        ListEmptyComponent={
          <View style={styles.center}>
            <Text style={styles.emptyText}>No scheduled posts.</Text>
          </View>
        }
        renderItem={({ item }) => (
          <View style={styles.card}>
            <View style={styles.dateColumn}>
              <Text style={styles.dateText}>{formatDate(item.scheduled_at)}</Text>
            </View>
            <View style={styles.infoColumn}>
              <Text style={styles.cardTitle} numberOfLines={2}>
                {item.content_title}
              </Text>
              <Text style={styles.cardMeta}>
                {item.platforms.join(" · ")} ·{" "}
                <Text
                  style={
                    item.status === "scheduled"
                      ? styles.statusScheduled
                      : styles.statusOther
                  }
                >
                  {item.status}
                </Text>
              </Text>
            </View>
          </View>
        )}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: "#0f172a" },
  center: { flex: 1, justifyContent: "center", alignItems: "center", padding: 24 },
  list: { padding: 16, gap: 10, paddingBottom: 32 },
  card: {
    flexDirection: "row",
    backgroundColor: "#1e293b",
    borderRadius: 10,
    padding: 14,
    gap: 12,
  },
  dateColumn: { justifyContent: "center", minWidth: 90 },
  dateText: { fontSize: 11, color: "#60a5fa", fontWeight: "600" },
  infoColumn: { flex: 1, gap: 4 },
  cardTitle: { fontSize: 14, fontWeight: "600", color: "#f1f5f9" },
  cardMeta: { fontSize: 12, color: "#64748b" },
  statusScheduled: { color: "#34d399" },
  statusOther: { color: "#f59e0b" },
  emptyText: { color: "#64748b", fontSize: 15 },
});
