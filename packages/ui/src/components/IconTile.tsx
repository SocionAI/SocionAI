import * as React from "react";

export type IconTileTone = "blue" | "brand" | "accent" | "sky" | "violet" | "amber" | "rose";

const TONE_CLASSES: Record<IconTileTone, { tile: string; icon: string }> = {
  blue: {
    tile: "bg-gradient-to-br from-[#EFF6FF] via-[#F0F7FF] to-[#DBEAFE] dark:from-[#1E3A8A]/70 dark:via-[#1E40AF]/60 dark:to-[#1D4ED8]/50",
    icon: "text-[#1D4ED8] dark:text-[#93C5FD]",
  },
  brand: {
    tile: "bg-gradient-to-br from-[#E0F2F1] via-[#F0FDFA] to-[#CCFBF1] dark:from-[#134E4A] dark:via-[#115E59] dark:to-[#0F766E]",
    icon: "text-[#0F766E] dark:text-[#5EEAD4]",
  },
  accent: {
    tile: "bg-gradient-to-br from-[#E0E7FF] via-[#EEF2FF] to-[#C7D2FE] dark:from-[#3730A3] dark:via-[#312E81] dark:to-[#4338CA]",
    icon: "text-[#4338CA] dark:text-[#A5B4FC]",
  },
  sky: {
    tile: "bg-gradient-to-br from-[#E0F2FE] via-[#F0F9FF] to-[#BAE6FD] dark:from-[#075985] dark:via-[#0C4A6E] dark:to-[#0369A1]",
    icon: "text-[#0369A1] dark:text-[#7DD3FC]",
  },
  violet: {
    tile: "bg-gradient-to-br from-[#F3E8FF] via-[#FAF5FF] to-[#E9D5FF] dark:from-[#6B21A8] dark:via-[#581C87] dark:to-[#7E22CE]",
    icon: "text-[#7E22CE] dark:text-[#D8B4FE]",
  },
  amber: {
    tile: "bg-gradient-to-br from-[#FEF3C7] via-[#FFFBEB] to-[#FDE68A] dark:from-[#92400E] dark:via-[#78350F] dark:to-[#B45309]",
    icon: "text-[#B45309] dark:text-[#FCD34D]",
  },
  rose: {
    tile: "bg-gradient-to-br from-[#FFE4E6] via-[#FFF1F2] to-[#FECDD3] dark:from-[#9F1239] dark:via-[#881337] dark:to-[#BE123C]",
    icon: "text-[#BE123C] dark:text-[#FDA4AF]",
  },
};

export interface IconTileProps {
  /** Icon node sized for the tile (e.g. a Lucide icon with className). */
  icon: React.ReactNode;
  tone?: IconTileTone;
  /** Rendered tile edge length in CSS classes. */
  size?: "sm" | "md" | "lg";
  className?: string;
}

const SIZE_CLASSES: Record<string, string> = {
  sm: "h-10 w-10 rounded-[10px]",
  md: "h-12 w-12 rounded-[14px]",
  lg: "h-14 w-14 rounded-[16px]",
};

const ICON_BOX_CLASSES: Record<string, string> = {
  sm: "h-5 w-5",
  md: "h-6 w-6",
  lg: "h-7 w-7",
};

/**
 * Glossy 3D-style icon tile — matches the approved icon design language
 * (soft gradient tile, centered glyph, subtle inner highlight).
 */
export function IconTile({
  icon,
  tone = "blue",
  size = "md",
  className = "",
}: IconTileProps): React.ReactElement {
  const palette = TONE_CLASSES[tone];
  return (
    <span
      className={[
        "relative inline-flex shrink-0 items-center justify-center",
        "shadow-[inset_0_1px_0_rgba(255,255,255,0.55),0_2px_6px_rgba(15,23,42,0.12)]",
        "[&_svg]:h-full [&_svg]:w-full [&_svg]:drop-shadow-sm",
        SIZE_CLASSES[size],
        palette.tile,
        className,
      ]
        .filter(Boolean)
        .join(" ")}
    >
      <span
        className={[palette.icon, "flex items-center justify-center", ICON_BOX_CLASSES[size]].join(" ")}
      >
        {icon}
      </span>
    </span>
  );
}