/**
 * Accounts screen — connected social accounts + profile + notifications.
 */
import React, { useEffect, useState } from "react";
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  ActivityIndicator,
  TouchableOpacity,
  Alert,
} from "react-native";
import { apiGet } from "../../src/services/apiClient";
import { useMobileSessionStore } from "../../src/store/session";
import { useRouter } from "expo-router";
import type { ConnectionsOverviewDTO } from "@damco/ts-types";
import {
  NativeButton,
  NativeChoice,
  NativeMessage,
} from "../../src/components/automation/NativeAutomationControls";
import {
  nativeTokens as tokens,
  useNativeTheme,
  type NativeThemeColors,
} from "../../src/theme/nativeTheme";

interface ConnectedAccount {
  id: string;
  platform: string;
  account_name: string;
  connection_status: string;
  expires_at: string | null;
}

interface ConnectionsOverview {
  connected: number;
  expired: number;
  error: number;
  accounts: ConnectedAccount[];
}

export default function AccountsScreen() {
  const [overview, setOverview] = useState<ConnectionsOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const { user, logout, activeOrgId, organizations, setActiveOrg } =
    useMobileSessionStore();
  const router = useRouter();
  const { colors } = useNativeTheme();
  const styles = accountStyles(colors);
  const [loadError, setLoadError] = useState(false);
  const [reload, setReload] = useState(0);
  const statusColors: Record<string, string> = {
    active: colors.success,
    connected: colors.success,
    expired: colors.warning,
    error: colors.error,
    revoked: colors.error,
  };

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setOverview(null);
    setLoadError(false);
    apiGet<ConnectionsOverviewDTO>("/api/v1/integrations/overview", {
      organizationId: activeOrgId,
      signal: controller.signal,
    })
      .then((data) => {
        if (controller.signal.aborted) return;
        const accounts = data.providers.flatMap((provider) =>
          provider.connections.map((connection) => ({
            id: connection.id,
            platform: provider.provider_key,
            account_name: connection.display_label,
            connection_status: connection.status.toLowerCase(),
            expires_at: connection.token_expires_at ?? null,
          })),
        );
        setOverview({
          connected: data.summary.connected_accounts_count,
          expired: accounts.filter(
            (account) => account.connection_status === "expired",
          ).length,
          error: data.summary.attention_required_count,
          accounts,
        });
      })
      .catch(() => {
        if (!controller.signal.aborted) setLoadError(true);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [activeOrgId, reload]);

  async function handleLogout() {
    Alert.alert("Sign Out", "Are you sure you want to sign out?", [
      { text: "Cancel", style: "cancel" },
      { text: "Sign Out", style: "destructive", onPress: () => void logout() },
    ]);
  }

  return (
    <ScrollView style={styles.root} contentContainerStyle={styles.content}>
      {user && (
        <View style={styles.profileCard}>
          <View style={styles.avatar}>
            <Text style={styles.avatarText}>
              {(user.full_name ?? user.email)[0]?.toUpperCase() ?? "U"}
            </Text>
          </View>
          <View style={styles.profileInfo}>
            <Text style={styles.profileName}>{user.full_name}</Text>
            <Text style={styles.profileEmail}>{user.email}</Text>
            {user.platform_role && (
              <Text style={styles.rolePill}>{user.platform_role}</Text>
            )}
          </View>
        </View>
      )}

      <View style={styles.tools}>
        <NativeChoice
          label="Workspace"
          value={activeOrgId ?? ""}
          options={organizations.map((organization) => ({
            value: organization.id,
            label: organization.name,
          }))}
          onChange={setActiveOrg}
        />
        <NativeButton
          label="Marketing automation"
          onPress={() => router.push("/automations")}
          testID="mobile-open-automations"
        />
      </View>
      <Text style={styles.sectionTitle}>Connected Accounts</Text>
      {loading && (
        <ActivityIndicator color={colors.primary} style={styles.spinner} />
      )}
      {loadError && (
        <>
          <NativeMessage
            message="We couldn't load connected accounts. Refresh to try again."
            error
          />
          <NativeButton
            label="Refresh connected accounts"
            onPress={() => setReload((value) => value + 1)}
          />
        </>
      )}
      {overview && (
        <>
          <View style={styles.summaryRow}>
            <SumBadge
              label="Active"
              value={overview.connected}
              color={colors.success}
            />
            <SumBadge
              label="Expired"
              value={overview.expired}
              color={colors.warning}
            />
            <SumBadge
              label="Attention"
              value={overview.error}
              color={colors.error}
            />
          </View>
          {overview.accounts.map((acc) => (
            <View key={acc.id} style={styles.accountCard}>
              <View
                style={[
                  styles.statusDot,
                  {
                    backgroundColor:
                      statusColors[acc.connection_status] ??
                      colors.textSecondary,
                  },
                ]}
              />
              <View style={styles.accountInfo}>
                <Text style={styles.accountName}>{acc.account_name}</Text>
                <Text style={styles.accountPlatform}>
                  {acc.platform.replace(/_/g, " ")}
                </Text>
              </View>
              <Text style={styles.accountStatus}>{acc.connection_status}</Text>
            </View>
          ))}
        </>
      )}

      <TouchableOpacity style={styles.logoutBtn} onPress={handleLogout}>
        <Text style={styles.logoutText}>Sign Out</Text>
      </TouchableOpacity>
    </ScrollView>
  );
}

function SumBadge({
  label,
  value,
  color,
}: {
  label: string;
  value: number;
  color: string;
}) {
  const { colors } = useNativeTheme();
  const styles = accountStyles(colors);
  return (
    <View style={[styles.sumBadge, { borderColor: color }]}>
      <Text style={[styles.sumValue, { color }]}>{value}</Text>
      <Text style={styles.sumLabel}>{label}</Text>
    </View>
  );
}

function accountStyles(colors: NativeThemeColors) {
  return StyleSheet.create({
    tools: { gap: tokens.space.md, marginBottom: tokens.space.xl },
    root: { flex: 1, backgroundColor: colors.background },
    content: { padding: tokens.space.lg, paddingBottom: tokens.space.xxl },
    profileCard: {
      flexDirection: "row",
      backgroundColor: colors.surface,
      borderRadius: tokens.radius.surface,
      padding: tokens.space.lg,
      gap: tokens.space.md,
      alignItems: "center",
      marginBottom: tokens.space.xl,
    },
    avatar: {
      width: tokens.controlHeight,
      height: tokens.controlHeight,
      borderRadius: tokens.space.xl,
      backgroundColor: colors.primary,
      justifyContent: "center",
      alignItems: "center",
    },
    avatarText: {
      color: colors.onPrimary,
      fontSize: tokens.font.title,
      fontWeight: tokens.weight.strong,
    },
    profileInfo: { flex: 1, gap: tokens.space.xs },
    profileName: {
      fontSize: tokens.font.section,
      fontWeight: tokens.weight.strong,
      color: colors.text,
    },
    profileEmail: { fontSize: tokens.font.body, color: colors.textSecondary },
    rolePill: {
      fontSize: tokens.font.caption,
      color: colors.primary,
      backgroundColor: colors.surfaceSecondary,
      paddingHorizontal: tokens.space.sm,
      paddingVertical: tokens.space.xs,
      borderRadius: tokens.radius.control,
      alignSelf: "flex-start",
      marginTop: tokens.space.xs,
    },
    sectionTitle: {
      fontSize: tokens.font.section,
      fontWeight: tokens.weight.strong,
      color: colors.text,
      marginBottom: tokens.space.md,
    },
    spinner: { marginVertical: tokens.space.xl },
    summaryRow: {
      flexDirection: "row",
      gap: tokens.space.md,
      marginBottom: tokens.space.lg,
    },
    sumBadge: {
      flex: 1,
      borderWidth: tokens.borderWidth,
      borderRadius: tokens.radius.control,
      padding: tokens.space.md,
      alignItems: "center",
    },
    sumValue: { fontSize: tokens.font.title, fontWeight: tokens.weight.strong },
    sumLabel: {
      fontSize: tokens.font.caption,
      color: colors.textSecondary,
      marginTop: tokens.space.xs,
    },
    accountCard: {
      flexDirection: "row",
      backgroundColor: colors.surface,
      borderRadius: tokens.radius.control,
      padding: tokens.space.md,
      gap: tokens.space.md,
      alignItems: "center",
      marginBottom: tokens.space.sm,
    },
    statusDot: {
      width: tokens.space.md,
      height: tokens.space.md,
      borderRadius: tokens.radius.control,
    },
    accountInfo: { flex: 1 },
    accountName: {
      fontSize: tokens.font.body,
      fontWeight: tokens.weight.medium,
      color: colors.text,
    },
    accountPlatform: {
      fontSize: tokens.font.caption,
      color: colors.textSecondary,
      textTransform: "capitalize",
    },
    accountStatus: {
      fontSize: tokens.font.caption,
      color: colors.textSecondary,
      textTransform: "capitalize",
    },
    logoutBtn: {
      backgroundColor: colors.surface,
      borderRadius: tokens.radius.control,
      padding: tokens.space.lg,
      alignItems: "center",
      marginTop: tokens.space.xxl,
      minHeight: tokens.controlHeight,
    },
    logoutText: {
      color: colors.error,
      fontWeight: tokens.weight.strong,
      fontSize: tokens.font.body,
    },
  });
}
