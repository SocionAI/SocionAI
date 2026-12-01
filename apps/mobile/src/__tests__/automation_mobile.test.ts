import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import * as SecureStore from "expo-secure-store";
import type {
  AutomationCapabilitiesDTO,
  AutomationGraphDTO,
} from "@damco/ts-types";
import {
  apiGet,
  apiPost,
  apiPut,
  clearMobileSession,
  getMobileSession,
  getMobileOrganizationId,
  paginatedRequest,
  setMobileOrganizationId,
  setMobileSession,
} from "../services/apiClient";
import { useMobileSessionStore } from "../store/session";
import {
  actionPayload,
  defaultGraph,
  draftIssues,
  removeNode,
  safeAutomationError,
  terminalStatuses,
} from "../components/automation/automationModel";
import { useNativeThemeStore } from "../theme/nativeTheme";
import { __reset as resetStorage } from "./mocks/expo-secure-store";

const organizationId = "11111111-1111-4111-8111-111111111111";
const secondOrganizationId = "22222222-2222-4222-8222-222222222222";
const businessId = "33333333-3333-4333-8333-333333333333";
const profile = {
  user: {
    id: "owner-1",
    email: "owner@example.com",
    full_name: "Owner",
    is_active: true,
    is_verified: true,
    is_platform_admin: false,
  },
  organizations: [organizationId, secondOrganizationId].map((id, index) => ({
    organization_id: id,
    organization_name: `Workspace ${index + 1}`,
    role: "OWNER",
    status: "ACTIVE",
    org_type: "STANDARD",
  })),
};
const capabilities: AutomationCapabilitiesDTO = {
  triggers: [
    { key: "manual", label: "Manual start", available: true },
    { key: "schedule", label: "Scheduled start", available: true },
  ],
  actions: [{ key: "notification", label: "Notify team", available: true }],
  permissions: { view: true, manage: true, execute: true },
  limits: { max_nodes: 40, max_attempts: 3 },
};
function response(data: unknown, status = 200) {
  return Response.json(
    {
      success: status < 400,
      data,
      ...(status >= 400
        ? {
            error: { code: "UNAUTHORIZED", message: "Private backend details" },
          }
        : {}),
    },
    { status },
  );
}
function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((accept) => {
    resolve = accept;
  });
  return { promise, resolve };
}

