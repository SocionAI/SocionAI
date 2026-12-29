"use client";

import type { UserOrganizationSummary, UserProfile } from "@socion/ts-types";
import { create } from "zustand";
import {
  ApiClientError,
  persistBrowserSessionOrganization,
  readBrowserSessionOrganization,
  restoreCookieSessionProfile,
} from "@socion/ui";

interface CustomerSessionState {
  accessToken: string | null;
  refreshToken: string | null;
  activeOrgId: string | null;
  user: UserProfile | null;
  organizations: UserOrganizationSummary[];
  hydrated: boolean;
  restoreFailed: boolean;
  setSession: (payload: {
    accessToken: string;
    refreshToken: string;
    user: UserProfile;
    organizations: UserOrganizationSummary[];
    activeOrgId?: string | null;
  }) => void;
  setOrganizations: (
    organizations: UserOrganizationSummary[],
    activeOrgId?: string | null,
  ) => void;
  setActiveOrgId: (orgId: string | null) => void;
  setUser: (user: UserProfile) => void;
  clearSession: () => void;
  hydrateFromStorage: () => Promise<void>;
}

const STORAGE_KEY = "socionai_customer_session";
const LEGACY_STORAGE_KEY = "socionai_customer_session";

function persistPreferredOrg(activeOrgId: string | null): void {
  persistBrowserSessionOrganization(STORAGE_KEY, activeOrgId);
  persistBrowserSessionOrganization(LEGACY_STORAGE_KEY, null);
}

function readPreferredOrgId(): string | null {
  const preferred = readBrowserSessionOrganization(STORAGE_KEY);
  if (preferred) return preferred;
  const legacy = readBrowserSessionOrganization(LEGACY_STORAGE_KEY);
  if (legacy) {
    persistPreferredOrg(legacy);
    return legacy;
  }
  return null;
}

let sessionRevision = 0;
let pendingHydration: { revision: number; operation: Promise<void> } | null = null;

const anonymousSession = {
  accessToken: null,
  refreshToken: null,
  activeOrgId: null,
  user: null,
  organizations: [],
};

export const useCustomerSessionStore = create<CustomerSessionState>((set) => ({
  ...anonymousSession,
  hydrated: false,
  restoreFailed: false,
  setSession: ({ user, organizations, activeOrgId }) => {
    sessionRevision += 1;
    const chosenOrg =
      organizations.find((org) => org.organization_id === activeOrgId)
        ?.organization_id ??
      organizations[0]?.organization_id ??
      null;
    persistPreferredOrg(chosenOrg);
    set({
      ...anonymousSession,
      user,
      organizations,
      activeOrgId: chosenOrg,
      hydrated: true,
      restoreFailed: false,
    });
  },
  setOrganizations: (organizations, activeOrgId) =>
    set((state) => {
      const requestedOrg = activeOrgId ?? state.activeOrgId;
      const chosenOrg =
        organizations.find((org) => org.organization_id === requestedOrg)
          ?.organization_id ??
        organizations[0]?.organization_id ??
        null;
      persistPreferredOrg(chosenOrg);
      return { organizations, activeOrgId: chosenOrg };
    }),
  setActiveOrgId: (activeOrgId) => {
    persistPreferredOrg(activeOrgId);
    set({ activeOrgId });
  },
  setUser: (user) => set({ user }),
  clearSession: () => {
    sessionRevision += 1;
    persistPreferredOrg(null);
    set({ ...anonymousSession, hydrated: true, restoreFailed: false });
  },
  hydrateFromStorage: () => {
    if (typeof window === "undefined") return Promise.resolve();
    const revision = sessionRevision;
    if (pendingHydration?.revision === revision) return pendingHydration.operation;
    const preferredOrgId = readPreferredOrgId();
    set({ hydrated: false, restoreFailed: false });
    const operation = restoreCookieSessionProfile()
      .then(({ user, organizations }) => {
        if (revision !== sessionRevision) return;
        if (typeof user?.is_active !== "boolean" || !user.id || !Array.isArray(organizations)) {
          throw new Error("Invalid session profile");
        }
        if (!user.is_active) {
          persistPreferredOrg(null);
          set({ ...anonymousSession, hydrated: true, restoreFailed: false });
          return;
        }
        const activeOrgId =
          organizations.find((org) => org.organization_id === preferredOrgId)
            ?.organization_id ??
          organizations[0]?.organization_id ??
          null;
        persistPreferredOrg(activeOrgId);
        set({
          ...anonymousSession,
          user,
          organizations,
          activeOrgId,
          hydrated: true,
          restoreFailed: false,
        });
      })
      .catch((error: unknown) => {
        if (revision !== sessionRevision) return;
        const sessionUnavailable = error instanceof ApiClientError && error.status === 401;
        if (sessionUnavailable) persistPreferredOrg(null);
        set({ ...anonymousSession, hydrated: true, restoreFailed: !sessionUnavailable });
      })
      .finally(() => {
        if (pendingHydration?.operation === operation) pendingHydration = null;
      });
    pendingHydration = { revision, operation };
    return operation;
  },
}));
