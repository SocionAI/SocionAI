import * as React from "react";
import { LoadingSpinner } from "./LoadingStates";

export type ButtonVariant =
  | "primary"
  | "secondary"
  | "ghost"
  | "outline"
  | "danger"
  | "dark"
  | "custom";
export type ButtonSize = "sm" | "md" | "lg";

export interface ButtonProps
  extends Omit<React.ButtonHTMLAttributes<HTMLButtonElement>, "className"> {
  /** Leading icon node (e.g. a Lucide icon element). */
  icon?: React.ReactNode;
  /** Optional trailing icon (e.g. chevron on menu triggers). */
  trailingIcon?: React.ReactNode;
  /** Shows a spinner and marks the button busy (aria-busy) while an action runs. */
  loading?: boolean;
  /** Accessible label announced while loading. */
  loadingLabel?: string;
  variant?: ButtonVariant;
  size?: ButtonSize;
  fullWidth?: boolean;
  className?: string;
}

const VARIANT_CLASSES: Record<ButtonVariant, string> = {
  primary:
    "bg-[#0F766E] text-white hover:bg-[#134E4A] focus-visible:outline-[#0F766E]",
  secondary:
    "bg-[#134E4A] text-white hover:bg-[#0F766E] focus-visible:outline-[#134E4A]",
  dark: "bg-[#0F172A] text-white hover:bg-[#0F766E] dark:bg-white dark:text-[#0F172A] dark:hover:bg-[#0F766E] dark:hover:text-white focus-visible:outline-[#0F172A]",
  outline:
    "border border-[#CBD5E1] text-[#0F172A] hover:border-[#0F766E] hover:text-[#0F766E] dark:border-[#334155] dark:text-white dark:hover:text-[#2DD4BF] focus-visible:outline-[#0F766E]",
  ghost:
    "text-[#0F172A] hover:bg-[#F1F5F9] dark:text-white dark:hover:bg-white/10 focus-visible:outline-[#0F766E]",
  danger:
    "bg-red-600 text-white hover:bg-red-700 focus-visible:outline-red-600",
  // Caller supplies its own background/text via className.
  custom: "",
};

const SIZE_CLASSES: Record<ButtonSize, string> = {
  sm: "min-h-9 px-2.5 py-1.5 text-xs gap-1.5",
  md: "min-h-11 px-4 py-2 text-xs gap-2",
  lg: "min-h-12 px-5 py-2.5 text-sm gap-2",
};

const ICON_SIZE_CLASSES =
  "inline-flex h-4 w-4 shrink-0 items-center justify-center [&_svg]:h-full [&_svg]:w-full";

/**
 * Shared action button with leading/trailing icon slots and a built-in
 * busy ("trigger") state. Every mutating action should route through this so
 * icons, focus rings and loading behavior stay consistent across apps.
 */
export function Button({
  icon,
  trailingIcon,
  loading = false,
  loadingLabel = "Working",
  variant = "primary",
  size = "md",
  fullWidth = false,
  className = "",
  children,
  disabled,
  type = "button",
  ...rest
}: ButtonProps): React.ReactElement {
  const isBusy = Boolean(loading);
  return (
    <button
      {...rest}
      type={type}
      disabled={disabled || isBusy}
      aria-busy={isBusy || undefined}
      data-loading={isBusy || undefined}
      className={[
        "inline-flex items-center justify-center rounded-[6px] font-bold uppercase tracking-wider",
        "transition-colors duration-150 disabled:cursor-not-allowed disabled:opacity-50",
        "focus-visible:outline-2 focus-visible:outline-offset-2",
        VARIANT_CLASSES[variant],
        SIZE_CLASSES[size],
        fullWidth ? "w-full" : "",
        className,
      ]
        .filter(Boolean)
        .join(" ")}
    >
      {icon ? (
        <span className={ICON_SIZE_CLASSES} aria-hidden="true">
          {icon}
        </span>
      ) : null}
      {isBusy ? <LoadingSpinner size="sm" label={loadingLabel} /> : null}
      {children ? <span>{children}</span> : null}
      {trailingIcon && !isBusy ? (
        <span className={ICON_SIZE_CLASSES} aria-hidden="true">
          {trailingIcon}
        </span>
      ) : null}
    </button>
  );
}

export interface IconButtonProps
  extends Omit<ButtonProps, "children" | "icon"> {
  /** Required accessible label for icon-only buttons. */
  label: string;
  icon: React.ReactNode;
}

/** Icon-only button. Requires a label for screen readers and tooltips. */
export function IconButton({
  label,
  icon,
  loading = false,
  loadingLabel = "Working",
  variant = "ghost",
  size = "md",
  className = "",
  type = "button",
  disabled,
  ...rest
}: IconButtonProps): React.ReactElement {
  const sizeClass =
    size === "sm" ? "h-9 w-9" : size === "lg" ? "h-12 w-12" : "h-11 w-11";
  return (
    <button
      {...rest}
      type={type}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      aria-label={label}
      title={label}
      className={[
        "inline-flex items-center justify-center rounded-[6px] transition-colors duration-150",
        "disabled:cursor-not-allowed disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-offset-2",
        VARIANT_CLASSES[variant],
        sizeClass,
        className,
      ]
        .filter(Boolean)
        .join(" ")}
    >
      {loading ? (
        <LoadingSpinner size="sm" label={loadingLabel} />
      ) : (
        <span
          className="inline-flex h-5 w-5 items-center justify-center [&_svg]:h-full [&_svg]:w-full"
          aria-hidden="true"
        >
          {icon}
        </span>
      )}
    </button>
  );
}