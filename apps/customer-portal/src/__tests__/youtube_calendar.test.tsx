import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ContentCalendarPanel } from "../components/ContentCalendarPanel";
import { YouTubePanel } from "../components/YouTubePanel";
import { useCustomerSessionStore } from "../store/session";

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
    await new Promise((resolve) => setTimeout(resolve, 40));
  });
}

describe("YouTubePanel & ContentCalendarPanel", () => {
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
    useCustomerSessionStore.getState().clearSession();
  });

  function mountWithQuery(node: React.ReactElement): HTMLDivElement {
    container = document.createElement("div");
    document.body.appendChild(container);
    const qc = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    const el = container;
    act(() => {
      root = createRoot(el);
      root.render(<QueryClientProvider client={qc}>{node}</QueryClientProvider>);
    });
    return el;
  }

  it("renders YouTube command center with separated Google identity, quota bar, and Shorts indicator", async () => {
    useCustomerSessionStore.getState().setSession({
      accessToken: "test_token",
      refreshToken: "test_refresh",
      user: {
        id: "u1",
        email: "studio@socionai.example.com",
        full_name: "SocionAI Studio",
        is_active: true,
        is_verified: true,
        is_platform_admin: false,
      },
      organizations: [
        {
          organization_id: "org-1",
          organization_name: "SocionAI Org",
          org_type: "STANDARD",
          role: "OWNER",
          status: "ACTIVE",
        },
      ],
      activeOrgId: "org-1",
    });

    mockApiRequest.mockImplementation(async (path: string) => {
      if (path.includes("/youtube/status")) {
        return {
          data: {
            connected: true,
            connections_count: 1,
            channels_count: 1,
            active_mappings_count: 1,
            videos_count: 1,
            published_videos_count: 1,
            scheduled_videos_count: 0,
            comments_count: 1,
            playlists_count: 1,
            analytics_records_count: 1,
            quota_units_used_today: 53,
            quota_daily_limit: 10000,
            upload_calls_used_today: 1,
            upload_daily_limit: 100,
            app_verified: false,
            sandbox_mode: true,
          },
        };
      }
      if (path.includes("/youtube/channels")) {
        return {
          data: [
            {
              id: "ch-db-1",
              organization_id: "org-1",
              connection_id: "conn-1",
              google_account_sub: "google_sub_1",
              google_email: "owner.google@socionai.example.com",
              google_name: "SocionAI Admin",
              channel_id: "UCsocionai_1",
              title: "SocionAI Growth Studio",
              custom_url: "@SOCIONAIGrowth",
              thumbnails_json: {},
              country: "US",
              is_linked_brand_account: true,
              is_verified_for_custom_thumbnails: true,
              subscriber_count: 42800,
              video_count: 146,
              view_count: 1924500,
              hidden_subscriber_count: false,
              granted_scopes_json: [],
              sync_interval_seconds: 900,
              websub_subscribed: true,
              created_at: "2026-11-01T00:00:00Z",
            },
          ],
        };
      }
      if (path.includes("/youtube/videos")) {
        return {
          data: [
            {
              id: "vid-1",
              organization_id: "org-1",
              channel_db_id: "ch-db-1",
              business_id: "biz-1",
              youtube_video_id: "yt_mock_1",
              title: "Vertical Growth Short",
              description: "Demo",
              tags_json: ["socionai"],
              category_id: "22",
              made_for_kids: false,
              requested_privacy_status: "public",
              privacy_status: "private",
              lifecycle_status: "PUBLISHED",
              use_native_publish_at: true,
              upload_progress_pct: 100,
              processing_status: "SUCCEEDED",
              processing_progress_json: {},
              is_short_candidate: true,
              aspect_ratio: "9:16",
              duration_seconds: 45,
              thumbnail_uploaded: false,
              caption_tracks_json: [],
              statistics_json: {},
              retry_count: 0,
              created_at: "2026-11-26T00:00:00Z",
              updated_at: "2026-11-26T00:00:00Z",
            },
          ],
        };
      }
      return { data: [] };
    });

    const el = mountWithQuery(<YouTubePanel />);
    await flushMicrotasks();

    const text = el.textContent ?? "";
    expect(el.querySelector('[data-testid="youtube-panel"]')).toBeTruthy();
    expect(text).toContain("SocionAI Growth Studio");
    expect(text).toContain("owner.google@socionai.example.com");
    expect(text).toContain("Vertical Growth Short");
    expect(text).toContain("Unavailable Metrics Notice");
  });

  it("renders Unified Content Calendar with provider and status filters", async () => {
    useCustomerSessionStore.getState().setSession({
      accessToken: "test_token",
      refreshToken: "test_refresh",
      user: {
        id: "u1",
        email: "studio@socionai.example.com",
        full_name: "SocionAI Studio",
        is_active: true,
        is_verified: true,
        is_platform_admin: false,
      },
      organizations: [
        {
          organization_id: "org-1",
          organization_name: "SocionAI Org",
          org_type: "STANDARD",
          role: "OWNER",
          status: "ACTIVE",
        },
      ],
      activeOrgId: "org-1",
    });

    mockApiRequest.mockResolvedValue({
      data: [
        {
          id: "cal-yt-1",
          platform: "YouTube",
          provider_key: "youtube",
          business_id: "biz-1",
          target_label: "Video",
          title: "Launch Keynote",
          summary: "Full product keynote",
          post_type: "VIDEO",
          status: "SCHEDULED",
          scheduled_at: "2026-12-01T10:00:00Z",
          created_at: "2026-11-26T00:00:00Z",
        },
      ],
    });

    const el = mountWithQuery(<ContentCalendarPanel />);
    await flushMicrotasks();

    const text = el.textContent ?? "";
    expect(el.querySelector('[data-testid="unified-calendar-panel"]')).toBeTruthy();
    expect(text).toContain("Launch Keynote");
  });
});