beforeEach(async () => {
  await clearMobileSession();
  resetStorage();
  useMobileSessionStore.setState({
    accessToken: null,
    refreshToken: null,
    user: null,
    organizations: [],
    activeOrgId: null,
    hydrated: false,
  });
});
afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("Native automation request and tenant contract", () => {
  it("sends the selected workspace immediately and preserves explicit request scopes", async () => {
    await setMobileSession({
      accessToken: "private-access",
      refreshToken: "private-refresh",
    });
    const fetch = vi.fn<typeof globalThis.fetch>(async () =>
      response({ ok: true }),
    );
    vi.stubGlobal("fetch", fetch);
    const persistence = setMobileOrganizationId(organizationId);
    await apiGet("/api/v1/automations/dashboard");
    await persistence;
    await apiGet("/api/v1/auth/me", { organizationId: null });
    await apiGet("/api/v1/automations/dashboard", {
      organizationId: secondOrganizationId,
    });
    const headers = fetch.mock.calls.map(
      (call) => (call[1] as RequestInit).headers as Record<string, string>,
    );
    expect(headers[0]?.["X-Organization-ID"]).toBe(organizationId);
    expect(headers[1]?.["X-Organization-ID"]).toBeUndefined();
    expect(headers[2]?.["X-Organization-ID"]).toBe(secondOrganizationId);
  });
  it("creates real UUID idempotency keys, preserves supplied retry keys and passes cancellation", async () => {
    const fetch = vi.fn<typeof globalThis.fetch>(async () =>
      response({ ok: true }),
    );
    vi.stubGlobal("fetch", fetch);
    const controller = new AbortController();
    await apiPost(
      "/api/v1/automations/validate",
      {},
      { signal: controller.signal },
    );
    await apiPut(
      "/api/v1/automations/workflows/workflow",
      {},
      { idempotencyKey: "44444444-4444-4444-8444-444444444444" },
    );
    const first = fetch.mock.calls[0]?.[1] as RequestInit;
    const second = fetch.mock.calls[1]?.[1] as RequestInit;
    expect(
      (first.headers as Record<string, string>)["Idempotency-Key"],
    ).toMatch(
      /^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/i,
    );
    expect(first.signal).toBe(controller.signal);
    expect((second.headers as Record<string, string>)["Idempotency-Key"]).toBe(
      "44444444-4444-4444-8444-444444444444",
    );
  });
  it("preserves real pagination metadata and encodes list search values", async () => {
    const pagination = {
      page: 2,
      page_size: 10,
      total_items: 25,
      total_pages: 3,
      has_next: true,
      has_previous: true,
    };
    const fetch = vi.fn<typeof globalThis.fetch>(async () =>
      Response.json({
        success: true,
        data: [{ id: "actual-record" }],
        meta: { pagination },
      }),
    );
    vi.stubGlobal("fetch", fetch);
    expect(
      await paginatedRequest("/api/v1/automations/workflows", {
        query: { page: 2, search: "Review & approval" },
      }),
    ).toEqual({ items: [{ id: "actual-record" }], pagination });
    expect(String(fetch.mock.calls[0]?.[0])).toContain(
      "search=Review%20%26%20approval",
    );
  });
  it("fails closed instead of inventing missing pagination counts", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => response([{ id: "record" }])),
    );
    await expect(
      paginatedRequest("/api/v1/automations/workflows"),
    ).rejects.toMatchObject({ code: "INVALID_RESPONSE" });
  });
  it("does not overwrite an explicit workspace switch with a stale persisted preference read", async () => {
    await setMobileOrganizationId(organizationId);
    const original = SecureStore.getItemAsync;
    const pending = deferred<string | null>();
    const getItem = vi
      .spyOn(SecureStore, "getItemAsync")
      .mockImplementation((key) =>
        key === "damco_active_organization" ? pending.promise : original(key),
      );
    const read = getMobileOrganizationId();
    await vi.waitFor(() =>
      expect(getItem).toHaveBeenCalledWith("damco_active_organization"),
    );
    await setMobileOrganizationId(secondOrganizationId);
    pending.resolve(organizationId);
    expect(await read).toBe(secondOrganizationId);
  });
});

