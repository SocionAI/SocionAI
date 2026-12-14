/**
 * Mobile Creative Studio & Brand Assets Screen (Prompt 37).
 * Uses Expo Router + nativeTheme tokens + secure mobile apiClient.
 */
import type {
  BrandAssetDTO,
  CreativeAnalyticsResponseDTO,
  CreativeDocumentDTO,
  CreativeUsageDashboardDTO,
  DesignTemplateDTO,
} from "@damco/ts-types";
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
import { apiGet, apiPost, paginatedRequest } from "../../src/services/apiClient";
import { nativeTokens, useNativeTheme } from "../../src/theme/nativeTheme";

type MobileCreativeTab = "summary" | "creatives" | "assets" | "templates";

export default function MobileCreativeStudioScreen() {
  const { colors } = useNativeTheme();
  const [tab, setTab] = useState<MobileCreativeTab>("summary");
  const [loading, setLoading] = useState<boolean>(true);
  const [usage, setUsage] = useState<CreativeUsageDashboardDTO | null>(null);
  const [analytics, setAnalytics] = useState<CreativeAnalyticsResponseDTO | null>(null);
  const [documents, setDocuments] = useState<CreativeDocumentDTO[]>([]);
  const [assets, setAssets] = useState<BrandAssetDTO[]>([]);
  const [templates, setTemplates] = useState<DesignTemplateDTO[]>([]);
  const [busyId, setBusyId] = useState<string | null>(null);

  async function loadCreativeStudio() {
    setLoading(true);
    try {
      const [usageRes, analyticsRes, docsRes, assetsRes, tplRes] = await Promise.all([
        apiGet<CreativeUsageDashboardDTO>("/api/v1/creative-studio/usage"),
        apiGet<CreativeAnalyticsResponseDTO>("/api/v1/creative-studio/analytics"),
        paginatedRequest<CreativeDocumentDTO>("/api/v1/creative-studio/documents?page=1&page_size=20"),
        paginatedRequest<BrandAssetDTO>("/api/v1/creative-studio/brand-assets?page=1&page_size=20"),
        apiGet<DesignTemplateDTO[]>("/api/v1/creative-studio/templates"),
      ]);
      setUsage(usageRes);
      setAnalytics(analyticsRes);
      setDocuments(docsRes.items);
      setAssets(assetsRes.items);
      setTemplates(tplRes);
    } catch {
      Alert.alert("Creative Studio", "Could not load Creative Studio workspace data.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadCreativeStudio();
  }, []);

  async function handleSubmitForApproval(doc: CreativeDocumentDTO) {
    setBusyId(doc.id);
    try {
      await apiPost("/api/v1/approvals/submit", {
        target_type: "CREATIVE_DOCUMENT",
        channel_entity_id: doc.id,
        business_id: doc.business_id,
        notes: "Submitted from mobile Creative Studio",
      });
      Alert.alert("Submitted", `'${doc.title}' submitted for approval.`);
      await loadCreativeStudio();
    } catch {
      Alert.alert("Approval Submission Failed", "Verify permissions or workflow configuration.");
    } finally {
      setBusyId(null);
    }
  }

  return (
    <ScrollView
      style={[styles.container, { backgroundColor: colors.background }]}
      contentContainerStyle={styles.content}
    >
      <View style={styles.headerRow}>
        <Text style={[styles.heading, { color: colors.text }]}>Creative Studio</Text>
        <View style={styles.tabRow}>
          {(
            [
              { id: "summary", label: "Summary" },
              { id: "creatives", label: `Creatives (${documents.length})` },
              { id: "assets", label: `Assets (${assets.length})` },
              { id: "templates", label: `Templates (${templates.length})` },
            ] as const
          ).map((item) => {
            const active = tab === item.id;
            return (
              <TouchableOpacity
                key={item.id}
                style={[
                  styles.tabBtn,
                  {
                    backgroundColor: active ? colors.primary : colors.surface,
                    borderColor: active ? colors.primary : colors.border,
                  },
                ]}
                onPress={() => setTab(item.id)}
              >
                <Text
                  style={[
                    styles.tabText,
                    { color: active ? colors.onPrimary : colors.text },
                  ]}
                >
                  {item.label}
                </Text>
              </TouchableOpacity>
            );
          })}
        </View>
      </View>

      {loading ? (
        <ActivityIndicator size="large" color={colors.primary} style={styles.loader} />
      ) : tab === "summary" ? (
        <View style={styles.grid}>
          <View
            style={[
              styles.card,
              { backgroundColor: colors.surface, borderColor: colors.border },
            ]}
          >
            <Text style={[styles.cardLabel, { color: colors.textSecondary }]}>
              Creatives / Approved
            </Text>
            <Text style={[styles.cardValue, { color: colors.text }]}>
              {analytics?.total_creatives ?? documents.length} /{" "}
              {analytics?.approved_creatives ?? 0}
            </Text>
          </View>
          <View
            style={[
              styles.card,
              { backgroundColor: colors.surface, borderColor: colors.border },
            ]}
          >
            <Text style={[styles.cardLabel, { color: colors.textSecondary }]}>
              Brand Assets (Reused / Unused)
            </Text>
            <Text style={[styles.cardValue, { color: colors.text }]}>
              {analytics?.reused_brand_assets ?? 0} / {analytics?.unused_brand_assets ?? 0}
            </Text>
          </View>
          <View
            style={[
              styles.card,
              { backgroundColor: colors.surface, borderColor: colors.border },
            ]}
          >
            <Text style={[styles.cardLabel, { color: colors.textSecondary }]}>
              Brand Storage Used
            </Text>
            <Text style={[styles.cardValue, { color: colors.text }]}>
              {usage ? `${usage.storage_used_mb.toFixed(2)} MB` : "0.00 MB"}
            </Text>
          </View>
          {analytics?.limitations_note ? (
            <Text style={[styles.noteText, { color: colors.textSecondary }]}>
              {analytics.limitations_note}
            </Text>
          ) : null}
        </View>
      ) : tab === "creatives" ? (
        <View style={styles.grid}>
          {documents.length === 0 ? (
            <Text style={[styles.empty, { color: colors.textSecondary }]}>
              No creative documents yet.
            </Text>
          ) : (
            documents.map((doc) => (
              <View
                key={doc.id}
                style={[
                  styles.card,
                  { backgroundColor: colors.surface, borderColor: colors.border },
                ]}
              >
                <Text style={[styles.itemTitle, { color: colors.text }]}>{doc.title}</Text>
                <Text style={[styles.metaText, { color: colors.textSecondary }]}>
                  {doc.target_platform.toUpperCase()} · {doc.width}x{doc.height} · v
                  {doc.current_version_number} · {doc.approval_status}
                </Text>
                {doc.needs_manual_review ? (
                  <Text style={[styles.warnText, { color: colors.warning }]}>
                    Manual review required on adapted layout before approval.
                  </Text>
                ) : null}
                {(doc.approval_status === "DRAFT" ||
                  doc.approval_status === "REVISION_REQUESTED") && (
                  <TouchableOpacity
                    disabled={busyId === doc.id}
                    style={[
                      styles.actionBtn,
                      { backgroundColor: colors.primary },
                    ]}
                    onPress={() => void handleSubmitForApproval(doc)}
                  >
                    <Text style={[styles.actionBtnText, { color: colors.onPrimary }]}>
                      {busyId === doc.id ? "Submitting..." : "Submit for Approval"}
                    </Text>
                  </TouchableOpacity>
                )}
              </View>
            ))
          )}
        </View>
      ) : tab === "assets" ? (
        <View style={styles.grid}>
          {assets.length === 0 ? (
            <Text style={[styles.empty, { color: colors.textSecondary }]}>
              No brand assets uploaded yet.
            </Text>
          ) : (
            assets.map((asset) => (
              <View
                key={asset.id}
                style={[
                  styles.card,
                  { backgroundColor: colors.surface, borderColor: colors.border },
                ]}
              >
                <Text style={[styles.itemTitle, { color: colors.text }]}>{asset.name}</Text>
                <Text style={[styles.metaText, { color: colors.textSecondary }]}>
                  {asset.category} · {asset.file_type.toUpperCase()} · Used {asset.usage_count}x ·{" "}
                  {asset.approval_status}
                </Text>
              </View>
            ))
          )}
        </View>
      ) : (
        <View style={styles.grid}>
          {templates.length === 0 ? (
            <Text style={[styles.empty, { color: colors.textSecondary }]}>
              No design templates available.
            </Text>
          ) : (
            templates.map((tpl) => (
              <View
                key={tpl.id}
                style={[
                  styles.card,
                  { backgroundColor: colors.surface, borderColor: colors.border },
                ]}
              >
                <Text style={[styles.itemTitle, { color: colors.text }]}>{tpl.name}</Text>
                <Text style={[styles.metaText, { color: colors.textSecondary }]}>
                  {tpl.category} · {tpl.target_platform.toUpperCase()} · {tpl.width}x{tpl.height} ·{" "}
                  {tpl.is_system ? "System" : "Tenant"}
                </Text>
              </View>
            ))
          )}
        </View>
      )}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1 },
  content: { padding: nativeTokens.space.lg },
  headerRow: { marginBottom: nativeTokens.space.md },
  heading: {
    fontSize: nativeTokens.font.title,
    fontWeight: "700",
    marginBottom: nativeTokens.space.sm,
  },
  tabRow: { flexDirection: "row", flexWrap: "wrap", gap: nativeTokens.space.sm },
  tabBtn: {
    borderWidth: nativeTokens.borderWidth,
    paddingHorizontal: 10,
    paddingVertical: 8,
    borderRadius: nativeTokens.radius.control,
  },
  tabText: { fontSize: nativeTokens.font.caption, fontWeight: "700" },
  loader: { marginTop: 32 },
  grid: { gap: nativeTokens.space.sm },
  card: {
    borderWidth: nativeTokens.borderWidth,
    borderRadius: nativeTokens.radius.surface,
    padding: nativeTokens.space.md,
  },
  cardLabel: {
    fontSize: nativeTokens.font.caption,
    fontWeight: "700",
    textTransform: "uppercase",
  },
  cardValue: { fontSize: 20, fontWeight: "800", marginTop: 4 },
  itemTitle: { fontSize: nativeTokens.font.body, fontWeight: "700" },
  metaText: { fontSize: nativeTokens.font.caption, marginTop: 4 },
  warnText: { fontSize: nativeTokens.font.caption, fontWeight: "600", marginTop: 4 },
  noteText: { fontSize: nativeTokens.font.caption, marginTop: 6 },
  actionBtn: {
    marginTop: 8,
    paddingVertical: 8,
    paddingHorizontal: 12,
    borderRadius: nativeTokens.radius.control,
    alignSelf: "flex-start",
  },
  actionBtnText: { fontSize: nativeTokens.font.caption, fontWeight: "700" },
  empty: { fontSize: nativeTokens.font.body },
});
