import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AdminIncidentsAlertsPanel } from "../components/AdminIncidentsAlertsPanel";
import { AdminJobsIntegrationsPanel } from "../components/AdminJobsIntegrationsPanel";
import { AdminMonitoringLogsPanel } from "../components/AdminMonitoringLogsPanel";
import { AdminSecurityAuditPanel } from "../components/AdminSecurityAuditPanel";
import { AdminSupportDrConfigPanel } from "../components/AdminSupportDrConfigPanel";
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

async function flush(): Promise<void> {
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 40));
  });
}

describe("Prompt 38 Enterprise Admin Control Center Panels", () => {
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

  function seedAdmin(): void {
    useAdminSessionStore.getState().setSession({
      accessToken: "admin-p38-token",
      refreshToken: "admin-p38-refresh",
      user: {
        id: "admin-p38",
        email: "ops@socionai.example.com",
        full_name: "Ops Admin",
        is_active: true,
        is_verified: true,
        is_platform_admin: true,
        platform_role: "SUPER_ADMIN",
      },
      organizations: [],
      activeOrgId: null,
    });
  }

  it("renders AdminMonitoringLogsPanel services with honest unavailable markers", async () => {
    seedAdmin();
    mockApiRequest.mockResolvedValue({
      success: true,
      data: {
        environment_key: "DEV",
        probe_interval_seconds: 30,
        cached: false,
        services: [
          {
            service_key: "backend-api",
            service_name: "FastAPI Backend API",
            environment_key: "DEV",
            status: "HEALTHY",
            available: true,
            response_time_ms: 1.2,
            details: "Active",
            checked_at: "2026-12-03T12:00:00Z",
          },
          {
            service_key: "nginx",
            service_name: "NGINX Reverse Proxy",
            environment_key: "DEV",
            status: "UNAVAILABLE",
            available: false,
            details: "Not configured in local repository Compose topology",
            checked_at: "2026-12-03T12:00:00Z",
          },
        ],
      },
    });
    const el = mount(<AdminMonitoringLogsPanel />);
    await flush();
    expect(el.textContent).toContain("FastAPI Backend API");
    expect(el.textContent).toContain("NGINX Reverse Proxy");
    expect(el.textContent).toContain("UNAVAILABLE");
  });

  it("renders AdminIncidentsAlertsPanel, AdminJobsIntegrationsPanel, AdminSecurityAuditPanel, and AdminSupportDrConfigPanel", async () => {
    seedAdmin();
    mockApiRequest.mockImplementation(async (url: string) => {
      if (url.includes("/incidents")) return { success: true, data: [] };
      if (url.includes("/alert-rules")) return { success: true, data: [] };
      if (url.includes("/maintenance")) return { success: true, data: [] };
      if (url.includes("/jobs")) {
        return {
          success: true,
          data: {
            jobs: [],
            scheduled_jobs: [{ schedule_key: "automation-sweep", task_name: "t", interval_seconds: 15 }],
          },
        };
      }
      if (url.includes("/integrations/health")) {
        return {
          success: true,
          data: {
            social_and_marketing_providers: {
              total_providers: 10,
              total_connections: 2,
              connected_connections: 2,
              attention_connections: 0,
              failed_webhook_events: 0,
              providers: [],
            },
            ai_providers: [],
            email_provider: { provider: "local_capture", total_deliveries: 3, failed_deliveries: 0, quota_status: "UNAVAILABLE" },
            quota_disclaimer: "Honest quota note",
          },
        };
      }
      if (url.includes("/usage-governance")) {
        return {
          success: true,
          data: {
            connected_accounts: 2,
            ai_usage: { total_requests: 5, total_tokens: 1200, total_images: 1 },
            storage_usage: { available: false, reason: "Unavailable" },
            note: "Billing owned by billing module",
          },
        };
      }
      if (url.includes("/security/events")) return { success: true, data: [] };
      if (url.includes("/audit-center")) return { success: true, data: [] };
      if (url.includes("/support-tickets")) return { success: true, data: [] };
      if (url.includes("/sla-analytics")) {
        return {
          success: true,
          data: {
            total_tickets: 1,
            overdue_tickets: 0,
            sla_unknown_or_unmeasured: 1,
            escalation_rate_pct: 0,
            reopened_tickets: 0,
            by_category: {},
            by_priority: {},
            by_organization: {},
            agent_workload: {},
          },
        };
      }
      if (url.includes("/sla-policies")) return { success: true, data: [] };
      if (url.includes("/dr/readiness")) {
        return {
          success: true,
          data: {
            rpo_target: "24h",
            rto_target: "4h",
            retention_policy: { dev_days: 7, qa_days: 14, prod_days: 30 },
            recovery_targets_verified: false,
            verification_note: "Not live-drill verified",
            total_backups: 1,
            verified_backups_count: 1,
            recent_restores: [],
          },
        };
      }
      if (url.includes("/security/url-threats")) {
        return {
          success: true,
          data: [
            {
              id: "scan-1",
              environment_key: "DEV",
              submitted_url: "https://evil-login.tk/verify",
              normalized_url: "https://evil-login.tk/verify",
              final_url: "https://evil-login.tk/verify",
              source_channel: "manual",
              engine_mode: "hybrid",
              engine_used: "socionai_native",
              verdict: "PHISHING",
              severity: "HIGH",
              risk_score: 85,
              ai_summary: "Detected phishing path keywords and high-abuse TLD.",
              redirect_chain_json: [],
              iocs_json: { domains: ["evil-login.tk"], resolved_ips: [] },
              notified_channels_json: ["soc_security_event"],
              status: "COMPLETED",
              created_at: "2026-12-17T00:00:00Z",
            },
            {
              id: "scan-legacy",
              environment_key: "DEV",
              submitted_url: "https://legacy-row.tk/login",
              normalized_url: "https://legacy-row.tk/login",
              final_url: "https://legacy-row.tk/login",
              source_channel: "manual",
              engine_mode: "hybrid",
              engine_used: "socionai_native",
              verdict: "SUSPICIOUS",
              severity: "MEDIUM",
              risk_score: 55,
              ai_summary: "Legacy stored engine row.",
              redirect_chain_json: [],
              iocs_json: { domains: ["legacy-row.tk"], resolved_ips: [] },
              notified_channels_json: [],
              status: "COMPLETED",
              created_at: "2026-12-16T00:00:00Z",
            },
          ],
        };
      }
      if (url.includes("/configs")) return { success: true, data: [] };
      return { success: true, data: [] };
    });

    const incEl = mount(<AdminIncidentsAlertsPanel />);
    await flush();
    expect(incEl.textContent).toContain("Declare & Track Operational Incidents");
    act(() => {
      root?.unmount();
    });
    root = null;

    const jobsEl = mount(<AdminJobsIntegrationsPanel />);
    await flush();
    expect(jobsEl.textContent).toContain("Registered Beat Schedules (1)");
    act(() => {
      root?.unmount();
    });
    root = null;

    const secEl = mount(<AdminSecurityAuditPanel />);
    await flush();
    expect(secEl.textContent).toContain("SECURITY OPERATIONS CENTER");
    expect(secEl.textContent).toContain("Automated URL Threat & NixGuard AI Analysis");
    expect(secEl.textContent).toContain("https://evil-login.tk/verify");
    expect(secEl.textContent).toContain("Engine: socionai_native");
    expect(secEl.textContent).toContain("https://legacy-row.tk/login");
    expect(secEl.textContent).toContain("Engine: socionai_native");
    act(() => {
      root?.unmount();
    });
    root = null;

    const supEl = mount(<AdminSupportDrConfigPanel />);
    await flush();
    expect(supEl.textContent).toContain("Not live-drill verified");
  });
});