describe("Native verified session restoration", () => {
  it.each(["network", "server"])(
    "retains valid stored credentials after a transient %s failure and supports retry",
    async (failure) => {
      await setMobileSession({
        accessToken: "retained-access",
        refreshToken: "retained-refresh",
      });
      const fetch = vi.fn<typeof globalThis.fetch>(async () => {
        if (failure === "network") throw new TypeError("Network unavailable");
        return response(null, 503);
      });
      vi.stubGlobal("fetch", fetch);
      await useMobileSessionStore.getState().rehydrate();
      expect(await getMobileSession()).toEqual({
        accessToken: "retained-access",
        refreshToken: "retained-refresh",
      });
      expect(useMobileSessionStore.getState()).toMatchObject({
        hydrated: true,
        user: null,
        accessToken: null,
      });
      expect(useMobileSessionStore.getState().restoreError).toContain(
        "try again",
      );
      fetch.mockResolvedValue(response(profile));
      await useMobileSessionStore.getState().rehydrate();
      expect(useMobileSessionStore.getState()).toMatchObject({
        user: { id: "owner-1" },
        restoreError: null,
      });
    },
  );
  it("preserves a newer explicit workspace selection while the verified profile is loading", async () => {
    await useMobileSessionStore
      .getState()
      .setSession(
        "stored-access",
        "stored-refresh",
        profile.user,
        profile.organizations,
        organizationId,
      );
    const pending = deferred<Response>();
    const fetch = vi.fn<typeof globalThis.fetch>(() => pending.promise);
    vi.stubGlobal("fetch", fetch);
    const restore = useMobileSessionStore.getState().rehydrate();
    await vi.waitFor(() => expect(fetch).toHaveBeenCalledTimes(1));
    useMobileSessionStore.getState().setActiveOrg(secondOrganizationId);
    pending.resolve(response(profile));
    await restore;
    expect(useMobileSessionStore.getState().activeOrgId).toBe(
      secondOrganizationId,
    );
    expect(await getMobileOrganizationId()).toBe(secondOrganizationId);
  });
  it("restores actual memberships and retains an authorized selected workspace", async () => {
    await setMobileSession({
      accessToken: "stored-access",
      refreshToken: "stored-refresh",
    });
    await setMobileOrganizationId(secondOrganizationId);
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => response(profile)),
    );
    await useMobileSessionStore.getState().rehydrate();
    expect(useMobileSessionStore.getState()).toMatchObject({
      hydrated: true,
      activeOrgId: secondOrganizationId,
      user: { id: "owner-1" },
      organizations: [{ id: organizationId }, { id: secondOrganizationId }],
    });
    useMobileSessionStore.getState().setActiveOrg("unowned-workspace");
    expect(useMobileSessionStore.getState().activeOrgId).toBe(
      secondOrganizationId,
    );
  });
  it("rotates an expired native session through the existing refresh API", async () => {
    await setMobileSession({
      accessToken: "expired-access",
      refreshToken: "stored-refresh",
    });
    const fetch = vi
      .fn()
      .mockResolvedValueOnce(response(null, 401))
      .mockResolvedValueOnce(
        response({
          ...profile,
          access_token: "renewed-access",
          refresh_token: "renewed-refresh",
        }),
      );
    vi.stubGlobal("fetch", fetch);
    await useMobileSessionStore.getState().rehydrate();
    expect(String(fetch.mock.calls[1]?.[0])).toContain("/api/v1/auth/refresh");
    expect(await getMobileSession()).toEqual({
      accessToken: "renewed-access",
      refreshToken: "renewed-refresh",
    });
    expect(useMobileSessionStore.getState().user?.id).toBe("owner-1");
  });
  it("does not resurrect tokens or user state if logout wins a pending refresh", async () => {
    await setMobileSession({
      accessToken: "expired-access",
      refreshToken: "stored-refresh",
    });
    const pending = deferred<Response>();
    const fetch = vi
      .fn()
      .mockResolvedValueOnce(response(null, 401))
      .mockImplementationOnce(() => pending.promise);
    vi.stubGlobal("fetch", fetch);
    const restore = useMobileSessionStore.getState().rehydrate();
    await vi.waitFor(() => expect(fetch).toHaveBeenCalledTimes(2));
    await useMobileSessionStore.getState().logout();
    pending.resolve(
      response({
        ...profile,
        access_token: "must-not-return",
        refresh_token: "must-not-persist",
      }),
    );
    await restore;
    expect(await getMobileSession()).toBeNull();
    expect(useMobileSessionStore.getState().user).toBeNull();
    expect(useMobileSessionStore.getState().activeOrgId).toBeNull();
  });
  it("clears rejected sessions rather than presenting a token-only signed-in state", async () => {
    await setMobileSession({
      accessToken: "expired-access",
      refreshToken: "invalid-refresh",
    });
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => response(null, 401)),
    );
    await useMobileSessionStore.getState().rehydrate();
    expect(await getMobileSession()).toBeNull();
    expect(useMobileSessionStore.getState()).toMatchObject({
      hydrated: true,
      user: null,
      activeOrgId: null,
    });
  });
});

