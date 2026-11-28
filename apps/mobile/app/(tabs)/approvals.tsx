/**
 * Approvals screen — approval task queue with approve/reject actions.
 */
import React, { useEffect, useState } from "react";
import {
  View,
  Text,
  StyleSheet,
  FlatList,
  TouchableOpacity,
  ActivityIndicator,
  Alert,
} from "react-native";
import { apiGet, apiPost } from "../../src/services/apiClient";

interface ApprovalTask {
  id: string;
  content_title: string;
  workflow_name: string;
  stage_name: string;
  assigned_at: string;
  approval_status: string | null;
}

interface ApprovalTasksResponse {
  tasks: ApprovalTask[];
  total: number;
}

export default function ApprovalsScreen() {
  const [tasks, setTasks] = useState<ApprovalTask[]>([]);
  const [loading, setLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState<string | null>(null);

  async function loadTasks() {
    setLoading(true);
    try {
      const data = await apiGet<ApprovalTasksResponse>(
        "/api/v1/approvals/tasks",
      );
      setTasks(data.tasks);
    } catch {
      Alert.alert("Error", "Could not load approval tasks.");
    } finally {
      setLoading(false);
    }
  }

  async function act(
    instanceId: string,
    action: "approve" | "reject",
    taskId: string,
  ) {
    setActionLoading(taskId);
    try {
      await apiPost(`/api/v1/approvals/instances/${instanceId}/act`, {
        action,
        comment: action === "reject" ? "Rejected via mobile" : undefined,
      });
      await loadTasks();
    } catch {
      Alert.alert("Error", `Failed to ${action} content.`);
    } finally {
      setActionLoading(null);
    }
  }

  useEffect(() => {
    void loadTasks();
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
        data={tasks}
        keyExtractor={(item) => item.id}
        contentContainerStyle={styles.list}
        ListEmptyComponent={
          <View style={styles.center}>
            <Text style={styles.emptyText}>No pending approvals.</Text>
          </View>
        }
        renderItem={({ item }) => (
          <View style={styles.card}>
            <Text style={styles.cardTitle} numberOfLines={2}>
              {item.content_title}
            </Text>
            <Text style={styles.cardMeta}>
              {item.workflow_name} → {item.stage_name}
            </Text>
            <View style={styles.actions}>
              <TouchableOpacity
                style={[styles.btn, styles.approveBtn]}
                disabled={actionLoading === item.id}
                onPress={() => void act(item.id, "approve", item.id)}
              >
                {actionLoading === item.id ? (
                  <ActivityIndicator color="#fff" size="small" />
                ) : (
                  <Text style={styles.btnText}>Approve</Text>
                )}
              </TouchableOpacity>
              <TouchableOpacity
                style={[styles.btn, styles.rejectBtn]}
                disabled={actionLoading === item.id}
                onPress={() => void act(item.id, "reject", item.id)}
              >
                <Text style={styles.btnText}>Reject</Text>
              </TouchableOpacity>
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
  list: { padding: 16, gap: 12, paddingBottom: 32 },
  card: {
    backgroundColor: "#1e293b",
    borderRadius: 10,
    padding: 16,
    gap: 8,
  },
  cardTitle: { fontSize: 15, fontWeight: "600", color: "#f1f5f9" },
  cardMeta: { fontSize: 12, color: "#64748b" },
  actions: { flexDirection: "row", gap: 10, marginTop: 4 },
  btn: { flex: 1, padding: 10, borderRadius: 6, alignItems: "center" },
  approveBtn: { backgroundColor: "#16a34a" },
  rejectBtn: { backgroundColor: "#dc2626" },
  btnText: { color: "#fff", fontWeight: "600", fontSize: 13 },
  emptyText: { color: "#64748b", fontSize: 15 },
});
