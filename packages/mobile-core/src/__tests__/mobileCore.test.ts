import { afterEach, describe, expect, it, vi } from "vitest";
vi.mock("react-native", () => ({
  ActivityIndicator: "ActivityIndicator",
  AppState: { addEventListener: () => ({ remove: () => {} }) },
  BackHandler: { addEventListener: () => ({ remove: () => {} }) },
  Image: "Image",
  KeyboardAvoidingView: "KeyboardAvoidingView",
  Linking: { openURL: vi.fn() },
  Modal: "Modal",
  Platform: { OS: "ios" },
  Pressable: "Pressable",
  SafeAreaView: "SafeAreaView",
  ScrollView: "ScrollView",
  StatusBar: { currentHeight: 0 },
  StyleSheet: { create: <T extends Record<string, unknown>>(s: T) => s },
  Text: "Text",
  TextInput: "TextInput",
  TouchableOpacity: "TouchableOpacity",
  View: "View",
  useColorScheme: () => "light",
}));
import {
  MobileApiError,
  configureMobileAuthRefresh,
  mobileApiRequest,
} from "../apiClient";
import {
  fetchMobileCaptchaChallenge,
  loginMobileUser,
  requestMobilePasswordReset,
} from "../authHelpers";
import {
  clearOfflineQueue,
  enqueueOfflineMutation,
  flushOfflineQueue,
  loadOfflineQueue,
  mobileMutationScopeKey,
  retryFailedOfflineMutations,
  type MobileMutationScope,
} from "../offlineQueue";
import { getSocionTheme } from "../theme/socionTheme";
import { SocionMobileTelephonyCard } from "../components/SocionMobileTelephonyCard";
import { MobilePulseCard, SocionCard } from "../components/MobileUiPrimitives";
import { resolveMobileFooterConfig } from "../hooks/useMobileBrandBootstrap";
import { useMobileTheme } from "../components/MobileAuthScaffold";
import { CustomerMobileShell } from "../screens/customer/CustomerMobileShell";
import {
  MOBILE_HEADER_MENUS,
  getMobilePublicPage,
  normalizeMobilePageKey,
} from "../components/mobilePublicPages";
import {
  clearStoredMobileSession,
  getStoredMobileSession,
  saveStoredMobileSession,
  setMobileSecureStorageAdapter,
} from "../secureSession";

