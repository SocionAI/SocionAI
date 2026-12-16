/**
 * Tab navigator layout — bottom tabs: Dashboard, Approvals, Inbox, Calendar, Accounts.
 */
import { Tabs } from "expo-router";
import React from "react";
import { Text, TouchableOpacity, View } from "react-native";
import { useMobileSessionStore } from "../../src/store/session";
import { useNativeTheme, useNativeThemeStore } from "../../src/theme/nativeTheme";

function MobileHeaderRight(): React.ReactElement {
  const { colors, dark } = useNativeTheme();
  const setPreference = useNativeThemeStore((s) => s.setPreference);
  const user = useMobileSessionStore((s) => s.user);
  const logout = useMobileSessionStore((s) => s.logout);
  const firstName =
    user?.full_name?.trim().split(/\s+/)[0] ||
    user?.email?.split("@")[0] ||
    "User";

  return (
    <View style={{ flexDirection: "row", alignItems: "center", gap: 8, marginRight: 12 }}>
      <Text style={{ color: colors.text, fontSize: 12, fontWeight: "700" }}>
        Hi, {firstName}
      </Text>
      <TouchableOpacity
        accessibilityRole="button"
        accessibilityLabel="Toggle theme"
        onPress={() => void setPreference(dark ? "light" : "dark")}
        style={{
          paddingHorizontal: 8,
          paddingVertical: 5,
          borderRadius: 6,
          borderWidth: 1,
          borderColor: colors.border,
          backgroundColor: colors.background,
        }}
      >
        <Text style={{ color: colors.text, fontSize: 11, fontWeight: "700" }}>
          {dark ? "Dark" : "Light"}
        </Text>
      </TouchableOpacity>
      <TouchableOpacity
        accessibilityRole="button"
        accessibilityLabel="Sign Out"
        onPress={() => void logout()}
        style={{
          paddingHorizontal: 8,
          paddingVertical: 5,
          borderRadius: 6,
          backgroundColor: colors.primary,
        }}
      >
        <Text style={{ color: "#FFFFFF", fontSize: 11, fontWeight: "700" }}>
          Sign Out
        </Text>
      </TouchableOpacity>
    </View>
  );
}

export default function TabLayout() {
  const { colors } = useNativeTheme();
  return (
    <Tabs
      screenOptions={{
        headerShown: true,
        headerRight: () => <MobileHeaderRight />,
        tabBarStyle: {
          backgroundColor: colors.surface,
          borderTopColor: colors.border,
        },
        tabBarActiveTintColor: colors.primary,
        tabBarInactiveTintColor: colors.textSecondary,
        headerStyle: { backgroundColor: colors.surface },
        headerTintColor: colors.text,
      }}
    >
      <Tabs.Screen
        name="index"
        options={{ title: "Dashboard", tabBarLabel: "Dash" }}
      />
      <Tabs.Screen
        name="campaigns"
        options={{ title: "Campaigns", tabBarLabel: "Campaigns" }}
      />
      <Tabs.Screen
        name="inbox"
        options={{ title: "Inbox", tabBarLabel: "Inbox" }}
      />
      <Tabs.Screen
        name="calendar"
        options={{ title: "Calendar", tabBarLabel: "Calendar" }}
      />
      <Tabs.Screen
        name="more"
        options={{ title: "More Workspaces", tabBarLabel: "More" }}
      />
      <Tabs.Screen name="crm" options={{ title: "CRM", href: null }} />
      <Tabs.Screen name="analytics" options={{ title: "Analytics", href: null }} />
      <Tabs.Screen name="seo" options={{ title: "SEO & SMO", href: null }} />
      <Tabs.Screen name="creative" options={{ title: "Creative Studio", href: null }} />
      <Tabs.Screen name="approvals" options={{ title: "Approvals", href: null }} />
      <Tabs.Screen name="accounts" options={{ title: "Accounts", href: null }} />
    </Tabs>
  );
}
