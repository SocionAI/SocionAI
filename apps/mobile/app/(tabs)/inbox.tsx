/**
 * Unified Inbox screen — conversations from all platforms.
 */
import React, { useEffect, useState } from "react";
import {
  View,
  Text,
  StyleSheet,
  FlatList,
  TouchableOpacity,
  ActivityIndicator,
} from "react-native";
import { apiGet } from "../../src/services/apiClient";

interface InboxConversation {
  id: string;
  platform: string;
  customer_display_name: string;
  last_message_preview: string;
  status: string;
  unread_count: number;
  updated_at: string;
}

interface InboxResponse {
  conversations: InboxConversation[];
  total: number;
  unread_total: number;
}

const PLATFORM_COLORS: Record<string, string> = {
  facebook: "#1877f2",
  instagram: "#e1306c",
  linkedin: "#0a66c2",
  twitter: "#1da1f2",
  x: "#1da1f2",
  whatsapp: "#25d366",
  google_business_profile: "#4285f4",
  youtube: "#ff0000",
  default: "#64748b",
};

export default function InboxScreen() {
  const [conversations, setConversations] = useState<InboxConversation[]>([]);
  const [loading, setLoading] = useState(true);

  async function loadConversations() {
    setLoading(true);
    try {
      const data = await apiGet<InboxResponse>(
        "/api/v1/inbox/conversations?page=1&page_size=30",
      );
      setConversations(data.conversations);
    } catch {
      // silent — show empty state
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadConversations();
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
        data={conversations}
        keyExtractor={(item) => item.id}
        contentContainerStyle={styles.list}
        ListEmptyComponent={
          <View style={styles.center}>
            <Text style={styles.emptyText}>No conversations yet.</Text>
          </View>
        }
        renderItem={({ item }) => {
          const platformColor =
            PLATFORM_COLORS[item.platform] ?? PLATFORM_COLORS["default"] ?? "#64748b";
          return (
            <TouchableOpacity style={styles.card}>
              <View style={[styles.platformBadge, { backgroundColor: platformColor }]}>
                <Text style={styles.platformLabel}>
                  {item.platform.toUpperCase().slice(0, 2)}
                </Text>
              </View>
              <View style={styles.cardBody}>
                <View style={styles.cardRow}>
                  <Text style={styles.name} numberOfLines={1}>
                    {item.customer_display_name}
                  </Text>
                  {item.unread_count > 0 && (
                    <View style={styles.badge}>
                      <Text style={styles.badgeText}>{item.unread_count}</Text>
                    </View>
                  )}
                </View>
                <Text style={styles.preview} numberOfLines={2}>
                  {item.last_message_preview}
                </Text>
              </View>
            </TouchableOpacity>
          );
        }}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: "#0f172a" },
  center: { flex: 1, justifyContent: "center", alignItems: "center", padding: 24 },
  list: { padding: 12, gap: 10, paddingBottom: 32 },
  card: {
    flexDirection: "row",
    backgroundColor: "#1e293b",
    borderRadius: 10,
    padding: 12,
    gap: 12,
    alignItems: "flex-start",
  },
  platformBadge: {
    width: 36,
    height: 36,
    borderRadius: 18,
    justifyContent: "center",
    alignItems: "center",
  },
  platformLabel: { color: "#fff", fontWeight: "700", fontSize: 11 },
  cardBody: { flex: 1, gap: 4 },
  cardRow: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  name: { fontSize: 14, fontWeight: "600", color: "#f1f5f9", flex: 1 },
  preview: { fontSize: 12, color: "#94a3b8", lineHeight: 17 },
  badge: { backgroundColor: "#2563eb", borderRadius: 10, paddingHorizontal: 6, paddingVertical: 2, marginLeft: 8 },
  badgeText: { color: "#fff", fontSize: 11, fontWeight: "700" },
  emptyText: { color: "#64748b", fontSize: 15 },
});
