import type {
  UserOrganizationSummary,
  UserProfile,
} from "../../packages/ts-types/src";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { logoutCookieSession } from "../../packages/ui/src/api-client";

interface SessionState {
  accessToken: string | null;
  refreshToken: string | null;
  user: UserProfile | null;
  organizations: UserOrganizationSummary[];
  activeOrgId: string | null;
  hydrated: boolean;
  setSession: (payload: {
    accessToken: string;
    refreshToken: string;
    user: UserProfile;
    organizations: UserOrganizationSummary[];
    activeOrgId?: string | null;
  }) => void;
  setActiveOrgId: (orgId: string | null) => void;
  setOrganizations?: (
    organizations: UserOrganizationSummary[],
    activeOrgId?: string | null,
  ) => void;
  setUser?: (user: UserProfile) => void;
  clearSession: () => void;
  hydrateFromStorage: () => Promise<void>;
}

export function browserSessionContract({
  storageKey,
  store,
  platformAdmin,
}: {
  storageKey: string;
  store: { getState: () => SessionState };
  platformAdmin: boolean;
}): void {
  const user: UserProfile = {
    id: "verified-user",
    email: "verified@example.test",
    full_name: "Verified User",
    is_active: true,
    is_verified: true,
    is_platform_admin: platformAdmin,
  };
  const organizations: UserOrganizationSummary[] = [
    {
      organization_id: "org-a",
      organization_name: "Organization A",
      org_type: "STANDARD",
      role: "OWNER",
      status: "ACTIVE",
    },
    {
      organization_id: "org-b",
      organization_name: "Organization B",
      org_type: "STANDARD",
      role: "ADMIN",
      status: "ACTIVE",
    },
  ];
  const profile = { user, organizations };
  const payload = {
    accessToken: "access-secret-never-persist",
    refreshToken: "refresh-secret-never-persist",
    ...profile,
  };
  const response = (data: unknown = profile, status = 200): Response =>
    new Response(
      JSON.stringify(
        status < 400
          ? { success: true, data }
          : {
              success: false,
              error: { code: "UNAUTHORIZED", message: "Sign in required" },
            },
      ),
      { status, headers: { "Content-Type": "application/json" } },
    );

  describe("HttpOnly cookie web session contract", () => {
    beforeEach(() => {
      vi.restoreAllMocks();
      vi.unstubAllGlobals();
      window.localStorage.clear();
      store.getState().clearSession();
    });

    afterEach(() => {
      store.getState().clearSession();
      vi.restoreAllMocks();
      vi.unstubAllGlobals();
      window.localStorage.clear();
    });

    it("keeps credentials out of client state and every persisted session update", () => {
      store.getState().setSession(payload);
      store.getState().setActiveOrgId("org-b");
      store.getState().setOrganizations?.(organizations, "org-b");
      store.getState().setUser?.({ ...user, full_name: "Updated User" });
      expect(store.getState().accessToken).toBeNull();
      expect(store.getState().refreshToken).toBeNull();
      expect(store.getState().user?.id).toBe(user.id);
      const saved = window.localStorage.getItem(storageKey);
      expect(JSON.parse(saved ?? "null")).toEqual({ activeOrgId: "org-b" });
      expect(saved).not.toContain("accessToken");
      expect(saved).not.toContain("refreshToken");
      expect(saved).not.toContain("secret-never-persist");
    });

    it("purges legacy token snapshots before waiting for cookie identity verification", async () => {
      window.localStorage.setItem(
        storageKey,
        JSON.stringify({
          ...payload,
          activeOrgId: "org-b",
          user: { ...user, id: "untrusted-local-user" },
        }),
      );
      let finish: (value: Response) => void = () => {
        throw new Error("Request not started");
      };
      vi.stubGlobal(
        "fetch",
        vi.fn(
          () =>
            new Promise<Response>((resolve) => {
              finish = resolve;
            }),
        ),
      );
      const restoring = store.getState().hydrateFromStorage();
      expect(window.localStorage.getItem(storageKey)).toBe(
        JSON.stringify({ activeOrgId: "org-b" }),
      );
      expect(store.getState().user).toBeNull();
      await Promise.resolve();
      finish(response());
      await restoring;
      expect(store.getState().user?.id).toBe("verified-user");
      expect(store.getState().activeOrgId).toBe("org-b");
      expect(store.getState().hydrated).toBe(true);
    });

    it("restores a signed-in page from cookies without any saved client identity", async () => {
      const fetchMock = vi.fn().mockImplementation(async () => response());
      vi.stubGlobal("fetch", fetchMock);
      await store.getState().hydrateFromStorage();
      expect(store.getState().user?.id).toBe(user.id);
      expect(store.getState().accessToken).toBeNull();
      expect(fetchMock).toHaveBeenCalledTimes(1);
      const [url, request] = fetchMock.mock.calls[0] as [string, RequestInit];
      expect(url).toContain("/api/v1/auth/me");
      expect(request.credentials).toBe("include");
      expect(new Headers(request.headers).has("Authorization")).toBe(false);
    });

    it("refreshes an expired access cookie without reading or sending refresh credentials", async () => {
      const fetchMock = vi
        .fn()
        .mockResolvedValueOnce(response(null, 401))
        .mockResolvedValueOnce(
          response({
            access_token: "rotated-access-secret",
            refresh_token: "rotated-refresh-secret",
          }),
        )
        .mockResolvedValueOnce(response());
      vi.stubGlobal("fetch", fetchMock);
      await store.getState().hydrateFromStorage();
      expect(store.getState().user?.id).toBe(user.id);
      expect(fetchMock).toHaveBeenCalledTimes(3);
      const [url, request] = fetchMock.mock.calls[1] as [string, RequestInit];
      expect(url).toContain("/api/v1/auth/refresh");
      expect(request.method).toBe("POST");
      expect(request.body).toBeUndefined();
      expect(request.credentials).toBe("include");
      expect(new Headers(request.headers).has("Authorization")).toBe(false);
      expect(window.localStorage.getItem(storageKey)).not.toContain("secret");
      expect(store.getState().refreshToken).toBeNull();
    });

    it("finishes anonymous restoration when both cookies are unavailable", async () => {
      vi.stubGlobal("fetch", vi.fn().mockImplementation(async () => response(null, 401)));
      await store.getState().hydrateFromStorage();
      expect(store.getState().user).toBeNull();
      expect(store.getState().hydrated).toBe(true);
      expect(window.localStorage.getItem(storageKey)).toBeNull();
    });

    it("rejects cached identity when verification fails over the network", async () => {
      window.localStorage.setItem(storageKey, JSON.stringify(payload));
      const fetchMock = vi
        .fn()
        .mockRejectedValue(new TypeError("Network unavailable"));
      vi.stubGlobal("fetch", fetchMock);
      await store.getState().hydrateFromStorage();
      expect(store.getState().user).toBeNull();
      expect(store.getState().hydrated).toBe(true);
      expect(window.localStorage.getItem(storageKey)).toBeNull();
      expect(fetchMock).toHaveBeenCalledTimes(1);
    });

    it("deduplicates concurrent restoration and cannot resurrect identity after logout", async () => {
      let finish: (value: Response) => void = () => {
        throw new Error("Request not started");
      };
      const fetchMock = vi.fn(
        () =>
          new Promise<Response>((resolve) => {
            finish = resolve;
          }),
      );
      vi.stubGlobal("fetch", fetchMock);
      const first = store.getState().hydrateFromStorage();
      const second = store.getState().hydrateFromStorage();
      expect(first).toBe(second);
      store.getState().clearSession();
      await Promise.resolve();
      finish(response());
      await Promise.all([first, second]);
      expect(fetchMock).toHaveBeenCalledTimes(1);
      expect(store.getState().user).toBeNull();
      expect(window.localStorage.getItem(storageKey)).toBeNull();
    });

    it("retains identity when server logout fails and allows a later logout retry", async () => {
      store.getState().setSession(payload);
      const fetchMock = vi
        .fn()
        .mockResolvedValueOnce(response(null, 503))
        .mockResolvedValueOnce(response({ message: "Logged out" }));
      vi.stubGlobal("fetch", fetchMock);
      await expect(logoutCookieSession()).rejects.toMatchObject({
        status: 503,
      });
      expect(store.getState().user?.id).toBe(user.id);
      await logoutCookieSession();
      store.getState().clearSession();
      expect(fetchMock).toHaveBeenCalledTimes(2);
      expect(store.getState().user).toBeNull();
    });

    it("uses the existing cookie logout transport and removes client preferences", async () => {
      store.getState().setSession(payload);
      const fetchMock = vi
        .fn()
        .mockResolvedValue(response({ message: "Logged out" }));
      vi.stubGlobal("fetch", fetchMock);
      await logoutCookieSession();
      store.getState().clearSession();
      const [, request] = fetchMock.mock.calls[0] as [string, RequestInit];
      expect(request.credentials).toBe("include");
      expect(new Headers(request.headers).has("Authorization")).toBe(false);
      expect(store.getState().user).toBeNull();
      expect(window.localStorage.getItem(storageKey)).toBeNull();
    });

    it("orders server logout after a delayed refresh response so renewed cookies cannot survive logout", async () => {
      let releaseRefresh: (value: Response) => void = () => {
        throw new Error("Refresh not started");
      };
      let refreshStarted: () => void = () => {};
      const refreshing = new Promise<void>((resolve) => {
        refreshStarted = resolve;
      });
      const refreshResponse = new Promise<Response>((resolve) => {
        releaseRefresh = resolve;
      });
      let serverCookieActive = false;
      const requests: string[] = [];
      vi.stubGlobal(
        "fetch",
        vi.fn(async (url: string) => {
          const requestPath = new URL(url).pathname;
          requests.push(requestPath);
          if (requestPath.endsWith("/refresh")) {
            refreshStarted();
            const result = await refreshResponse;
            serverCookieActive = true;
            return result;
          }
          if (requestPath.endsWith("/logout")) {
            serverCookieActive = false;
            return response({ message: "Logged out" });
          }
          return serverCookieActive ? response() : response(null, 401);
        }),
      );
      const restoring = store.getState().hydrateFromStorage();
      await refreshing;
      const loggingOut = logoutCookieSession();
      await Promise.resolve();
      expect(requests).not.toContain("/api/v1/auth/logout");
      releaseRefresh(
        response({
          access_token: "rotated-access-secret",
          refresh_token: "rotated-refresh-secret",
        }),
      );
      await restoring;
      await loggingOut;
      store.getState().clearSession();
      expect(requests).toEqual([
        "/api/v1/auth/me",
        "/api/v1/auth/refresh",
        "/api/v1/auth/me",
        "/api/v1/auth/logout",
      ]);
      expect(serverCookieActive).toBe(false);
      expect(store.getState().user).toBeNull();
    });

    it("discards corrupt preferences and validates organization membership after reload", async () => {
      window.localStorage.setItem(storageKey, "not valid JSON");
      vi.stubGlobal("fetch", vi.fn().mockImplementation(async () => response()));
      await store.getState().hydrateFromStorage();
      expect(store.getState().activeOrgId).toBe("org-a");
      store.getState().clearSession();
      window.localStorage.setItem(
        storageKey,
        JSON.stringify({ activeOrgId: "outside-membership" }),
      );
      await store.getState().hydrateFromStorage();
      expect(store.getState().activeOrgId).toBe("org-a");
    });

    it("removes old credentials when browser preference writes exceed quota", async () => {
      window.localStorage.setItem(
        storageKey,
        JSON.stringify({ ...payload, activeOrgId: "org-b" }),
      );
      vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
        throw new DOMException("Storage full", "QuotaExceededError");
      });
      vi.stubGlobal("fetch", vi.fn().mockImplementation(async () => response()));
      await store.getState().hydrateFromStorage();
      expect(store.getState().user?.id).toBe(user.id);
      expect(window.localStorage.getItem(storageKey)).toBeNull();
    });

    it("allows cookie authentication when browser storage is unavailable", async () => {
      vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
        throw new Error("Storage unavailable");
      });
      vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
        throw new Error("Storage unavailable");
      });
      vi.spyOn(Storage.prototype, "removeItem").mockImplementation(() => {
        throw new Error("Storage unavailable");
      });
      vi.stubGlobal("fetch", vi.fn().mockImplementation(async () => response()));
      await store.getState().hydrateFromStorage();
      expect(store.getState().user?.id).toBe(user.id);
      expect(store.getState().hydrated).toBe(true);
    });

    if (platformAdmin) {
      it("does not treat a customer cookie as an administrator session", async () => {
        vi.stubGlobal(
          "fetch",
          vi.fn().mockResolvedValue(
            response({
              user: { ...user, is_platform_admin: false },
              organizations,
            }),
          ),
        );
        await store.getState().hydrateFromStorage();
        expect(store.getState().user).toBeNull();
        expect(store.getState().hydrated).toBe(true);
      });
    }
  });
}
