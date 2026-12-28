import React, { useCallback, useEffect, useState } from "react";
import { ScrollView, StyleSheet, Text, View } from "react-native";
import { MobileApiError, mobileApiRequest } from "../../apiClient";
import { MobileSecurityPanel } from "../../components/MobileSecurityPanel";
import {
  SocionBadge,
  SocionButton,
  SocionCard,
  SocionChipGroup,
  SocionEmptyState,
  SocionInput,
  SocionSectionHeader,
  SocionStatCard,
  SocionStatusBanner,
} from "../../components/MobileUiPrimitives";
import { useCustomerMobile } from "../../customerSession";

type AccountSubTab = "profile" | "billing" | "notifications" | "security" | "support";

interface UsageSummary {
  tokens_used?: number;
  tokens_limit?: number;
  estimated_cost_usd?: number;
}

interface NotificationItem {
  id: string;
  title?: string;
  message?: string;
  is_read?: boolean;
}

interface TicketItem {
  id: string;
  subject: string;
  priority: string;
  status: string;
}

export function CustomerAccountScreen(): React.ReactElement {
  const {
    apiBaseUrl,
    session,
    activeOrgId,
    theme,
    colorScheme,
    setColorScheme,
    signOut,
  } = useCustomerMobile();

  const [subTab, setSubTab] = useState<AccountSubTab>("profile");
  const [usage, setUsage] = useState<UsageSummary | null>(null);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [tickets, setTickets] = useState<TicketItem[]>([]);
  const [ticketSubject, setTicketSubject] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);

  const loadAccountData = useCallback(async () => {
    if (!session?.access_token) return;
    const opts = { accessToken: session.access_token, organizationId: activeOrgId };
    const [us, nt, tk] = await Promise.allSettled([
      mobileApiRequest<UsageSummary>(apiBaseUrl, "/api/v1/ai/usage", opts),
      mobileApiRequest<{ items?: NotificationItem[] } | NotificationItem[]>(
        apiBaseUrl,
        "/api/v1/publishing/notifications",
        opts,
      ),
      mobileApiRequest<TicketItem[]>(apiBaseUrl, "/api/v1/engagement/tickets", opts),
    ]);
    if (us.status === "fulfilled") setUsage(us.value);
    if (nt.status === "fulfilled") {
      const val = nt.value;
      setNotifications(Array.isArray(val) ? val : val?.items ?? []);
    }
    if (tk.status === "fulfilled" && Array.isArray(tk.value)) setTickets(tk.value);
  }, [apiBaseUrl, session?.access_token, activeOrgId]);

  useEffect(() => {
    void loadAccountData();
  }, [loadAccountData]);

  const handleMarkAllRead = async () => {
    if (!session?.access_token) return;
    try {
      await mobileApiRequest(apiBaseUrl, "/api/v1/publishing/notifications/read-all", {
        method: "POST",
        accessToken: session.access_token,
        organizationId: activeOrgId,
      });
      setInfo("All notifications marked as read.");
      await loadAccountData();
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Unable to update notifications.");
    }
  };

  const handleCreateTicket = async () => {
    if (!ticketSubject.trim() || !session?.access_token) return;
    setBusy(true);
    setErr(null);
    try {
      await mobileApiRequest(apiBaseUrl, "/api/v1/engagement/tickets", {
        method: "POST",
        accessToken: session.access_token,
        organizationId: activeOrgId,
        body: { subject: ticketSubject.trim(), category: "general", priority: "normal" },
      });
      setTicketSubject("");
      setInfo("Support ticket created.");
      await loadAccountData();
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to create ticket.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <ScrollView contentContainerStyle={styles.container}>
      <SocionChipGroup
        theme={theme}
        value={subTab}
        onChange={setSubTab}
        options={[
          { value: "profile", label: "Profile" },
          { value: "billing", label: "Billing & AI" },
          { value: "notifications", label: `Alerts (${notifications.length})` },
          { value: "security", label: "Security" },
          { value: "support", label: "Support" },
        ]}
      />

      <SocionStatusBanner theme={theme} message={err} tone="error" />
      <SocionStatusBanner theme={theme} message={info} tone="success" />

      {subTab === "profile" ? (
        <SocionCard theme={theme}>
          <SocionSectionHeader
            theme={theme}
            title={session?.user.full_name ?? "Customer User"}
            subtitle={session?.user.email ?? ""}
          />
          <View style={styles.rowBetween}>
            <Text style={{ color: theme.textSecondary, fontSize: 13 }}>Appearance</Text>
            <SocionChipGroup
              theme={theme}
              value={colorScheme}
              onChange={setColorScheme}
              options={[
                { value: "light", label: "Light" },
                { value: "dark", label: "Dark" },
              ]}
            />
          </View>
          <SocionButton theme={theme} variant="danger" label="Sign Out" onPress={() => void signOut()} />
        </SocionCard>
      ) : null}

      {subTab === "billing" ? (
        <SocionCard theme={theme}>
          <SocionSectionHeader
            theme={theme}
            title="Subscription & AI Token Usage"
            subtitle="Two-phase FinOps token metering synced with Web Billing"
          />
          <View style={styles.rowGap}>
            <SocionStatCard
              theme={theme}
              label="AI Tokens Used"
              value={
                usage?.tokens_used !== undefined ? usage.tokens_used.toLocaleString() : "0"
              }
              hint={
                usage?.tokens_limit !== undefined
                  ? `of ${usage.tokens_limit.toLocaleString()}`
                  : "Current cycle"
              }
            />
            <SocionStatCard
              theme={theme}
              label="Estimated Usage"
              value={
                usage?.estimated_cost_usd !== undefined
                  ? `$${usage.estimated_cost_usd.toFixed(2)}`
                  : "$0.00"
              }
            />
          </View>
        </SocionCard>
      ) : null}

      {subTab === "notifications" ? (
        <SocionCard theme={theme}>
          <SocionSectionHeader
            theme={theme}
            title="Notifications"
            subtitle="Publishing, approval, and security alerts"
            actionLabel="Mark All Read"
            onAction={() => void handleMarkAllRead()}
          />
          {notifications.length === 0 ? (
            <SocionEmptyState
              theme={theme}
              title="No notifications"
              description="You are all caught up."
            />
          ) : (
            notifications.slice(0, 12).map((n) => (
              <View
                key={n.id}
                style={[styles.listItem, { borderColor: theme.border, backgroundColor: theme.surfaceMuted }]}
              >
                <View style={styles.rowBetween}>
                  <Text style={[styles.itemTitle, { color: theme.textPrimary }]}>
                    {n.title || "Workspace Alert"}
                  </Text>
                  <SocionBadge
                    theme={theme}
                    label={n.is_read ? "READ" : "NEW"}
                    tone={n.is_read ? "neutral" : "primary"}
                  />
                </View>
                <Text style={[styles.itemSub, { color: theme.textSecondary }]}>
                  {n.message || ""}
                </Text>
              </View>
            ))
          )}
        </SocionCard>
      ) : null}

      {subTab === "security" && session ? (
        <MobileSecurityPanel
          apiBaseUrl={apiBaseUrl}
          accessToken={session.access_token}
          organizationId={activeOrgId}
        />
      ) : null}

      {subTab === "support" ? (
        <SocionCard theme={theme}>
          <SocionSectionHeader
            theme={theme}
            title={`Help Desk (${tickets.length})`}
            subtitle="Create and track workspace support tickets"
          />
          <SocionInput
            theme={theme}
            value={ticketSubject}
            onChangeText={setTicketSubject}
            placeholder="Describe your issue..."
          />
          <SocionButton
            theme={theme}
            loading={busy}
            label="Submit Ticket"
            onPress={() => void handleCreateTicket()}
          />
          {tickets.map((t) => (
            <View
              key={t.id}
              style={[styles.listItem, { borderColor: theme.border, backgroundColor: theme.surfaceMuted }]}
            >
              <View style={styles.rowBetween}>
                <Text style={[styles.itemTitle, { color: theme.textPrimary }]}>{t.subject}</Text>
                <SocionBadge theme={theme} label={t.status || "OPEN"} tone="primary" />
              </View>
            </View>
          ))}
        </SocionCard>
      ) : null}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: 16, gap: 14 },
  rowGap: { flexDirection: "row", gap: 10 },
  rowBetween: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  listItem: { borderWidth: 1, borderRadius: 10, padding: 12, gap: 4 },
  itemTitle: { fontSize: 14, fontWeight: "700", flex: 1 },
  itemSub: { fontSize: 12 },
});
