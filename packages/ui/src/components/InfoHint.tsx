"use client";

import React, { useEffect, useId, useRef, useState } from "react";

export interface CardHintSpec {
  what: string;
  when: string;
  why: string;
  formula?: string;
}

export interface InfoHintProps {
  hint: CardHintSpec | string;
  label?: string;
  className?: string;
  testId?: string;
}

function normalizeHint(hint: CardHintSpec | string): CardHintSpec {
  if (typeof hint === "string") {
    return {
      what: hint,
      when: "Updated automatically whenever underlying workspace data changes.",
      why: "Provides operational context for this section or metric.",
    };
  }
  return hint;
}

/**
 * Accessible (?) hint trigger and popover explaining What, When, Why, and Formula.
 * Opens on hover (desktop) or click/tap (all devices), and closes on Escape or outside click.
 */
export function InfoHint({
  hint,
  label = "Details",
  className = "",
  testId,
}: InfoHintProps): React.ReactElement {
  const [open, setOpen] = useState(false);
  const [pinned, setPinned] = useState(false);
  const containerRef = useRef<HTMLDivElement | null>(null);
  const triggerRef = useRef<HTMLButtonElement | null>(null);
  const closeTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const popoverId = useId();
  const titleId = useId();

  const spec = normalizeHint(hint);

  const clearCloseTimer = (): void => {
    if (closeTimerRef.current) {
      clearTimeout(closeTimerRef.current);
      closeTimerRef.current = null;
    }
  };

  useEffect(() => {
    if (!open) return;
    const onPointerDown = (event: MouseEvent): void => {
      if (
        containerRef.current &&
        !containerRef.current.contains(event.target as Node)
      ) {
        setOpen(false);
        setPinned(false);
      }
    };
    const onKeyDown = (event: KeyboardEvent): void => {
      if (event.key === "Escape") {
        setOpen(false);
        setPinned(false);
        triggerRef.current?.focus();
      }
    };
    document.addEventListener("mousedown", onPointerDown);
    window.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [open]);

  useEffect(() => () => clearCloseTimer(), []);

  return (
    <div
      ref={containerRef}
      className={`relative inline-flex shrink-0 items-center ${className}`}
      onMouseEnter={() => {
        clearCloseTimer();
        setOpen(true);
      }}
      onMouseLeave={() => {
        if (pinned) return;
        clearCloseTimer();
        closeTimerRef.current = setTimeout(() => setOpen(false), 120);
      }}
    >
      <button
        ref={triggerRef}
        type="button"
        data-testid={testId ?? "info-hint-trigger"}
        aria-expanded={open}
        aria-controls={open ? popoverId : undefined}
        aria-label={`About ${label}`}
        title={`About ${label}`}
        onClick={() => {
          clearCloseTimer();
          setPinned((prev) => {
            const next = !prev;
            setOpen(next);
            return next;
          });
        }}
        className="inline-flex h-6 w-6 items-center justify-center rounded-full border border-[#0F172A]/20 bg-[#F8FAFC] text-[11px] font-extrabold text-[#0F172A]/75 transition-colors hover:border-[#0F766E] hover:bg-[#F0FDFA] hover:text-[#0F766E] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0F766E] dark:border-white/20 dark:bg-[#1E293B] dark:text-white/80 dark:hover:border-[#F59E0B] dark:hover:text-[#F59E0B]"
      >
        <span aria-hidden="true">?</span>
      </button>

      {open ? (
        <div
          id={popoverId}
          role="dialog"
          aria-labelledby={titleId}
          data-testid="info-hint-popover"
          className="absolute left-0 top-full z-50 mt-2 w-[min(calc(100vw-2rem),22rem)] rounded-[10px] border border-[#0F172A]/15 bg-white p-3.5 text-left shadow-xl dark:border-white/15 dark:bg-[#090D16]"
        >
          <div className="flex items-start justify-between gap-2 border-b border-[#0F172A]/10 pb-2 dark:border-white/10">
            <h3
              id={titleId}
              className="text-xs font-extrabold tracking-wide text-[#0F172A] uppercase dark:text-white"
            >
              {label}
            </h3>
            <button
              type="button"
              aria-label={`Close ${label} details`}
              onClick={() => {
                setOpen(false);
                setPinned(false);
                triggerRef.current?.focus();
              }}
              className="inline-flex h-5 w-5 shrink-0 items-center justify-center rounded text-xs font-bold text-[#0F172A]/60 hover:bg-[#F0FDFA] hover:text-[#0F172A] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#0F766E] dark:text-white/60 dark:hover:bg-[#1E293B] dark:hover:text-white"
            >
              ×
            </button>
          </div>
          <dl className="mt-2.5 space-y-2 text-xs leading-relaxed text-[#0F172A]/85 dark:text-white/85">
            <div>
              <dt className="font-bold text-[#134E4A] dark:text-[#F59E0B]">What</dt>
              <dd>{spec.what}</dd>
            </div>
            <div>
              <dt className="font-bold text-[#134E4A] dark:text-[#F59E0B]">When</dt>
              <dd>{spec.when}</dd>
            </div>
            <div>
              <dt className="font-bold text-[#134E4A] dark:text-[#F59E0B]">Why</dt>
              <dd>{spec.why}</dd>
            </div>
            {spec.formula ? (
              <div>
                <dt className="font-bold text-[#134E4A] dark:text-[#F59E0B]">
                  Calculation / Formula
                </dt>
                <dd className="mt-1 rounded-[6px] border border-[#0F172A]/10 bg-[#F8FAFC] px-2.5 py-1.5 font-mono text-[11px] text-[#0F172A] dark:border-white/10 dark:bg-[#1E293B] dark:text-white">
                  {spec.formula}
                </dd>
              </div>
            ) : null}
          </dl>
        </div>
      ) : null}
    </div>
  );
}
