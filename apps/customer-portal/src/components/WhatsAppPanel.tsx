"use client";

import type {
  Business,
  WhatsAppAccount,
  WhatsAppAnalyticsSummary,
  WhatsAppBusinessMapping,
  WhatsAppCampaign,
  WhatsAppContact,
  WhatsAppConversation,
  WhatsAppGroupsEligibility,
  WhatsAppMessage,
  WhatsAppNotification,
  WhatsAppPhoneNumber,
  WhatsAppStatusSummary,
  WhatsAppTemplate,
  WhatsAppWalletAccount,
  WhatsAppWalletTransaction,
} from "@socion/ts-types";
import { ApiClientError, PulseCard, StatusBadge, apiRequest, ProviderBrandIcon } from "@socion/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
import { useCustomerSessionStore } from "@/store/session";
import { WhatsAppBulkCampaignStudio } from "./whatsapp/WhatsAppBulkCampaignStudio";
import { WhatsAppOptOutManager } from "./whatsapp/WhatsAppOptOutManager";
import {
  WhatsAppGroupsEligibilityCard,
  WhatsAppInteractiveBuilder,
} from "./whatsapp/WhatsAppTemplateBuilderExtras";
import { WhatsAppPhase2AutomationHub } from "./whatsapp/WhatsAppPhase2AutomationHub";
import { WhatsAppCallingOverlay } from "./whatsapp/WhatsAppCallingOverlay";
import { WhatsAppAppCenter } from "./whatsapp/WhatsAppAppCenter";

