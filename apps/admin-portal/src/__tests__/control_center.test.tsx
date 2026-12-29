import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AdminOpsTelemetryPanel } from "../components/AdminOpsTelemetryPanel";
import { AdminOverviewPanel } from "../components/AdminOverviewPanel";
import { AdminReleaseGovernancePanel } from "../components/AdminReleaseGovernancePanel";
import { AiGovernancePanel } from "../components/AiGovernancePanel";
import { useAdminSessionStore } from "../store/session";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

const { mockApiRequest } = vi.hoisted(() => ({
  mockApiRequest: vi.fn(),
}));

vi.mock("@socion/ui", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@socion/ui")>();
  return {
    ...actual,
    apiRequest: mockApiRequest,
  };
});

async function flushMicrotasks(): Promise<void> {
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 45));
  });
}

describe("Prompt 31 Admin Control Center Panels", () => {
  let root: Root | null = null;
  let container: HTMLDivElement | null = null;

  afterEach(() => {
    if (root) {
      act(() => {
        root?.unmount();
      });
      root = null;
    }
    if (container) {
      container.remove();
      container = null;
    }
    vi.clearAllMocks();
    useAdminSessionStore.getState().clearSession();
  });

  function mount(node: React.ReactNode): HTMLDivElement {
    container = document.createElement("div");
    document.body.appendChild(container);
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    act(() => {
      root = createRoot(container!);
      root.render(<QueryClientProvider client={qc}>{node}</QueryClientProvider>);
    });
    return container;
  }

  function seedAdminSession(): void {
    useAdminSessionStore.getState().setSession({
      accessToken: "admin-jwt-p31",
      refreshToken: "admin-refresh-p31",
      user: {
        id: "admin-1",
        email: "ops@socionai.example.com",
        full_name: "Release Ops Admin",
        is_active: true,
        is_verified: true,
        is_platform_admin: true,
        platform_role: "SUPER_ADMIN",
      },
      organizations: [
        {
          organization_id: "org-hq",
          organization_name: "SocionAI Platform HQ",
          org_type: "ENTERPRISE",
          role: "OWNER",
          status: "ACTIVE",
        },
      ],
      activeOrgId: "org-hq",
    });
  }

  it("renders AdminOverviewPanel KPIs and DEV/QA/PROD release state", async () => {
    seedAdminSession();
    const onNavigate = vi.fn();

    mockApiRequest.mockResolvedValue({
      success: true,
      data: {
        environment: "development",
        environment_tier: "DEV",
        app_version: "1.31.0",
        commit_sha: "devsha111",
        sandbox_mode: true,
        users: { total_users: 42, active_users: 40, platform_admins: 3 },
        tenancy: {
          total_organizations: 12,
          active_organizations: 11,
          agency_organizations: 4,
          active_agency_client_links: 9,
        },
        businesses: { total_businesses: 28, total_branches: 54, pending_verifications: 2 },
        billing: {
          active_plans: 4,
          subscriptions_total: 12,
          subscriptions_active: 10,
          subscriptions_trialing: 2,
          subscriptions_past_due: 0,
          subscriptions_cancelled: 0,
          revenue_by_currency: { USD: { total_amount: "4990.00", paid_invoices: 10 } },
        },
        integrations: {
          total_providers: 10,
          total_connections: 31,
          connected_connections: 29,
          attention_connections: 2,
          failed_webhook_events: 0,
        },
        content_and_engagement: { publishing: {}, approvals: {}, inbox: {} },
        ai_totals: {
          total_requests: 180,
          total_tokens: 95400,
          total_images: 14,
          total_video_seconds: 25,
        },
        release_governance: {
          pending_promotions: 1,
          open_alerts: 0,
          environments: [
            {
              env_key: "DEV",
              current_version: "1.31.0",
              current_commit_sha: "devsha111",
              sandbox_mode_enabled: true,
              is_deployment_locked: false,
            },
            {
              env_key: "QA",
              current_version: "1.30.0",
              current_commit_sha: "qasha222",
              sandbox_mode_enabled: true,
              is_deployment_locked: false,
            },
            {
              env_key: "PROD",
              current_version: "1.29.0",
              current_commit_sha: "prodsha333",
              sandbox_mode_enabled: false,
              is_deployment_locked: true,
            },
          ],
        },
      },
    });

    const el = mount(<AdminOverviewPanel onNavigate={onNavigate} />);
    await flushMicrotasks();

    expect(el.querySelector('[data-testid="admin-kpi-orgs"]')?.textContent).toBe("12");
    expect(el.textContent).toContain("USD 4990.00");
    expect(el.querySelector('[data-testid="admin-overview-env-PROD"]')?.textContent).toContain(
      "v1.29.0"
    );

    const buttons = Array.from(el.querySelectorAll("button"));
    const releasesBtn = buttons.find((b) => b.textContent?.includes("Releases & Approvals"));
    expect(releasesBtn).toBeTruthy();
    act(() => {
      releasesBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    expect(onNavigate).toHaveBeenCalledWith("releases");
  });

  it("registers a release and toggles environment lock in AdminReleaseGovernancePanel", async () => {
    seedAdminSession();

    mockApiRequest.mockImplementation(async (path: string, opts?: { method?: string }) => {
      if (path === "/api/v1/platform/environments" && !opts?.method) {
        return {
          success: true,
          data: [
            {
              id: "env-dev",
              env_key: "DEV",
              environment_mode: "development",
              display_name: "Development Sandbox",
              branch_name: "dev",
              api_base_url: "http://localhost:8000",
              admin_portal_url: "http://localhost:3000",
              customer_portal_url: "http://localhost:3001",
              mobile_channel: "development",
              db_identifier: "postgres-dev",
              redis_identifier: "redis-dev",
              storage_bucket: "socionai-dev-assets",
              sandbox_mode_enabled: true,
              debug_enabled: true,
              requires_manual_approval: false,
              is_deployment_locked: false,
              metadata_json: {},
              created_at: new Date().toISOString(),
              updated_at: new Date().toISOString(),
            },
          ],
        };
      }
      if (path === "/api/v1/platform/releases" && opts?.method === "POST") {
        return {
          success: true,
          data: {
            id: "rel-99",
            release_tag: "v1.31.1-rc",
            version: "1.31.1",
            commit_sha: "local-rc-sha",
            branch_name: "dev",
            source_env: "DEV",
            target_env: "QA",
            title: "Incremental Platform Release",
            changed_files_json: [],
            impacted_modules_json: ["platform_ops"],
            impacted_apps_json: ["backend", "web-customer"],
            migration_revisions_json: [],
            requires_migration: false,
            has_destructive_migration_risk: false,
            risk_level: "MEDIUM",
            required_test_suites_json: ["backend-unit"],
            deployment_strategy: "rolling",
            rollback_plan: "Restore previous SHA",
            impact_summary: "Impacts 2 apps",
            status: "DRAFT",
            created_at: new Date().toISOString(),
            updated_at: new Date().toISOString(),
          },
        };
      }
      if (path === "/api/v1/platform/environments/DEV" && opts?.method === "PATCH") {
        return { success: true, data: { env_key: "DEV", is_deployment_locked: true } };
      }
      return { success: true, data: [] };
    });

    const el = mount(<AdminReleaseGovernancePanel />);
    await flushMicrotasks();

    expect(el.textContent).toContain("Development Sandbox");
    const lockBtn = Array.from(el.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Lock Deploys")
    );
    expect(lockBtn).toBeTruthy();

    await act(async () => {
      lockBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    await flushMicrotasks();

    expect(el.querySelector('[data-testid="release-gov-feedback"]')?.textContent).toContain(
      "DEV lock enabled"
    );

    const form = el.querySelector("form");
    expect(form).toBeTruthy();
    await act(async () => {
      form?.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    });
    await flushMicrotasks();

    expect(el.querySelector('[data-testid="release-gov-feedback"]')?.textContent).toContain(
      "Registered release v1.31.1-rc (MEDIUM risk)."
    );
  });

  it("renders monitoring probes and triggers AI provider health probe cleanly", async () => {
    seedAdminSession();

    mockApiRequest.mockImplementation(async (path: string, opts?: { method?: string }) => {
      if (path === "/api/v1/platform/monitoring") {
        return {
          success: true,
          data: {
            environment_tier: "DEV",
            probes: {
              postgresql: { healthy: true, latency_ms: 2.1 },
              redis: { healthy: true, latency_ms: 0.9 },
            },
            celery_queues: { publishing: 0, ai_generation: 1 },
            open_alerts_count: 0,
            alerts: [],
          },
        };
      }
      if (path === "/api/v1/platform/tests") {
        return { success: true, data: { catalog: [], runs: [] } };
      }
      if (path === "/api/v1/ai/admin/overview") {
        return {
          success: true,
          data: {
            environment: "development",
            environment_tier: "DEV",
            sandbox_mode: true,
            providers: [
              {
                provider_key: "gemini",
                display_name: "Google Gemini AI",
                vendor_name: "Google DeepMind",
                supports_text: true,
                supports_structured_json: true,
                supports_image: false,
                supports_video: false,
                health_status: "HEALTHY",
                env_key_present: false,
                platform_key_source: "VAULT",
                platform_api_key_masked: "••••1234",
                default_timeout_seconds: 20,
                default_priority: 10,
                default_rate_limit_rpm: 120,
                is_active: true,
              },
            ],
            models: [],
            platform_usage_totals: {
              total_requests: 5,
              total_tokens: 1200,
              total_images: 0,
              total_video_seconds: 0,
            },
          },
        };
      }
      if (path === "/api/v1/ai/admin/providers/gemini/test" && opts?.method === "POST") {
        return {
          success: true,
          data: {
            provider_key: "gemini",
            healthy: true,
            status: "SANDBOX_VERIFIED",
            sanitized_message: "Deterministic sandbox transport verified.",
          },
        };
      }
      return { success: true, data: [] };
    });

    const opsEl = mount(<AdminOpsTelemetryPanel />);
    await flushMicrotasks();
    expect(opsEl.textContent).toContain("PostgreSQL 16");
    expect(opsEl.textContent).toContain("2.1");

    act(() => {
      root?.unmount();
    });
    opsEl.remove();

    const aiEl = mount(<AiGovernancePanel />);
    await flushMicrotasks();
    const testBtn = Array.from(aiEl.querySelectorAll("button")).find((b) =>
      b.textContent?.includes("Test Key")
    );
    expect(testBtn).toBeTruthy();

    await act(async () => {
      testBtn?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    });
    await flushMicrotasks();

    expect(aiEl.textContent).toContain("gemini probe: SANDBOX_VERIFIED");
  });
});
