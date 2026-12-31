"use client";

import React, { useEffect, useState } from "react";

const TEXT_SCALE_KEY = "socion-ai-text-scale-v1";
const SCALES = [90, 100, 112, 125] as const;
type TextScalePct = (typeof SCALES)[number];

/**
 * Accessible AA root text scaling control persisted in localStorage.
 */
export function TextScaleToggle({ className = "" }: { className?: string }): React.ReactElement {
  const [scale, setScale] = useState<TextScalePct>(100);

  useEffect(() => {
    try {
      const saved = Number(window.localStorage.getItem(TEXT_SCALE_KEY));
      if (SCALES.includes(saved as TextScalePct)) {
        setScale(saved as TextScalePct);
      }
    } catch {
      // Ignore storage access errors.
    }
  }, []);

  useEffect(() => {
    if (typeof document === "undefined") return;
    document.documentElement.style.fontSize = `${Math.round((16 * scale) / 100)}px`;
  }, [scale]);

  const cycleScale = (): void => {
    const idx = SCALES.indexOf(scale);
    const next = SCALES[(idx + 1) % SCALES.length] ?? 100;
    setScale(next);
    try {
      window.localStorage.setItem(TEXT_SCALE_KEY, String(next));
    } catch {
      // Ignore storage write errors.
    }
  };

  const hasDisplayClass = /\b(hidden|block|flex|grid|inline-flex)\b/.test(className);

  return (
    <button
      type="button"
      data-testid="text-scale-toggle"
      onClick={cycleScale}
      title={`Adjust text size (${scale}%)`}
      aria-label={`Adjust text size, currently ${scale}%`}
      className={`${hasDisplayClass ? "" : "inline-flex "}min-h-9 items-center gap-1 rounded-[6px] border border-[#CBD5E1] bg-white px-2 text-xs font-extrabold text-[#0F172A] transition-colors hover:bg-[#F0FDFA] focus-visible:outline-2 focus-visible:outline-[#0F766E] dark:border-[#334155] dark:bg-[#111827] dark:text-[#F8FAFC] dark:hover:bg-[#1E293B] ${className}`}
    >
      <span>AA</span>
      <span className="text-[10px] font-semibold opacity-70">{scale}%</span>
    </button>
  );
}
