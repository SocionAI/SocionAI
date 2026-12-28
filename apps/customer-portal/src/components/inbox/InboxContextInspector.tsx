"use client";

import type {
  CrmContactDTO,
  CrmLeadDTO,
  CrmOpportunityDTO,
  InboxContactSummaryDTO,
  InboxConversationDetailDTO,
  InboxLabelDTO,
  OrganizationMember,
  Team,
} from "@socion/ts-types";
import { apiRequest } from "@socion/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
import { useCustomerSessionStore } from "@/store/session";

export interface InboxContextInspectorProps {
  detail: InboxConversationDetailDTO | null;
  members: OrganizationMember[];
  teams: Team[];
  labels: InboxLabelDTO[];
  allContacts: InboxContactSummaryDTO[];
  onAssign: (payload: {
    assigned_user_id?: string | null;
    assigned_team_id?: string | null;
    reason?: string;
  }) => Promise<void>;
  onUpdateTriage: (payload: {
    status?: string;
    priority?: string;
    sentiment?: string;
    intent?: string;
    lead_status?: string;
    is_potential_lead?: boolean;
  }) => Promise<void>;
  onAttachLabel: (labelId: string) => Promise<void>;
  onDetachLabel: (labelId: string) => Promise<void>;
  onCreateLabel: (payload: { name: string; color_hex: string }) => Promise<void>;
  onLinkContact: (contactId: string, targetPrimaryId: string) => Promise<void>;
}

