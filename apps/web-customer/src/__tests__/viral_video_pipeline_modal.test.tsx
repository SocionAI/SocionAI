import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ViralVideoPipelineModal } from "../components/automation/ViralVideoPipelineModal";
import { useCustomerSessionStore } from "../store/session";

(
  globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }
).IS_REACT_ACT_ENVIRONMENT = true;

const mockFetch = vi.fn();

describe("ViralVideoPipelineModal E2E flow", () => {
  let container: HTMLDivElement;
  let root: Root;

  beforeEach(() => {
    vi.clearAllMocks();
    vi.stubGlobal("fetch", mockFetch);
    useCustomerSessionStore.setState({
      accessToken: "test-jwt-token",
      activeOrgId: "11111111-1111-1111-1111-111111111111",
    });
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });

  afterEach(async () => {
    await act(async () => {
      root.unmount();
    });
    container.remove();
  });

  it("submits viral video pipeline request and renders stitched video + TikTok/YouTube/Instagram results", async () => {
    mockFetch.mockResolvedValueOnce({
      ok: true,
      status: 201,
      headers: new Headers({ "content-type": "application/json" }),
      json: async () => ({
        success: true,
        data: {
          id: "22222222-2222-2222-2222-222222222222",
          topic: "3 morning habits for founders",
          niche: "productivity",
          aspect_ratio: "9:16",
          scene_count: 3,
          status: "COMPLETED",
          concept_title: "3 morning habits for founders — Viral Productivity Short",
          caption: "3 morning habits for founders #Productivity #AI",
          hashtags_json: ["Productivity", "AIVideo"],
          scene_prompts_json: ["scene 1", "scene 2", "scene 3"],
          scene_video_urls_json: [
            "https://sandbox.gbs.local/media/s1.mp4",
            "https://sandbox.gbs.local/media/s2.mp4",
            "https://sandbox.gbs.local/media/s3.mp4",
          ],
          audio_url: "https://sandbox.gbs.local/media/sfx.mp3",
          final_video_url: "https://sandbox.gbs.local/media/seedance-final.mp4",
          target_platforms_json: ["tiktok", "youtube", "instagram"],
          publish_results_json: {
            tiktok: {
              status: "PUBLISHED",
              external_post_id: "tt_vid_1",
              external_post_url: "https://www.tiktok.com/@gbs/video/1",
            },
            youtube: {
              status: "PUBLISHED",
              external_post_id: "yt_1",
              external_post_url: "https://youtube.com/shorts/1",
            },
            instagram: {
              status: "PUBLISHED",
              external_post_id: "ig_1",
              external_post_url: "https://instagram.com/reel/1",
            },
          },
          is_sandbox: true,
          error_message: null,
          created_at: "2026-12-17T00:00:00Z",
        },
      }),
    });

    const qc = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    await act(async () => {
      root.render(
        <QueryClientProvider client={qc}>
          <ViralVideoPipelineModal open onClose={() => {}} />
        </QueryClientProvider>
      );
    });

    const input = container.querySelector(
      'input[placeholder*="3 morning habits"]'
    ) as HTMLInputElement | null;
    expect(input).not.toBeNull();
    await act(async () => {
      if (input) {
        const setter = Object.getOwnPropertyDescriptor(
          HTMLInputElement.prototype,
          "value"
        )?.set;
        setter?.call(input, "3 morning habits for founders");
        input.dispatchEvent(new Event("input", { bubbles: true }));
        input.dispatchEvent(new Event("change", { bubbles: true }));
      }
    });

    const form = container.querySelector("form");
    expect(form).not.toBeNull();
    await act(async () => {
      form?.dispatchEvent(
        new Event("submit", { bubbles: true, cancelable: true })
      );
    });

    expect(container.textContent).toContain("seedance-final.mp4");
    expect(container.textContent?.toLowerCase()).toContain("tiktok");
    expect(container.textContent?.toLowerCase()).toContain("youtube");
    expect(container.textContent?.toLowerCase()).toContain("instagram");
    expect(mockFetch).toHaveBeenCalledTimes(1);
    expect(String(mockFetch.mock.calls[0]?.[0])).toContain(
      "/api/v1/automations/viral-videos/run"
    );
  });
});
