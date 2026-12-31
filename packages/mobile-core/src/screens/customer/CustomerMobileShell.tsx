import React, { useEffect, useState } from "react";
import {
  ActivityIndicator,
  BackHandler,
  Platform,
  SafeAreaView,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from "react-native";
import { type MobilePlatformTarget } from "../../apiClient";
import { CustomerMobileProvider, useCustomerMobile } from "../../customerSession";
import { useMobileBrandBootstrap } from "../../hooks/useMobileBrandBootstrap";
import { MobileAuthModal } from "../../components/MobileAuthModal";
import { MobileFooterSection } from "../../components/MobileFooterSection";
import { MobilePersonaLanding } from "../../components/MobilePersonaLanding";
import { MobilePublicPageModal } from "../../components/MobilePublicPageModal";
import {
  normalizeMobilePageKey,
  type MobilePublicPageKey,
} from "../../components/mobilePublicPages";
import { CustomerAccountScreen } from "./CustomerAccountScreen";
import { CustomerAuthScreen } from "./CustomerAuthScreen";
import { CustomerBlogLink } from "./CustomerBlogLink";
import { CustomerDashboardScreen } from "./CustomerDashboardScreen";
import { CustomerGrowthOpsScreen } from "./CustomerGrowthOpsScreen";
import { CustomerInboxCrmScreen } from "./CustomerInboxCrmScreen";
import {
  CustomerStudioPublishingScreen,
  type MobilePickedMedia,
} from "./CustomerStudioPublishingScreen";

export type CustomerMobileTabKey = "dashboard" | "studio" | "inbox" | "growth" | "account";

const TABS: Array<{ key: CustomerMobileTabKey; label: string }> = [
  { key: "dashboard", label: "Home" },
  { key: "studio", label: "Studio" },
  { key: "inbox", label: "Inbox" },
  { key: "growth", label: "Growth" },
  { key: "account", label: "Account" },
];

const TAB_ICONS: Record<CustomerMobileTabKey, string> = {
  dashboard: "⌂",
  studio: "✎",
  inbox: "✉",
  growth: "↗",
  account: "●",
};

function CustomerMobileShellInner({
  initialTab = "dashboard",
  onPickMedia,
  customerWebOrigin,
}: {
  initialTab?: CustomerMobileTabKey;
  customerWebOrigin?: string;
  onPickMedia?: () => Promise<MobilePickedMedia | null>;
}): React.ReactElement {
  const { session, setSession, hydrated, theme, pendingMutations, colorScheme, setColorScheme, apiBaseUrl, platform } =
    useCustomerMobile();
  const [activeTab, setActiveTab] = useState<CustomerMobileTabKey>(initialTab);
  const [showAuth, setShowAuth] = useState(false);
  const [authInitialMode, setAuthInitialMode] = useState<"login" | "register">("login");
  const [footerPageKey, setFooterPageKey] = useState<MobilePublicPageKey | null>(null);
  const brand = useMobileBrandBootstrap(apiBaseUrl, "customer");

  useEffect(() => {
    setActiveTab(initialTab);
  }, [initialTab]);

  // Android hardware back button returns to Home tab before exiting app
  useEffect(() => {
    if (Platform.OS !== "android") return;
    const sub = BackHandler.addEventListener("hardwareBackPress", () => {
      if (session && activeTab !== "dashboard") {
        setActiveTab("dashboard");
        return true;
      }
      return false;
    });
    return () => sub.remove();
  }, [session, activeTab]);

  if (!hydrated) {
    return (
      <SafeAreaView style={[styles.center, { backgroundColor: theme.canvas }]}>
        <ActivityIndicator size="large" color={theme.primary} />
        <Text style={{ color: theme.textMuted, marginTop: 10, fontSize: 13 }}>
          Restoring SocionAI session...
        </Text>
      </SafeAreaView>
    );
  }

  if (!session) {
    return (
      <>
        <MobilePersonaLanding
          persona="customer"
          platform={platform}
          apiBaseUrl={apiBaseUrl}
          brand={brand}
          theme={theme}
          colorScheme={colorScheme}
          onToggleTheme={() => setColorScheme(colorScheme === "dark" ? "light" : "dark")}
          onOpenSignIn={() => {
            setAuthInitialMode("login");
            setShowAuth(true);
          }}
          onOpenRegister={() => {
            setAuthInitialMode("register");
            setShowAuth(true);
          }}
        />
        <MobileAuthModal
          visible={showAuth}
          onClose={() => setShowAuth(false)}
          apiBaseUrl={apiBaseUrl}
          persona="customer"
          platform={platform}
          theme={theme}
          initialMode={authInitialMode}
          onAuthenticated={async (nextSession) => {
            await setSession(nextSession);
            setShowAuth(false);
          }}
        />
      </>
    );
  }

  return (
    <SafeAreaView style={[styles.root, { backgroundColor: theme.canvas }]}>
      <View
        style={[
          styles.topBar,
          { backgroundColor: theme.surface, borderBottomColor: theme.border },
        ]}
      >
        <View>
          <Text style={[styles.brandEyebrow, { color: theme.primary }]}>SOCIONAI</Text>
          <Text style={[styles.brandTitle, { color: theme.textPrimary }]}>
            {TABS.find((t) => t.key === activeTab)?.label ?? "Workspace"}
          </Text>
        </View>
        <CustomerBlogLink origin={customerWebOrigin} />
        {pendingMutations.length > 0 ? (
          <View style={[styles.offlinePill, { backgroundColor: theme.warningSoft }]}>
            <Text style={{ color: theme.warning, fontSize: 11, fontWeight: "700" }}>
              {pendingMutations.length} Offline
            </Text>
          </View>
        ) : (
          <Text style={{ color: theme.textMuted, fontSize: 11, fontWeight: "600" }}>
            {colorScheme === "dark" ? "DARK" : "LIVE SYNC"}
          </Text>
        )}
      </View>

      <View style={styles.content}>
        {activeTab === "dashboard" && (
          <CustomerDashboardScreen onNavigateTab={setActiveTab} />
        )}
        {activeTab === "studio" && (
          <CustomerStudioPublishingScreen onPickMedia={onPickMedia} />
        )}
        {activeTab === "inbox" && <CustomerInboxCrmScreen />}
        {activeTab === "growth" && <CustomerGrowthOpsScreen />}
        {activeTab === "account" && (
          <>
            <CustomerAccountScreen />
            <View style={{ paddingHorizontal: 16, paddingBottom: 24 }}>
              <MobileFooterSection
                apiBaseUrl={apiBaseUrl}
                persona="customer"
                footer={brand.footer}
                theme={theme}
                onRefreshConfig={brand.refresh}
                onSelectLegalKey={(rawKey) => {
                  const normalized = normalizeMobilePageKey(rawKey);
                  if (normalized) setFooterPageKey(normalized);
                }}
              />
            </View>
          </>
        )}
      </View>
      <MobilePublicPageModal
        visible={footerPageKey !== null}
        persona="customer"
        pageKey={footerPageKey}
        theme={theme}
        onClose={() => setFooterPageKey(null)}
      />

      <View
        accessibilityRole="tablist"
        style={[
          styles.bottomBar,
          { backgroundColor: theme.surface, borderTopColor: theme.border },
        ]}
      >
        {TABS.map((tab) => {
          const active = tab.key === activeTab;
          return (
            <TouchableOpacity
              key={tab.key}
              accessibilityRole="tab"
              accessibilityState={{ selected: active }}
              accessibilityLabel={`${tab.label} tab`}
              onPress={() => setActiveTab(tab.key)}
              style={styles.tabBtn}
            >
              <Text
                accessible={false}
                style={{ color: active ? theme.primary : theme.textMuted, fontSize: 15, fontWeight: "700" }}
              >
                {TAB_ICONS[tab.key]}
              </Text>
              <Text
                style={[
                  styles.tabLabel,
                  { color: active ? theme.primary : theme.textMuted },
                ]}
              >
                {tab.label}
              </Text>
              {active ? (
                <View style={[styles.tabIndicator, { backgroundColor: theme.primary }]} />
              ) : null}
            </TouchableOpacity>
          );
        })}
      </View>
    </SafeAreaView>
  );
}

export function CustomerMobileShell({
  apiBaseUrl,
  platform,
  initialTab = "dashboard",
  onPickMedia,
  customerWebOrigin,
}: {
  apiBaseUrl: string;
  platform: MobilePlatformTarget;
  customerWebOrigin?: string;
  initialTab?: CustomerMobileTabKey;
  onPickMedia?: () => Promise<MobilePickedMedia | null>;
}): React.ReactElement {
  return (
    <CustomerMobileProvider apiBaseUrl={apiBaseUrl} platform={platform}>
      <CustomerMobileShellInner initialTab={initialTab} onPickMedia={onPickMedia} customerWebOrigin={customerWebOrigin} />
    </CustomerMobileProvider>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1 },
  center: { flex: 1, alignItems: "center", justifyContent: "center" },
  topBar: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    paddingHorizontal: 16,
    paddingVertical: 12,
    borderBottomWidth: 1,
  },
  brandEyebrow: { fontSize: 10, fontWeight: "800", letterSpacing: 1 },
  brandTitle: { fontSize: 17, fontWeight: "800" },
  offlinePill: { borderRadius: 999, paddingHorizontal: 10, paddingVertical: 4 },
  content: { flex: 1 },
  bottomBar: {
    flexDirection: "row",
    borderTopWidth: 1,
    paddingBottom: 6,
    paddingTop: 6,
  },
  tabBtn: {
    flex: 1,
    minHeight: 44,
    alignItems: "center",
    justifyContent: "center",
    gap: 4,
  },
  tabLabel: { fontSize: 12, fontWeight: "700" },
  tabIndicator: { width: 20, height: 3, borderRadius: 99 },
});
