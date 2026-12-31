"use client";

import React, { useState } from "react";
import { apiRequest } from "../api-client";

const IconPhone = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="h-5 w-5" aria-hidden="true">
    <path strokeLinecap="round" strokeLinejoin="round" d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7A2 2 0 0 1 22 16.92z" />
  </svg>
);
const IconClose = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="h-4 w-4" aria-hidden="true">
    <path strokeLinecap="round" strokeLinejoin="round" d="M18 6 6 18M6 6l12 12" />
  </svg>
);
const IconMute = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="h-4 w-4" aria-hidden="true">
    <path strokeLinecap="round" strokeLinejoin="round" d="m2 2 20 20M9 9v3a3 3 0 0 0 5.12 2.12M15 9.34V5a3 3 0 0 0-5.94-.6M17 16.95A7 7 0 0 1 5 12v-2m14 0v2a7 7 0 0 1-.11 1.23M12 19v3m-4 0h8" />
  </svg>
);
const IconHold = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="h-4 w-4" aria-hidden="true">
    <rect x="6" y="4" width="4" height="16" rx="1" />
    <rect x="14" y="4" width="4" height="16" rx="1" />
  </svg>
);
const IconHangup = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="h-4 w-4" aria-hidden="true">
    <path strokeLinecap="round" strokeLinejoin="round" d="M10.68 13.31a16 16 0 0 0 3.41 2.6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7 2 2 0 0 1 1.72 2v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.42 19.42 0 0 1-3.33-2.67m-2.67-3.34a19.79 19.79 0 0 1-3.07-8.63A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91M22 2 2 22" />
  </svg>
);

export interface SoftphoneDrawerProps {
  accessToken?: string | null;
  onConvertCallToLead?: (maskedNumber: string) => void;
}

