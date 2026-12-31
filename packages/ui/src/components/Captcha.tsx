"use client";

import React, { useCallback, useEffect, useId, useRef, useState } from "react";
import { apiRequest } from "../api-client";
import { LoadingSpinner } from "./LoadingStates";

export interface CaptchaProps {
  onValidate: (challengeId: string, verifiedToken: string, isVerified: boolean) => void;
  className?: string;
}

interface ChallengePayload {
  challenge_id: string;
  svg: string;
  prompt: string;
  token: string;
  expires_in_seconds: number;
}

const IconVolume = ({ className = "h-4 w-4" }: { className?: string }): React.ReactElement => (
  <svg
    viewBox="0 0 24 24"
    className={className}
    fill="none"
    stroke="currentColor"
    strokeWidth="2"
    strokeLinecap="round"
    strokeLinejoin="round"
    aria-hidden="true"
  >
    <polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5" />
    <path d="M15.54 8.46a5 5 0 0 1 0 7.07" />
    <path d="M19.07 4.93a10 10 0 0 1 0 14.14" />
  </svg>
);

const IconStop = ({ className = "h-4 w-4" }: { className?: string }): React.ReactElement => (
  <svg
    viewBox="0 0 24 24"
    className={className}
    fill="currentColor"
    aria-hidden="true"
  >
    <rect x="6" y="6" width="12" height="12" rx="2" />
  </svg>
);

const IconRefresh = ({ className = "h-4 w-4" }: { className?: string }): React.ReactElement => (
  <svg
    viewBox="0 0 24 24"
    className={className}
    fill="none"
    stroke="currentColor"
    strokeWidth="2"
    strokeLinecap="round"
    strokeLinejoin="round"
    aria-hidden="true"
  >
    <path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8" />
    <path d="M21 3v5h-5" />
    <path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16" />
    <path d="M8 16H3v5" />
  </svg>
);

const IconCheck = ({ className = "h-4 w-4" }: { className?: string }): React.ReactElement => (
  <svg
    viewBox="0 0 24 24"
    className={className}
    fill="none"
    stroke="currentColor"
    strokeWidth="2.5"
    strokeLinecap="round"
    strokeLinejoin="round"
    aria-hidden="true"
  >
    <path d="M20 6 9 17l-5-5" />
  </svg>
);

function formatCountdown(seconds: number): string {
  const s = Math.max(0, Math.floor(seconds));
  const mins = Math.floor(s / 60);
  const rem = s % 60;
  return `${mins}:${String(rem).padStart(2, "0")}`;
}

/**
 * Reusable, accessible SVG + Spoken Audio CAPTCHA component.
 *
 * Security guarantees:
 * - Uses opaque server-side challenge tokens (zero answer exposed in DOM or token).
 * - Sends `previous_token` on refresh so stale challenges and audio URLs are invalidated.
 * - Immediately stops and clears audio on refresh, expiration, verification, or unmount.
 * - Uses icon-only Listen/Stop and Refresh controls with accessible labels & tooltips.
 */
