/**
 * Tab navigator layout — bottom tabs: Dashboard, Approvals, Inbox, Calendar, Accounts.
 */
import { Tabs } from "expo-router";

export default function TabLayout() {
  return (
    <Tabs
      screenOptions={{
        headerShown: true,
        tabBarStyle: { backgroundColor: "#0f172a", borderTopColor: "#1e293b" },
        tabBarActiveTintColor: "#3b82f6",
        tabBarInactiveTintColor: "#64748b",
        headerStyle: { backgroundColor: "#0f172a" },
        headerTintColor: "#f8fafc",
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
