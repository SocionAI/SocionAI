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

interface InboxContactSummary {
  display_name?: string | null;
}

interface ConversationItem {
  id: string;
  platform?: string;
  interaction_type?: string;
  subject_title?: string | null;
  last_message_preview?: string | null;
  star_rating?: number | null;
  requires_reply_approval?: boolean;
  primary_contact?: InboxContactSummary | null;
  status?: string;
}

interface InboxListResponse {
  items?: ConversationItem[];
  total?: number;
  unread_total?: number;
}

interface LeadItem {
  id: string;
  full_name?: string;
  email?: string;
  status?: string;
  source_key?: string;
  lead_score?: number;
  ai_score?: number | null;
}

export function CustomerInboxCrmScreen(): React.ReactElement {
  const { apiBaseUrl, session, activeOrgId, theme, requestWithOfflineSupport } =
    useCustomerMobile();

  const activeOrg =
    session?.organizations?.find((o) => o.organization_id === activeOrgId) ??
    session?.organizations?.[0];
  const isViewer = activeOrg?.role === "VIEWER";

  const [subTab, setSubTab] = useState<InboxSubTab>("inbox");
  const [conversations, setConversations] = useState<ConversationItem[]>([]);
  const [selectedConvId, setSelectedConvId] = useState<string | null>(null);
  const [replyText, setReplyText] = useState("");

  const [reviews, setReviews] = useState<ConversationItem[]>([]);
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
      mobileApiRequest<InboxListResponse>(apiBaseUrl, "/api/v1/inbox/conversations", opts),
      mobileApiRequest<InboxListResponse>(
        apiBaseUrl,
        "/api/v1/inbox/conversations?interaction_type=REVIEW",
        opts,
      ),
      mobileApiRequest<LeadItem[]>(apiBaseUrl, "/api/v1/crm/leads", opts),
    ]);
    if (convRes.status === "fulfilled" && Array.isArray(convRes.value?.items)) {
      setConversations(convRes.value.items);
    }
    if (revRes.status === "fulfilled" && Array.isArray(revRes.value?.items)) {
      setReviews(revRes.value.items);
    }
    if (leadRes.status === "fulfilled" && Array.isArray(leadRes.value)) {
      setLeads(leadRes.value);
    }
  }, [apiBaseUrl, session?.access_token, activeOrgId]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleSendReply = async (convId: string) => {
    if (isViewer || !replyText.trim()) return;
    setBusy(true);
    setErr(null);
    setInfo(null);
    try {
      const res = await requestWithOfflineSupport(
        `/api/v1/inbox/conversations/${convId}/reply`,
        {
          method: "POST",
          label: "Send inbox reply",
          body: { body_text: replyText.trim() },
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

  const handleReplyReview = async (rev: ConversationItem) => {
    if (isViewer || !reviewReply.trim()) return;
    setBusy(true);
    setErr(null);
    setInfo(null);
    const requiresApproval =
      Boolean(rev.requires_reply_approval) || (rev.star_rating ?? 5) < 3;
    try {
      const res = await requestWithOfflineSupport(`/api/v1/inbox/conversations/${rev.id}/reply`, {
        method: "POST",
        label: "Reply to review",
        body: {
          body_text: reviewReply.trim(),
          require_approval: requiresApproval,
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
    if (isViewer) return;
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
          source_key: "MOBILE_APP",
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
    if (isViewer) return;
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
      {isViewer ? (
        <SocionStatusBanner
          theme={theme}
          tone="info"
          message="Read-only Viewer role: sending replies, responding to reviews, and editing CRM leads are disabled."
        />
      ) : null}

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
                        {c.primary_contact?.display_name || c.subject_title || "Customer"}
                      </Text>
                      <SocionBadge theme={theme} label={(c.platform || "SOCIAL").toUpperCase()} tone="primary" />
                    </View>
                    <Text style={[styles.itemSub, { color: theme.textSecondary }]}>
                      {c.last_message_preview || "No message preview"}
                    </Text>
                  </TouchableOpacity>
                  {expanded && !isViewer ? (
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
                        disabled={busy}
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
          {!isViewer ? (
            <SocionInput
              theme={theme}
              value={reviewReply}
              onChangeText={setReviewReply}
              placeholder="Draft review response..."
            />
          ) : null}
          {reviews.length === 0 ? (
            <SocionEmptyState
              theme={theme}
              title="No reviews synced"
              description="Connect Google Business Profile to monitor and reply to customer reviews."
            />
          ) : (
            reviews.slice(0, 10).map((r) => {
              const rating = r.star_rating ?? 5;
              const requiresApproval = Boolean(r.requires_reply_approval) || rating < 3;
              return (
                <View
                  key={r.id}
                  style={[styles.listItem, { borderColor: theme.border, backgroundColor: theme.surfaceMuted }]}
                >
                  <View style={styles.rowBetween}>
                    <Text style={[styles.itemTitle, { color: theme.textPrimary }]}>
                      {r.primary_contact?.display_name || r.subject_title || "Reviewer"} · {rating}★
                    </Text>
                    {requiresApproval ? (
                      <SocionBadge theme={theme} label="Approval Required" tone="warning" />
                    ) : null}
                  </View>
                  <Text style={[styles.itemSub, { color: theme.textSecondary }]}>
                    {r.last_message_preview || "No comment text"}
                  </Text>
                  {!isViewer ? (
                    <SocionButton
                      theme={theme}
                      variant="outline"
                      loading={busy}
                      disabled={busy}
                      label={requiresApproval ? "Submit for Approval" : "Publish Reply"}
                      onPress={() => void handleReplyReview(r)}
                    />
                  ) : null}
                </View>
              );
            })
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
          {!isViewer ? (
            <>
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
                disabled={busy}
                label="Add Lead"
                onPress={() => void handleCreateLead()}
              />
            </>
          ) : null}
          {leads.slice(0, 10).map((l) => (
            <View
              key={l.id}
              style={[styles.listItem, { borderColor: theme.border, backgroundColor: theme.surfaceMuted }]}
            >
              <View style={styles.rowBetween}>
                <Text style={[styles.itemTitle, { color: theme.textPrimary }]}>
                  {l.full_name || "Lead"}
                </Text>
                <View style={{ flexDirection: "row", gap: 6, alignItems: "center" }}>
                  {typeof l.lead_score === "number" ? (
                    <SocionBadge
                      theme={theme}
                      label={
                        typeof l.ai_score === "number"
                          ? `Score ${l.lead_score} · AI ${l.ai_score}`
                          : `Score ${l.lead_score}`
                      }
                      tone="neutral"
                    />
                  ) : null}
                  <SocionBadge theme={theme} label={l.status || "NEW"} tone="primary" />
                </View>
              </View>
              <Text style={[styles.itemSub, { color: theme.textMuted }]}>
                {l.email || "No email"} · {l.source_key || "MANUAL"}
              </Text>
              {!isViewer ? (
                <View style={styles.stageRow}>
                  {(["NEW", "QUALIFIED", "CONVERTED", "LOST"] as const).map((stage) => (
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
              ) : null}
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
