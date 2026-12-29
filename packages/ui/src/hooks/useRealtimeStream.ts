"use client";

import { useEffect, useRef, useState } from "react";

export interface RealtimeEventMessage<T = Record<string, unknown>> {
  id: string | null;
  type: string;
  data: T;
}

export interface UseRealtimeStreamOptions<T = Record<string, unknown>> {
  /** Absolute or relative SSE endpoint URL (e.g. `${apiUrl}/api/v1/realtime/events`). */
  url: string | null | undefined;
  /** Disable connection without clearing url. Defaults to true. */
  enabled?: boolean;
  /** Event names to subscribe to in addition to default messages. */
  events?: readonly string[];
  /** Callback invoked on every incoming event. */
  onEvent?: (event: RealtimeEventMessage<T>) => void;
  /** Initial reconnect delay in milliseconds (doubles up to 30s). */
  reconnectBaseMs?: number;
}

export type RealtimeConnectionStatus = "idle" | "connecting" | "connected" | "reconnecting" | "closed";

/**
 * Tenant-scoped Server-Sent Events (SSE) client hook with exponential backoff reconnect.
 * Uses cookies (`withCredentials: true`) so HttpOnly JWT sessions authenticate cleanly.
 */
export function useRealtimeStream<T = Record<string, unknown>>({
  url,
  enabled = true,
  events = [],
  onEvent,
  reconnectBaseMs = 1000,
}: UseRealtimeStreamOptions<T>): {
  status: RealtimeConnectionStatus;
  lastEvent: RealtimeEventMessage<T> | null;
} {
  const [status, setStatus] = useState<RealtimeConnectionStatus>("idle");
  const [lastEvent, setLastEvent] = useState<RealtimeEventMessage<T> | null>(null);
  const onEventRef = useRef(onEvent);
  const eventsKey = events.join(",");

  useEffect(() => {
    onEventRef.current = onEvent;
  }, [onEvent]);

  useEffect(() => {
    if (!enabled || !url || typeof EventSource === "undefined") {
      setStatus("idle");
      return;
    }

    let cancelled = false;
    let retryTimer: ReturnType<typeof setTimeout> | null = null;
    let source: EventSource | null = null;
    let attempt = 0;
    const namedEvents = eventsKey ? eventsKey.split(",").filter(Boolean) : [];

    const connect = () => {
      if (cancelled) return;
      setStatus(attempt === 0 ? "connecting" : "reconnecting");
      source = new EventSource(url, { withCredentials: true });

      const dispatch = (type: string, ev: MessageEvent) => {
        if (cancelled) return;
        let parsed: unknown = ev.data;
        try {
          parsed = JSON.parse(String(ev.data));
        } catch {
          // Leave raw string payload when event data is not JSON.
        }
        const message: RealtimeEventMessage<T> = {
          id: ev.lastEventId || null,
          type,
          data: parsed as T,
        };
        setLastEvent(message);
        onEventRef.current?.(message);
      };

      source.onopen = () => {
        attempt = 0;
        if (!cancelled) setStatus("connected");
      };

      source.addEventListener("connected", (ev) => dispatch("connected", ev as MessageEvent));
      source.addEventListener("heartbeat", (ev) => dispatch("heartbeat", ev as MessageEvent));
      for (const eventName of namedEvents) {
        if (eventName === "connected" || eventName === "heartbeat") continue;
        source.addEventListener(eventName, (ev) => dispatch(eventName, ev as MessageEvent));
      }
      source.onmessage = (ev) => dispatch("message", ev);

      source.onerror = () => {
        source?.close();
        source = null;
        if (cancelled) return;
        const delay = Math.min(reconnectBaseMs * 2 ** attempt, 30_000);
        attempt += 1;
        setStatus("reconnecting");
        retryTimer = setTimeout(connect, delay);
      };
    };

    connect();

    return () => {
      cancelled = true;
      if (retryTimer) clearTimeout(retryTimer);
      source?.close();
      setStatus("closed");
    };
  }, [url, enabled, eventsKey, reconnectBaseMs]);

  return { status, lastEvent };
}
