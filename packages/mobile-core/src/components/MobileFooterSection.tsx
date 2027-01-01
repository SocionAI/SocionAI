import React, { useState } from "react";
import {
  ActivityIndicator,
  Linking,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
  useWindowDimensions,
} from "react-native";
import type { MobilePersona } from "../apiClient";
import type { MobileResolvedFooterConfig } from "../hooks/useMobileBrandBootstrap";
import type { SocionThemePalette } from "../theme/socionTheme";

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export interface MobileFooterSectionProps {
  apiBaseUrl: string;
  persona: MobilePersona;
  footer: MobileResolvedFooterConfig;
  theme: SocionThemePalette;
  onRefreshConfig?: () => Promise<void>;
  onSelectLegalKey?: (key: string) => void;
}

/**
 * Dynamic, Admin-configured mobile footer shared across Customer, Partner, and
 * Admin Android/iOS apps. Connects newsletter signup directly to the live
 * `/api/v1/public/newsletter/subscribe` backend endpoint with consent, validation,
 * circular loading indicator, and duplicate-subscription handling.
 */
export function MobileFooterSection({
  apiBaseUrl,
  persona,
  footer,
  theme,
  onRefreshConfig,
  onSelectLegalKey,
}: MobileFooterSectionProps): React.ReactElement {
  const [email, setEmail] = useState("");
  const [consent, setConsent] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [collapsedGroups, setCollapsedGroups] = useState<Record<string, boolean>>({});
  const { width } = useWindowDimensions();
  const isWide = width >= 640;
  const isTablet = width >= 768;

  const openExternal = (url: string): void => {
    if (/^https?:\/\//i.test(url)) {
      void Linking.openURL(url);
    }
  };

  const handleSubscribe = async (): Promise<void> => {
    if (submitting) return;
    const trimmed = email.trim();
    if (!EMAIL_RE.test(trimmed)) {
      setStatusMsg(null);
      setErrorMsg("Please enter a valid email address.");
      return;
    }
    if (!consent) {
      setStatusMsg(null);
      setErrorMsg("Please provide consent before subscribing.");
      return;
    }
    setSubmitting(true);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const normalized = apiBaseUrl.replace(/\/$/, "");
      const res = await fetch(`${normalized}/api/v1/public/newsletter/subscribe`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email: trimmed,
          consent: true,
          portal_scope: persona,
        }),
      });
      const body = (await res.json().catch(() => null)) as {
        data?: { status?: string; message?: string | null };
        error?: { message?: string };
        detail?: string;
      } | null;
      if (!res.ok) {
        throw new Error(
          body?.error?.message || body?.detail || "Subscription failed. Please try again.",
        );
      }
      if (body?.data?.status === "consent_required") {
        setErrorMsg(body.data.message || "Please provide consent before subscribing.");
        return;
      }
      setEmail("");
      setStatusMsg(
        body?.data?.message ||
          "Your subscription request was accepted. Check your inbox for confirmation.",
      );
    } catch (err) {
      setErrorMsg(
        err instanceof Error && err.message
          ? err.message
          : "Subscription failed. Please try again.",
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <View
      testID="mobile-dynamic-footer"
      style={[
        styles.container,
        { backgroundColor: theme.surface, borderColor: theme.border },
      ]}
    >
      <View style={isTablet ? styles.topRowWide : styles.topStack}>
      <View style={[styles.brandHeader, isTablet && { flex: 1 }]}>
        <View style={{ flex: 1 }}>
          <Text style={[styles.brandTitle, { color: theme.textPrimary }]}>
            {footer.brandTitle}
          </Text>
          <Text style={[styles.brandDesc, { color: theme.textSecondary }]}>
            {footer.description}
          </Text>
        </View>
        {onRefreshConfig ? (
          <TouchableOpacity
            accessibilityRole="button"
            accessibilityLabel="Refresh footer configuration"
            onPress={() => void onRefreshConfig()}
            style={[styles.refreshBtn, { borderColor: theme.border }]}
          >
            <Text style={[styles.refreshText, { color: theme.primary }]}>↻</Text>
          </TouchableOpacity>
        ) : null}
      </View>

      {footer.groups.length > 0 ? (
        <View style={[styles.groupsWrap, isWide && styles.groupsGridWide]}>
          {footer.groups.map((group, idx) => {
            const expanded = !collapsedGroups[group.title];
            const isOddLast =
              isWide && footer.groups.length % 2 === 1 && idx === footer.groups.length - 1;
            return (
              <View
                key={group.title}
                style={[
                  styles.groupBox,
                  isWide && (isOddLast ? styles.groupBoxFull : styles.groupBoxHalf),
                  { borderColor: theme.border },
                ]}
              >
                <TouchableOpacity
                  accessibilityRole="button"
                  accessibilityState={{ expanded }}
                  onPress={() =>
                    setCollapsedGroups((prev) => ({
                      ...prev,
                      [group.title]: !prev[group.title],
                    }))
                  }
                  style={styles.groupToggle}
                >
                  <Text style={[styles.groupTitle, { color: theme.textPrimary }]}>
                    {group.title}
                  </Text>
                  <Text style={{ color: theme.primary, fontWeight: "800" }}>
                    {expanded ? "−" : "+"}
                  </Text>
                </TouchableOpacity>
                {expanded ? (
                  <View style={styles.groupLinks}>
                    {group.links.map((link) => (
                      <TouchableOpacity
                        key={`${group.title}-${link.href}`}
                        accessibilityRole="link"
                        onPress={() => {
                          if (/^https?:\/\//i.test(link.href)) {
                            openExternal(link.href);
                          } else if (onSelectLegalKey) {
                            onSelectLegalKey(link.href.replace(/^\//, ""));
                          }
                        }}
                        style={styles.linkRow}
                      >
                        <Text style={{ color: theme.primary, fontSize: 12 }}>↗</Text>
                        <Text style={[styles.linkLabel, { color: theme.textSecondary }]}>
                          {link.label}
                        </Text>
                      </TouchableOpacity>
                    ))}
                  </View>
                ) : null}
              </View>
            );
          })}
        </View>
      ) : null}

      </View>

      {footer.socialLinks.length > 0 ? (
        <View style={styles.socialRow}>
          {footer.socialLinks.map((social) => (
            <TouchableOpacity
              key={`${social.label}-${social.href}`}
              accessibilityRole="link"
              accessibilityLabel={`Open ${social.label}`}
              onPress={() => openExternal(social.href)}
              style={[
                styles.socialPill,
                { borderColor: theme.border, backgroundColor: theme.surfaceMuted },
              ]}
            >
              <Text style={[styles.socialText, { color: theme.textPrimary }]}>
                ↗ {social.label}
              </Text>
            </TouchableOpacity>
          ))}
        </View>
      ) : null}

      {footer.contact.email || footer.contact.phone || footer.contact.address ? (
        <View style={[styles.contactBox, { borderTopColor: theme.border }]}>
          {footer.contact.email ? (
            <Text style={[styles.contactText, { color: theme.textSecondary }]}>
              ✉ {footer.contact.email}
            </Text>
          ) : null}
          {footer.contact.phone ? (
            <Text style={[styles.contactText, { color: theme.textSecondary }]}>
              ☎ {footer.contact.phone}
            </Text>
          ) : null}
          {footer.contact.address ? (
            <Text style={[styles.contactText, { color: theme.textSecondary }]}>
              ⌖ {footer.contact.address}
            </Text>
          ) : null}
        </View>
      ) : null}

      {footer.newsletter.enabled ? (
        <View style={[styles.newsletterBox, { borderColor: theme.border, backgroundColor: theme.surfaceMuted }]}>
          <Text style={[styles.newsletterTitle, { color: theme.textPrimary }]}>
            ✉ {footer.newsletter.title}
          </Text>
          <Text style={[styles.newsletterDesc, { color: theme.textSecondary }]}>
            {footer.newsletter.description}
          </Text>
          <TextInput
            accessibilityLabel="Newsletter email address"
            value={email}
            onChangeText={setEmail}
            placeholder="you@company.com"
            placeholderTextColor={theme.textMuted}
            autoCapitalize="none"
            keyboardType="email-address"
            style={[
              styles.input,
              {
                borderColor: theme.border,
                backgroundColor: theme.surface,
                color: theme.textPrimary,
              },
            ]}
          />
          <TouchableOpacity
            accessibilityRole="checkbox"
            accessibilityState={{ checked: consent }}
            onPress={() => setConsent((prev) => !prev)}
            style={styles.consentRow}
          >
            <View
              style={[
                styles.checkbox,
                {
                  borderColor: consent ? theme.primary : theme.border,
                  backgroundColor: consent ? theme.primary : "transparent",
                },
              ]}
            >
              {consent ? <Text style={styles.checkGlyph}>✓</Text> : null}
            </View>
            <Text style={[styles.consentText, { color: theme.textSecondary }]}>
              {footer.newsletter.consentLabel}
            </Text>
          </TouchableOpacity>

          {errorMsg ? (
            <Text accessibilityRole="alert" style={[styles.errorText, { color: theme.danger }]}>
              {errorMsg}
            </Text>
          ) : null}
          {statusMsg ? (
            <Text accessibilityRole="summary" style={[styles.successText, { color: theme.success }]}>
              {statusMsg}
            </Text>
          ) : null}

          <TouchableOpacity
            accessibilityRole="button"
            accessibilityState={{ busy: submitting, disabled: submitting }}
            disabled={submitting}
            onPress={() => void handleSubscribe()}
            style={[
              styles.submitBtn,
              { backgroundColor: theme.primary, opacity: submitting ? 0.7 : 1 },
            ]}
          >
            {submitting ? (
              <ActivityIndicator size="small" color={theme.white} />
            ) : (
              <Text style={styles.submitText}>Subscribe</Text>
            )}
          </TouchableOpacity>
        </View>
      ) : null}

      {footer.legalLinks.length > 0 ? (
        <View
          accessibilityRole="list"
          style={[styles.legalRow, { borderTopColor: theme.border }]}
        >
          {footer.legalLinks.map((link) => (
            <TouchableOpacity
              key={`legal-${link.href}`}
              accessibilityRole="link"
              onPress={() => {
                if (/^https?:\/\//i.test(link.href)) {
                  openExternal(link.href);
                } else if (onSelectLegalKey) {
                  onSelectLegalKey(link.href.replace(/^\//, ""));
                }
              }}
              style={styles.legalPill}
            >
              <Text style={[styles.legalLabel, { color: theme.textSecondary }]}>
                {link.label}
              </Text>
            </TouchableOpacity>
          ))}
        </View>
      ) : null}

      <Text style={[styles.copyright, { color: theme.textMuted }]}>
        © {new Date().getFullYear()} SocionAI. All rights reserved.
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    borderWidth: 1,
    borderRadius: 14,
    padding: 16,
    marginTop: 16,
    gap: 12,
  },
  topStack: { gap: 12 },
  topRowWide: { flexDirection: "row", flexWrap: "wrap", gap: 16, alignItems: "flex-start" },
  brandHeader: {
    flexDirection: "row",
    alignItems: "flex-start",
    justifyContent: "space-between",
    gap: 10,
  },
  brandTitle: { fontSize: 15, fontWeight: "800" },
  brandDesc: { fontSize: 12, lineHeight: 17, marginTop: 2 },
  refreshBtn: {
    width: 38,
    height: 38,
    borderRadius: 8,
    borderWidth: 1,
    alignItems: "center",
    justifyContent: "center",
  },
  refreshText: { fontSize: 14, fontWeight: "700" },
  groupsWrap: { gap: 8 },
  groupsGridWide: { flexDirection: "row", flexWrap: "wrap", gap: 10, width: "100%" },
  groupBox: { borderWidth: 1, borderRadius: 10, overflow: "hidden" },
  groupBoxHalf: { flexGrow: 1, flexBasis: "47%", minWidth: 200 },
  groupBoxFull: { width: "100%" },
  groupToggle: {
    minHeight: 42,
    paddingHorizontal: 12,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
  },
  groupTitle: { fontSize: 13, fontWeight: "700" },
  groupLinks: { paddingHorizontal: 12, paddingBottom: 10, gap: 4 },
  linkRow: { flexDirection: "row", alignItems: "center", gap: 6, minHeight: 40 },
  linkLabel: { fontSize: 12, fontWeight: "500" },
  socialRow: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  socialPill: {
    minHeight: 38,
    paddingHorizontal: 12,
    borderRadius: 999,
    borderWidth: 1,
    alignItems: "center",
    justifyContent: "center",
  },
  socialText: { fontSize: 12, fontWeight: "700" },
  contactBox: { borderTopWidth: 1, paddingTop: 10, gap: 4 },
  contactText: { fontSize: 12 },
  newsletterBox: { borderWidth: 1, borderRadius: 12, padding: 12, gap: 8 },
  newsletterTitle: { fontSize: 13, fontWeight: "800" },
  newsletterDesc: { fontSize: 12, lineHeight: 16 },
  input: {
    minHeight: 42,
    borderWidth: 1,
    borderRadius: 8,
    paddingHorizontal: 12,
    fontSize: 13,
  },
  consentRow: { flexDirection: "row", alignItems: "flex-start", gap: 8 },
  checkbox: {
    width: 18,
    height: 18,
    borderRadius: 4,
    borderWidth: 1.5,
    alignItems: "center",
    justifyContent: "center",
    marginTop: 2,
  },
  checkGlyph: { color: "#FFFFFF", fontSize: 11, fontWeight: "800" },
  consentText: { flex: 1, fontSize: 11, lineHeight: 16 },
  errorText: { fontSize: 12, fontWeight: "600" },
  successText: { fontSize: 12, fontWeight: "600" },
  submitBtn: {
    minHeight: 42,
    borderRadius: 8,
    alignItems: "center",
    justifyContent: "center",
  },
  submitText: { color: "#FFFFFF", fontSize: 13, fontWeight: "800" },
  legalRow: {
    borderTopWidth: 1,
    paddingTop: 10,
    flexDirection: "row",
    flexWrap: "wrap",
    justifyContent: "center",
    gap: 8,
  },
  legalPill: {
    minHeight: 36,
    paddingHorizontal: 8,
    justifyContent: "center",
  },
  legalLabel: { fontSize: 11, fontWeight: "600", textDecorationLine: "underline" },
  copyright: { fontSize: 11, textAlign: "center", marginTop: 4 },
});
