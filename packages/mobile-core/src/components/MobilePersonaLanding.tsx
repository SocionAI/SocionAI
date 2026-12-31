import React, { useState } from "react";
import {
  KeyboardAvoidingView,
  Linking,
  Platform,
  SafeAreaView,
  ScrollView,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from "react-native";
import type { MobilePersona, MobilePlatformTarget } from "../apiClient";
import type { MobileBrandBootstrap } from "../hooks/useMobileBrandBootstrap";
import type { MobileColorScheme, SocionThemePalette } from "../theme/socionTheme";
import { MobileFooterSection } from "./MobileFooterSection";
import { MobilePublicPageModal } from "./MobilePublicPageModal";
import {
  MOBILE_HEADER_MENUS,
  normalizeMobilePageKey,
  type MobilePublicPageKey,
} from "./mobilePublicPages";

interface PersonaLandingCopy {
  badge: string;
  title: string;
  subtitle: string;
  primaryCta: string;
  secondaryCta?: string;
  highlights: Array<{ icon: string; title: string; body: string }>;
}

const PERSONA_LANDING_COPY: Record<MobilePersona, PersonaLandingCopy> = {
  customer: {
    badge: "SOCIONAI WORKSPACE",
    title: "Grow every channel from one AI marketing studio.",
    subtitle:
      "Plan campaigns, generate brand-safe creatives, reply to customers in a unified inbox, and track real-time performance on mobile.",
    primaryCta: "Sign In to Workspace",
    secondaryCta: "Create Account",
    highlights: [
      {
        icon: "✎",
        title: "AI Creative Studio",
        body: "Draft, approve, and schedule posts across Google, Meta, LinkedIn, X, YouTube & WhatsApp.",
      },
      {
        icon: "✉",
        title: "Unified Inbox & CRM",
        body: "Manage leads, reviews, and customer messages with role-scoped permissions.",
      },
      {
        icon: "↗",
        title: "Growth Analytics",
        body: "Monitor reach, marketing score, SEO signals, and token usage with live sync.",
      },
    ],
  },
  partner: {
    badge: "SOCIONAI FOR PARTNERS",
    title: "Manage clients, bookings, KYC & payouts anywhere.",
    subtitle:
      "Purpose-built for agencies, restaurants, local vendors, and service providers with isolated multi-client operations.",
    primaryCta: "Sign In as Partner",
    secondaryCta: "Register Partner / Vendor",
    highlights: [
      {
        icon: "▦",
        title: "Multi-Client Operations",
        body: "Manage authorized client organizations with strict tenant isolation.",
      },
      {
        icon: "◷",
        title: "Bookings & Availability",
        body: "Set staff weekday schedules, manage appointments, and sync local directories.",
      },
      {
        icon: "◇",
        title: "KYC & Payout Ledger",
        body: "Submit verification documents and track partner settlements securely.",
      },
    ],
  },
  admin: {
    badge: "RESTRICTED OPERATIONS ENTRY",
    title: "SocionAI Platform Administration",
    subtitle:
      "Authorized entry point for platform reliability, governance, brand/footer CMS, AI safety, and immutable audit trails. Zero tenant or operational data is exposed before MFA sign-in.",
    primaryCta: "Administrator Sign In",
    highlights: [
      {
        icon: "◇",
        title: "Zero Public Data Exposure",
        body: "Protected by RBAC, TOTP MFA, CAPTCHA, and encrypted Expo SecureStore sessions.",
      },
      {
        icon: "▦",
        title: "Multi-Tenant Governance",
        body: "Oversee organization health, security events, and compliance exports after sign-in.",
      },
      {
        icon: "↗",
        title: "Live Brand & Footer Sync",
        body: "Published configurations propagate across Customer, Partner, and Admin portals and apps.",
      },
    ],
  },
};

export interface MobilePersonaLandingProps {
  persona: MobilePersona;
  platform: MobilePlatformTarget;
  apiBaseUrl: string;
  brand: MobileBrandBootstrap;
  theme: SocionThemePalette;
  colorScheme: MobileColorScheme;
  onToggleTheme: () => void;
  onOpenSignIn: () => void;
  onOpenRegister?: () => void;
  partnerPortalUrl?: string;
}

/**
 * Persona-specific public landing screen shared by all 6 Android & iOS apps
 * before authentication. Strictly isolates Customer, Partner, and Admin copy
 * and never renders private operational data.
 */
export function MobilePersonaLanding({
  persona,
  platform,
  apiBaseUrl,
  brand,
  theme,
  colorScheme,
  onToggleTheme,
  onOpenSignIn,
  onOpenRegister,
  partnerPortalUrl = "https://partner.socionai.com",
}: MobilePersonaLandingProps): React.ReactElement {
  const copy = PERSONA_LANDING_COPY[persona];
  const headerMenus = MOBILE_HEADER_MENUS[persona];
  const [menuOpen, setMenuOpen] = useState(false);
  const [expandedMenuGroup, setExpandedMenuGroup] = useState<string | null>(
    headerMenus[0]?.id ?? null,
  );
  const [activePageKey, setActivePageKey] = useState<MobilePublicPageKey | null>(null);

  return (
    <SafeAreaView style={[styles.safe, { backgroundColor: theme.canvas }]}>
      <View
        style={[
          styles.topBar,
          { backgroundColor: theme.surface, borderBottomColor: theme.border },
        ]}
      >
        <View style={{ flex: 1 }}>
          <Text style={[styles.topEyebrow, { color: theme.primary }]}>
            {brand.productName.toUpperCase()} · {platform.toUpperCase()}
          </Text>
          <Text style={[styles.topTitle, { color: theme.textPrimary }]}>
            {persona === "admin"
              ? "Admin Console"
              : persona === "partner"
                ? "Partners"
                : "Workspace"}
          </Text>
        </View>
        <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
          <TouchableOpacity
            testID={`mobile-landing-${persona}-menu-toggle`}
            accessibilityRole="button"
            accessibilityLabel={menuOpen ? "Close navigation menu" : "Open navigation menu"}
            accessibilityState={{ expanded: menuOpen }}
            onPress={() => setMenuOpen((prev) => !prev)}
            style={[
              styles.themeBtn,
              {
                borderColor: menuOpen ? theme.primary : theme.border,
                backgroundColor: menuOpen ? theme.primarySoft : "transparent",
              },
            ]}
          >
            <Text style={[styles.themeBtnText, { color: theme.textPrimary }]}>
              {menuOpen ? "✕ Menu" : "☰ Menu"}
            </Text>
          </TouchableOpacity>
          <TouchableOpacity
            accessibilityRole="button"
            accessibilityLabel={
              colorScheme === "dark" ? "Switch to light mode" : "Switch to dark mode"
            }
            onPress={onToggleTheme}
            style={[styles.themeBtn, { borderColor: theme.border }]}
          >
            <Text style={[styles.themeBtnText, { color: theme.textPrimary }]}>
              {colorScheme === "dark" ? "☼ Light" : "☾ Dark"}
            </Text>
          </TouchableOpacity>
        </View>
      </View>

      {menuOpen ? (
        <View
          testID={`mobile-landing-${persona}-menu-drawer`}
          style={[
            styles.menuDrawer,
            { backgroundColor: theme.surface, borderBottomColor: theme.border },
          ]}
        >
          {headerMenus.map((group) => {
            const expanded = expandedMenuGroup === group.id;
            return (
              <View
                key={group.id}
                style={[styles.menuGroup, { borderColor: theme.border }]}
              >
                <TouchableOpacity
                  testID={`mobile-menu-group-${group.id}`}
                  accessibilityRole="button"
                  accessibilityState={{ expanded }}
                  onPress={() => setExpandedMenuGroup(expanded ? null : group.id)}
                  style={styles.menuGroupHeader}
                >
                  <Text style={[styles.menuGroupTitle, { color: theme.textPrimary }]}>
                    {group.label}
                  </Text>
                  <Text style={{ color: theme.primary, fontWeight: "800" }}>
                    {expanded ? "−" : "+"}
                  </Text>
                </TouchableOpacity>
                {expanded ? (
                  <View style={styles.menuSubItems}>
                    {group.items.map((item) => (
                      <TouchableOpacity
                        key={item.key}
                        testID={`mobile-menu-item-${item.key}`}
                        accessibilityRole="menuitem"
                        onPress={() => {
                          setMenuOpen(false);
                          setActivePageKey(item.key);
                        }}
                        style={styles.menuSubItem}
                      >
                        <Text style={{ color: theme.primary, fontSize: 12 }}>›</Text>
                        <Text style={[styles.menuSubItemText, { color: theme.textSecondary }]}>
                          {item.label}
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

      <KeyboardAvoidingView
        style={{ flex: 1 }}
        behavior={Platform.OS === "ios" ? "padding" : undefined}
      >
      <ScrollView
        contentContainerStyle={styles.scroll}
        keyboardShouldPersistTaps="handled"
      >
        <View
          testID={`mobile-landing-${persona}`}
          style={[
            styles.heroCard,
            { backgroundColor: theme.surface, borderColor: theme.border },
          ]}
        >
          <View style={[styles.badgePill, { backgroundColor: theme.primarySoft }]}>
            <Text style={[styles.badgeText, { color: theme.primary }]}>{copy.badge}</Text>
          </View>
          <Text style={[styles.heroTitle, { color: theme.textPrimary }]}>{copy.title}</Text>
          <Text style={[styles.heroSub, { color: theme.textSecondary }]}>{copy.subtitle}</Text>

          <View style={styles.ctaStack}>
            <TouchableOpacity
              testID={`mobile-landing-${persona}-signin`}
              accessibilityRole="button"
              onPress={onOpenSignIn}
              style={[styles.primaryBtn, { backgroundColor: theme.primary }]}
            >
              <Text style={styles.primaryBtnText}>↪ {copy.primaryCta}</Text>
            </TouchableOpacity>
            {copy.secondaryCta && onOpenRegister ? (
              <TouchableOpacity
                testID={`mobile-landing-${persona}-register`}
                accessibilityRole="button"
                onPress={onOpenRegister}
                style={[
                  styles.secondaryBtn,
                  { borderColor: theme.border, backgroundColor: theme.surfaceMuted },
                ]}
              >
                <Text style={[styles.secondaryBtnText, { color: theme.textPrimary }]}>
                  + {copy.secondaryCta}
                </Text>
              </TouchableOpacity>
            ) : null}
          </View>

          {persona === "customer" ? (
            <TouchableOpacity
              accessibilityRole="link"
              onPress={() => void Linking.openURL(partnerPortalUrl)}
              style={styles.partnerLink}
            >
              <Text style={[styles.partnerLinkText, { color: theme.primary }]}>
                Agency or vendor? Become a Partner ↗
              </Text>
            </TouchableOpacity>
          ) : null}
        </View>

        <View style={styles.highlightsWrap}>
          {copy.highlights.map((item) => (
            <View
              key={item.title}
              style={[
                styles.highlightCard,
                { backgroundColor: theme.surface, borderColor: theme.border },
              ]}
            >
              <Text style={[styles.highlightIcon, { color: theme.primary }]}>{item.icon}</Text>
              <View style={{ flex: 1 }}>
                <Text style={[styles.highlightTitle, { color: theme.textPrimary }]}>
                  {item.title}
                </Text>
                <Text style={[styles.highlightBody, { color: theme.textSecondary }]}>
                  {item.body}
                </Text>
              </View>
            </View>
          ))}
        </View>

        <MobileFooterSection
          apiBaseUrl={apiBaseUrl}
          persona={persona}
          footer={brand.footer}
          theme={theme}
          onRefreshConfig={brand.refresh}
          onSelectLegalKey={(rawKey) => {
            const normalized = normalizeMobilePageKey(rawKey);
            if (normalized) setActivePageKey(normalized);
          }}
        />
      </ScrollView>
      </KeyboardAvoidingView>
      <MobilePublicPageModal
        visible={activePageKey !== null}
        persona={persona}
        pageKey={activePageKey}
        theme={theme}
        onClose={() => setActivePageKey(null)}
        onOpenAuth={(mode) => {
          if (mode === "register" && onOpenRegister) {
            onOpenRegister();
          } else {
            onOpenSignIn();
          }
        }}
      />
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1 },
  topBar: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingHorizontal: 16,
    paddingVertical: 12,
    borderBottomWidth: 1,
  },
  topEyebrow: { fontSize: 10, fontWeight: "800", letterSpacing: 0.8 },
  topTitle: { fontSize: 17, fontWeight: "800" },
  themeBtn: {
    minHeight: 36,
    borderWidth: 1,
    borderRadius: 8,
    paddingHorizontal: 10,
    justifyContent: "center",
  },
  themeBtnText: { fontSize: 12, fontWeight: "700" },
  menuDrawer: {
    paddingHorizontal: 16,
    paddingVertical: 12,
    borderBottomWidth: 1,
    gap: 8,
  },
  menuGroup: {
    borderWidth: 1,
    borderRadius: 10,
    overflow: "hidden",
  },
  menuGroupHeader: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingHorizontal: 12,
    paddingVertical: 10,
  },
  menuGroupTitle: { fontSize: 13, fontWeight: "800" },
  menuSubItems: {
    paddingHorizontal: 12,
    paddingBottom: 10,
    gap: 6,
  },
  menuSubItem: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    paddingVertical: 4,
  },
  menuSubItemText: { fontSize: 13, fontWeight: "600" },
  scroll: { padding: 16, paddingBottom: 32 },
  heroCard: { borderWidth: 1, borderRadius: 16, padding: 20, gap: 12 },
  badgePill: {
    alignSelf: "flex-start",
    borderRadius: 999,
    paddingHorizontal: 10,
    paddingVertical: 4,
  },
  badgeText: { fontSize: 10, fontWeight: "800", letterSpacing: 0.8 },
  heroTitle: { fontSize: 24, fontWeight: "900", lineHeight: 30 },
  heroSub: { fontSize: 13, lineHeight: 19 },
  ctaStack: { gap: 10, marginTop: 4 },
  primaryBtn: {
    minHeight: 46,
    borderRadius: 10,
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: 16,
  },
  primaryBtnText: { color: "#FFFFFF", fontSize: 14, fontWeight: "800" },
  secondaryBtn: {
    minHeight: 44,
    borderRadius: 10,
    borderWidth: 1,
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: 16,
  },
  secondaryBtnText: { fontSize: 13, fontWeight: "700" },
  partnerLink: { paddingTop: 4, alignSelf: "flex-start" },
  partnerLinkText: { fontSize: 12, fontWeight: "700", textDecorationLine: "underline" },
  highlightsWrap: { marginTop: 14, gap: 10 },
  highlightCard: {
    borderWidth: 1,
    borderRadius: 12,
    padding: 14,
    flexDirection: "row",
    gap: 12,
    alignItems: "flex-start",
  },
  highlightIcon: { fontSize: 18, fontWeight: "800", width: 24, textAlign: "center" },
  highlightTitle: { fontSize: 14, fontWeight: "800" },
  highlightBody: { fontSize: 12, lineHeight: 17, marginTop: 2 },
});
