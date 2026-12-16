import { useRouter } from "expo-router";
import React from "react";
import { ScrollView, Text, TouchableOpacity, View } from "react-native";
import { useNativeTheme } from "../../src/theme/nativeTheme";

const MORE_WORKSPACES = [
  { group: "Studio & Operations", label: "Marketing Automation", route: "/automations" },
  { group: "Studio & Operations", label: "AI Creative Studio", route: "/(tabs)/creative" },
  { group: "Studio & Operations", label: "Content Approvals", route: "/(tabs)/approvals" },
  { group: "Studio & Operations", label: "CRM & Leads", route: "/(tabs)/crm" },
  { group: "Analytics & Growth", label: "Analytics & BI", route: "/(tabs)/analytics" },
  { group: "Analytics & Growth", label: "SEO & SMO", route: "/(tabs)/seo" },
  { group: "Overview", label: "Connected Accounts", route: "/(tabs)/accounts" },
] as const;

export default function MoreWorkspacesScreen(): React.ReactElement {
  const router = useRouter();
  const { colors } = useNativeTheme();

  return (
    <ScrollView style={{ flex: 1, backgroundColor: colors.background }} contentContainerStyle={{ padding: 16, gap: 10 }}>
      <Text style={{ color: colors.text, fontSize: 16, fontWeight: "700", marginBottom: 4 }}>
        All Workspaces
      </Text>
      {MORE_WORKSPACES.map((item) => (
        <TouchableOpacity
          key={item.route}
          accessibilityRole="button"
          onPress={() => router.push(item.route as never)}
          style={{
            backgroundColor: colors.surface,
            borderWidth: 1,
            borderColor: colors.border,
            borderRadius: 10,
            padding: 14,
            flexDirection: "row",
            justifyContent: "space-between",
            alignItems: "center",
          }}
        >
          <View>
            <Text style={{ color: colors.primary, fontSize: 10, fontWeight: "700", textTransform: "uppercase" }}>
              {item.group}
            </Text>
            <Text style={{ color: colors.text, fontSize: 14, fontWeight: "700", marginTop: 2 }}>
              {item.label}
            </Text>
          </View>
          <Text style={{ color: colors.textSecondary, fontSize: 16, fontWeight: "700" }}>›</Text>
        </TouchableOpacity>
      ))}
    </ScrollView>
  );
}
