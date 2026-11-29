"use client";

import type { UserOrganizationSummary, UserProfile } from "@damco/ts-types";
import { create } from "zustand";

interface CustomerSessionState {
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
  setOrganizations: (organizations: UserOrganizationSummary[], activeOrgId?: string | null) => void;
  setActiveOrgId: (orgId: string | null) => void;
  setUser: (user: UserProfile) => void;
  clearSession: () => void;
  hydrateFromStorage: () => void;
}

const STORAGE_KEY = "damco_customer_session";

export const useCustomerSessionStore = create<CustomerSessionState>((set) => ({
  accessToken: null,
  refreshToken: null,
  activeOrgId: null,
  user: null,
  organizations: [],
  hydrated: false,
  setSession: ({ accessToken, refreshToken, user, organizations, activeOrgId }) => {
    const chosenOrg =
      activeOrgId ?? organizations[0]?.organization_id ?? null;
    const snapshot = {
      accessToken,
      refreshToken,
      activeOrgId: chosenOrg,
      user,
      organizations,
    };
    if (typeof window !== "undefined") {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(snapshot));
    }
    set({
      ...snapshot,
      hydrated: true,
    });
  },
  setOrganizations: (organizations, activeOrgId) =>
    set((state) => {
      const nextOrgId =
        activeOrgId ?? state.activeOrgId ?? organizations[0]?.organization_id ?? null;
      if (typeof window !== "undefined" && state.accessToken) {
        window.localStorage.setItem(
          STORAGE_KEY,
          JSON.stringify({
            accessToken: state.accessToken,
            refreshToken: state.refreshToken,
            activeOrgId: nextOrgId,
            user: state.user,
            organizations,
          })
        );
      }
      return { organizations, activeOrgId: nextOrgId };
    }),
  setActiveOrgId: (orgId) =>
    set((state) => {
      if (typeof window !== "undefined" && state.accessToken) {
        window.localStorage.setItem(
          STORAGE_KEY,
          JSON.stringify({
            accessToken: state.accessToken,
            refreshToken: state.refreshToken,
            activeOrgId: orgId,
            user: state.user,
            organizations: state.organizations,
          })
        );
      }
      return { activeOrgId: orgId };
    }),
  setUser: (user) =>
    set((state) => {
      if (typeof window !== "undefined" && state.accessToken) {
        window.localStorage.setItem(
          STORAGE_KEY,
          JSON.stringify({
            accessToken: state.accessToken,
            refreshToken: state.refreshToken,
            activeOrgId: state.activeOrgId,
            user,
            organizations: state.organizations,
          })
        );
      }
      return { user };
    }),
  clearSession: () => {
    if (typeof window !== "undefined") {
      window.localStorage.removeItem(STORAGE_KEY);
    }
    set({
      accessToken: null,
      refreshToken: null,
      activeOrgId: null,
      user: null,
      organizations: [],
      hydrated: true,
    });
  },
  hydrateFromStorage: () => {
    if (typeof window === "undefined") {
      return;
    }
    try {
      const raw = window.localStorage.getItem(STORAGE_KEY);
      if (!raw) {
        set({ hydrated: true });
        return;
      }
      const parsed = JSON.parse(raw) as Partial<CustomerSessionState>;
      set({
        accessToken: parsed.accessToken ?? null,
        refreshToken: parsed.refreshToken ?? null,
        activeOrgId: parsed.activeOrgId ?? null,
        user: parsed.user ?? null,
        organizations: parsed.organizations ?? [],
        hydrated: true,
      });
    } catch {
      set({ hydrated: true });
    }
  },
}));