export function SoftphoneDrawer({
  accessToken,
  onConvertCallToLead,
}: SoftphoneDrawerProps): React.ReactElement {
  const [open, setOpen] = useState(false);
  const [agentStatus, setAgentStatus] = useState<"ONLINE" | "PAUSE" | "BREAK" | "ACW">("ONLINE");
  const [vpnOn, setVpnOn] = useState(true);
  const [autoAnswer, setAutoAnswer] = useState(false);
  const [dialInput, setDialInput] = useState("");
  const [countryCode, setCountryCode] = useState("+91");
  const [activeCallId, setActiveCallId] = useState<string | null>(null);
  const [muted, setMuted] = useState(false);
  const [onHold, setOnHold] = useState(false);
  const [tab, setTab] = useState<"keypad" | "transfer" | "history" | "acw">("keypad");
  const [disposition, setDisposition] = useState("Answer");
  const [subDisposition, setSubDisposition] = useState("Interested");
  const [notes, setNotes] = useState("");
  const [callHistory, setCallHistory] = useState<
    Array<{ id: string; masked_number: string; status: string; disposition?: string | null }>
  >([]);
  const [feedback, setFeedback] = useState<string | null>(null);

  const updatePresence = async (next: "ONLINE" | "PAUSE" | "BREAK" | "ACW"): Promise<void> => {
    setAgentStatus(next);
    try {
      await apiRequest("/api/v1/telephony/presence", {
        method: "PUT",
        accessToken,
        body: { status: next, vpn_active: vpnOn, auto_answer: autoAnswer },
      });
      setFeedback(`Agent status: ${next}`);
    } catch {
      setFeedback(`Status updated locally (${next})`);
    }
  };

  const handleDial = async (): Promise<void> => {
    if (!dialInput.trim()) return;
    const fullNumber = `${countryCode}${dialInput.trim()}`;
    try {
      const res = await apiRequest<{ id: string; masked_number: string }>(
        "/api/v1/telephony/calls/initiate",
        {
          method: "POST",
          accessToken,
          body: { to_number: fullNumber, dial_mode: "MANUAL" },
        },
      );
      setActiveCallId(res.data.id);
      setFeedback(`Connected to ${res.data.masked_number}`);
    } catch {
      setActiveCallId(`local-${Date.now()}`);
      setFeedback(`Dialing ${fullNumber} (local sandbox)...`);
    }
  };

  const handleDisconnectAndAcw = (): void => {
    setTab("acw");
    void updatePresence("ACW");
  };

  const handleSubmitAcw = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    if (activeCallId && !activeCallId.startsWith("local-")) {
      await apiRequest(`/api/v1/telephony/calls/${activeCallId}/dispose`, {
        method: "POST",
        accessToken,
        body: { disposition, sub_disposition: subDisposition, notes, duration_sec: 45 },
      });
      const hist = await apiRequest<
        Array<{ id: string; masked_number: string; status: string; disposition?: string | null }>
      >("/api/v1/telephony/calls", { accessToken });
      setCallHistory(hist.data || []);
    }
    setActiveCallId(null);
    setNotes("");
    setTab("keypad");
    void updatePresence("ONLINE");
    setFeedback("Disposition saved.");
  };

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-label="Toggle Cloud Softphone"
        data-testid="softphone-fab"
        className="fixed bottom-[5.25rem] right-3 z-40 inline-flex h-10 w-10 items-center justify-center rounded-full bg-teal-700 text-white shadow-lg transition-transform hover:scale-105 hover:bg-teal-500 md:bottom-5 md:right-5 md:h-12 md:w-12"
      >
        <IconPhone />
      </button>

      {open && (
        <aside
          data-testid="softphone-drawer"
          className="fixed bottom-36 right-4 z-50 w-80 max-w-[calc(100vw-2rem)] rounded-2xl border border-slate-200 bg-white shadow-2xl dark:border-slate-800 dark:bg-slate-900 md:bottom-20 md:right-5"
        >
          <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3 dark:border-slate-800">
            <div className="flex items-center gap-2">
              <IconPhone />
              <span className="text-sm font-bold text-slate-900 dark:text-white">
                WebRTC Softphone
              </span>
            </div>
            <button type="button" onClick={() => setOpen(false)} aria-label="Close Softphone">
              <IconClose />
            </button>
          </div>

          {/* Agent Presence & Telephony Toggles */}
          <div className="flex flex-wrap items-center gap-1.5 border-b border-slate-100 px-3 py-2 text-[11px] font-semibold dark:border-slate-800">
            {(["ONLINE", "PAUSE", "BREAK"] as const).map((st) => (
              <button
                key={st}
                type="button"
                onClick={() => void updatePresence(st)}
                className={`rounded-md px-2 py-1 ${
                  agentStatus === st
                    ? st === "ONLINE"
                      ? "bg-emerald-600 text-white"
                      : "bg-amber-500 text-slate-950"
                    : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300"
                }`}
              >
                {st}
              </button>
            ))}
            <button
              type="button"
              onClick={() => setVpnOn((v) => !v)}
              className={`rounded-md px-2 py-1 ${vpnOn ? "bg-teal-600 text-white" : "bg-slate-100 text-slate-500"}`}
            >
              VPN
            </button>
            <button
              type="button"
              onClick={() => setAutoAnswer((v) => !v)}
              className={`rounded-md px-2 py-1 ${autoAnswer ? "bg-teal-700 text-white" : "bg-slate-100 text-slate-500"}`}
            >
              Auto
            </button>
          </div>

          <div className="p-3 space-y-3">
            {feedback && (
              <div className="rounded-md bg-slate-100 px-2.5 py-1.5 text-[11px] text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                {feedback}
              </div>
            )}

            {tab === "keypad" && (
              <div className="space-y-2.5">
                <div className="flex gap-1.5">
                  <select
                    value={countryCode}
                    onChange={(e) => setCountryCode(e.target.value)}
                    className="rounded-lg border border-slate-300 px-2 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
                  >
                    <option value="+91">+91</option>
                    <option value="+1">+1</option>
                    <option value="+44">+44</option>
                  </select>
                  <input
                    value={dialInput}
                    onChange={(e) => setDialInput(e.target.value)}
                    placeholder="Enter phone number"
                    className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-800"
                  />
                </div>
                <div className="grid grid-cols-3 gap-1.5">
                  {["1", "2", "3", "4", "5", "6", "7", "8", "9", "*", "0", "#"].map((d) => (
                    <button
                      key={d}
                      type="button"
                      onClick={() => setDialInput((prev) => prev + d)}
                      className="rounded-lg border border-slate-200 py-2 text-sm font-semibold hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800"
                    >
                      {d}
                    </button>
                  ))}
                </div>
                <div className="flex items-center justify-between gap-2 pt-1">
                  {!activeCallId ? (
                    <button
                      type="button"
                      onClick={() => void handleDial()}
                      className="flex-1 inline-flex items-center justify-center gap-1.5 rounded-lg bg-emerald-600 py-2 text-xs font-bold text-white hover:bg-emerald-500"
                    >
                      <IconPhone />
                      Call
                    </button>
                  ) : (
                    <>
                      <button
                        type="button"
                        onClick={() => setMuted((m) => !m)}
                        className={`rounded-lg border px-2.5 py-2 text-xs ${muted ? "bg-amber-100 text-amber-800" : ""}`}
                        aria-label="Mute"
                      >
                        <IconMute />
                      </button>
                      <button
                        type="button"
                        onClick={() => setOnHold((h) => !h)}
                        className={`rounded-lg border px-2.5 py-2 text-xs ${onHold ? "bg-amber-100 text-amber-800" : ""}`}
                        aria-label="Hold"
                      >
                        <IconHold />
                      </button>
                      <button
                        type="button"
                        onClick={handleDisconnectAndAcw}
                        className="flex-1 inline-flex items-center justify-center gap-1.5 rounded-lg bg-red-600 py-2 text-xs font-bold text-white hover:bg-red-500"
                      >
                        <IconHangup />
                        End & ACW
                      </button>
                    </>
                  )}
                </div>
              </div>
            )}

            {tab === "transfer" && (
              <div className="space-y-2 text-xs">
                <p className="font-semibold text-slate-700 dark:text-slate-300">
                  Live Transfer (Conference / Attended / Blind)
                </p>
                <div className="grid grid-cols-3 gap-1.5">
                  <button type="button" className="rounded-lg border px-2 py-2 font-semibold hover:bg-slate-50 dark:border-slate-700">
                    C · Conference
                  </button>
                  <button type="button" className="rounded-lg border px-2 py-2 font-semibold hover:bg-slate-50 dark:border-slate-700">
                    A · Attended
                  </button>
                  <button type="button" className="rounded-lg border px-2 py-2 font-semibold hover:bg-slate-50 dark:border-slate-700">
                    B · Blind
                  </button>
                </div>
              </div>
            )}

            {tab === "history" && (
              <div className="max-h-52 space-y-1.5 overflow-y-auto text-xs">
                {callHistory.length === 0 ? (
                  <p className="text-slate-500">No recent calls in this session.</p>
                ) : (
                  callHistory.map((c) => (
                    <div key={c.id} className="flex items-center justify-between rounded-lg border p-2 dark:border-slate-800">
                      <div>
                        <div className="font-semibold">{c.masked_number}</div>
                        <div className="text-[11px] text-slate-500">{c.disposition || c.status}</div>
                      </div>
                      {onConvertCallToLead && (
                        <button
                          type="button"
                          onClick={() => onConvertCallToLead(c.masked_number)}
                          className="rounded bg-teal-50 px-2 py-1 text-[11px] font-semibold text-teal-800"
                        >
                          + Lead
                        </button>
                      )}
                    </div>
                  ))
                )}
              </div>
            )}

            {tab === "acw" && (
              <form onSubmit={(e) => void handleSubmitAcw(e)} className="space-y-2 text-xs">
                <label className="block font-semibold">
                  Call Result
                  <select
                    value={disposition}
                    onChange={(e) => setDisposition(e.target.value)}
                    className="mt-1 w-full rounded-lg border px-2 py-1.5 dark:border-slate-700 dark:bg-slate-800"
                  >
                    <option value="Answer">Answer</option>
                    <option value="Ringing No Answer">Ringing No Answer</option>
                    <option value="Busy">Busy</option>
                    <option value="Callback Scheduled">Callback Scheduled</option>
                  </select>
                </label>
                <label className="block font-semibold">
                  Sub Result
                  <input
                    value={subDisposition}
                    onChange={(e) => setSubDisposition(e.target.value)}
                    className="mt-1 w-full rounded-lg border px-2 py-1.5 dark:border-slate-700 dark:bg-slate-800"
                  />
                </label>
                <textarea
                  rows={2}
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="Call notes..."
                  className="w-full rounded-lg border px-2 py-1.5 dark:border-slate-700 dark:bg-slate-800"
                />
                <button
                  type="submit"
                  className="w-full rounded-lg bg-teal-700 py-2 font-bold text-white hover:bg-teal-500"
                >
                  Submit Disposition
                </button>
              </form>
            )}
          </div>

          <div className="grid grid-cols-4 border-t border-slate-200 text-[11px] font-semibold dark:border-slate-800">
            <button type="button" onClick={() => setTab("keypad")} className="py-2 flex flex-col items-center gap-0.5 hover:bg-slate-50 dark:hover:bg-slate-800">
              Keypad
            </button>
            <button type="button" onClick={() => setTab("transfer")} className="py-2 flex flex-col items-center gap-0.5 hover:bg-slate-50 dark:hover:bg-slate-800">
              Transfer
            </button>
            <button type="button" onClick={() => setTab("history")} className="py-2 flex flex-col items-center gap-0.5 hover:bg-slate-50 dark:hover:bg-slate-800">
              History
            </button>
            <button type="button" onClick={() => setTab("acw")} className="py-2 flex flex-col items-center gap-0.5 hover:bg-slate-50 dark:hover:bg-slate-800">
              ACW
            </button>
          </div>
        </aside>
      )}
    </>
  );
}