export function WhatsAppPanel(): React.ReactElement {
  const { user, accessToken, activeOrgId } = useCustomerSessionStore();
  const queryClient = useQueryClient();

  const [pinInput, setPinInput] = useState("246810");
  const [selectedBusinessId, setSelectedBusinessId] = useState("");
  const [selectedPhoneId] = useState("");
  const [selectedWabaId] = useState("");

  // Contacts & Inbox state
  const [contactPhone, setContactPhone] = useState("+15550104422");
  const [contactName, setContactName] = useState("Elena Vance");
  const [contactOptIn, setContactOptIn] = useState<"OPTED_IN" | "OPTED_OUT">("OPTED_IN");
  const [activeConvId, setActiveConvId] = useState("");
  const [replyText, setReplyText] = useState("");
  const [sendTemplateId, setSendTemplateId] = useState("");
  const [sendVar1, setSendVar1] = useState("Elena");
  const [sendVar2, setSendVar2] = useState("ORD-2026");

  // Template Studio state
  const [tplName, setTplName] = useState("order_delivery_update");
  const [tplCategory, setTplCategory] = useState<"UTILITY" | "MARKETING" | "AUTHENTICATION">(
    "UTILITY"
  );
  const [tplBody, setTplBody] = useState(
    "Hi {{1}}, your order {{2}} is confirmed and out for delivery."
  );
  const [tplFooter, setTplFooter] = useState("Reply STOP to opt out");
  const [tplHeaderType, setTplHeaderType] = useState<string | null>(null);
  const [tplComponents, setTplComponents] = useState<Array<Record<string, unknown>>>([]);

  // Campaign state
  const [campaignName, setCampaignName] = useState("VIP Winter Re-engagement");
  const [campaignTplId, setCampaignTplId] = useState("");

  const [analyticsData, setAnalyticsData] = useState<WhatsAppAnalyticsSummary | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const invalidateWhatsAppQueries = async (): Promise<void> => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ["wa-status"] }),
      queryClient.invalidateQueries({ queryKey: ["wa-wabas"] }),
      queryClient.invalidateQueries({ queryKey: ["wa-phones"] }),
      queryClient.invalidateQueries({ queryKey: ["wa-mappings"] }),
      queryClient.invalidateQueries({ queryKey: ["wa-templates"] }),
      queryClient.invalidateQueries({ queryKey: ["wa-contacts"] }),
      queryClient.invalidateQueries({ queryKey: ["wa-conversations"] }),
      queryClient.invalidateQueries({ queryKey: ["wa-messages"] }),
      queryClient.invalidateQueries({ queryKey: ["wa-campaigns"] }),
      queryClient.invalidateQueries({ queryKey: ["wa-wallet"] }),
      queryClient.invalidateQueries({ queryKey: ["wa-notifications"] }),
    ]);
  };

  const statusQuery = useQuery({
    queryKey: ["wa-status", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<WhatsAppStatusSummary>("/api/v1/integrations/whatsapp/status", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const groupsEligibilityQuery = useQuery({
    queryKey: ["wa-groups-eligibility", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<WhatsAppGroupsEligibility>(
          "/api/v1/integrations/whatsapp/groups/eligibility",
          {
            accessToken,
            organizationId: activeOrgId,
          }
        )
      ).data,
  });

  const businessesQuery = useQuery({
    queryKey: ["wa-businesses", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<Business[]>("/api/v1/businesses", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const wabasQuery = useQuery({
    queryKey: ["wa-wabas", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<WhatsAppAccount[]>("/api/v1/integrations/whatsapp/wabas", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const phonesQuery = useQuery({
    queryKey: ["wa-phones", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<WhatsAppPhoneNumber[]>("/api/v1/integrations/whatsapp/phone-numbers", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const mappingsQuery = useQuery({
    queryKey: ["wa-mappings", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<WhatsAppBusinessMapping[]>("/api/v1/integrations/whatsapp/mappings", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const templatesQuery = useQuery({
    queryKey: ["wa-templates", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<WhatsAppTemplate[]>("/api/v1/integrations/whatsapp/templates", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const contactsQuery = useQuery({
    queryKey: ["wa-contacts", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<WhatsAppContact[]>("/api/v1/integrations/whatsapp/contacts", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const conversationsQuery = useQuery({
    queryKey: ["wa-conversations", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<WhatsAppConversation[]>("/api/v1/integrations/whatsapp/conversations", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const activeConversation =
    (conversationsQuery.data ?? []).find((c) => c.id === activeConvId) ??
    (conversationsQuery.data ?? [])[0] ??
    null;

  const messagesQuery = useQuery({
    queryKey: ["wa-messages", activeOrgId, activeConversation?.id, user?.id],
    enabled: Boolean(user && activeOrgId && activeConversation?.id),
    queryFn: async () =>
      (
        await apiRequest<WhatsAppMessage[]>(
          `/api/v1/integrations/whatsapp/conversations/${activeConversation?.id}/messages`,
          { accessToken, organizationId: activeOrgId }
        )
      ).data,
  });

  const campaignsQuery = useQuery({
    queryKey: ["wa-campaigns", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<WhatsAppCampaign[]>("/api/v1/integrations/whatsapp/campaigns", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const walletQuery = useQuery({
    queryKey: ["wa-wallet", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<{
          wallet: WhatsAppWalletAccount;
          transactions: WhatsAppWalletTransaction[];
        }>("/api/v1/integrations/whatsapp/wallet", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const notificationsQuery = useQuery({
    queryKey: ["wa-notifications", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<WhatsAppNotification[]>("/api/v1/integrations/whatsapp/notifications", {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const primaryPhone =
    (phonesQuery.data ?? []).find((p) => p.id === selectedPhoneId) ??
    (phonesQuery.data ?? [])[0] ??
    null;
  const primaryWaba =
    (wabasQuery.data ?? []).find((w) => w.id === selectedWabaId) ??
    (wabasQuery.data ?? [])[0] ??
    null;
  const approvedTemplates = (templatesQuery.data ?? []).filter((t) => t.status === "APPROVED");

  const runAction = async (fn: () => Promise<void>): Promise<void> => {
    setErrorMsg(null);
    setFeedback(null);
    try {
      await fn();
      await invalidateWhatsAppQueries();
    } catch (err) {
      if (err instanceof ApiClientError) {
        setErrorMsg(`${err.code}: ${err.message}`);
      } else {
        setErrorMsg("WhatsApp Business operation failed.");
      }
    }
  };

  const handleEmbeddedSignupConnect = async (): Promise<void> => {
    await runAction(async () => {
      const origin = typeof window !== "undefined" ? window.location.origin : "http://localhost:3000";
      const redirectUri = `${origin}/integrations/callback`;
      const bizId = selectedBusinessId || (businessesQuery.data?.[0]?.id ?? undefined);
      await apiRequest("/api/v1/integrations/whatsapp/embedded-signup/complete", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          redirect_uri: redirectUri,
          code: `mock_wa_embedded_${Date.now()}`,
          business_id: bizId,
          pin: pinInput.length === 6 ? pinInput : undefined,
          subscribe_webhooks: true,
        },
      });
      setFeedback("WhatsApp Business Account onboarded, subscribed to webhooks, and registered.");
    });
  };

  const handleSyncTemplates = async (): Promise<void> => {
    if (!primaryWaba) return;
    await runAction(async () => {
      await apiRequest(`/api/v1/integrations/whatsapp/templates/sync?waba_db_id=${primaryWaba.id}`, {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
      });
      setFeedback("Synchronized Meta WABA templates.");
    });
  };

  const handleCreateTemplate = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    if (!primaryWaba) return;
    await runAction(async () => {
      await apiRequest("/api/v1/integrations/whatsapp/templates", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          whatsapp_account_db_id: primaryWaba.id,
          name: tplName,
          language: "en_US",
          category: tplCategory,
          header_type: tplHeaderType,
          body_text: tplBody,
          footer_text: tplFooter,
          components: tplComponents,
        },
      });
      setFeedback(`Submitted WhatsApp template '${tplName}'.`);
    });
  };

  const handleUpsertContact = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    await runAction(async () => {
      await apiRequest("/api/v1/integrations/whatsapp/contacts", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: {
          phone_e164: contactPhone,
          profile_name: contactName,
          opt_in_status: contactOptIn,
          opt_in_source: "CUSTOMER_PORTAL",
        },
      });
      setFeedback(`Saved contact ${contactPhone} (${contactOptIn}).`);
    });
  };

  const handleTopUpWallet = async (): Promise<void> => {
    await runAction(async () => {
      await apiRequest("/api/v1/integrations/whatsapp/wallet/top-up", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        includeIdempotencyKey: true,
        body: { amount_usd: "25.00", description: "Prepaid WhatsApp Cloud API Credits" },
      });
      setFeedback("Credited $25.00 to WhatsApp Prepaid Messaging Wallet.");
    });
  };

  const handleSendTemplateMessage = async (): Promise<void> => {
    if (!primaryPhone) return;
    const tplId = sendTemplateId || approvedTemplates[0]?.id;
    if (!tplId) {
      setErrorMsg("No APPROVED template available. Sync or create an approved template first.");
      return;
    }
    const targetPhone = activeConversation?.contact?.phone_e164 ?? contactPhone;
    await runAction(async () => {
      await apiRequest("/api/v1/integrations/whatsapp/messages/send", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        includeIdempotencyKey: true,
        body: {
          whatsapp_phone_db_id: primaryPhone.id,
          to_phone_e164: targetPhone,
          message_type: "template",
          template_id: tplId,
          template_variables: { "1": sendVar1, "2": sendVar2, "3": "SHIPPED" },
        },
      });
      setFeedback(`Dispatched approved template message to ${targetPhone}.`);
    });
  };

  const handleSendTextReply = async (simulateWindowOpen = false): Promise<void> => {
    if (!primaryPhone) return;
    const targetPhone = activeConversation?.contact?.phone_e164 ?? contactPhone;
    await runAction(async () => {
      await apiRequest("/api/v1/integrations/whatsapp/messages/send", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        includeIdempotencyKey: true,
        body: {
          whatsapp_phone_db_id: primaryPhone.id,
          to_phone_e164: targetPhone,
          message_type: "text",
          text_body: replyText || "Thanks for messaging SocionAI Support! How can we help today?",
          simulate_inbound_open_window: simulateWindowOpen,
        },
      });
      setReplyText("");
      setFeedback(`Sent 24h Customer Service Window reply to ${targetPhone}.`);
    });
  };

  const handleLaunchCampaign = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    if (!primaryPhone) return;
    const tplId = campaignTplId || approvedTemplates[0]?.id;
    const contactIds = (contactsQuery.data ?? []).map((c) => c.id);
    if (!tplId || contactIds.length === 0) {
      setErrorMsg("Select an APPROVED template and add at least one contact before launching.");
      return;
    }
    await runAction(async () => {
      await apiRequest("/api/v1/integrations/whatsapp/campaigns", {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        includeIdempotencyKey: true,
        body: {
          whatsapp_phone_db_id: primaryPhone.id,
          template_db_id: tplId,
          name: campaignName,
          recipient_contact_ids: contactIds,
          variables_payload: { "1": "Valued Customer", "2": "VIP-25", "3": "READY" },
          dispatch_immediately: true,
        },
      });
      setFeedback(`Launched WhatsApp broadcast campaign '${campaignName}'.`);
    });
  };

  const handleQueryPricingAnalytics = async (): Promise<void> => {
    if (!primaryWaba) return;
    await runAction(async () => {
      const res = await apiRequest<WhatsAppAnalyticsSummary>(
        "/api/v1/integrations/whatsapp/analytics/pricing/query",
        {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          body: { whatsapp_account_db_id: primaryWaba.id, granularity: "DAY", refresh_remote: true },
        }
      );
      setAnalyticsData(res.data);
      setFeedback("Refreshed WhatsApp pricing_analytics (July 2025+ per-message billing model).");
    });
  };

  return (
    <div data-testid="whatsapp-panel" className="space-y-6">
      {errorMsg && (
        <div
          role="alert"
          data-testid="whatsapp-error-banner"
          className="rounded-[8px] border border-[var(--brand-primary)] bg-[var(--brand-primary)]/10 px-4 py-3 text-sm font-semibold text-[#9E1600] dark:text-[#FF8A75]"
        >
          {errorMsg}
        </div>
      )}
      {feedback && (
        <div
          data-testid="whatsapp-feedback-banner"
          className="rounded-[8px] border border-emerald-600/40 bg-emerald-50 px-4 py-3 text-sm font-semibold text-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-200"
        >
          {feedback}
        </div>
      )}

      {/* Command Center Overview */}
      <PulseCard
        eyebrow="Cloud API v25.0"
        icon={<ProviderBrandIcon providerKey="whatsapp" size="md" />}
        hint={{
          what: "WhatsApp Business Cloud API pre-approved template messaging and wallet balance.",
          when: "Updates on template approval sync and prepaid message settlement.",
          why: "Ensures compliant template delivery and prevents balance-blocked sends.",
        }}
        title="WhatsApp Business Platform Command Center"
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge status={statusQuery.data?.latest_connection_status ?? "DISCONNECTED"} />
            <span className="rounded bg-[var(--brand-ink)]/10 px-2.5 py-1 text-xs font-bold dark:bg-white/10">
              {statusQuery.data?.sandbox_mode ? "SANDBOX" : "LIVE"}
            </span>
          </div>
        }
      >
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4 lg:grid-cols-6">
          <div className="rounded-[6px] border border-[var(--brand-ink)]/10 p-3 dark:border-white/10">
            <p className="text-[11px] font-bold uppercase opacity-70">Connected WABAs</p>
            <p className="text-xl font-black">{statusQuery.data?.connected_wabas_count ?? 0}</p>
          </div>
          <div className="rounded-[6px] border border-[var(--brand-ink)]/10 p-3 dark:border-white/10">
            <p className="text-[11px] font-bold uppercase opacity-70">Phone Numbers</p>
            <p className="text-xl font-black">{statusQuery.data?.registered_phones_count ?? 0}</p>
          </div>
          <div className="rounded-[6px] border border-[var(--brand-ink)]/10 p-3 dark:border-white/10">
            <p className="text-[11px] font-bold uppercase opacity-70">Approved Templates</p>
            <p className="text-xl font-black">{statusQuery.data?.approved_templates_count ?? 0}</p>
          </div>
          <div className="rounded-[6px] border border-[var(--brand-ink)]/10 p-3 dark:border-white/10">
            <p className="text-[11px] font-bold uppercase opacity-70">Open 24h Windows</p>
            <p className="text-xl font-black">{statusQuery.data?.active_windows_count ?? 0}</p>
          </div>
          <div className="rounded-[6px] border border-[var(--brand-ink)]/10 p-3 dark:border-white/10">
            <p className="text-[11px] font-bold uppercase opacity-70">Prepaid Wallet</p>
            <p className="text-xl font-black" data-testid="whatsapp-wallet-balance">
              ${Number(statusQuery.data?.wallet_available_usd ?? 0).toFixed(2)}
            </p>
          </div>
          <div className="rounded-[6px] border border-[var(--brand-ink)]/10 p-3 dark:border-white/10">
            <p className="text-[11px] font-bold uppercase opacity-70">Unread Alerts</p>
            <p className="text-xl font-black">{statusQuery.data?.unread_notifications_count ?? 0}</p>
          </div>
        </div>

        <div className="mt-4 text-xs opacity-80">
          Policy Guardrails: 24-hour Customer Service Window required for free-form/interactive
          replies (Meta error 131047 otherwise); explicit OPTED_IN consent enforced before Marketing
          templates; 131049 frequency-capped messages are never auto-retried or billed. Active
          business bindings: {(mappingsQuery.data ?? []).length}.
        </div>
      </PulseCard>

      {/* App Center Quick-Launch Hub (immediately visible above the fold) */}
      <WhatsAppAppCenter
        status={statusQuery.data}
        onJumpSection={(sectionId) => {
          const el = document.getElementById(sectionId);
          if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
        }}
      />

      {/* Onboarding & WABA / Phone Health */}
      <div id="wa-accounts" className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <PulseCard
          eyebrow="Embedded Signup & Asset Discovery"
          title="Connect WABA & Register Business Numbers"
        
        hint={{
          what: "Displays and manages connect waba & register business numbers controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes connect waba & register business numbers governance and day-to-day workflow execution.",
        }}
      >
          <div className="space-y-3">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <label className="block text-xs font-bold">
                Target SocionAI Business
                <select
                  value={selectedBusinessId}
                  onChange={(e) => setSelectedBusinessId(e.target.value)}
                  className="mt-1 w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs dark:border-white/20 dark:bg-[#1E293B]"
                >
                  <option value="">-- Optional Business Mapping --</option>
                  {(businessesQuery.data ?? []).map((b) => (
                    <option key={b.id} value={b.id}>
                      {b.name}
                    </option>
                  ))}
                </select>
              </label>
              <label className="block text-xs font-bold">
                6-Digit Two-Step PIN (14-day /register)
                <input
                  type="password"
                  maxLength={6}
                  data-testid="whatsapp-pin-input"
                  value={pinInput}
                  onChange={(e) => setPinInput(e.target.value)}
                  className="mt-1 w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs dark:border-white/20 dark:bg-[#1E293B]"
                />
              </label>
            </div>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                data-testid="whatsapp-connect-btn"
                onClick={() => void handleEmbeddedSignupConnect()}
                className="rounded-[6px] bg-[var(--brand-primary)] px-4 py-2 text-xs font-bold uppercase tracking-wider text-white hover:bg-[var(--brand-ink)]"
              >
                Complete Embedded Signup
              </button>
              <button
                type="button"
                onClick={() => void handleTopUpWallet()}
                data-testid="whatsapp-wallet-topup-btn"
                className="rounded-[6px] bg-[var(--brand-ink)] px-4 py-2 text-xs font-bold uppercase tracking-wider text-white hover:bg-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)]"
              >
                Top Up Wallet (+$25)
              </button>
            </div>

            {(wabasQuery.data ?? []).length > 0 && (
              <div className="space-y-2 pt-2">
                <p className="text-xs font-bold uppercase opacity-70">Connected WABAs & Phones</p>
                {(wabasQuery.data ?? []).map((w) => (
                  <div
                    key={w.id}
                    className="rounded-[6px] border border-[var(--brand-ink)]/15 p-3 text-xs dark:border-white/15"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-bold">{w.name}</span>
                      <StatusBadge status={w.messaging_limit_tier} />
                    </div>
                    <p className="mt-1 opacity-75">
                      WABA ID: <code>{w.waba_id}</code> | Daily Portfolio Cap:{" "}
                      {w.daily_portfolio_limit} | Webhook Subscribed:{" "}
                      {w.is_app_subscribed ? "Yes" : "No"}
                    </p>
                    <div className="mt-2 space-y-1">
                      {w.phone_numbers.map((p) => (
                        <div
                          key={p.id}
                          className="flex flex-wrap items-center justify-between rounded bg-[#F0FDFA]/50 px-2.5 py-1.5 dark:bg-white/5"
                        >
                          <span>
                            <strong>{p.verified_name}</strong> ({p.display_phone_number}) —{" "}
                            {p.throughput_mps} MPS
                          </span>
                          <div className="flex items-center gap-1.5">
                            <StatusBadge status={p.quality_rating} />
                            <StatusBadge status={p.is_registered ? "CONNECTED" : "PENDING"} />
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </PulseCard>

        {/* Contacts & Opt-In Registry */}
        <div id="wa-contacts"><PulseCard eyebrow="Consent & 131049 Hygiene" title="Contacts & Opt-In Registry"
        hint={{
          what: "Displays and manages contacts & opt-in registry controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes contacts & opt-in registry governance and day-to-day workflow execution.",
        }}
      >
          <form onSubmit={(e) => void handleUpsertContact(e)} className="space-y-3">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <label className="block text-xs font-bold">
                E.164 Phone
                <input
                  type="text"
                  data-testid="whatsapp-contact-phone-input"
                  value={contactPhone}
                  onChange={(e) => setContactPhone(e.target.value)}
                  className="mt-1 w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs dark:border-white/20 dark:bg-[#1E293B]"
                />
              </label>
              <label className="block text-xs font-bold">
                Contact Name
                <input
                  type="text"
                  value={contactName}
                  onChange={(e) => setContactName(e.target.value)}
                  className="mt-1 w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs dark:border-white/20 dark:bg-[#1E293B]"
                />
              </label>
              <label className="block text-xs font-bold">
                Opt-In Consent
                <select
                  value={contactOptIn}
                  onChange={(e) => setContactOptIn(e.target.value as "OPTED_IN" | "OPTED_OUT")}
                  className="mt-1 w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs dark:border-white/20 dark:bg-[#1E293B]"
                >
                  <option value="OPTED_IN">OPTED_IN</option>
                  <option value="OPTED_OUT">OPTED_OUT</option>
                </select>
              </label>
            </div>
            <button
              type="submit"
              data-testid="whatsapp-contact-upsert-btn"
              className="rounded-[6px] bg-[var(--brand-ink)] px-4 py-2 text-xs font-bold uppercase tracking-wider text-white hover:bg-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)]"
            >
              Save Contact Consent
            </button>
          </form>

          <div className="mt-4 max-h-44 space-y-2 overflow-y-auto">
            {(contactsQuery.data ?? []).map((c) => (
              <div
                key={c.id}
                className="flex items-center justify-between rounded-[6px] border border-[var(--brand-ink)]/10 px-3 py-2 text-xs dark:border-white/10"
              >
                <span>
                  <strong>{c.profile_name || c.phone_e164}</strong> ({c.phone_e164})
                </span>
                <StatusBadge status={c.opt_in_status} />
              </div>
            ))}
          </div>
        </PulseCard></div>
      </div>

      {/* Team Inbox & 24h Window Composer */}
      <PulseCard
        eyebrow="Team Inbox & 24h Window Engine"
        title="Conversations, Template Dispatch & Service Replies"
      
        hint={{
          what: "Displays and manages conversations, template dispatch & service replies controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes conversations, template dispatch & service replies governance and day-to-day workflow execution.",
        }}
      >
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <div className="space-y-2">
            <p className="text-xs font-bold uppercase opacity-70">Inbox Threads</p>
            {(conversationsQuery.data ?? []).length === 0 ? (
              <p className="text-xs opacity-70">
                No conversations yet. Send an approved template or receive an inbound webhook.
              </p>
            ) : (
              (conversationsQuery.data ?? []).map((c) => (
                <button
                  key={c.id}
                  type="button"
                  onClick={() => setActiveConvId(c.id)}
                  className={`w-full rounded-[6px] border p-2.5 text-left text-xs ${
                    activeConversation?.id === c.id
                      ? "border-[var(--brand-primary)] bg-[var(--brand-primary)]/10"
                      : "border-[var(--brand-ink)]/15 dark:border-white/15"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-bold">
                      {c.contact?.profile_name || c.contact?.phone_e164 || c.id}
                    </span>
                    <span
                      data-testid="whatsapp-window-badge"
                      className={`rounded px-1.5 py-0.5 text-[10px] font-bold ${
                        c.window_open
                          ? "bg-emerald-600 text-white"
                          : "bg-amber-600 text-white"
                      }`}
                    >
                      {c.window_open ? "24h OPEN" : "TEMPLATE ONLY"}
                    </span>
                  </div>
                  <p className="mt-1 truncate opacity-75">{c.last_message_preview || "Thread opened"}</p>
                </button>
              ))
            )}
          </div>

          <div className="space-y-4 lg:col-span-2">
            <div className="max-h-48 space-y-2 overflow-y-auto rounded-[6px] border border-[var(--brand-ink)]/10 p-3 dark:border-white/10">
              {(messagesQuery.data ?? []).map((m) => (
                <div
                  key={m.id}
                  className={`rounded-[6px] p-2.5 text-xs ${
                    m.direction === "INBOUND"
                      ? "bg-[#F0FDFA] dark:bg-white/10"
                      : "bg-[var(--brand-ink)]/5 dark:bg-white/5"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-bold">
                      {m.direction} ({m.message_type})
                    </span>
                    <StatusBadge status={m.delivery_status} />
                  </div>
                  <p className="mt-1">{m.text_body}</p>
                </div>
              ))}
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div className="space-y-2 rounded-[6px] border border-[var(--brand-ink)]/10 p-3 dark:border-white/10">
                <p className="text-xs font-bold uppercase opacity-75">Send Approved Template</p>
                <select
                  value={sendTemplateId}
                  onChange={(e) => setSendTemplateId(e.target.value)}
                  className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2.5 py-1.5 text-xs dark:border-white/20 dark:bg-[#1E293B]"
                >
                  <option value="">-- First Approved Template --</option>
                  {approvedTemplates.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.name} ({t.category})
                    </option>
                  ))}
                </select>
                <div className="grid grid-cols-2 gap-2">
                  <input
                    type="text"
                    value={sendVar1}
                    onChange={(e) => setSendVar1(e.target.value)}
                    placeholder="Var {{1}}"
                    className="rounded border border-[var(--brand-ink)]/20 bg-white px-2 py-1 text-xs dark:border-white/20 dark:bg-[#1E293B]"
                  />
                  <input
                    type="text"
                    value={sendVar2}
                    onChange={(e) => setSendVar2(e.target.value)}
                    placeholder="Var {{2}}"
                    className="rounded border border-[var(--brand-ink)]/20 bg-white px-2 py-1 text-xs dark:border-white/20 dark:bg-[#1E293B]"
                  />
                </div>
                <button
                  type="button"
                  data-testid="whatsapp-send-template-btn"
                  onClick={() => void handleSendTemplateMessage()}
                  className="w-full rounded-[6px] bg-[var(--brand-primary)] px-3 py-1.5 text-xs font-bold uppercase text-white hover:bg-[var(--brand-ink)]"
                >
                  Send Approved Template
                </button>
              </div>

              <div className="space-y-2 rounded-[6px] border border-[var(--brand-ink)]/10 p-3 dark:border-white/10">
                <p className="text-xs font-bold uppercase opacity-75">
                  24h Window Service Reply
                </p>
                <textarea
                  rows={2}
                  data-testid="whatsapp-reply-input"
                  value={replyText}
                  onChange={(e) => setReplyText(e.target.value)}
                  placeholder="Free-form reply (only allowed while 24h CSW is open)"
                  className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white p-2 text-xs dark:border-white/20 dark:bg-[#1E293B]"
                />
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    data-testid="whatsapp-send-text-btn"
                    onClick={() => void handleSendTextReply(false)}
                    className="rounded-[6px] bg-[var(--brand-ink)] px-3 py-1.5 text-xs font-bold uppercase text-white hover:bg-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)]"
                  >
                    Send Reply
                  </button>
                  <button
                    type="button"
                    data-testid="whatsapp-send-text-sim-btn"
                    onClick={() => void handleSendTextReply(true)}
                    className="rounded-[6px] border border-[var(--brand-ink)]/25 px-3 py-1.5 text-xs font-bold hover:bg-[#F0FDFA] dark:border-white/25"
                  >
                    Reply (Open 24h Sandbox Window)
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>
      </PulseCard>

      {/* Template Studio & Campaign Broadcaster */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div id="wa-templates"><PulseCard
          eyebrow="Template Studio"
          title="Message Templates (Marketing, Utility & Authentication)"
          actions={
            <button
              type="button"
              data-testid="whatsapp-sync-templates-btn"
              onClick={() => void handleSyncTemplates()}
              className="rounded-[6px] bg-[var(--brand-ink)] px-3 py-1.5 text-xs font-bold text-white hover:bg-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)]"
            >
              Sync Templates
            </button>
          }
        
        hint={{
          what: "Displays and manages message templates (marketing, utility & authentication) controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes message templates (marketing, utility & authentication) governance and day-to-day workflow execution.",
        }}
      >
          <form onSubmit={(e) => void handleCreateTemplate(e)} className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <input
                type="text"
                data-testid="whatsapp-template-name-input"
                value={tplName}
                onChange={(e) => setTplName(e.target.value)}
                placeholder="template_slug_name"
                className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs dark:border-white/20 dark:bg-[#1E293B]"
              />
              <select
                value={tplCategory}
                onChange={(e) =>
                  setTplCategory(e.target.value as "UTILITY" | "MARKETING" | "AUTHENTICATION")
                }
                className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs dark:border-white/20 dark:bg-[#1E293B]"
              >
                <option value="UTILITY">UTILITY</option>
                <option value="MARKETING">MARKETING</option>
                <option value="AUTHENTICATION">AUTHENTICATION</option>
              </select>
            </div>
            <textarea
              rows={2}
              data-testid="whatsapp-template-body-input"
              value={tplBody}
              onChange={(e) => setTplBody(e.target.value)}
              className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white p-2 text-xs dark:border-white/20 dark:bg-[#1E293B]"
            />
            <input
              type="text"
              value={tplFooter}
              onChange={(e) => setTplFooter(e.target.value)}
              placeholder="Footer text (optional)"
              className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-1.5 text-xs dark:border-white/20 dark:bg-[#1E293B]"
            />
            <WhatsAppInteractiveBuilder
              bodyText={tplBody}
              footerText={tplFooter}
              onApplyComponents={(comps, hdrType) => {
                setTplComponents(comps);
                setTplHeaderType(hdrType);
                setFeedback(`Attached ${comps.length} interactive template components.`);
              }}
            />
            <button
              type="submit"
              data-testid="whatsapp-create-template-btn"
              className="rounded-[6px] bg-[var(--brand-primary)] px-4 py-2 text-xs font-bold uppercase text-white hover:bg-[var(--brand-ink)]"
            >
              Create Template
            </button>
          </form>

          <div className="mt-4 max-h-44 space-y-2 overflow-y-auto">
            {(templatesQuery.data ?? []).map((t) => (
              <div
                key={t.id}
                className="rounded-[6px] border border-[var(--brand-ink)]/10 p-2.5 text-xs dark:border-white/10"
              >
                <div className="flex items-center justify-between">
                  <span className="font-bold">
                    {t.name} ({t.language} · {t.category})
                  </span>
                  <StatusBadge status={t.status} />
                </div>
                <p className="mt-1 opacity-75">{t.body_text}</p>
              </div>
            ))}
          </div>
        </PulseCard></div>

        <div id="wa-reports"><PulseCard
          eyebrow="Consent-Gated Broadcaster & Analytics"
          title="Template Campaigns & Per-Message Pricing Analytics"
          actions={
            <button
              type="button"
              data-testid="whatsapp-analytics-query-btn"
              onClick={() => void handleQueryPricingAnalytics()}
              className="rounded-[6px] bg-[var(--brand-ink)] px-3 py-1.5 text-xs font-bold text-white hover:bg-[var(--brand-primary)] dark:bg-white dark:text-[var(--brand-ink)]"
            >
              Query pricing_analytics
            </button>
          }
        
        hint={{
          what: "Displays and manages template campaigns & per-message pricing analytics controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes template campaigns & per-message pricing analytics governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
          <form onSubmit={(e) => void handleLaunchCampaign(e)} className="space-y-3">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <input
                type="text"
                data-testid="whatsapp-campaign-name-input"
                value={campaignName}
                onChange={(e) => setCampaignName(e.target.value)}
                className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs dark:border-white/20 dark:bg-[#1E293B]"
              />
              <select
                value={campaignTplId}
                onChange={(e) => setCampaignTplId(e.target.value)}
                className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs dark:border-white/20 dark:bg-[#1E293B]"
              >
                <option value="">-- Use First Approved Template --</option>
                {approvedTemplates.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name}
                  </option>
                ))}
              </select>
            </div>
            <button
              type="submit"
              data-testid="whatsapp-create-campaign-btn"
              className="rounded-[6px] bg-[var(--brand-primary)] px-4 py-2 text-xs font-bold uppercase text-white hover:bg-[var(--brand-ink)]"
            >
              Launch Consent-Gated Campaign
            </button>
          </form>

          {(campaignsQuery.data ?? []).length > 0 && (
            <div className="mt-4 space-y-2">
              {(campaignsQuery.data ?? []).map((camp) => (
                <div
                  key={camp.id}
                  className="flex items-center justify-between rounded-[6px] border border-[var(--brand-ink)]/10 px-3 py-2 text-xs dark:border-white/10"
                >
                  <span>
                    <strong>{camp.name}</strong> ({camp.sent_count}/{camp.total_recipients} sent ·{" "}
                    {camp.suppressed_131049_count} cap-suppressed · {camp.opt_out_skipped_count}{" "}
                    opt-out skipped)
                  </span>
                  <StatusBadge status={camp.status} />
                </div>
              ))}
            </div>
          )}

          {analyticsData && (
            <div
              data-testid="whatsapp-analytics-summary"
              className="mt-4 rounded-[6px] border border-[var(--brand-ink)]/15 p-3 text-xs dark:border-white/15"
            >
              <p className="font-bold">
                Model: {analyticsData.pricing_model} | Volume: {analyticsData.total_volume} | Cost:
                ${Number(analyticsData.total_cost_usd).toFixed(4)}
              </p>
            </div>
          )}

          {(notificationsQuery.data ?? []).length > 0 && (
            <div data-testid="whatsapp-notifications-list" className="mt-4 space-y-1.5">
              <p className="text-xs font-bold uppercase opacity-70">Recent Operator Alerts</p>
              {(notificationsQuery.data ?? []).slice(0, 5).map((n) => (
                <div
                  key={n.id}
                  className="flex items-center justify-between rounded bg-[#F0FDFA]/50 px-2.5 py-1.5 text-xs dark:bg-white/5"
                >
                  <span>
                    <strong>[{n.notification_type}]</strong> {n.title}
                  </span>
                  <StatusBadge status={n.is_read ? "READ" : n.severity} />
                </div>
              ))}
            </div>
          )}

          {(walletQuery.data?.transactions ?? []).length > 0 && (
            <div className="mt-3 text-[11px] opacity-75">
              Latest Wallet Ledger:{" "}
              {walletQuery.data?.transactions
                .slice(0, 3)
                .map((tx) => `${tx.transaction_type} $${tx.amount_usd}`)
                .join(" | ")}
            </div>
          )}
        </PulseCard></div>
      </div>

      <div className="mt-4 space-y-4">
        <div id="wa-bulk">
          <WhatsAppBulkCampaignStudio
            accessToken={accessToken}
            activeOrgId={activeOrgId}
            selectedBusinessId={selectedBusinessId || undefined}
            phones={phonesQuery.data ?? []}
            templates={templatesQuery.data ?? []}
            campaigns={campaignsQuery.data ?? []}
            onRefresh={invalidateWhatsAppQueries}
            onFeedback={setFeedback}
            onError={setErrorMsg}
          />
        </div>

        <div id="wa-optout" className="grid grid-cols-1 gap-4 xl:grid-cols-2">
          <WhatsAppOptOutManager
            accessToken={accessToken}
            activeOrgId={activeOrgId}
            contacts={contactsQuery.data ?? []}
            onRefresh={invalidateWhatsAppQueries}
            onFeedback={setFeedback}
            onError={setErrorMsg}
          />
          <div id="wa-groups">
            <WhatsAppGroupsEligibilityCard eligibility={groupsEligibilityQuery.data} />
          </div>
        </div>

        <div id="wa-ai">
          <WhatsAppPhase2AutomationHub
            accessToken={accessToken}
            activeOrgId={activeOrgId}
            phones={phonesQuery.data ?? []}
            templates={templatesQuery.data ?? []}
            contacts={contactsQuery.data ?? []}
            onFeedback={setFeedback}
            onError={setErrorMsg}
          />
        </div>

        <div id="wa-calling">
          <WhatsAppCallingOverlay
            accessToken={accessToken}
            activeOrgId={activeOrgId}
            defaultPhone={contactPhone}
            onFeedback={setFeedback}
            onError={setErrorMsg}
          />
        </div>
      </div>
    </div>
  );
}
