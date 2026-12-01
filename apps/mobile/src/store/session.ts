/**
 * Zustand session store for the mobile app.
 * Uses expo-secure-store for persistence — no localStorage, no DOM.
 */
import { create } from "zustand";
import type {
  AuthSessionData,
  UserMeData,
  UserOrganizationSummary,
} from "@damco/ts-types";
import {
  apiGet,
  apiPost,
  getMobileSession,
  getMobileOrganizationId,
  MobileApiError,
  setMobileOrganizationId,
  setMobileSession,
  clearMobileSession,
} from "../services/apiClient";

export interface MobileUser {
  id: string;
  email: string;
  full_name: string;
  platform_role?: string | null;
}

export interface MobileOrg {
  id: string;
  name: string;
  slug?: string;
  role?: string;
}

interface SessionState {
  accessToken: string | null;
  refreshToken: string | null;
  activeOrgId: string | null;
  user: MobileUser | null;
  organizations: MobileOrg[];
  hydrated: boolean;
  restoreError: string | null;

  // Actions
  setSession: (
    accessToken: string,
    refreshToken: string,
    user: MobileUser,
    organizations: Array<MobileOrg | UserOrganizationSummary>,
    preferredOrgId?: string | null,
  ) => Promise<void>;
  setActiveOrg: (orgId: string) => void;
  rehydrate: () => Promise<void>;
  logout: () => Promise<void>;
}

let sessionRevision = 0;
let organizationSelectionRevision = 0;
let pendingRestore: Promise<void> | null = null;
const anonymous = {
  accessToken: null,
  refreshToken: null,
  activeOrgId: null,
  user: null,
  organizations: [],
};
function normalizeOrganizations(
  organizations: Array<MobileOrg | UserOrganizationSummary>,
): MobileOrg[] {
  return organizations
    .filter(
      (organization) =>
        !("status" in organization) || organization.status === "ACTIVE",
    )
    .map((organization) =>
      "organization_id" in organization
        ? {
            id: organization.organization_id,
            name: organization.organization_name,
            role: organization.role,
          }
        : organization,
    );
}

export const useMobileSessionStore = create<SessionState>((set) => ({
  accessToken: null,
  refreshToken: null,
  activeOrgId: null,
  user: null,
  organizations: [],
  hydrated: false,
  restoreError: null,

  setSession: async (
    accessToken: string,
    refreshToken: string,
    user: MobileUser,
    organizations: Array<MobileOrg | UserOrganizationSummary>,
    preferredOrgId?: string | null,
  ) => {
    const revision = ++sessionRevision;
    await setMobileSession({ accessToken, refreshToken });
    if (revision !== sessionRevision) return;
    const memberships = normalizeOrganizations(organizations);
    const defaultOrg =
      memberships.find((organization) => organization.id === preferredOrgId)
        ?.id ??
      memberships[0]?.id ??
      null;
    await setMobileOrganizationId(defaultOrg);
    if (revision !== sessionRevision) return;
    set({
      accessToken,
      refreshToken,
      user,
      organizations: memberships,
      activeOrgId: defaultOrg,
      hydrated: true,
      restoreError: null,
    });
  },

  setActiveOrg: (orgId: string) => {
    if (
      !useMobileSessionStore
        .getState()
        .organizations.some((organization) => organization.id === orgId)
    )
      return;
    organizationSelectionRevision += 1;
    void setMobileOrganizationId(orgId).catch(() => undefined);
    set({ activeOrgId: orgId });
  },

  rehydrate: () => {
    if (pendingRestore) return pendingRestore;
    const revision = sessionRevision;
    const selectionRevision = organizationSelectionRevision;
    set({ hydrated: false, restoreError: null });
    const restore = async (): Promise<void> => {
      try {
        let session = await getMobileSession();
        if (!session) {
          if (revision === sessionRevision)
            set({ ...anonymous, hydrated: true, restoreError: null });
          return;
        }
        const preferred = await getMobileOrganizationId();
        let profile: UserMeData;
        try {
          profile = await apiGet<UserMeData>("/api/v1/auth/me", {
            organizationId: null,
          });
        } catch (error) {
          if (!(error instanceof MobileApiError) || error.statusCode !== 401)
            throw error;
          const refreshed = await apiPost<AuthSessionData>(
            "/api/v1/auth/refresh",
            { refresh_token: session.refreshToken },
            { organizationId: null },
          );
          if (revision !== sessionRevision) return;
          session = {
            accessToken: refreshed.access_token,
            refreshToken: refreshed.refresh_token,
          };
          await setMobileSession(session);
          profile = {
            user: refreshed.user,
            organizations: refreshed.organizations,
          };
        }
        if (revision !== sessionRevision) return;
        if (!profile.user.is_active)
          throw new MobileApiError(
            403,
            "INACTIVE_ACCOUNT",
            "Account is inactive",
          );
        const organizations = normalizeOrganizations(profile.organizations);
        const requested =
          selectionRevision === organizationSelectionRevision
            ? preferred
            : useMobileSessionStore.getState().activeOrgId;
        const activeOrgId =
          organizations.find((organization) => organization.id === requested)
            ?.id ??
          organizations[0]?.id ??
          null;
        const persistence = setMobileOrganizationId(activeOrgId);
        set({
          ...session,
          user: profile.user,
          organizations,
          activeOrgId,
          hydrated: true,
          restoreError: null,
        });
        await persistence.catch(() => undefined);
      } catch (error) {
        if (revision !== sessionRevision) return;
        const rejected =
          error instanceof MobileApiError &&
          [401, 403].includes(error.statusCode);
        if (rejected) await clearMobileSession();
        if (revision === sessionRevision)
          set({
            ...anonymous,
            hydrated: true,
            restoreError: rejected
              ? null
              : "We couldn't restore your saved session. Check your connection and try again.",
          });
      }
    };
    const operation = restore().finally(() => {
      if (pendingRestore === operation) pendingRestore = null;
    });
    pendingRestore = operation;
    return operation;
  },

  logout: async () => {
    sessionRevision += 1;
    set({ ...anonymous, hydrated: true, restoreError: null });
    await clearMobileSession();
  },
}));
