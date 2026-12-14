/**
 * Tab navigator layout — bottom tabs: Dashboard, Approvals, Inbox, Calendar, Accounts.
 */
import { Tabs } from "expo-router";
import { useNativeTheme } from "../../src/theme/nativeTheme";

export default function TabLayout() {
  const { colors } = useNativeTheme();
  return (
    <Tabs
      screenOptions={{
        headerShown: true,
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
        options={{ title: "Dashboard", tabBarLabel: "Dashboard" }}
      />
      <Tabs.Screen
        name="campaigns"
        options={{ title: "Campaigns", tabBarLabel: "Campaigns" }}
      />
      <Tabs.Screen
        name="crm"
        options={{ title: "CRM", tabBarLabel: "CRM" }}
      />
      <Tabs.Screen
        name="analytics"
        options={{ title: "Analytics", tabBarLabel: "Analytics" }}
      />
      <Tabs.Screen
        name="seo"
        options={{ title: "SEO & SMO", tabBarLabel: "SEO & SMO" }}
      />
      <Tabs.Screen
        name="creative"
        options={{ title: "Creative Studio", tabBarLabel: "Creative" }}
      />
      <Tabs.Screen
        name="approvals"
        options={{ title: "Approvals", tabBarLabel: "Approvals" }}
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
        name="accounts"
        options={{ title: "Accounts", tabBarLabel: "Accounts" }}
      />
    </Tabs>
  );
}
