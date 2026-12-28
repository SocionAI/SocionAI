import React, { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { AppState, useColorScheme } from "react-native";
import type { CustomerThemePreference } from "@socion/ts-types";
import { MobileApiError, type MobilePlatformTarget, configureMobileAuthRefresh, createMobileIdempotencyKey, mobileApiRequest } from "./apiClient";
import { type MobileAuthSession, refreshMobileSession } from "./authHelpers";
import { type MobileMutationScope, type QueuedMobileMutation, clearOfflineQueue, enqueueOfflineMutation, flushOfflineQueue, loadOfflineQueue, mobileMutationScopeKey, retryFailedOfflineMutations } from "./offlineQueue";
import { clearStoredMobileSession, getMobileStorageAdapter, getStoredMobileSession, saveStoredMobileSession } from "./secureSession";
import { type MobileColorScheme, type SocionThemePalette, getCustomerTheme } from "./theme/socionTheme";

interface CustomerMobileContextValue {
  apiBaseUrl: string;
  platform: MobilePlatformTarget;
  session: MobileAuthSession | null;
  activeOrgId: string | null;
  contextKey: string;
  hydrated: boolean;
  colorScheme: MobileColorScheme;
  themePreference: CustomerThemePreference;
  theme: SocionThemePalette;
  pendingMutations: QueuedMobileMutation[];
  isOffline: boolean;
  syncStatusMessage: string | null;
  sessionError: string | null;
  can: (permission: string) => boolean;
  setColorScheme: (scheme: CustomerThemePreference) => void;
  setSession: (next: MobileAuthSession) => Promise<void>;
  setActiveOrgId: (orgId: string) => void;
  signOut: () => Promise<void>;
  requestWithOfflineSupport: <T>(path: string, options: {
    method: "POST" | "PUT" | "PATCH" | "DELETE"; body?: unknown; label: string;
  }) => Promise<{ queued: boolean; data?: T }>;
  syncOfflineQueue: () => Promise<void>;
  retryOfflineMutations: () => Promise<void>;
  clearOfflineMutations: () => Promise<void>;
}

const CustomerMobileContext = createContext<CustomerMobileContextValue | null>(null);
const THEME_KEY = "socionai.customer.theme";

export function CustomerMobileProvider({ apiBaseUrl, platform, initialScheme = "system", children }: {
  apiBaseUrl: string; platform: MobilePlatformTarget; initialScheme?: CustomerThemePreference; children: React.ReactNode;
}): React.ReactElement {
  const [session, setSessionState] = useState<MobileAuthSession | null>(null);
  const [activeOrgId, setActiveOrgIdState] = useState<string | null>(null);
  const [hydrated, setHydrated] = useState(false);
  const [themePreference, setThemePreference] = useState<CustomerThemePreference>(initialScheme);
  const [pendingMutations, setPendingMutations] = useState<QueuedMobileMutation[]>([]);
  const [isOffline, setIsOffline] = useState(false);
  const [syncStatusMessage, setSyncStatusMessage] = useState<string | null>(null);
  const [sessionError, setSessionError] = useState<string | null>(null);
  const systemScheme = useColorScheme();
  const colorScheme: MobileColorScheme = themePreference === "system" ? (systemScheme === "dark" ? "dark" : "light") : themePreference;
  const theme = useMemo(() => getCustomerTheme(colorScheme), [colorScheme]);
  const scope = useMemo<MobileMutationScope | null>(() => session && activeOrgId ? {
    persona: "customer", environment: apiBaseUrl.replace(/\/$/, ""), userId: session.user.id, organizationId: activeOrgId,
  } : null, [apiBaseUrl, session?.user.id, activeOrgId]);
  const contextKey = scope ? mobileMutationScopeKey(scope) : "signed-out";
  const currentContext = useRef(contextKey);
  currentContext.current = contextKey;
  const syncing = useRef(false);

  useEffect(() => {
    let active = true;
    void (async () => {
      try {
        const [stored, preference] = await Promise.all([
          getStoredMobileSession("customer", apiBaseUrl), getMobileStorageAdapter().getItemAsync(THEME_KEY),
        ]);
        if (!active) return;
        if (preference === "light" || preference === "dark" || preference === "system") setThemePreference(preference);
        if (stored) {
          setSessionState(stored);
          setActiveOrgIdState(stored.default_organization_id ?? stored.organizations?.[0]?.organization_id ?? null);
        }
      } catch {
        if (active) setSessionError("Your saved session could not be restored. Please sign in again.");
      } finally { if (active) setHydrated(true); }
    })();
    return () => { active = false; };
  }, [apiBaseUrl]);

  const setColorScheme = useCallback((preference: CustomerThemePreference) => {
    setThemePreference(preference);
    void getMobileStorageAdapter().setItemAsync(THEME_KEY, preference).catch(() => setSessionError("Your appearance changed, but could not be saved. Try again."));
  }, []);

  useEffect(() => {
    let active = true;
    setPendingMutations([]);
    setSyncStatusMessage(null);
    if (scope) void loadOfflineQueue(scope).then((items) => { if (active) setPendingMutations(items); })
      .catch(() => { if (active) setSyncStatusMessage("Your offline outbox could not be restored. No actions were sent. Try again before clearing it."); });
    return () => { active = false; };
  }, [scope]);

  useEffect(() => {
    if (!session?.refresh_token) { configureMobileAuthRefresh(null); return; }
    configureMobileAuthRefresh(async () => {
      try {
        const refreshed = await refreshMobileSession(apiBaseUrl, session.refresh_token);
        const merged = { ...session, ...refreshed, default_organization_id: activeOrgId ?? refreshed.default_organization_id };
        if (currentContext.current !== contextKey) return null;
        setSessionState(merged);
        await saveStoredMobileSession("customer", merged, apiBaseUrl);
        return merged.access_token;
      } catch {
        if (currentContext.current === contextKey) {
          currentContext.current = "signed-out";
          setSessionState(null); setActiveOrgIdState(null); setPendingMutations([]);
          await clearStoredMobileSession("customer", apiBaseUrl);
        }
        return null;
      }
    });
    return () => configureMobileAuthRefresh(null);
  }, [apiBaseUrl, session, activeOrgId, contextKey]);

  // Refresh effective permissions from the server instead of deriving grants
  // from a role name. Missing/empty permissions remain denied.
  useEffect(() => {
    if (!session?.access_token) return;
    let active = true;
    void mobileApiRequest<{ user: MobileAuthSession["user"]; organizations: NonNullable<MobileAuthSession["organizations"]> }>(apiBaseUrl, "/api/v1/auth/me", {
      accessToken: session.access_token, organizationId: activeOrgId,
    }).then((me) => {
      if (!active || !Array.isArray(me.organizations)) return;
      setSessionState((previous) => previous ? { ...previous, user: me.user, organizations: me.organizations } : previous);
    }).catch(() => { if (active) setSessionError("We couldn't refresh workspace access. Some actions may be unavailable. Reopen the app or sign in again to retry."); });
    return () => { active = false; };
  }, [apiBaseUrl, session?.access_token, activeOrgId]);

  const can = useCallback((permission: string) => {
    const organization = session?.organizations?.find((item) => item.organization_id === activeOrgId);
    return organization?.effective_permissions?.includes(permission) ?? false;
  }, [session?.organizations, activeOrgId]);

  const setSession = useCallback(async (next: MobileAuthSession) => {
    currentContext.current = "changing-session";
    setPendingMutations([]); setSessionError(null);
    setSessionState(next);
    setActiveOrgIdState(next.default_organization_id ?? next.organizations?.[0]?.organization_id ?? null);
    await saveStoredMobileSession("customer", next, apiBaseUrl);
  }, [apiBaseUrl]);

  const setActiveOrgId = useCallback((orgId: string) => {
    if (!session?.organizations?.some((org) => org.organization_id === orgId)) return;
    currentContext.current = "changing-workspace";
    setPendingMutations([]); setSyncStatusMessage(null);
    setActiveOrgIdState(orgId);
    const next = { ...session, default_organization_id: orgId };
    setSessionState(next);
    void saveStoredMobileSession("customer", next, apiBaseUrl).catch(() => setSessionError("Your workspace changed, but could not be saved for next time."));
  }, [session, apiBaseUrl]);

  const signOut = useCallback(async () => {
    const token = session?.access_token;
    currentContext.current = "signed-out";
    configureMobileAuthRefresh(null);
    setSessionState(null); setActiveOrgIdState(null); setPendingMutations([]); setSyncStatusMessage(null);
    // Outbox records remain encrypted under their original identity; another
    // account or environment can never discover or replay them.
    await clearStoredMobileSession("customer", apiBaseUrl);
    if (token) await mobileApiRequest(apiBaseUrl, "/api/v1/auth/logout", { method: "POST", accessToken: token }).catch(() => undefined);
  }, [apiBaseUrl, session?.access_token]);

  const syncOfflineQueue = useCallback(async () => {
    if (!scope || !session?.access_token || syncing.current) return;
    syncing.current = true;
    const key = mobileMutationScopeKey(scope);
    try {
      const result = await flushOfflineQueue(scope, session.access_token, () => currentContext.current === key);
      if (currentContext.current !== key) return;
      setPendingMutations(result.remaining);
      setIsOffline(result.remaining.some((item) => item.state === "pending"));
      setSyncStatusMessage(result.failed > 0 ? "Some actions still need attention in your outbox." : result.synced > 0 ? `Synced ${result.synced} offline action(s).` : null);
    } catch { if (currentContext.current === key) setSyncStatusMessage("Your outbox could not be synchronized. Your saved actions were retained."); }
    finally { syncing.current = false; }
  }, [scope, session?.access_token]);

  useEffect(() => {
    if (!scope) return;
    const listener = AppState.addEventListener("change", (state) => { if (state === "active") void syncOfflineQueue(); });
    const timer = setInterval(() => { if (AppState.currentState === "active") void syncOfflineQueue(); }, 30000);
    return () => { listener.remove(); clearInterval(timer); };
  }, [scope, syncOfflineQueue]);

  const retryOfflineMutations = useCallback(async () => {
    if (!scope) return;
    await retryFailedOfflineMutations(scope);
    await syncOfflineQueue();
  }, [scope, syncOfflineQueue]);
  const clearOfflineMutations = useCallback(async () => {
    if (!scope) return;
    await clearOfflineQueue(scope); setPendingMutations([]); setSyncStatusMessage(null);
  }, [scope]);

  const requestWithOfflineSupport = useCallback(async <T,>(path: string, options: {
    method: "POST" | "PUT" | "PATCH" | "DELETE"; body?: unknown; label: string;
  }): Promise<{ queued: boolean; data?: T }> => {
    if (!session?.access_token || !scope) throw new MobileApiError("Choose a workspace and sign in to continue.", 401, "UNAUTHORIZED");
    const idempotencyKey = createMobileIdempotencyKey();
    const key = mobileMutationScopeKey(scope);
    try {
      const data = await mobileApiRequest<T>(apiBaseUrl, path, { ...options,
        accessToken: session.access_token, organizationId: activeOrgId, idempotencyKey, includeIdempotencyKey: true,
      });
      if (currentContext.current === key) setIsOffline(false);
      return { queued: false, data };
    } catch (error) {
      if (!(error instanceof MobileApiError) || ![0, 408].includes(error.status)) throw error;
      const nextQueue = await enqueueOfflineMutation({ ...options, path, scope, idempotencyKey });
      if (currentContext.current === key) {
        setIsOffline(true); setPendingMutations(nextQueue);
        setSyncStatusMessage(`Saved offline: ${options.label}. Sync retries while this app is active.`);
      }
      return { queued: true };
    }
  }, [apiBaseUrl, session?.access_token, scope, activeOrgId]);

  return <CustomerMobileContext.Provider value={{ apiBaseUrl, platform, session, activeOrgId, contextKey, hydrated,
    colorScheme, themePreference, theme, pendingMutations, isOffline, syncStatusMessage, sessionError, can,
    setColorScheme, setSession, setActiveOrgId, signOut, requestWithOfflineSupport, syncOfflineQueue,
    retryOfflineMutations, clearOfflineMutations }}>{children}</CustomerMobileContext.Provider>;
}

export function useCustomerMobile(): CustomerMobileContextValue {
  const context = useContext(CustomerMobileContext);
  if (!context) throw new Error("useCustomerMobile must be used within CustomerMobileProvider.");
  return context;
}