export function Captcha({ onValidate, className = "" }: CaptchaProps): React.ReactElement {
  const inputId = useId();
  const [challengeId, setChallengeId] = useState("");
  const [token, setToken] = useState("");
  const [svgMarkup, setSvgMarkup] = useState("");
  const [answer, setAnswer] = useState("");
  const [loading, setLoading] = useState(true);
  const [verifying, setVerifying] = useState(false);
  const [verified, setVerified] = useState(false);
  const [audioLoading, setAudioLoading] = useState(false);
  const [playingAudio, setPlayingAudio] = useState(false);
  const [remainingSeconds, setRemainingSeconds] = useState(0);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const tokenRef = useRef("");
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const audioUrlRef = useRef<string | null>(null);
  const audioAbortRef = useRef<AbortController | null>(null);

  const stopAudio = useCallback((): void => {
    if (audioAbortRef.current) {
      audioAbortRef.current.abort();
      audioAbortRef.current = null;
    }
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
      audioRef.current = null;
    }
    if (audioUrlRef.current) {
      try {
        URL.revokeObjectURL(audioUrlRef.current);
      } catch {
        // Ignore revoke errors in detached environments
      }
      audioUrlRef.current = null;
    }
    setAudioLoading(false);
    setPlayingAudio(false);
  }, []);

  const fetchChallenge = useCallback(async (): Promise<void> => {
    stopAudio();
    const previousToken = tokenRef.current || undefined;
    setLoading(true);
    setVerified(false);
    setErrorMsg(null);
    setAnswer("");
    try {
      const res = await apiRequest<ChallengePayload>("/api/v1/auth/captcha/challenge", {
        method: "POST",
        body: previousToken ? { previous_token: previousToken } : undefined,
      });
      tokenRef.current = res.data.token;
      setChallengeId(res.data.challenge_id);
      setToken(res.data.token);
      setSvgMarkup(res.data.svg);
      setRemainingSeconds(res.data.expires_in_seconds || 300);
      onValidate(res.data.challenge_id, "", false);
    } catch {
      tokenRef.current = "";
      setToken("");
      setSvgMarkup("");
      setRemainingSeconds(0);
      setErrorMsg("Unable to load security CAPTCHA. Try refreshing.");
      onValidate("", "", false);
    } finally {
      setLoading(false);
    }
  }, [onValidate, stopAudio]);

  useEffect(() => {
    void fetchChallenge();
    return () => stopAudio();
  }, [fetchChallenge, stopAudio]);

  useEffect(() => {
    if (verified || loading || remainingSeconds <= 0) return;
    const timer = window.setInterval(() => {
      setRemainingSeconds((prev) => {
        if (prev <= 1) {
          stopAudio();
          setErrorMsg("CAPTCHA expired. Please refresh for a new challenge.");
          onValidate(challengeId, "", false);
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
    return () => window.clearInterval(timer);
  }, [challengeId, loading, onValidate, remainingSeconds, stopAudio, verified]);

  const expired = !loading && !verified && token.length > 0 && remainingSeconds <= 0;

  const handlePlayAudio = async (): Promise<void> => {
    if (!token || verified || expired) return;
    if (playingAudio || audioLoading) {
      stopAudio();
      return;
    }
    stopAudio();
    setErrorMsg(null);
    setAudioLoading(true);
    const controller = new AbortController();
    audioAbortRef.current = controller;
    const activeToken = token;

    try {
      const base = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");
      const res = await fetch(
        `${base}/api/v1/auth/captcha/audio/${encodeURIComponent(activeToken)}`,
        {
          method: "GET",
          cache: "no-store",
          signal: controller.signal,
        },
      );
      if (!res.ok) {
        if (res.status === 429) {
          setErrorMsg("Too many audio replays. Please refresh the CAPTCHA.");
        } else {
          setErrorMsg("Audio expired or unavailable. Refresh the CAPTCHA and try again.");
        }
        setAudioLoading(false);
        return;
      }
      const blob = await res.blob();
      if (controller.signal.aborted || tokenRef.current !== activeToken) {
        setAudioLoading(false);
        return;
      }
      const objectUrl = URL.createObjectURL(blob);
      audioUrlRef.current = objectUrl;
      const audio = new Audio(objectUrl);
      audioRef.current = audio;
      audio.onended = () => {
        stopAudio();
      };
      audio.onerror = () => {
        stopAudio();
        setErrorMsg("Audio playback unavailable. Refresh the challenge or use another device.");
      };
      setAudioLoading(false);
      setPlayingAudio(true);
      await audio.play();
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") {
        return;
      }
      stopAudio();
      setErrorMsg("Audio playback unavailable. Refresh the challenge or check speaker settings.");
    }
  };

  const handleVerify = async (): Promise<void> => {
    if (!token || expired || !answer.trim()) {
      setErrorMsg(expired ? "CAPTCHA expired. Refresh for a new challenge." : "Enter the exact characters shown.");
      return;
    }
    setVerifying(true);
    setErrorMsg(null);
    stopAudio();
    try {
      const res = await apiRequest<{ valid: boolean; verified_token: string }>(
        "/api/v1/auth/captcha/verify",
        {
          method: "POST",
          body: { token, answer: answer.trim() },
        },
      );
      if (res.data.valid) {
        setVerified(true);
        stopAudio();
        onValidate(challengeId, res.data.verified_token, true);
      }
    } catch {
      setVerified(false);
      setErrorMsg("Incorrect code (case-sensitive). Loading a new challenge.");
      onValidate(challengeId, "", false);
      void fetchChallenge();
    } finally {
      setVerifying(false);
    }
  };

  return (
    <div
      data-testid="captcha-widget"
      className={`rounded-[10px] border border-[#CBD5E1] bg-[#F8FAFC] p-3 text-xs dark:border-[#334155] dark:bg-[#0F172A]/80 ${className}`}
    >
      <div className="mb-2 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="font-bold uppercase tracking-wider text-[#0F172A]/80 dark:text-white/80">
            Security Verification
          </span>
          {!loading && !verified && token ? (
            <span
              data-testid="captcha-timer"
              aria-live="off"
              className={`rounded-full px-1.5 py-0.5 font-mono text-[10px] font-bold ${
                expired
                  ? "bg-red-500/15 text-red-700 dark:text-red-300"
                  : remainingSeconds <= 30
                    ? "bg-amber-500/15 text-amber-700 dark:text-amber-300"
                    : "bg-[#0F766E]/10 text-[#0F766E] dark:bg-[#2DD4BF]/15 dark:text-[#2DD4BF]"
              }`}
            >
              {expired ? "Expired" : formatCountdown(remainingSeconds)}
            </span>
          ) : null}
        </div>
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            data-testid="captcha-audio-btn"
            onClick={() => void handlePlayAudio()}
            disabled={loading || verified || expired || !token}
            aria-label={
              audioLoading
                ? "Loading audio CAPTCHA"
                : playingAudio
                  ? "Stop audio CAPTCHA"
                  : "Listen to audio CAPTCHA"
            }
            aria-busy={audioLoading || undefined}
            title={playingAudio ? "Stop audio" : "Listen to exact characters"}
            className="inline-flex h-9 w-9 items-center justify-center rounded-md border border-[#CBD5E1] bg-white text-[#0F172A] transition-colors hover:border-[#0F766E] hover:text-[#0F766E] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0F766E] disabled:opacity-45 dark:border-[#334155] dark:bg-[#1E293B] dark:text-[#F8FAFC] dark:hover:border-[#2DD4BF] dark:hover:text-[#2DD4BF]"
          >
            {audioLoading ? (
              <LoadingSpinner size="sm" label="Loading audio" />
            ) : playingAudio ? (
              <IconStop className="h-4 w-4" />
            ) : (
              <IconVolume className="h-4 w-4" />
            )}
          </button>
          <button
            type="button"
            data-testid="captcha-refresh-btn"
            onClick={() => void fetchChallenge()}
            disabled={loading}
            aria-label="Refresh CAPTCHA"
            aria-busy={loading || undefined}
            title="Refresh CAPTCHA"
            className="inline-flex h-9 w-9 items-center justify-center rounded-md border border-[#CBD5E1] bg-white text-[#0F172A] transition-colors hover:border-[#0F766E] hover:text-[#0F766E] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0F766E] disabled:opacity-45 dark:border-[#334155] dark:bg-[#1E293B] dark:text-[#F8FAFC] dark:hover:border-[#2DD4BF] dark:hover:text-[#2DD4BF]"
          >
            <IconRefresh className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
          </button>
        </div>
      </div>

      <div className="mb-2 flex min-h-[64px] items-center justify-center overflow-hidden rounded-[6px] border border-[#CBD5E1]/70 bg-[#F0FDFA] p-1 dark:border-[#334155]">
        {loading ? (
          <LoadingSpinner size="sm" label="Loading CAPTCHA" />
        ) : svgMarkup ? (
          <img
            src={`data:image/svg+xml;charset=utf-8,${encodeURIComponent(svgMarkup)}`}
            alt="Security verification characters (case-sensitive)"
            className={`h-[56px] max-w-full select-none object-contain ${expired ? "opacity-40 grayscale" : ""}`}
            draggable={false}
          />
        ) : null}
      </div>

      <div className="flex items-center gap-2">
        <input
          id={inputId}
          name="captcha_code"
          type="text"
          autoComplete="off"
          spellCheck={false}
          autoCapitalize="none"
          value={answer}
          disabled={verified || loading || expired}
          onChange={(e) => setAnswer(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") {
              e.preventDefault();
              void handleVerify();
            }
          }}
          placeholder="Exact characters (case-sensitive)"
          aria-label="CAPTCHA verification code (case-sensitive)"
          className="w-full rounded-[6px] border border-[#CBD5E1] bg-white px-2.5 py-2 text-sm text-[#0F172A] focus-visible:outline-2 focus-visible:outline-[#0F766E] dark:border-[#334155] dark:bg-[#1E293B] dark:text-white"
        />
        <button
          type="button"
          data-testid="captcha-verify-btn"
          disabled={verifying || verified || loading || expired || !answer.trim()}
          onClick={() => void handleVerify()}
          aria-label={verified ? "CAPTCHA verified" : "Verify CAPTCHA"}
          className={`inline-flex min-h-9 shrink-0 items-center gap-1 rounded-[6px] px-3 py-2 font-bold text-white transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0F766E] ${
            verified ? "bg-emerald-600" : "bg-[#0F766E] hover:bg-[#115E59]"
          } disabled:opacity-50`}
        >
          {verifying ? (
            <LoadingSpinner size="sm" label="Verifying CAPTCHA" />
          ) : verified ? (
            <IconCheck className="h-4 w-4" />
          ) : (
            <span>Verify</span>
          )}
        </button>
      </div>

      {errorMsg ? (
        <p
          role="alert"
          data-testid="captcha-error"
          className="mt-1.5 font-semibold text-red-700 dark:text-amber-300"
        >
          {errorMsg}
        </p>
      ) : null}
      {verified ? (
        <p
          role="status"
          data-testid="captcha-verified-status"
          className="mt-1.5 font-semibold text-emerald-700 dark:text-emerald-300"
        >
          Verified
        </p>
      ) : null}
    </div>
  );
}
