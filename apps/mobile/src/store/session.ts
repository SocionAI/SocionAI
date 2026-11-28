/**
 * Zustand session store for the mobile app.
 * Uses expo-secure-store for persistence — no localStorage, no DOM.
 */
import { create } from "zustand";
import {
  getMobileSession,
  setMobileSession,
  clearMobileSession,
} from "../services/apiClient";

export interface MobileUser {
  id: string;
  email: string;
  full_name: string;
  platform_role?: string;
}

export interface MobileOrg {
  id: string;
  name: string;
  slug: string;
}

interface SessionState {
  accessToken: string | null;
  refreshToken: string | null;
  activeOrgId: string | null;
  user: MobileUser | null;
  organizations: MobileOrg[];
  hydrated: boolean;

  // Actions
  setSession: (
    accessToken: string,
    refreshToken: string,
    user: MobileUser,
    organizations: MobileOrg[],
  ) => Promise<void>;
  setActiveOrg: (orgId: string) => void;
  rehydrate: () => Promise<void>;
  logout: () => Promise<void>;
}

export const useMobileSessionStore = create<SessionState>((set) => ({
  accessToken: null,
  refreshToken: null,
  activeOrgId: null,
  user: null,
  organizations: [],
  hydrated: false,

  setSession: async (
    accessToken: string,
    refreshToken: string,
    user: MobileUser,
    organizations: MobileOrg[],
  ) => {
    await setMobileSession({ accessToken, refreshToken });
    const defaultOrg = organizations[0]?.id ?? null;
    set({
      accessToken,
      refreshToken,
      user,
      organizations,
      activeOrgId: defaultOrg,
      hydrated: true,
    });
  },

  setActiveOrg: (orgId: string) => {
    set({ activeOrgId: orgId });
  },

  rehydrate: async () => {
    const session = await getMobileSession();
    if (session) {
      set({
        accessToken: session.accessToken,
        refreshToken: session.refreshToken,
        hydrated: true,
      });
    } else {
      set({ hydrated: true });
    }
  },

  logout: async () => {
    await clearMobileSession();
    set({
      accessToken: null,
      refreshToken: null,
      activeOrgId: null,
      user: null,
      organizations: [],
      hydrated: true,
    });
  },
}));
