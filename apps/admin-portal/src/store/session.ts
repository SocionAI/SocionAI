"use client";

import type { UserOrganizationSummary, UserProfile } from "@damco/ts-types";
import { create } from "zustand";
import {
  persistBrowserSessionOrganization,
  readBrowserSessionOrganization,
  restoreCookieSessionProfile,
} from "@damco/ui";

interface AdminSessionState {
  accessToken: string | null;
  refreshToken: string | null;
  activeOrgId: string | null;
  user: UserProfile | null;
  organizations: UserOrganizationSummary[];
  hydrated: boolean;
  setSession: (payload: {
    accessToken: string;
    refreshToken: string;
    user: UserProfile;
    organizations: UserOrganizationSummary[];
    activeOrgId?: string | null;
  }) => void;
  setActiveOrgId: (orgId: string | null) => void;
  clearSession: () => void;
  hydrateFromStorage: () => Promise<void>;
}

const STORAGE_KEY = "damco_admin_session";

let sessionRevision = 0;
let pendingHydration: Promise<void> | null = null;

const anonymousSession = {
  accessToken: null,
  refreshToken: null,
  activeOrgId: null,
  user: null,
  organizations: [],
};

export const useAdminSessionStore = create<AdminSessionState>((set) => ({
  ...anonymousSession,
  hydrated: false,
  setSession: ({ user, organizations, activeOrgId }) => {
    sessionRevision += 1;
    const chosenOrg =
      organizations.find((org) => org.organization_id === activeOrgId)
        ?.organization_id ??
      organizations[0]?.organization_id ??
      null;
    persistBrowserSessionOrganization(STORAGE_KEY, chosenOrg);
    set({
      ...anonymousSession,
      user,
      organizations,
      activeOrgId: chosenOrg,
      hydrated: true,
    });
  },
  setActiveOrgId: (activeOrgId) => {
    persistBrowserSessionOrganization(STORAGE_KEY, activeOrgId);
    set({ activeOrgId });
  },
  clearSession: () => {
    sessionRevision += 1;
    persistBrowserSessionOrganization(STORAGE_KEY, null);
    set({ ...anonymousSession, hydrated: true });
  },
  hydrateFromStorage: () => {
    if (typeof window === "undefined") return Promise.resolve();
    if (pendingHydration) return pendingHydration;
    const revision = sessionRevision;
    const preferredOrgId = readBrowserSessionOrganization(STORAGE_KEY);
    set({ hydrated: false });
    const operation = restoreCookieSessionProfile()
      .then(({ user, organizations }) => {
        if (revision !== sessionRevision) return;
        if (!user.is_active || !user.is_platform_admin) {
          persistBrowserSessionOrganization(STORAGE_KEY, null);
          set({ ...anonymousSession, hydrated: true });
          return;
        }
        const activeOrgId =
          organizations.find((org) => org.organization_id === preferredOrgId)
            ?.organization_id ??
          organizations[0]?.organization_id ??
          null;
        persistBrowserSessionOrganization(STORAGE_KEY, activeOrgId);
        set({
          ...anonymousSession,
          user,
          organizations,
          activeOrgId,
          hydrated: true,
        });
      })
      .catch(() => {
        if (revision !== sessionRevision) return;
        persistBrowserSessionOrganization(STORAGE_KEY, null);
        set({ ...anonymousSession, hydrated: true });
      })
      .finally(() => {
        if (pendingHydration === operation) pendingHydration = null;
      });
    pendingHydration = operation;
    return operation;
  },
}));
