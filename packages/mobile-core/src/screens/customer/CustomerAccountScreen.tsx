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

const ACCOUNT_LEGAL_LINKS = [
  {
    key: "privacy",
    label: "Privacy",
    title: "Privacy Policy",
    body: "OAuth tokens are encrypted with AES-256-GCM and tenant records are isolated via PostgreSQL FORCE ROW LEVEL SECURITY.",
  },
  {
    key: "terms",
    label: "Terms",
    title: "Terms of Service",
    body: "Use of SocionAI follows connected channel policies, including manual approval for <3-star review replies and explicit messaging opt-in.",
  },
  {
    key: "status",
    label: "Status",
    title: "Service Status",
    body: "API Control Plane (/api/v1/health), PostgreSQL 16 RLS, Redis, and Celery workers are monitored continuously.",
  },
] as const;

interface UsageSummary {
  total_tokens?: number;
  total_requests?: number;
  image_count?: number;
  video_seconds?: number;
  verified_cost_usd?: string | null;
}

interface SubscriptionSummary {
  plan_name?: string | null;
  plan_code?: string | null;
  status?: string;
  billing_cycle?: string;
  currency?: string;
  unit_price?: string | number;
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
  const [activeLegalKey, setActiveLegalKey] = useState<"privacy" | "terms" | "status" | null>(null);
  const [usage, setUsage] = useState<UsageSummary | null>(null);
  const [subscription, setSubscription] = useState<SubscriptionSummary | null>(null);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [tickets, setTickets] = useState<TicketItem[]>([]);
  const [ticketSubject, setTicketSubject] = useState("");
  const [busy, setBusy] = useState(false);
  const [signOutBusy, setSignOutBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);

  const loadAccountData = useCallback(async () => {
    if (!session?.access_token) return;
    const opts = { accessToken: session.access_token, organizationId: activeOrgId };
    const [us, sub, nt, tk] = await Promise.allSettled([
      mobileApiRequest<UsageSummary>(apiBaseUrl, "/api/v1/ai/usage", opts),
      mobileApiRequest<SubscriptionSummary | null>(
        apiBaseUrl,
        "/api/v1/billing/subscriptions/current",
        opts,
      ),
      mobileApiRequest<{ items?: NotificationItem[] } | NotificationItem[]>(
        apiBaseUrl,
        "/api/v1/publishing/notifications",
        opts,
      ),
      mobileApiRequest<TicketItem[]>(apiBaseUrl, "/api/v1/engagement/tickets", opts),
    ]);
    if (us.status === "fulfilled") setUsage(us.value);
    if (sub.status === "fulfilled") setSubscription(sub.value ?? null);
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
          <View style={[styles.legalSection, { borderTopColor: theme.border }]}>
            <Text style={[styles.itemSub, { color: theme.textMuted }]}>Legal &amp; Status</Text>
            <SocionChipGroup
              theme={theme}
              value={activeLegalKey ?? "privacy"}
              onChange={(key) => setActiveLegalKey(activeLegalKey === key ? null : key)}
              options={ACCOUNT_LEGAL_LINKS.map((item) => ({ value: item.key, label: item.label }))}
            />
            {activeLegalKey ? (
              <View
                style={[
                  styles.listItem,
                  { borderColor: theme.border, backgroundColor: theme.surfaceMuted },
                ]}
              >
                <Text style={[styles.itemTitle, { color: theme.textPrimary }]}>
                  {ACCOUNT_LEGAL_LINKS.find((item) => item.key === activeLegalKey)?.title}
                </Text>
                <Text style={[styles.itemSub, { color: theme.textSecondary }]}>
                  {ACCOUNT_LEGAL_LINKS.find((item) => item.key === activeLegalKey)?.body}
                </Text>
              </View>
            ) : null}
          </View>
          <SocionButton
            theme={theme}
            variant="danger"
            label="Sign Out"
            icon={<Text accessible={false} style={{ color: theme.white, fontSize: 16, fontWeight: "700" }}>⇥</Text>}
            loading={signOutBusy}
            onPress={() => {
              setSignOutBusy(true);
              void signOut().finally(() => setSignOutBusy(false));
            }}
          />
        </SocionCard>
      ) : null}

      {subTab === "billing" ? (
        <SocionCard theme={theme}>
          <SocionSectionHeader
            theme={theme}
            title="Subscription & AI Token Usage"
            subtitle="Read-only plan & FinOps token metering synced with Web Billing"
            actionLabel="Refresh"
            onAction={() => void loadAccountData()}
          />
          <View
            style={[styles.listItem, { borderColor: theme.border, backgroundColor: theme.surfaceMuted }]}
          >
            <View style={styles.rowBetween}>
              <Text style={[styles.itemTitle, { color: theme.textPrimary }]}>
                {subscription?.plan_name || subscription?.plan_code || "No active plan"}
              </Text>
              <SocionBadge
                theme={theme}
                label={subscription?.status ?? "FREE / NONE"}
                tone={subscription?.status === "ACTIVE" ? "success" : "neutral"}
              />
            </View>
            {subscription ? (
              <Text style={[styles.itemSub, { color: theme.textSecondary }]}>
                Cycle: {subscription.billing_cycle ?? "—"} · Price:{" "}
                {subscription.currency ?? "USD"} {String(subscription.unit_price ?? "0.00")}
              </Text>
            ) : (
              <Text style={[styles.itemSub, { color: theme.textMuted }]}>
                Manage upgrades, invoices, and payment methods in the Customer Web Portal.
              </Text>
            )}
          </View>
          <View style={styles.rowGap}>
            <SocionStatCard
              theme={theme}
              label="AI Tokens (30d)"
              value={
                usage?.total_tokens !== undefined ? usage.total_tokens.toLocaleString() : "0"
              }
              hint={`${usage?.total_requests ?? 0} requests`}
            />
            <SocionStatCard
              theme={theme}
              label="Verified AI Cost"
              value={
                usage?.verified_cost_usd
                  ? `$${Number(usage.verified_cost_usd).toFixed(2)}`
                  : "$0.00"
              }
              hint={`${usage?.image_count ?? 0} img · ${usage?.video_seconds ?? 0}s vid`}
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
  legalSection: { borderTopWidth: 1, paddingTop: 10, gap: 8 },
});
