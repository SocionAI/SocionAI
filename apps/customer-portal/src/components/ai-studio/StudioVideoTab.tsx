"use client";

import { PulseCard } from "@socion/ui";
import React from "react";

export interface StudioVideoTabProps {
  topic: string;
  setTopic: (value: string) => void;
  scriptDuration: number;
  setScriptDuration: (value: number) => void;
  videoPrompt: string;
  setVideoPrompt: (value: string) => void;
  videoNotice: string | null;
  busy: boolean;
  onGenerateScript: () => void;
  onRequestVideoRender: (e: React.FormEvent) => void;
}

export function StudioVideoTab({
  topic,
  setTopic,
  scriptDuration,
  setScriptDuration,
  videoPrompt,
  setVideoPrompt,
  videoNotice,
  busy,
  onGenerateScript,
  onRequestVideoRender,
}: StudioVideoTabProps): React.ReactElement {
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <PulseCard
        title="Video Scripts, Hooks & Scene-by-Scene Storyboards"
        eyebrow="Reels, Shorts & YouTube Creative Planning"
        data-testid="ai-video-script-card"
        hint={{
          what: "Displays and manages video scripts, hooks & scene-by-scene storyboards controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes video scripts, hooks & scene-by-scene storyboards governance and day-to-day workflow execution.",
        }}
      >
        <div className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-bold uppercase">Video Concept / Topic</label>
            <input
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
              className="w-full rounded-[6px] border border-[#D4C8BE] px-3 py-2 text-sm dark:border-[#334155] dark:bg-[var(--brand-ink)] dark:text-white"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-bold uppercase">Target Duration (sec)</label>
            <input
              type="number"
              min={15}
              max={180}
              value={scriptDuration}
              onChange={(e) => setScriptDuration(Number(e.target.value) || 30)}
              className="w-full rounded-[6px] border border-[#D4C8BE] px-3 py-2 text-sm dark:border-[#334155] dark:bg-[var(--brand-ink)] dark:text-white"
            />
          </div>
          <button
            type="button"
            disabled={busy}
            onClick={onGenerateScript}
            data-testid="ai-generate-video-script-btn"
            className="rounded-[6px] bg-[var(--brand-primary)] px-4 py-2 text-sm font-bold text-white"
          >
            Generate Video Script & Storyboard
          </button>
        </div>
      </PulseCard>

      <PulseCard
        title="Direct AI Video Rendering Status"
        eyebrow="Honest Provider Capability Gate · Zero Video Quota Charged If Unavailable"
        data-testid="ai-video-capability-card"
        hint={{
          what: "Displays and manages direct ai video rendering status controls, records, and operational status.",
          when: "Updates automatically on load and after mutations or background syncs.",
          why: "Centralizes direct ai video rendering status governance and day-to-day workflow execution.",
          formula: "Rate % = (Matching Events / MAX(Total Events, 1)) * 100",
        }}
      >
        <form onSubmit={onRequestVideoRender} className="space-y-4">
          <p className="text-xs text-[#4A433D] dark:text-[#C8C0B8]">
            Direct video synthesis executes only when a verified video provider (e.g. licensed Replicate video token) is explicitly enabled. Otherwise the gateway truthfully reports unavailability and refunds any quota reservation.
          </p>
          <input
            value={videoPrompt}
            onChange={(e) => setVideoPrompt(e.target.value)}
            data-testid="ai-video-render-prompt"
            className="w-full rounded-[6px] border border-[#D4C8BE] px-3 py-2 text-sm dark:border-[#334155] dark:bg-[var(--brand-ink)] dark:text-white"
          />
          <button
            type="submit"
            disabled={busy}
            data-testid="ai-request-video-render-btn"
            className="rounded-[6px] border border-[var(--brand-ink)] bg-white px-4 py-2 text-sm font-bold text-[var(--brand-ink)] hover:bg-[var(--brand-ink)] hover:text-white"
          >
            Check & Request Video Render
          </button>
          {videoNotice && (
            <div
              className="rounded bg-[#FFF4E5] px-3 py-2 text-xs font-medium text-[#B25E09]"
              data-testid="ai-video-capability-notice"
            >
              {videoNotice}
            </div>
          )}
        </form>
      </PulseCard>
    </div>
  );
}
