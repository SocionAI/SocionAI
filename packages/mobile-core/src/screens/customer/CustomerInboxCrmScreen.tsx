import React, { useCallback, useEffect, useState } from "react";
import { ScrollView, StyleSheet, Text, TouchableOpacity, View } from "react-native";
import { MobileApiError, mobileApiRequest } from "../../apiClient";
import {
  SocionBadge,
  SocionButton,
  SocionCard,
  SocionChipGroup,
  SocionEmptyState,
  SocionInput,
  SocionSectionHeader,
  SocionStatusBanner,
} from "../../components/MobileUiPrimitives";
import { SocionMobileTelephonyCard } from "../../components/SocionMobileTelephonyCard";
import { useCustomerMobile } from "../../customerSession";

type InboxSubTab = "inbox" | "reviews" | "crm" | "telephony";

interface ConversationItem {
  id: string;
  sender_name?: string;
  channel?: string;
  last_message?: string;
  status?: string;
}

interface ReviewItem {
  id: string;
  author_name?: string;
  rating?: number;
  comment?: string;
  status?: string;
}

interface LeadItem {
  id: string;
  full_name?: string;
  email?: string;
  status?: string;
  source?: string;
}

export function CustomerInboxCrmScreen(): React.ReactElement {
  const { apiBaseUrl, session, activeOrgId, theme, requestWithOfflineSupport } =
    useCustomerMobile();

  const [subTab, setSubTab] = useState<InboxSubTab>("inbox");
  const [conversations, setConversations] = useState<ConversationItem[]>([]);
  const [selectedConvId, setSelectedConvId] = useState<string | null>(null);
  const [replyText, setReplyText] = useState("");

  const [reviews, setReviews] = useState<ReviewItem[]>([]);
  const [reviewReply, setReviewReply] = useState("");

  const [leads, setLeads] = useState<LeadItem[]>([]);
  const [leadName, setLeadName] = useState("");
  const [leadEmail, setLeadEmail] = useState("");

  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    if (!session?.access_token) return;
    setErr(null);
    const opts = { accessToken: session.access_token, organizationId: activeOrgId };
    const [convRes, revRes, leadRes] = await Promise.allSettled([
      mobileApiRequest<ConversationItem[]>(apiBaseUrl, "/api/v1/inbox/conversations", opts),
      mobileApiRequest<ReviewItem[]>(apiBaseUrl, "/api/v1/inbox/conversations", opts),
      mobileApiRequest<LeadItem[]>(apiBaseUrl, "/api/v1/crm/leads", opts),
    ]);
    if (convRes.status === "fulfilled" && Array.isArray(convRes.value)) {
      setConversations(convRes.value);
    }
    if (revRes.status === "fulfilled" && Array.isArray(revRes.value)) {
      setReviews(revRes.value);
    }
    if (leadRes.status === "fulfilled" && Array.isArray(leadRes.value)) {
      setLeads(leadRes.value);
    }
  }, [apiBaseUrl, session?.access_token, activeOrgId]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleSendReply = async (convId: string) => {
    if (!replyText.trim()) return;
    setBusy(true);
    setErr(null);
    setInfo(null);
    try {
      const res = await requestWithOfflineSupport(
        `/api/v1/inbox/conversations/${convId}/reply`,
        {
          method: "POST",
          label: "Send inbox reply",
          body: { message: replyText.trim() },
        },
      );
      setReplyText("");
      setInfo(res.queued ? "Reply queued offline." : "Reply sent.");
      if (!res.queued) await loadAll();
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to send reply.");
    } finally {
      setBusy(false);
    }
  };

  const handleReplyReview = async (rev: ReviewItem) => {
    if (!reviewReply.trim()) return;
    setBusy(true);
    setErr(null);
    setInfo(null);
    const requiresApproval = (rev.rating ?? 5) < 3;
    try {
      const res = await requestWithOfflineSupport(`/api/v1/inbox/conversations/${rev.id}/reply`, {
        method: "POST",
        label: "Reply to review",
        body: {
          reply_text: reviewReply.trim(),
          require_manual_approval: requiresApproval,
        },
      });
      setReviewReply("");
      setInfo(
        res.queued
          ? "Review reply queued offline."
          : requiresApproval
            ? "Reply routed to Approvals (<3-star review policy)."
            : "Review reply published.",
      );
      if (!res.queued) await loadAll();
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to submit review reply.");
    } finally {
      setBusy(false);
    }
  };

  const handleCreateLead = async () => {
    if (!leadName.trim() || !leadEmail.trim()) {
      setErr("Enter lead name and email.");
      return;
    }
    setBusy(true);
    setErr(null);
    setInfo(null);
    try {
      const res = await requestWithOfflineSupport("/api/v1/crm/leads", {
        method: "POST",
        label: "Create CRM lead",
        body: {
          full_name: leadName.trim(),
          email: leadEmail.trim(),
          source: "MOBILE_APP",
        },
      });
      setLeadName("");
      setLeadEmail("");
      setInfo(res.queued ? "Lead saved offline." : "Lead created.");
      if (!res.queued) await loadAll();
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to create lead.");
    } finally {
      setBusy(false);
    }
  };

  const handleUpdateLeadStage = async (leadId: string, nextStatus: string) => {
    try {
      await requestWithOfflineSupport(`/api/v1/crm/leads/${leadId}`, {
        method: "PATCH",
        label: `Update lead stage to ${nextStatus}`,
        body: { status: nextStatus },
      });
      setInfo(`Lead moved to ${nextStatus}.`);
      await loadAll();
    } catch (e) {
      setErr(e instanceof MobileApiError ? e.message : "Failed to update lead stage.");
    }
  };

  return (
    <ScrollView contentContainerStyle={styles.container}>
      <SocionChipGroup
        theme={theme}
        value={subTab}
        onChange={setSubTab}
        options={[
          { value: "inbox", label: `Inbox (${conversations.length})` },
          { value: "reviews", label: `Reviews (${reviews.length})` },
          { value: "crm", label: `CRM (${leads.length})` },
          { value: "telephony", label: "Telephony" },
        ]}
      />

      <SocionStatusBanner theme={theme} message={err} tone="error" />
      <SocionStatusBanner theme={theme} message={info} tone="success" />

      {subTab === "inbox" ? (
        <SocionCard theme={theme}>
          <SocionSectionHeader
            theme={theme}
            title="Unified Social Inbox"
            subtitle="Respond to DMs and comments across channels"
            actionLabel="Refresh"
            onAction={() => void loadAll()}
          />
          {conversations.length === 0 ? (
            <SocionEmptyState
              theme={theme}
              title="Inbox is clear"
              description="New social messages and comments will appear here."
            />
          ) : (
            conversations.slice(0, 12).map((c) => {
              const expanded = selectedConvId === c.id;
              return (
                <View
                  key={c.id}
                  style={[styles.listItem, { borderColor: theme.border, backgroundColor: theme.surfaceMuted }]}
                >
                  <TouchableOpacity onPress={() => setSelectedConvId(expanded ? null : c.id)}>
                    <View style={styles.rowBetween}>
                      <Text style={[styles.itemTitle, { color: theme.textPrimary }]}>
                        {c.sender_name || "Customer"}
                      </Text>
                      <SocionBadge theme={theme} label={(c.channel || "SOCIAL").toUpperCase()} tone="primary" />
                    </View>
                    <Text style={[styles.itemSub, { color: theme.textSecondary }]}>
                      {c.last_message || "No message preview"}
                    </Text>
                  </TouchableOpacity>
                  {expanded ? (
                    <View style={{ gap: 8, marginTop: 6 }}>
                      <SocionInput
                        theme={theme}
                        value={replyText}
                        onChangeText={setReplyText}
                        placeholder="Write your reply..."
                      />
                      <SocionButton
                        theme={theme}
                        loading={busy}
                        label="Send Reply"
                        onPress={() => void handleSendReply(c.id)}
                      />
                    </View>
                  ) : null}
                </View>
              );
            })
          )}
        </SocionCard>
      ) : null}

      {subTab === "reviews" ? (
        <SocionCard theme={theme}>
          <SocionSectionHeader
            theme={theme}
            title="Customer Reviews"
            subtitle="Replies to <3-star reviews require manual approval"
            actionLabel="Refresh"
            onAction={() => void loadAll()}
          />
          <SocionInput
            theme={theme}
            value={reviewReply}
            onChangeText={setReviewReply}
            placeholder="Draft review response..."
          />
          {reviews.length === 0 ? (
            <SocionEmptyState
              theme={theme}
              title="No reviews synced"
              description="Connect Google Business Profile to monitor and reply to customer reviews."
            />
          ) : (
            reviews.slice(0, 10).map((r) => (
              <View
                key={r.id}
                style={[styles.listItem, { borderColor: theme.border, backgroundColor: theme.surfaceMuted }]}
              >
                <View style={styles.rowBetween}>
                  <Text style={[styles.itemTitle, { color: theme.textPrimary }]}>
                    {r.author_name || "Reviewer"} · {r.rating ?? 5}★
                  </Text>
                  {(r.rating ?? 5) < 3 ? (
                    <SocionBadge theme={theme} label="Approval Required" tone="warning" />
                  ) : null}
                </View>
                <Text style={[styles.itemSub, { color: theme.textSecondary }]}>
                  {r.comment || "No comment text"}
                </Text>
                <SocionButton
                  theme={theme}
                  variant="outline"
                  loading={busy}
                  label={(r.rating ?? 5) < 3 ? "Submit for Approval" : "Publish Reply"}
                  onPress={() => void handleReplyReview(r)}
                />
              </View>
            ))
          )}
        </SocionCard>
      ) : null}

      {subTab === "crm" ? (
        <SocionCard theme={theme}>
          <SocionSectionHeader
            theme={theme}
            title={`CRM & Leads (${leads.length})`}
            subtitle="Capture leads and advance pipeline stages"
            actionLabel="Refresh"
            onAction={() => void loadAll()}
          />
          <SocionInput
            theme={theme}
            label="Full Name"
            value={leadName}
            onChangeText={setLeadName}
            placeholder="Jordan Taylor"
          />
          <SocionInput
            theme={theme}
            label="Email"
            value={leadEmail}
            onChangeText={setLeadEmail}
            placeholder="jordan@company.com"
            keyboardType="email-address"
          />
          <SocionButton
            theme={theme}
            loading={busy}
            label="Add Lead"
            onPress={() => void handleCreateLead()}
          />
          {leads.slice(0, 10).map((l) => (
            <View
              key={l.id}
              style={[styles.listItem, { borderColor: theme.border, backgroundColor: theme.surfaceMuted }]}
            >
              <View style={styles.rowBetween}>
                <Text style={[styles.itemTitle, { color: theme.textPrimary }]}>
                  {l.full_name || "Lead"}
                </Text>
                <SocionBadge theme={theme} label={l.status || "NEW"} tone="primary" />
              </View>
              <Text style={[styles.itemSub, { color: theme.textMuted }]}>
                {l.email || "No email"} · {l.source || "DIRECT"}
              </Text>
              <View style={styles.stageRow}>
                {(["NEW", "QUALIFIED", "CONVERTED"] as const).map((stage) => (
                  <TouchableOpacity
                    key={stage}
                    onPress={() => void handleUpdateLeadStage(l.id, stage)}
                    style={[styles.stageBtn, { borderColor: theme.border }]}
                  >
                    <Text style={{ fontSize: 11, fontWeight: "700", color: theme.primary }}>
                      {stage}
                    </Text>
                  </TouchableOpacity>
                ))}
              </View>
            </View>
          ))}
        </SocionCard>
      ) : null}

      {subTab === "telephony" ? <SocionMobileTelephonyCard /> : null}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: 16, gap: 14 },
  rowBetween: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  listItem: { borderWidth: 1, borderRadius: 10, padding: 12, gap: 6 },
  itemTitle: { fontSize: 14, fontWeight: "700" },
  itemSub: { fontSize: 12, lineHeight: 18 },
  stageRow: { flexDirection: "row", gap: 8, marginTop: 4 },
  stageBtn: { borderWidth: 1, borderRadius: 6, paddingHorizontal: 8, paddingVertical: 4 },
});
