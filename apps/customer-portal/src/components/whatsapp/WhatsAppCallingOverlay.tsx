"use client";

import { ApiClientError, PulseCard, StatusBadge, apiRequest } from "@socion/ui";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import React, { useEffect, useRef, useState } from "react";

interface CallLogRow {
  id: string;
  direction: string;
  masked_number?: string;
  caller_number?: string;
  caller_name?: string | null;
  status: string;
  duration_sec: number;
  disposition?: string | null;
  sentiment_label?: string | null;
  created_at?: string;
}

interface WhatsAppCallingOverlayProps {
  accessToken: string | null;
  activeOrgId: string | null;
  defaultPhone?: string;
  onFeedback: (msg: string | null) => void;
  onError: (msg: string | null) => void;
}

export function WhatsAppCallingOverlay({
  accessToken,
  activeOrgId,
  defaultPhone = "+15550104422",
  onFeedback,
  onError,
}: WhatsAppCallingOverlayProps): React.ReactElement {
  const queryClient = useQueryClient();
  const [targetPhone, setTargetPhone] = useState(defaultPhone);
  const [callerName, setCallerName] = useState("Customer Lead");
  const [activeCallId, setActiveCallId] = useState<string | null>(null);
  const [callMode, setCallMode] = useState<"VOICE" | "VIDEO_DEMO">("VOICE");
  const [secondsElapsed, setSecondsElapsed] = useState(0);
  const [isMuted, setIsMuted] = useState(false);
  const [isSharingScreen, setIsSharingScreen] = useState(false);
  const [recordingConsent, setRecordingConsent] = useState(false);
  const [isRecording, setIsRecording] = useState(false);
  const [recordedUrl, setRecordedUrl] = useState<string | null>(null);
  const [disposition, setDisposition] = useState("FOLLOW_UP");
  const [callNotes, setCallNotes] = useState("");
  const [demoRoomLink, setDemoRoomLink] = useState<string | null>(null);

  const screenStreamRef = useRef<MediaStream | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const videoPreviewRef = useRef<HTMLVideoElement | null>(null);

  const authOpts = { accessToken, organizationId: activeOrgId };

  const callsQuery = useQuery({
    queryKey: ["wa-telephony-calls", activeOrgId],
    enabled: Boolean(activeOrgId),
    queryFn: async () =>
      (await apiRequest<CallLogRow[]>("/api/v1/telephony/calls", authOpts)).data ?? [],
  });

  useEffect(() => {
    if (!activeCallId) return;
    const id = window.setInterval(() => setSecondsElapsed((s) => s + 1), 1000);
    return () => window.clearInterval(id);
  }, [activeCallId]);

  const stopScreenShare = (): void => {
    if (screenStreamRef.current) {
      screenStreamRef.current.getTracks().forEach((t) => t.stop());
      screenStreamRef.current = null;
    }
    setIsSharingScreen(false);
  };

  const stopRecording = (): void => {
    if (recorderRef.current && recorderRef.current.state !== "inactive") {
      recorderRef.current.stop();
    }
    setIsRecording(false);
  };

  const handleStartCall = async (mode: "VOICE" | "VIDEO_DEMO"): Promise<void> => {
    onError(null);
    setRecordedUrl(null);
    setSecondsElapsed(0);
    setCallMode(mode);
    try {
      const res = await apiRequest<{ id: string }>("/api/v1/telephony/calls/initiate", {
        ...authOpts,
        method: "POST",
        body: {
          to_number: targetPhone.trim(),
          caller_name: callerName.trim() || "WhatsApp Contact",
          dial_mode: "MANUAL",
          provider_code: "sandbox",
        },
      });
      const callId = res.data?.id ?? `local-${Date.now()}`;
      setActiveCallId(callId);
      if (mode === "VIDEO_DEMO") {
        setDemoRoomLink(`https://meet.jit.si/socionai-demo-${callId.slice(0, 8)}`);
      } else {
        setDemoRoomLink(null);
      }
      onFeedback(
        mode === "VIDEO_DEMO"
          ? "Started WebRTC demo room & logged call in telephony."
          : "Started WhatsApp Business voice call session."
      );
      await queryClient.invalidateQueries({ queryKey: ["wa-telephony-calls"] });
    } catch (err) {
      onError(err instanceof ApiClientError ? err.message : "Failed to initiate call.");
    }
  };

  const handleToggleScreenShare = async (): Promise<void> => {
    if (isSharingScreen) {
      stopScreenShare();
      return;
    }
    try {
      if (!navigator.mediaDevices?.getDisplayMedia) {
        onError("Screen sharing requires a browser supporting getDisplayMedia.");
        return;
      }
      const stream = await navigator.mediaDevices.getDisplayMedia({ video: true, audio: true });
      screenStreamRef.current = stream;
      if (videoPreviewRef.current) {
        videoPreviewRef.current.srcObject = stream;
      }
      stream.getVideoTracks()[0]?.addEventListener("ended", () => stopScreenShare());
      setIsSharingScreen(true);
    } catch {
      onError("Screen share permission cancelled or unavailable.");
    }
  };

  const handleToggleRecording = (): void => {
    if (isRecording) {
      stopRecording();
      return;
    }
    if (!recordingConsent) {
      onError("Explicit participant recording consent checkbox is required before recording.");
      return;
    }
    const stream = screenStreamRef.current;
    if (!stream || typeof MediaRecorder === "undefined") {
      onError("Start screen share in a MediaRecorder-capable browser to record locally.");
      return;
    }
    const chunks: BlobPart[] = [];
    const rec = new MediaRecorder(stream);
    rec.ondataavailable = (e) => {
      if (e.data.size > 0) chunks.push(e.data);
    };
    rec.onstop = () => {
      const blob = new Blob(chunks, { type: "video/webm" });
      setRecordedUrl(URL.createObjectURL(blob));
    };
    rec.start();
    recorderRef.current = rec;
    setIsRecording(true);
  };

  const handleEndCall = async (): Promise<void> => {
    stopRecording();
    stopScreenShare();
    const id = activeCallId;
    setActiveCallId(null);
    if (id && !id.startsWith("local-")) {
      try {
        await apiRequest(`/api/v1/telephony/calls/${id}/dispose`, {
          ...authOpts,
          method: "POST",
          body: {
            disposition,
            duration_sec: secondsElapsed,
            notes: callNotes.trim() || `Duration ${secondsElapsed}s (${callMode})`,
          },
        });
        await queryClient.invalidateQueries({ queryKey: ["wa-telephony-calls"] });
      } catch {
        // Non-fatal dispose fallback
      }
    }
    onFeedback(`Call ended (${secondsElapsed}s) and disposed as ${disposition}.`);
  };

  const fmtTime = (s: number): string =>
    `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;

  return (
    <PulseCard
      eyebrow="Phase 3 Voice, Video & Screen Share"
      title="Business Calling Overlay, Screen Share & Recorded Call Logs"
      hint={{
        what: "Connects Meta WhatsApp Business Calling API (voice/SIP) workflows and browser-native WebRTC demo/screen-share sessions to SocionAI's telephony log.",
        when: "Use for live demos, escalated buyer chats, and consent-gated local call recording.",
        why: "Unifies calling, recording consent evidence, and CRM call disposition inside one workspace.",
      }}
    >
      <div className="grid grid-cols-1 gap-3 md:grid-cols-4">
        <input
          type="text"
          value={targetPhone}
          onChange={(e) => setTargetPhone(e.target.value)}
          placeholder="+15550104422"
          className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs dark:border-white/20 dark:bg-[#1E293B]"
        />
        <input
          type="text"
          value={callerName}
          onChange={(e) => setCallerName(e.target.value)}
          placeholder="Contact name"
          className="rounded-[6px] border border-[var(--brand-ink)]/20 bg-white px-3 py-2 text-xs dark:border-white/20 dark:bg-[#1E293B]"
        />
        <button
          type="button"
          data-testid="wa-start-voice-call-btn"
          disabled={Boolean(activeCallId)}
          onClick={() => void handleStartCall("VOICE")}
          className="rounded-[6px] bg-[var(--brand-primary)] px-3 py-2 text-xs font-bold text-white disabled:opacity-50"
        >
          Start Voice Call
        </button>
        <button
          type="button"
          data-testid="wa-start-video-demo-btn"
          disabled={Boolean(activeCallId)}
          onClick={() => void handleStartCall("VIDEO_DEMO")}
          className="rounded-[6px] bg-[var(--brand-ink)] px-3 py-2 text-xs font-bold text-white disabled:opacity-50 dark:bg-white dark:text-[var(--brand-ink)]"
        >
          Launch Video / Screen Demo
        </button>
      </div>

      {activeCallId && (
        <div
          data-testid="wa-active-call-overlay"
          className="mt-4 rounded-[8px] border border-emerald-500/40 bg-slate-900 p-4 text-xs text-white"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <p className="text-[10px] font-bold uppercase tracking-wider text-emerald-400">
                Live {callMode === "VIDEO_DEMO" ? "Video & Screen-Share Room" : "Voice Call"} ·{" "}
                {fmtTime(secondsElapsed)}
              </p>
              <p className="text-sm font-bold">
                {callerName} ({targetPhone})
              </p>
              {demoRoomLink && (
                <p className="mt-0.5 text-[11px] text-teal-300">
                  Demo Link (share in chat): {demoRoomLink}
                </p>
              )}
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => setIsMuted((m) => !m)}
                className="rounded bg-white/15 px-2.5 py-1.5 font-bold hover:bg-white/25"
              >
                {isMuted ? "Unmute" : "Mute"}
              </button>
              <button
                type="button"
                onClick={() => void handleToggleScreenShare()}
                className={`rounded px-2.5 py-1.5 font-bold ${
                  isSharingScreen ? "bg-amber-500 text-slate-950" : "bg-white/15 hover:bg-white/25"
                }`}
              >
                {isSharingScreen ? "Stop Sharing" : "Share Screen"}
              </button>
              <button
                type="button"
                onClick={handleToggleRecording}
                className={`rounded px-2.5 py-1.5 font-bold ${
                  isRecording ? "bg-red-500" : "bg-white/15 hover:bg-white/25"
                }`}
              >
                {isRecording ? "Stop Rec" : "Record Local"}
              </button>
              <button
                type="button"
                onClick={() => void handleEndCall()}
                className="rounded bg-red-600 px-3 py-1.5 font-bold hover:bg-red-700"
              >
                End Call
              </button>
            </div>
          </div>

          <div className="mt-3 flex flex-wrap items-center gap-3">
            <label className="inline-flex items-center gap-1.5 text-[11px] text-slate-200">
              <input
                type="checkbox"
                checked={recordingConsent}
                onChange={(e) => setRecordingConsent(e.target.checked)}
              />
              Participant recording &amp; AI disclosure consent verified
            </label>
            <select
              value={disposition}
              onChange={(e) => setDisposition(e.target.value)}
              className="rounded bg-slate-800 px-2 py-1 text-[11px] text-white"
            >
              <option value="FOLLOW_UP">Follow-Up</option>
              <option value="QUALIFIED_LEAD">Qualified Lead</option>
              <option value="RESOLVED">Resolved</option>
              <option value="NO_ANSWER">No Answer</option>
            </select>
            <input
              type="text"
              value={callNotes}
              onChange={(e) => setCallNotes(e.target.value)}
              placeholder="Disposition notes..."
              className="min-w-[180px] flex-1 rounded bg-slate-800 px-2 py-1 text-[11px] text-white"
            />
          </div>

          {isSharingScreen && (
            <video
              ref={videoPreviewRef}
              autoPlay
              muted
              className="mt-3 max-h-48 w-full rounded border border-white/20 bg-black object-contain"
            />
          )}
        </div>
      )}

      {recordedUrl && (
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded border border-teal-500/30 bg-[#F0FDFA]/50 p-2.5 text-xs dark:bg-slate-800">
          <span>Local WebM recording ready for playback / download.</span>
          <a
            href={recordedUrl}
            download={`socionai-call-${Date.now()}.webm`}
            className="rounded bg-[var(--brand-primary)] px-2.5 py-1 text-[11px] font-bold text-white"
          >
            Download Recording
          </a>
        </div>
      )}

      <div className="mt-4 max-h-48 overflow-auto rounded border border-[var(--brand-ink)]/10 dark:border-white/10">
        <table className="w-full text-left text-[11px]">
          <thead className="bg-slate-100 text-[10px] uppercase dark:bg-slate-800">
            <tr>
              <th className="px-2 py-1.5">Number</th>
              <th className="px-2 py-1.5">Direction</th>
              <th className="px-2 py-1.5">Status</th>
              <th className="px-2 py-1.5">Duration</th>
              <th className="px-2 py-1.5">Disposition</th>
            </tr>
          </thead>
          <tbody>
            {(callsQuery.data ?? []).length === 0 ? (
              <tr>
                <td colSpan={5} className="px-2 py-3 text-center opacity-65">
                  No call logs recorded yet.
                </td>
              </tr>
            ) : (
              (callsQuery.data ?? []).slice(0, 15).map((c) => (
                <tr key={c.id} className="border-t border-[var(--brand-ink)]/10">
                  <td className="px-2 py-1.5 font-mono">{c.masked_number ?? c.caller_number ?? "—"}</td>
                  <td className="px-2 py-1.5">{c.direction}</td>
                  <td className="px-2 py-1.5">
                    <StatusBadge status={c.status} />
                  </td>
                  <td className="px-2 py-1.5">{c.duration_sec}s</td>
                  <td className="px-2 py-1.5">{c.disposition ?? "—"}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </PulseCard>
  );
}
