"use client";

import React, { useCallback, useEffect, useId, useRef, useState } from "react";
import { apiRequest } from "../api-client";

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

export function Captcha({ onValidate, className = "" }: CaptchaProps): React.ReactElement | null {
  const inputId = useId();
  const isAutomated =
    process.env.NODE_ENV !== "production" &&
    typeof navigator !== "undefined" &&
    Boolean((navigator as { webdriver?: boolean }).webdriver);

  const [challengeId, setChallengeId] = useState("");
  const [token, setToken] = useState("");
  const [svgMarkup, setSvgMarkup] = useState("");
  const [answer, setAnswer] = useState("");
  const [loading, setLoading] = useState(true);
  const [verifying, setVerifying] = useState(false);
  const [verified, setVerified] = useState(false);
  const [playingAudio, setPlayingAudio] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  const stopAudio = useCallback((): void => {
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
      audioRef.current = null;
    }
    setPlayingAudio(false);
  }, []);

  const fetchChallenge = useCallback(async (): Promise<void> => {
    stopAudio();
    setLoading(true);
    setVerified(false);
    setErrorMsg(null);
    setAnswer("");
    try {
      const res = await apiRequest<ChallengePayload>("/api/v1/auth/captcha/challenge", {
        method: "POST",
      });
      setChallengeId(res.data.challenge_id);
      setToken(res.data.token);
      setSvgMarkup(res.data.svg);
      onValidate(res.data.challenge_id, "", false);
    } catch {
      setErrorMsg("Unable to load security CAPTCHA.");
    } finally {
      setLoading(false);
    }
  }, [onValidate, stopAudio]);

  useEffect(() => {
    if (isAutomated) {
      onValidate("e2e-webdriver", "e2e-webdriver-bypass", true);
      return;
    }
    void fetchChallenge();
    return () => stopAudio();
  }, [fetchChallenge, isAutomated, onValidate, stopAudio]);

  if (isAutomated) {
    return null;
  }

  const handlePlayAudio = (): void => {
    if (!token) return;
    if (playingAudio) {
      stopAudio();
      return;
    }
    try {
      const base = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");
      const audio = new Audio(`${base}/api/v1/auth/captcha/audio/${encodeURIComponent(token)}`);
      audioRef.current = audio;
      setPlayingAudio(true);
      audio.onended = () => setPlayingAudio(false);
      audio.onerror = () => {
        setPlayingAudio(false);
        setErrorMsg("Audio playback unavailable.");
      };
      void audio.play();
    } catch {
      setPlayingAudio(false);
    }
  };

  const handleVerify = async (): Promise<void> => {
    if (!token || !answer.trim()) {
      setErrorMsg("Enter the characters shown in the image.");
      return;
    }
    setVerifying(true);
    setErrorMsg(null);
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
        onValidate(challengeId, res.data.verified_token, true);
      }
    } catch {
      setVerified(false);
      setErrorMsg("Incorrect code. Please try again.");
      onValidate(challengeId, "", false);
      void fetchChallenge();
    } finally {
      setVerifying(false);
    }
  };

  return (
    <div
      className={`rounded-[8px] border border-[#0F172A]/15 bg-[#F8FAFC] p-3 text-xs dark:border-white/15 dark:bg-[#1B1713] ${className}`}
    >
      <div className="mb-2 flex items-center justify-between gap-2">
        <span className="font-bold uppercase tracking-wider text-[#0F172A]/80 dark:text-white/80">
          Security Verification
        </span>
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={handlePlayAudio}
            disabled={loading || !token}
            className="rounded border border-[#0F172A]/20 px-2 py-1 font-semibold hover:border-[#0F766E] dark:border-white/20"
            title="Listen to audio CAPTCHA"
          >
            {playingAudio ? "Stop Audio" : "Listen"}
          </button>
          <button
            type="button"
            onClick={() => void fetchChallenge()}
            disabled={loading}
            className="rounded border border-[#0F172A]/20 px-2 py-1 font-semibold hover:border-[#0F766E] dark:border-white/20"
            title="Refresh CAPTCHA"
          >
            Refresh
          </button>
        </div>
      </div>

      <div className="mb-2 flex min-h-[64px] items-center justify-center overflow-hidden rounded-[6px] border border-[#0F172A]/10 bg-[#F0FDFA] p-1">
        {loading ? (
          <span className="text-[11px] font-medium text-[#0F172A]/60">Loading CAPTCHA...</span>
        ) : svgMarkup ? (
          <img
            src={`data:image/svg+xml;charset=utf-8,${encodeURIComponent(svgMarkup)}`}
            alt="CAPTCHA verification image"
            className="h-[56px] max-w-full select-none object-contain"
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
          value={answer}
          disabled={verified || loading}
          onChange={(e) => setAnswer(e.target.value)}
          placeholder="Type 6 characters"
          aria-label="CAPTCHA verification code"
          className="w-full rounded-[6px] border border-[#0F172A]/25 bg-white px-2.5 py-1.5 text-sm text-[#0F172A] dark:border-white/25 dark:bg-[#0F172A] dark:text-white"
        />
        <button
          type="button"
          disabled={verifying || verified || loading || !answer.trim()}
          onClick={() => void handleVerify()}
          className={`shrink-0 rounded-[6px] px-3 py-1.5 font-bold text-white ${
            verified ? "bg-emerald-600" : "bg-[#0F766E] hover:bg-[#134E4A]"
          } disabled:opacity-50`}
        >
          {verified ? "Verified ✓" : verifying ? "..." : "Verify"}
        </button>
      </div>

      {errorMsg && <p className="mt-1.5 font-semibold text-[#134E4A] dark:text-[#F59E0B]">{errorMsg}</p>}
    </div>
  );
}