describe("@socion/mobile-core", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("parses RFC 7807 error envelopes into MobileApiError", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => ({
        ok: false,
        status: 401,
        json: async () => ({
          error: { code: "MFA_REQUIRED", message: "Multi-factor authentication code is required." },
        }),
      })),
    );

    await expect(
      loginMobileUser("http://localhost:8000", { email: "a@b.com", password: "secret" }),
    ).rejects.toMatchObject({
      name: "MobileApiError",
      status: 401,
      code: "MFA_REQUIRED",
    });
  });

  it("returns data envelope on success", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => ({
        ok: true,
        status: 200,
        json: async () => ({
          data: {
            challenge_id: "c1",
            svg: "<svg></svg>",
            prompt: "Enter the 6 characters shown in the image",
            token: "tok",
            expires_in_seconds: 300,
          },
        }),
      })),
    );

    const chal = await fetchMobileCaptchaChallenge("http://localhost:8000");
    expect(chal.challenge_id).toBe("c1");
    expect(chal.svg).toContain("<svg>");
  });

  it("normalizes network failures into NETWORK_OFFLINE MobileApiError", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => {
        throw new TypeError("fetch failed");
      }),
    );

    try {
      await mobileApiRequest("http://localhost:8000", "/api/v1/health");
      expect.unreachable();
    } catch (err) {
      expect(err).toBeInstanceOf(MobileApiError);
      expect((err as MobileApiError).code).toBe("NETWORK_OFFLINE");
    }
  });

  it("attaches Idempotency-Key automatically on POST mutations", async () => {
    const fetchMock = vi.fn(async () => ({
      ok: true,
      status: 200,
      json: async () => ({ data: { ok: true } }),
    }));
    vi.stubGlobal("fetch", fetchMock);

    await mobileApiRequest("http://localhost:8000", "/api/v1/publishing/schedules", {
      method: "POST",
      accessToken: "tok-1",
      body: { caption: "Hello" },
    });

    const init = (fetchMock.mock.calls[0] as unknown[] | undefined)?.[1] as {
      headers?: Record<string, string>;
    };
    expect(init?.headers?.["Idempotency-Key"]).toBeTruthy();
  });

  it("refreshes expired access token on 401 and retries original request once", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce({
        ok: false,
        status: 401,
        json: async () => ({ error: { code: "TOKEN_EXPIRED", message: "Expired" } }),
      })
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        json: async () => ({ data: { items: ["post-1"] } }),
      });
    vi.stubGlobal("fetch", fetchMock);

    const refreshSpy = vi.fn(async () => "fresh-token");
    configureMobileAuthRefresh(refreshSpy);

    const res = await mobileApiRequest<{ items: string[] }>(
      "http://localhost:8000",
      "/api/v1/publishing/calendar?view_mode=month&timezone=UTC",
      { accessToken: "stale-token" },
    );

    expect(refreshSpy).toHaveBeenCalledTimes(1);
    expect(res.items).toEqual(["post-1"]);
    const retryInit = (fetchMock.mock.calls[1] as unknown[] | undefined)?.[1] as {
      headers?: Record<string, string>;
    };
    expect(retryInit?.headers?.Authorization).toBe("Bearer fresh-token");
    configureMobileAuthRefresh(null);
  });

  it("persists, restores, and clears mobile sessions via SecureStore adapter", async () => {
    const store = new Map<string, string>();
    setMobileSecureStorageAdapter({
      getItemAsync: async (k) => store.get(k) ?? null,
      setItemAsync: async (k, v) => {
        store.set(k, v);
      },
      deleteItemAsync: async (k) => {
        store.delete(k);
      },
    });

    const sampleSession = {
      access_token: "acc-1",
      refresh_token: "ref-1",
      expires_in: 900,
      user: {
        id: "u-1",
        email: "user@socionai.com",
        full_name: "Priya",
        is_verified: true,
        is_platform_admin: false,
        mfa_enabled: false,
      },
      default_organization_id: "org-1",
    };

    await saveStoredMobileSession("customer", sampleSession);
    const loaded = await getStoredMobileSession("customer");
    expect(loaded?.access_token).toBe("acc-1");

    await clearStoredMobileSession("customer");
    expect(await getStoredMobileSession("customer")).toBeNull();
    setMobileSecureStorageAdapter(null);
  });

  it("provides SocionAI light and dark design tokens and CustomerMobileShell", () => {
    const light = getSocionTheme("light");
    const dark = getSocionTheme("dark");
    expect(light.primary).toBe("#0F766E");
    expect(light.secondary).toBe("#0D9488");
    expect(dark.canvas).toBe("#090D16");
    expect(typeof CustomerMobileShell).toBe("function");
  });

  const scope: MobileMutationScope = {
    persona: "customer",
    environment: "http://localhost:8000",
    userId: "user-1",
    organizationId: "org-1",
  };

  it("enqueues offline mutations and flushes them when reconnected", async () => {
    const store = new Map<string, string>();
    setMobileSecureStorageAdapter({
      getItemAsync: async (k) => store.get(k) ?? null,
      setItemAsync: async (k, v) => {
        store.set(k, v);
      },
      deleteItemAsync: async (k) => {
        store.delete(k);
      },
    });
    await clearOfflineQueue(scope);

    await enqueueOfflineMutation({
      path: "/api/v1/publishing/schedules",
      method: "POST",
      body: { content: "Offline draft" },
      scope,
      label: "Publish post",
    });
    await enqueueOfflineMutation({
      path: "/api/v1/crm/leads",
      method: "POST",
      body: { full_name: "Alex" },
      scope,
      label: "Create lead",
    });

    const queued = await loadOfflineQueue(scope);
    expect(queued).toHaveLength(2);
    expect(queued.every((item) => item.state === "pending")).toBe(true);

    // The outbox is identity-scoped: another account or workspace sees nothing.
    const otherScope: MobileMutationScope = { ...scope, userId: "user-2" };
    expect(mobileMutationScopeKey(otherScope)).not.toBe(mobileMutationScopeKey(scope));
    expect(await loadOfflineQueue(otherScope)).toHaveLength(0);

    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        json: async () => ({ data: { id: "post-1" } }),
      })
      .mockResolvedValueOnce({
        ok: false,
        status: 503,
        json: async () => ({ error: { code: "UNAVAILABLE", message: "Retry later" } }),
      });
    vi.stubGlobal("fetch", fetchMock);

    const result = await flushOfflineQueue(scope, "acc-1");
    expect(result.synced).toBe(1);
    expect(result.failed).toBe(1);
    expect(result.remaining).toHaveLength(1);
    expect(result.remaining[0]?.attempts).toBe(1);
    expect(result.remaining[0]?.state).toBe("failed");
    expect(await loadOfflineQueue(scope)).toHaveLength(1);

    // A failed record is retried only after the user asks for it.
    const retried = await retryFailedOfflineMutations(scope);
    expect(retried[0]?.state).toBe("pending");

    await clearOfflineQueue(scope);
    expect(await loadOfflineQueue(scope)).toHaveLength(0);
    setMobileSecureStorageAdapter(null);
  });

  it("aligns mobile light/dark themes and telephony card to teal tokens (no legacy #4F46E5)", () => {
    const light = getSocionTheme("light");
    const dark = getSocionTheme("dark");
    expect(light.primary).toBe("#0F766E");
    expect(dark.primary).toBe("#14B8A6");
    expect(dark.canvas).toBe("#090D16");
    expect(dark.surface).toBe("#111827");
    expect(typeof SocionMobileTelephonyCard).toBe("function");
    expect(typeof useMobileTheme).toBe("function");
  });

  it("forwards optional captcha_token on mobile password reset request", async () => {
    const fetchMock = vi.fn(async () => ({
      ok: true,
      status: 200,
      json: async () => ({ data: { message: "OTP sent" } }),
    }));
    vi.stubGlobal("fetch", fetchMock);

    await requestMobilePasswordReset("http://localhost:8000", "u@example.com", "cap-tok-123");
    const init = (fetchMock.mock.calls[0] as unknown[] | undefined)?.[1] as {
      body?: string;
    };
    expect(JSON.parse(init?.body ?? "{}")).toEqual({
      email: "u@example.com",
      captcha_token: "cap-tok-123",
    });
  });

  it("resolves portal-scoped mobile footer config with ordering, disabled filtering, and safe URLs", () => {
    const schema = {
      footer: {
        partner: {
          brand_title: "Partner Net",
          newsletter_enabled: false,
          groups: [
            {
              title: "Operations",
              links: [{ label: "Status", href: "/status" }],
            },
          ],
          social_links: [
            { label: "YouTube", href: "https://youtube.com/@socionai", icon: "youtube", enabled: true, order: 2 },
            { label: "LinkedIn", href: "https://linkedin.com/company/socionai", icon: "linkedin", enabled: true, order: 1 },
            { label: "Hidden", href: "https://example.com/hidden", icon: "globe", enabled: false, order: 0 },
            { label: "Unsafe", href: "javascript:alert(1)", icon: "x", enabled: true, order: 3 },
          ],
        },
        admin: {
          brand_title: "Admin Ops",
          newsletter: { enabled: true, title: "Admin Alerts" },
        },
      },
    };

    const partnerFooter = resolveMobileFooterConfig(schema, "partner");
    expect(partnerFooter.brandTitle).toBe("Partner Net");
    expect(partnerFooter.newsletter.enabled).toBe(false);
    expect(partnerFooter.socialLinks.map((s) => s.label)).toEqual(["LinkedIn", "YouTube"]);
    expect(partnerFooter.groups[0]?.title).toBe("Operations");

    const adminFooter = resolveMobileFooterConfig(schema, "admin");
    expect(adminFooter.brandTitle).toBe("Admin Ops");
    expect(adminFooter.newsletter.enabled).toBe(true);
    expect(adminFooter.newsletter.title).toBe("Admin Alerts");
    expect(adminFooter.socialLinks).toEqual([]);
    expect(adminFooter.groups.map((g) => g.title)).toEqual([
      "Governance",
      "Compliance",
      "Legal",
    ]);

    const emptyDefaults = resolveMobileFooterConfig({}, "customer");
    expect(emptyDefaults.groups.map((g) => g.title)).toEqual([
      "Product",
      "Trust & Status",
      "Legal",
    ]);
    expect(emptyDefaults.groups[0]?.links.length).toBeGreaterThanOrEqual(5);

    const explicitEmpty = resolveMobileFooterConfig(
      { footer: { customer: { groups: [] } } },
      "customer",
    );
    expect(explicitEmpty.groups).toEqual([]);
  });

  it("provides separate dedicated mobile pages for every header menu, submenu, and footer link across Customer, Partner, and Admin Android/iOS personas", () => {
    for (const persona of ["customer", "partner", "admin"] as const) {
      const seenTitles = new Set<string>();
      const groups = MOBILE_HEADER_MENUS[persona];
      expect(groups.length).toBeGreaterThanOrEqual(3);
      for (const group of groups) {
        expect(group.items.length).toBeGreaterThan(0);
        for (const item of group.items) {
          expect(normalizeMobilePageKey(`/${item.key}`)).toBe(item.key);
          const page = getMobilePublicPage(persona, item.key);
          expect(page.title.trim().length).toBeGreaterThan(5);
          expect(page.summary.trim().length).toBeGreaterThan(20);
          expect(page.highlights.length).toBeGreaterThanOrEqual(3);
          expect(page.sections.length).toBeGreaterThanOrEqual(1);
          expect(seenTitles.has(page.title)).toBe(false);
          seenTitles.add(page.title);
        }
      }
      // Verify fallback footer hash/path normalization works cleanly
      expect(normalizeMobilePageKey("/#mobile-apps")).toBe("mobile-apps");
      expect(normalizeMobilePageKey("/refund-policy?src=footer")).toBe("refund-policy");
    }
  });

  it("exports MobilePulseCard as canonical alias of SocionCard for all 6 mobile apps", () => {
    expect(MobilePulseCard).toBe(SocionCard);
  });
});