describe("Native automation model and preferences", () => {
  it("starts with a connected notification workflow and exposes all final run states", () => {
    const graph = defaultGraph(capabilities);
    expect(graph.nodes.map((node) => node.type)).toEqual([
      "TRIGGER",
      "ACTION",
      "COMPLETE",
    ]);
    const action = graph.nodes.find((node) => node.type === "ACTION");
    if (action)
      action.config.payload = {
        title: "Team update",
        message: "This workflow has started.",
      };
    expect(
      draftIssues("Team notification", businessId, graph, capabilities),
    ).toEqual([]);
    expect([...terminalStatuses]).toEqual(
      expect.arrayContaining([
        "CANCELLED",
        "COMPLETED",
        "FAILED",
        "DEAD_LETTER",
        "BLOCKED",
      ]),
    );
    expect(terminalStatuses.has("PAUSED")).toBe(false);
  });
  it("rejects disconnected and circular graphs without weakening branch requirements", () => {
    const graph = defaultGraph(capabilities);
    graph.nodes.push({
      id: "orphan",
      type: "COMPLETE",
      label: "Unused",
      config: {},
    });
    expect(
      draftIssues("Valid name", businessId, graph, capabilities),
    ).toContain("Connect every step to the start path.");
    const cycle: AutomationGraphDTO = {
      trigger: "manual",
      nodes: [
        {
          id: "start",
          type: "TRIGGER",
          label: "Start",
          config: {},
          next: "loop",
        },
        {
          id: "loop",
          type: "ACTION",
          label: "Loop",
          config: { action: "notification", payload: {} },
          next: "start",
        },
      ],
    };
    expect(
      draftIssues("Valid name", businessId, cycle, capabilities),
    ).toContain("Remove circular step connections.");
  });
  it("removes all stale destinations and seeds only the two allowed event bindings", () => {
    const graph = defaultGraph(capabilities);
    expect(
      removeNode(graph, "action").nodes.find((node) => node.type === "TRIGGER")
        ?.next,
    ).toBeUndefined();
    expect(actionPayload("update_contact")).toEqual({
      contact_id: "$event.contact_id",
      lead_status: "NONE",
    });
    expect(actionPayload("create_task")).toMatchObject({
      campaign_id: "$event.campaign_id",
    });
  });
  it("keeps backend details out of user-facing automation errors", () => {
    const fallback = "Try again.";
    expect(
      safeAutomationError(new Error("SQL password private"), fallback),
    ).toBe(fallback);
    expect(safeAutomationError({ statusCode: 409 }, fallback)).toContain(
      "changed in another session",
    );
  });
  it("identifies incomplete notification fields and malformed condition values before a request", () => {
    const graph = defaultGraph(capabilities);
    expect(
      draftIssues("Team notification", businessId, graph, capabilities),
    ).toContain("Complete the notification title and message.");
    graph.nodes[0]!.next = "condition";
    graph.nodes.push({
      id: "condition",
      type: "CONDITION",
      label: "Check rating",
      config: {
        mode: "all",
        rules: [{ field: "rating", operator: "gt", value: "not-a-number" }],
      },
      on_true: "action",
      on_false: "complete",
    });
    expect(
      draftIssues("Team notification", businessId, graph, capabilities),
    ).toContain(
      "Complete condition rules using supported facts and comparison values.",
    );
  });
  it("rejects fabricated contact enums and arbitrary event bindings", () => {
    const graph = defaultGraph({
      ...capabilities,
      actions: [
        { key: "update_contact", label: "Update contact", available: true },
      ],
    });
    const action = graph.nodes.find((node) => node.type === "ACTION");
    if (action)
      action.config.payload = {
        contact_id: "$event.arbitrary_field",
        lead_status: "NEW",
      };
    expect(
      draftIssues("Contact update", businessId, graph, {
        ...capabilities,
        actions: [
          { key: "update_contact", label: "Update contact", available: true },
        ],
      }),
    ).toContain("Choose the contact source and a supported lead status.");
  });
  it("persists native theme choices and protects an immediate selection from delayed restoration", async () => {
    await useNativeThemeStore.getState().setPreference("dark");
    await useNativeThemeStore.getState().hydrate();
    expect(useNativeThemeStore.getState().preference).toBe("dark");
    const pending = useNativeThemeStore.getState().hydrate();
    await useNativeThemeStore.getState().setPreference("light");
    await pending;
    expect(useNativeThemeStore.getState().preference).toBe("light");
  });
});