export function InboxContextInspector({
  detail,
  members,
  teams,
  labels,
  allContacts,
  onAssign,
  onUpdateTriage,
  onAttachLabel,
  onDetachLabel,
  onCreateLabel,
  onLinkContact,
}: InboxContextInspectorProps): React.ReactElement {
  const { activeOrgId } = useCustomerSessionStore();
  const queryClient = useQueryClient();
  const [newLabelName, setNewLabelName] = useState("");
  const [linkTargetId, setLinkTargetId] = useState("");
  const [crmStatusMsg, setCrmStatusMsg] = useState<string | null>(null);

  const crmContextQuery = useQuery({
    queryKey: ["inbox-crm-context", activeOrgId, detail?.id],
    enabled: Boolean(activeOrgId && detail?.id),
    retry: false,
    queryFn: async () => {
      try {
        const res = await apiRequest<{
          linked_contact: CrmContactDTO | null;
          uncertain_candidates: Array<CrmContactDTO & { requires_manual_confirmation?: boolean }>;
          leads: CrmLeadDTO[];
          opportunities: CrmOpportunityDTO[];
        }>(`/api/v1/crm/inbox/conversations/${detail?.id}/context`, { organizationId: activeOrgId });
        return res?.data ?? null;
      } catch {
        return null;
      }
    },
  });

  const handleLinkOrCreateCrm = async (candidateContactId?: string, createLead = false) => {
    if (!detail?.id) return;
    try {
      await apiRequest("/api/v1/crm/inbox/link", {
        method: "POST",
        organizationId: activeOrgId,
        body: {
          conversation_id: detail.id,
          contact_id: candidateContactId || undefined,
          create_lead: createLead,
          confirmed_match: Boolean(candidateContactId),
        },
      });
      setCrmStatusMsg(createLead ? "CRM Lead created & linked." : "CRM Contact linked.");
      await queryClient.invalidateQueries({ queryKey: ["inbox-crm-context", activeOrgId, detail.id] });
    } catch {
      setCrmStatusMsg("Could not link CRM record.");
    }
  };

  if (!detail) {
    return (
      <aside
        data-testid="inbox-inspector-empty"
        className="rounded-[8px] border border-[var(--brand-ink)]/15 bg-white p-4 text-xs opacity-70 dark:border-white/15 dark:bg-[#090D16]"
      >
        Customer context, SLA tracking, and assignment details appear here.
      </aside>
    );
  }

  const contact = detail.primary_contact;
  const attachedIds = new Set(detail.labels.map((l) => l.id));

  const handleNewLabel = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newLabelName.trim()) return;
    await onCreateLabel({ name: newLabelName.trim(), color_hex: "#DF6A42" });
    setNewLabelName("");
  };

  return (
    <aside
      data-testid="inbox-context-inspector"
      className="flex flex-col gap-3 rounded-[8px] border border-[var(--brand-ink)]/15 bg-white p-3.5 shadow-sm dark:border-white/15 dark:bg-[#090D16]"
    >
      {/* Customer Profile & Conservative Linking */}
      <div className="border-b border-[var(--brand-ink)]/10 pb-3 dark:border-white/10">
        <h4 className="text-[11px] font-extrabold uppercase tracking-wider opacity-75">
          Customer Context
        </h4>
        {contact ? (
          <div className="mt-2 space-y-1 text-xs">
            <p className="text-sm font-extrabold">{contact.display_name}</p>
            {contact.handle && <p className="opacity-75">{contact.handle}</p>}
            {contact.phone_e164 && <p className="opacity-75">Phone: {contact.phone_e164}</p>}
            <p className="opacity-75">
              Interactions: {contact.interaction_count} • Lead Score: {contact.lead_score}
            </p>
            {contact.linked_primary_contact_id && (
              <p className="text-[11px] font-semibold text-emerald-700 dark:text-emerald-400">
                Linked Identity ({contact.verified_link_method})
              </p>
            )}
            <div className="mt-2 flex gap-1">
              <select
                aria-label="Link Customer Identity"
                value={linkTargetId}
                onChange={(e) => setLinkTargetId(e.target.value)}
                className="flex-1 rounded border border-[var(--brand-ink)]/20 bg-white px-2 py-1 text-[11px] dark:border-white/20 dark:bg-[#1E293B]"
              >
                <option value="">Link verified contact...</option>
                {allContacts
                  .filter((c) => c.id !== contact.id)
                  .map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.display_name} ({c.platform})
                    </option>
                  ))}
              </select>
              <button
                type="button"
                disabled={!linkTargetId}
                onClick={() => {
                  if (linkTargetId) {
                    void onLinkContact(contact.id, linkTargetId);
                    setLinkTargetId("");
                  }
                }}
                className="rounded bg-[var(--brand-ink)] px-2 py-1 text-[10px] font-bold text-white disabled:opacity-40 dark:bg-white dark:text-[var(--brand-ink)]"
              >
                Link
              </button>
            </div>
          </div>
        ) : (
          <p className="mt-1 text-xs opacity-70">Unresolved contact profile</p>
        )}
      </div>

      {/* CRM Integration Card */}
      <div className="space-y-1.5 border-b border-[var(--brand-ink)]/10 pb-3 text-xs dark:border-white/10">
        <h4 className="text-[11px] font-extrabold uppercase tracking-wider opacity-75">
          CRM Profile & Pipeline
        </h4>
        {crmContextQuery.data?.linked_contact ? (
          <div className="space-y-1">
            <p className="font-bold">
              {crmContextQuery.data.linked_contact.full_name} ({crmContextQuery.data.linked_contact.lifecycle_stage_key})
            </p>
            <p className="opacity-75">
              Leads: {crmContextQuery.data.leads.length} • Deals: {crmContextQuery.data.opportunities.length}
            </p>
            <button
              type="button"
              onClick={() => void handleLinkOrCreateCrm(crmContextQuery.data?.linked_contact?.id, true)}
              className="rounded bg-[var(--brand-primary)] px-2 py-1 text-[10px] font-bold text-white"
            >
              + Create CRM Lead
            </button>
          </div>
        ) : (
          <div className="space-y-1.5">
            {(crmContextQuery.data?.uncertain_candidates?.length ?? 0) > 0 && (
              <div className="space-y-1 rounded bg-[#F0FDFA]/60 p-1.5 dark:bg-[#1E293B]">
                <p className="text-[10px] font-bold">Possible CRM Match (Confirm Manually):</p>
                {crmContextQuery.data?.uncertain_candidates.slice(0, 2).map((cand) => (
                  <button
                    key={cand.id}
                    type="button"
                    onClick={() => void handleLinkOrCreateCrm(cand.id, false)}
                    className="block w-full rounded border border-[var(--brand-ink)]/20 px-1.5 py-0.5 text-left text-[10px] font-semibold hover:border-[var(--brand-primary)]"
                  >
                    Confirm link: {cand.full_name}
                  </button>
                ))}
              </div>
            )}
            <button
              type="button"
              data-testid="inbox-create-crm-lead-btn"
              onClick={() => void handleLinkOrCreateCrm(undefined, true)}
              className="rounded bg-[var(--brand-ink)] px-2 py-1 text-[10px] font-bold text-white dark:bg-white dark:text-[var(--brand-ink)]"
            >
              Create CRM Contact & Lead
            </button>
          </div>
        )}
        {crmStatusMsg && <p className="text-[10px] font-semibold text-emerald-700 dark:text-emerald-400">{crmStatusMsg}</p>}
      </div>

      {/* Ownership & Team Assignment */}
      <div className="space-y-2 border-b border-[var(--brand-ink)]/10 pb-3 dark:border-white/10">
        <h4 className="text-[11px] font-extrabold uppercase tracking-wider opacity-75">
          Ownership & Team
        </h4>
        <select
          aria-label="Assign User"
          data-testid="inbox-assign-user-select"
          value={detail.assigned_user_id || ""}
          onChange={(e) =>
            void onAssign({
              assigned_user_id: e.target.value || null,
              assigned_team_id: detail.assigned_team_id || null,
              reason: "Manual operator assignment",
            })
          }
          className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2.5 py-1.5 text-xs dark:border-white/20 dark:bg-[#1E293B]"
        >
          <option value="">Unassigned User</option>
          {members.map((m) => (
            <option key={m.user_id} value={m.user_id}>
              {m.user_full_name || m.user_email} ({m.role})
            </option>
          ))}
        </select>

        <select
          aria-label="Assign Team"
          data-testid="inbox-assign-team-select"
          value={detail.assigned_team_id || ""}
          onChange={(e) =>
            void onAssign({
              assigned_user_id: detail.assigned_user_id || null,
              assigned_team_id: e.target.value || null,
              reason: "Team queue routing",
            })
          }
          className="w-full rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-2.5 py-1.5 text-xs dark:border-white/20 dark:bg-[#1E293B]"
        >
          <option value="">No Team Queue</option>
          {teams.map((t) => (
            <option key={t.id} value={t.id}>
              {t.name}
            </option>
          ))}
        </select>
      </div>

      {/* Triage, Workflow Status, Sentiment & Lead Classification */}
      <div className="space-y-2 border-b border-[var(--brand-ink)]/10 pb-3 dark:border-white/10">
        <h4 className="text-[11px] font-extrabold uppercase tracking-wider opacity-75">
          Status, Priority & Leads
        </h4>
        <div className="grid grid-cols-2 gap-1.5">
          <select
            aria-label="Conversation Status"
            data-testid="inbox-detail-status-select"
            value={detail.status}
            onChange={(e) => void onUpdateTriage({ status: e.target.value })}
            className="rounded border border-[var(--brand-ink)]/20 bg-white px-2 py-1 text-xs dark:border-white/20 dark:bg-[#1E293B]"
          >
            <option value="NEW">New</option>
            <option value="OPEN">Open</option>
            <option value="ASSIGNED">Assigned</option>
            <option value="IN_PROGRESS">In Progress</option>
            <option value="WAITING_FOR_CUSTOMER">Waiting Customer</option>
            <option value="WAITING_FOR_INTERNAL_TEAM">Waiting Team</option>
            <option value="RESOLVED">Resolved</option>
            <option value="CLOSED">Closed</option>
            <option value="ARCHIVED">Archived</option>
          </select>

          <select
            aria-label="Conversation Priority"
            data-testid="inbox-detail-priority-select"
            value={detail.priority}
            onChange={(e) => void onUpdateTriage({ priority: e.target.value })}
            className="rounded border border-[var(--brand-ink)]/20 bg-white px-2 py-1 text-xs dark:border-white/20 dark:bg-[#1E293B]"
          >
            <option value="LOW">Low Priority</option>
            <option value="NORMAL">Normal</option>
            <option value="HIGH">High</option>
            <option value="URGENT">Urgent</option>
          </select>
        </div>

        <div className="grid grid-cols-2 gap-1.5">
          <select
            aria-label="Conversation Sentiment"
            value={detail.sentiment}
            onChange={(e) => void onUpdateTriage({ sentiment: e.target.value })}
            className="rounded border border-[var(--brand-ink)]/20 bg-white px-2 py-1 text-xs dark:border-white/20 dark:bg-[#1E293B]"
          >
            <option value="UNKNOWN">Sentiment: Unknown</option>
            <option value="POSITIVE">Positive</option>
            <option value="NEUTRAL">Neutral</option>
            <option value="NEGATIVE">Negative</option>
            <option value="MIXED">Mixed</option>
          </select>

          <select
            aria-label="Conversation Intent"
            value={detail.intent}
            onChange={(e) => void onUpdateTriage({ intent: e.target.value })}
            className="rounded border border-[var(--brand-ink)]/20 bg-white px-2 py-1 text-xs dark:border-white/20 dark:bg-[#1E293B]"
          >
            <option value="ENQUIRY">Enquiry</option>
            <option value="SUPPORT">Support</option>
            <option value="COMPLAINT">Complaint</option>
            <option value="REVIEW">Review</option>
            <option value="LEAD">Lead</option>
            <option value="SPAM">Spam</option>
            <option value="OTHER">Other</option>
          </select>
        </div>

        <select
          aria-label="Lead Status"
          data-testid="inbox-lead-status-select"
          value={detail.lead_status}
          onChange={(e) => void onUpdateTriage({ lead_status: e.target.value })}
          className="w-full rounded border border-[var(--brand-ink)]/20 bg-white px-2 py-1 text-xs dark:border-white/20 dark:bg-[#1E293B]"
        >
          <option value="NONE">Lead Status: None</option>
          <option value="POTENTIAL_LEAD">Potential Lead</option>
          <option value="QUALIFIED_LEAD">Qualified Lead</option>
          <option value="CONVERTED">Converted</option>
          <option value="NOT_A_LEAD">Not a Lead</option>
        </select>
      </div>

      {/* SLA Timing */}
      <div className="border-b border-[var(--brand-ink)]/10 pb-3 text-[11px] dark:border-white/10">
        <h4 className="font-extrabold uppercase tracking-wider opacity-75">SLA Status</h4>
        <p className="mt-1 font-bold">{detail.sla_status}</p>
        {detail.sla_first_response_due_at && (
          <p className="opacity-75">
            First Response Due: {new Date(detail.sla_first_response_due_at).toLocaleString()}
          </p>
        )}
        {detail.sla_resolution_due_at && (
          <p className="opacity-75">
            Resolution Due: {new Date(detail.sla_resolution_due_at).toLocaleString()}
          </p>
        )}
      </div>

      {/* Labels */}
      <div className="space-y-2">
        <h4 className="text-[11px] font-extrabold uppercase tracking-wider opacity-75">
          Conversation Labels
        </h4>
        <div className="flex flex-wrap gap-1.5">
          {labels.map((lbl) => {
            const active = attachedIds.has(lbl.id);
            return (
              <button
                key={lbl.id}
                type="button"
                onClick={() =>
                  void (active ? onDetachLabel(lbl.id) : onAttachLabel(lbl.id))
                }
                className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold transition-opacity ${
                  active ? "text-white opacity-100" : "border border-[var(--brand-ink)]/25 opacity-75 dark:border-white/25"
                }`}
                style={active ? { backgroundColor: lbl.color_hex || "#0F766E" } : undefined}
              >
                {active ? "✓ " : "+ "}
                {lbl.name}
              </button>
            );
          })}
        </div>

        <form onSubmit={(e) => void handleNewLabel(e)} className="flex gap-1">
          <input
            type="text"
            value={newLabelName}
            onChange={(e) => setNewLabelName(e.target.value)}
            placeholder="New label..."
            className="flex-1 rounded border border-[var(--brand-ink)]/20 bg-white px-2 py-1 text-[11px] dark:border-white/20 dark:bg-[#1E293B]"
          />
          <button
            type="submit"
            className="rounded bg-[var(--brand-ink)] px-2.5 py-1 text-[10px] font-bold text-white dark:bg-white dark:text-[var(--brand-ink)]"
          >
            Add
          </button>
        </form>
      </div>
    </aside>
  );
}
