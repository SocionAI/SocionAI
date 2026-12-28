"use client";

import type {
  AgencyAccessRequest,
  InvitationCreatedResult,
  Organization,
  OrganizationInvitation,
  OrganizationMember,
  Team,
  UserMeData,
} from "@socion/ts-types";
import { ApiClientError, PulseCard, StatusBadge, apiRequest } from "@socion/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useState } from "react";
import { useCustomerSessionStore } from "@/store/session";

export function WorkspaceTeamPanel(): React.ReactElement {
  const { user, accessToken, activeOrgId, setOrganizations } = useCustomerSessionStore();
  const queryClient = useQueryClient();

  const [newOrgName, setNewOrgName] = useState("");
  const [newOrgType, setNewOrgType] = useState<"STANDARD" | "AGENCY">("STANDARD");
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState("MEMBER");
  const [lastInviteToken, setLastInviteToken] = useState<string | null>(null);
  const [teamName, setTeamName] = useState("");
  const [teamDept, setTeamDept] = useState("Growth");
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const orgQuery = useQuery({
    queryKey: ["customer-org-detail", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<Organization>(`/api/v1/organizations/${activeOrgId}`, {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const membersQuery = useQuery({
    queryKey: ["customer-org-members", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<OrganizationMember[]>(
          `/api/v1/organizations/${activeOrgId}/members`,
          { accessToken, organizationId: activeOrgId }
        )
      ).data,
  });

  const invitationsQuery = useQuery({
    queryKey: ["customer-org-invitations", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<OrganizationInvitation[]>(
          `/api/v1/organizations/${activeOrgId}/invitations`,
          { accessToken, organizationId: activeOrgId }
        )
      ).data,
  });

  const myInvitationsQuery = useQuery({
    queryKey: ["customer-my-invitations", user?.id],
    enabled: Boolean(user),
    queryFn: async () =>
      (await apiRequest<OrganizationInvitation[]>("/api/v1/invitations/me", { accessToken })).data,
  });

  const teamsQuery = useQuery({
    queryKey: ["customer-org-teams", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<Team[]>(`/api/v1/organizations/${activeOrgId}/teams`, {
          accessToken,
          organizationId: activeOrgId,
        })
      ).data,
  });

  const agencyRequestsQuery = useQuery({
    queryKey: ["customer-agency-requests", activeOrgId, user?.id],
    enabled: Boolean(user && activeOrgId),
    queryFn: async () =>
      (
        await apiRequest<AgencyAccessRequest[]>(
          `/api/v1/organizations/${activeOrgId}/agency-requests`,
          { accessToken, organizationId: activeOrgId }
        )
      ).data,
  });

  const refreshMe = async (preferredOrgId?: string): Promise<void> => {
    if (!user) return;
    const me = await apiRequest<UserMeData>("/api/v1/auth/me", { accessToken });
    setOrganizations(me.data.organizations, preferredOrgId);
  };

  const handleCreateOrg = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    setFeedback(null);
    setErrorMsg(null);
    try {
      const created = await apiRequest<Organization>("/api/v1/organizations", {
        method: "POST",
        accessToken,
        includeIdempotencyKey: true,
        body: { name: newOrgName.trim(), org_type: newOrgType, country: "US", currency: "USD" },
      });
      await refreshMe(created.data.id);
      setNewOrgName("");
      setFeedback(`Workspace "${created.data.name}" provisioned and selected.`);
      await queryClient.invalidateQueries();
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to create workspace.");
    }
  };

  const handleInviteMember = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    if (!activeOrgId) return;
    setFeedback(null);
    setErrorMsg(null);
    try {
      const res = await apiRequest<InvitationCreatedResult>(
        `/api/v1/organizations/${activeOrgId}/invitations`,
        {
          method: "POST",
          accessToken,
          organizationId: activeOrgId,
          includeIdempotencyKey: true,
          body: { email: inviteEmail.trim(), role: inviteRole, expires_in_days: 7 },
        }
      );
      setLastInviteToken(res.data.invitation_token ?? null);
      setInviteEmail("");
      setFeedback(`Invitation dispatched to ${res.data.invitation.email}.`);
      await queryClient.invalidateQueries({ queryKey: ["customer-org-invitations"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to invite member.");
    }
  };

  const handleCreateTeam = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    if (!activeOrgId) return;
    setFeedback(null);
    setErrorMsg(null);
    try {
      await apiRequest<Team>(`/api/v1/organizations/${activeOrgId}/teams`, {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body: { name: teamName.trim(), department: teamDept.trim() },
      });
      setTeamName("");
      setFeedback("Team created successfully.");
      await queryClient.invalidateQueries({ queryKey: ["customer-org-teams"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to create team.");
    }
  };

  const handleRespondAgencyRequest = async (
    requestId: string,
    approve: boolean
  ): Promise<void> => {
    if (!activeOrgId) return;
    setFeedback(null);
    setErrorMsg(null);
    try {
      const path = approve
        ? `/api/v1/organizations/${activeOrgId}/agency-requests/${requestId}/approve`
        : `/api/v1/organizations/${activeOrgId}/agency-requests/${requestId}/reject`;
      const body = approve
        ? { granted_permissions: ["business:view", "business:manage"], restricted_business_ids: [] }
        : { rejection_reason: "Declined by workspace owner" };
      await apiRequest(path, {
        method: "POST",
        accessToken,
        organizationId: activeOrgId,
        body,
      });
      setFeedback(`Agency request ${approve ? "approved" : "rejected"}.`);
      await queryClient.invalidateQueries({ queryKey: ["customer-agency-requests"] });
    } catch (err) {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Action failed.");
    }
  };

  return (
    <div className="space-y-6">
      {feedback && (
        <div
          data-testid="workspace-feedback"
          className="rounded-[6px] bg-[var(--brand-ink)] px-4 py-2.5 text-sm font-bold text-white dark:bg-[#F0FDFA] dark:text-[var(--brand-ink)]"
        >
          {feedback}
        </div>
      )}
      {errorMsg && (
        <div
          data-testid="workspace-error"
          className="rounded-[6px] bg-[var(--brand-primary)] px-4 py-2.5 text-sm font-bold text-white"
        >
          {errorMsg}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <PulseCard
          eyebrow="ACTIVE ORGANIZATION"
          title={orgQuery.data?.name ?? "Workspace Overview"}
          actions={orgQuery.data ? <StatusBadge status={orgQuery.data.status} /> : null}
        
        hint={{
          what: "Displays and manages active organization controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes active organization governance and day-to-day workflow execution.",
        }}
      >
          {orgQuery.data && (
            <dl className="grid gap-2 text-sm sm:grid-cols-2" data-testid="active-org-summary">
              <div>
                <dt className="text-xs font-bold uppercase opacity-70">Org Type</dt>
                <dd className="font-bold">{orgQuery.data.org_type}</dd>
              </div>
              <div>
                <dt className="text-xs font-bold uppercase opacity-70">Region / Currency</dt>
                <dd className="font-bold">
                  {orgQuery.data.country ?? "US"} &middot; {orgQuery.data.currency ?? "USD"}
                </dd>
              </div>
              <div className="sm:col-span-2">
                <dt className="text-xs font-bold uppercase opacity-70">Tenant UUID</dt>
                <dd className="font-mono text-xs">{orgQuery.data.id}</dd>
              </div>
            </dl>
          )}

          <form
            onSubmit={handleCreateOrg}
            className="mt-5 border-t border-[var(--brand-ink)]/10 pt-4 dark:border-white/10"
          >
            <p className="mb-2 text-xs font-bold uppercase tracking-wider">
              Create Additional Tenant Workspace
            </p>
            <div className="flex flex-wrap gap-2">
              <input
                type="text"
                required
                minLength={2}
                data-testid="create-org-name"
                value={newOrgName}
                onChange={(e) => setNewOrgName(e.target.value)}
                placeholder="Second Brand Workspace"
                className="min-w-[180px] flex-1 rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm text-[var(--brand-ink)] dark:border-white/25 dark:bg-[var(--brand-ink)] dark:text-white"
              />
              <select
                value={newOrgType}
                onChange={(e) => setNewOrgType(e.target.value as "STANDARD" | "AGENCY")}
                className="rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm text-[var(--brand-ink)] dark:border-white/25 dark:bg-[var(--brand-ink)] dark:text-white"
              >
                <option value="STANDARD">STANDARD</option>
                <option value="AGENCY">AGENCY</option>
              </select>
              <button
                type="submit"
                data-testid="create-org-submit"
                className="rounded-[6px] bg-[var(--brand-primary)] px-4 py-2 text-xs font-bold uppercase text-white hover:bg-[#134E4A]"
              >
                Create Org
              </button>
            </div>
          </form>
        </PulseCard>

        <PulseCard variant="cream" eyebrow="ACCESS CONTROL" title="Members & Invitations"
        hint={{
          what: "Displays and manages members & invitations controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes members & invitations governance and day-to-day workflow execution.",
        }}
      >
          <form onSubmit={handleInviteMember} className="mb-4 flex flex-wrap gap-2">
            <input
              type="email"
              required
              data-testid="invite-email-input"
              value={inviteEmail}
              onChange={(e) => setInviteEmail(e.target.value)}
              placeholder="teammate@company.com"
              className="min-w-[180px] flex-1 rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm text-[var(--brand-ink)] dark:border-white/25 dark:bg-[var(--brand-ink)] dark:text-white"
            />
            <select
              data-testid="invite-role-select"
              value={inviteRole}
              onChange={(e) => setInviteRole(e.target.value)}
              className="rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm text-[var(--brand-ink)] dark:border-white/25 dark:bg-[var(--brand-ink)] dark:text-white"
            >
              <option value="ADMIN">ADMIN</option>
              <option value="MEMBER">MEMBER</option>
              <option value="COLLABORATOR">COLLABORATOR</option>
              <option value="VIEWER">VIEWER</option>
            </select>
            <button
              type="submit"
              data-testid="invite-submit-btn"
              className="rounded-[6px] bg-[var(--brand-ink)] px-4 py-2 text-xs font-bold uppercase text-white hover:bg-[var(--brand-primary)] dark:bg-[var(--brand-primary)]"
            >
              Invite
            </button>
          </form>

          {lastInviteToken && (
            <div
              data-testid="last-invite-token"
              className="mb-3 rounded-[6px] bg-white p-2.5 font-mono text-xs text-[var(--brand-ink)] dark:bg-[var(--brand-ink)] dark:text-white"
            >
              Invitation Token: {lastInviteToken}
            </div>
          )}

          <div className="space-y-2 text-sm" data-testid="org-members-list">
            {(membersQuery.data ?? []).map((m) => (
              <div
                key={m.id}
                className="flex items-center justify-between rounded-[6px] bg-white px-3 py-2 dark:bg-[var(--brand-ink)]"
              >
                <div>
                  <span className="font-bold">{m.user_full_name || m.user_email || m.user_id}</span>
                  <span className="ml-2 text-xs opacity-70">{m.user_email}</span>
                </div>
                <StatusBadge status={m.role} />
              </div>
            ))}
          </div>

          {(invitationsQuery.data ?? []).length > 0 && (
            <div className="mt-4 border-t border-[var(--brand-ink)]/10 pt-3 text-xs dark:border-white/10">
              <p className="mb-1.5 font-bold uppercase opacity-75">Sent Invitations</p>
              {invitationsQuery.data?.map((inv) => (
                <div key={inv.id} className="flex justify-between py-1">
                  <span>{inv.email}</span>
                  <StatusBadge status={inv.status} />
                </div>
              ))}
            </div>
          )}
        </PulseCard>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <PulseCard eyebrow="DEPARTMENTS & PODS" title="Organization Teams"
        hint={{
          what: "Displays and manages organization teams controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes organization teams governance and day-to-day workflow execution.",
        }}
      >
          <form onSubmit={handleCreateTeam} className="mb-4 flex flex-wrap gap-2">
            <input
              type="text"
              required
              minLength={2}
              data-testid="team-name-input"
              value={teamName}
              onChange={(e) => setTeamName(e.target.value)}
              placeholder="Social Creative Pod"
              className="min-w-[160px] flex-1 rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm text-[var(--brand-ink)] dark:border-white/25 dark:bg-[var(--brand-ink)] dark:text-white"
            />
            <input
              type="text"
              required
              value={teamDept}
              onChange={(e) => setTeamDept(e.target.value)}
              placeholder="Department"
              className="w-36 rounded-[6px] border border-[var(--brand-ink)]/25 bg-white px-3 py-2 text-sm text-[var(--brand-ink)] dark:border-white/25 dark:bg-[var(--brand-ink)] dark:text-white"
            />
            <button
              type="submit"
              data-testid="team-create-btn"
              className="rounded-[6px] bg-[var(--brand-primary)] px-4 py-2 text-xs font-bold uppercase text-white hover:bg-[#134E4A]"
            >
              Add Team
            </button>
          </form>
          <ul className="space-y-2 text-sm" data-testid="org-teams-list">
            {(teamsQuery.data ?? []).map((team) => (
              <li
                key={team.id}
                className="flex items-center justify-between rounded-[6px] border border-[var(--brand-ink)]/15 px-3 py-2 dark:border-white/15"
              >
                <span className="font-bold">{team.name}</span>
                <span className="text-xs opacity-75">{team.department ?? "General"}</span>
              </li>
            ))}
            {(teamsQuery.data ?? []).length === 0 && (
              <li className="text-sm opacity-70">No teams created in this workspace yet.</li>
            )}
          </ul>
        </PulseCard>

        <PulseCard eyebrow="INCOMING INVITATIONS & AGENCIES" title="Collaborations"
        hint={{
          what: "Displays and manages collaborations controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes collaborations governance and day-to-day workflow execution.",
        }}
      >
          <div className="space-y-4 text-sm">
            <div>
              <h3 className="mb-2 text-xs font-bold uppercase tracking-wider opacity-75">
                My Pending Invitations
              </h3>
              {(myInvitationsQuery.data ?? []).length === 0 ? (
                <p className="opacity-70">No pending workspace invitations for your account.</p>
              ) : (
                myInvitationsQuery.data?.map((inv) => (
                  <div key={inv.id} className="flex items-center justify-between py-1">
                    <span>{inv.email} ({inv.role})</span>
                    <StatusBadge status={inv.status} />
                  </div>
                ))
              )}
            </div>

            <div className="border-t border-[var(--brand-ink)]/10 pt-3 dark:border-white/10">
              <h3 className="mb-2 text-xs font-bold uppercase tracking-wider opacity-75">
                Agency Access Requests
              </h3>
              {(agencyRequestsQuery.data ?? []).length === 0 ? (
                <p className="opacity-70">No pending agency delegation requests.</p>
              ) : (
                agencyRequestsQuery.data?.map((req) => (
                  <div
                    key={req.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-[6px] border border-[var(--brand-ink)]/15 p-2.5 dark:border-white/15"
                  >
                    <span className="font-mono text-xs">{req.agency_org_id}</span>
                    <div className="flex gap-2">
                      <StatusBadge status={req.status} />
                      {req.status === "PENDING" && (
                        <>
                          <button
                            type="button"
                            onClick={() => void handleRespondAgencyRequest(req.id, true)}
                            className="rounded bg-[var(--brand-ink)] px-2 py-1 text-xs font-bold text-white"
                          >
                            Approve
                          </button>
                          <button
                            type="button"
                            onClick={() => void handleRespondAgencyRequest(req.id, false)}
                            className="rounded bg-[var(--brand-primary)] px-2 py-1 text-xs font-bold text-white"
                          >
                            Reject
                          </button>
                        </>
                      )}
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        </PulseCard>
      </div>
    </div>
  );
}
