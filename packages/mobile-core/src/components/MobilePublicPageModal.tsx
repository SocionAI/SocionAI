import React from "react";
import {
  Modal,
  SafeAreaView,
  ScrollView,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from "react-native";
import type { MobilePersona } from "../apiClient";
import type { SocionThemePalette } from "../theme/socionTheme";
import { getMobilePublicPage, type MobilePublicPageKey } from "./mobilePublicPages";
import { getAndroidSafeAreaStyle } from "./MobileUiPrimitives";

export interface MobilePublicPageModalProps {
  visible: boolean;
  persona: MobilePersona;
  pageKey: MobilePublicPageKey | null;
  theme: SocionThemePalette;
  onClose: () => void;
  onOpenAuth?: (mode: "login" | "register") => void;
}

/**
 * Full-screen responsive mobile reader for every header, submenu, and footer link
 * across Customer, Partner, and Admin Android & iOS apps.
 */
export function MobilePublicPageModal({
  visible,
  persona,
  pageKey,
  theme,
  onClose,
  onOpenAuth,
}: MobilePublicPageModalProps): React.ReactElement {
  const def = pageKey ? getMobilePublicPage(persona, pageKey) : null;

  return (
    <Modal
      visible={Boolean(visible && def)}
      animationType="slide"
      presentationStyle="pageSheet"
      onRequestClose={onClose}
    >
      <SafeAreaView
        style={[
          styles.safe,
          getAndroidSafeAreaStyle(),
          { backgroundColor: theme.canvas },
        ]}
      >
        <View
          style={[
            styles.header,
            { backgroundColor: theme.surface, borderBottomColor: theme.border },
          ]}
        >
          <View style={{ flex: 1 }}>
            <Text style={[styles.eyebrow, { color: theme.primary }]}>
              {def?.eyebrow ?? "SOCIONAI"}
            </Text>
            <Text numberOfLines={1} style={[styles.headerTitle, { color: theme.textPrimary }]}>
              {def?.title ?? ""}
            </Text>
          </View>
          <TouchableOpacity
            testID="mobile-public-page-close"
            accessibilityRole="button"
            accessibilityLabel="Close page view"
            onPress={onClose}
            style={[styles.closeBtn, { borderColor: theme.border }]}
          >
            <Text style={[styles.closeText, { color: theme.textPrimary }]}>✕ Close</Text>
          </TouchableOpacity>
        </View>

        {def ? (
          <ScrollView contentContainerStyle={styles.scroll}>
            <View
              testID={`mobile-public-page-${def.key}`}
              style={[
                styles.card,
                { backgroundColor: theme.surface, borderColor: theme.border },
              ]}
            >
              <Text style={[styles.title, { color: theme.textPrimary }]}>{def.title}</Text>
              <Text style={[styles.summary, { color: theme.textSecondary }]}>{def.summary}</Text>

              <View style={styles.sectionWrap}>
                <Text style={[styles.sectionLabel, { color: theme.primary }]}>KEY HIGHLIGHTS</Text>
                {def.highlights.map((item) => (
                  <View key={item} style={styles.bulletRow}>
                    <Text style={[styles.bulletDot, { color: theme.primary }]}>✓</Text>
                    <Text style={[styles.bulletText, { color: theme.textPrimary }]}>{item}</Text>
                  </View>
                ))}
              </View>

              {def.sections.map((section) => (
                <View
                  key={section.heading}
                  style={[
                    styles.detailBox,
                    { backgroundColor: theme.surfaceMuted, borderColor: theme.border },
                  ]}
                >
                  <Text style={[styles.detailHeading, { color: theme.textPrimary }]}>
                    {section.heading}
                  </Text>
                  <Text style={[styles.detailBody, { color: theme.textSecondary }]}>
                    {section.body}
                  </Text>
                </View>
              ))}

              {onOpenAuth ? (
                <View style={styles.ctaRow}>
                  <TouchableOpacity
                    accessibilityRole="button"
                    onPress={() => {
                      onClose();
                      onOpenAuth("login");
                    }}
                    style={[styles.primaryBtn, { backgroundColor: theme.primary }]}
                  >
                    <Text style={styles.primaryBtnText}>
                      {persona === "admin" ? "Administrator Sign In" : "Sign In"}
                    </Text>
                  </TouchableOpacity>
                  {persona !== "admin" ? (
                    <TouchableOpacity
                      accessibilityRole="button"
                      onPress={() => {
                        onClose();
                        onOpenAuth("register");
                      }}
                      style={[
                        styles.secondaryBtn,
                        { borderColor: theme.border, backgroundColor: theme.surfaceMuted },
                      ]}
                    >
                      <Text style={[styles.secondaryBtnText, { color: theme.textPrimary }]}>
                        Create Account
                      </Text>
                    </TouchableOpacity>
                  ) : null}
                </View>
              ) : null}
            </View>
          </ScrollView>
        ) : null}
      </SafeAreaView>
    </Modal>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1 },
  header: {
    flexDirection: "row",
    alignItems: "center",
    gap: 12,
    paddingHorizontal: 16,
    paddingVertical: 12,
    borderBottomWidth: 1,
  },
  eyebrow: { fontSize: 10, fontWeight: "800", letterSpacing: 0.7 },
  headerTitle: { fontSize: 15, fontWeight: "800", marginTop: 2 },
  closeBtn: {
    borderWidth: 1,
    borderRadius: 8,
    paddingHorizontal: 10,
    paddingVertical: 6,
  },
  closeText: { fontSize: 12, fontWeight: "700" },
  scroll: { padding: 16, paddingBottom: 32 },
  card: { borderWidth: 1, borderRadius: 14, padding: 18, gap: 14 },
  title: { fontSize: 20, fontWeight: "900", lineHeight: 26 },
  summary: { fontSize: 13, lineHeight: 20 },
  sectionWrap: { gap: 8, marginTop: 4 },
  sectionLabel: { fontSize: 10, fontWeight: "800", letterSpacing: 0.8 },
  bulletRow: { flexDirection: "row", alignItems: "flex-start", gap: 8 },
  bulletDot: { fontSize: 13, fontWeight: "900", lineHeight: 18 },
  bulletText: { flex: 1, fontSize: 13, lineHeight: 18 },
  detailBox: { borderWidth: 1, borderRadius: 10, padding: 12, gap: 4 },
  detailHeading: { fontSize: 13, fontWeight: "800" },
  detailBody: { fontSize: 12, lineHeight: 18 },
  ctaRow: { flexDirection: "row", gap: 10, marginTop: 6, flexWrap: "wrap" },
  primaryBtn: {
    flex: 1,
    minWidth: 130,
    minHeight: 42,
    borderRadius: 8,
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: 14,
  },
  primaryBtnText: { color: "#FFFFFF", fontSize: 13, fontWeight: "800" },
  secondaryBtn: {
    flex: 1,
    minWidth: 130,
    minHeight: 42,
    borderRadius: 8,
    borderWidth: 1,
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: 14,
  },
  secondaryBtnText: { fontSize: 13, fontWeight: "700" },
});
