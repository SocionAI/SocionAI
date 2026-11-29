import React from "react";
import { LoadingSpinner } from "./LoadingStates";

export interface FormFieldProps {
  id: string;
  label: string;
  required?: boolean;
  error?: string | null;
  helperText?: string;
  children: React.ReactNode;
}

export function FormField({
  id,
  label,
  required = false,
  error,
  helperText,
  children,
}: FormFieldProps): React.ReactElement {
  return (
    <div className="flex flex-col gap-1">
      <label
        htmlFor={id}
        className="text-xs font-bold uppercase tracking-wide text-[#100D08] dark:text-white"
      >
        {label}
        {required ? <span className="ml-1 text-[#E32200]">*</span> : null}
      </label>
      {children}
      {error ? (
        <p role="alert" className="text-xs font-semibold text-[#E32200]">
          {error}
        </p>
      ) : helperText ? (
        <p className="text-xs text-[#100D08]/65 dark:text-white/65">{helperText}</p>
      ) : null}
    </div>
  );
}

export interface FormSubmitButtonProps {
  label: string;
  isSubmitting?: boolean;
  disabled?: boolean;
  onClick?: () => void;
  type?: "button" | "submit";
  variant?: "primary" | "secondary" | "dark";
  testId?: string;
}

export function FormSubmitButton({
  label,
  isSubmitting = false,
  disabled = false,
  onClick,
  type = "submit",
  variant = "primary",
  testId,
}: FormSubmitButtonProps): React.ReactElement {
  const variantClasses =
    variant === "secondary"
      ? "bg-[#94122C] text-white hover:bg-[#E32200]"
      : variant === "dark"
        ? "bg-[#100D08] text-white hover:bg-[#E32200] dark:bg-white dark:text-[#100D08] dark:hover:bg-[#E32200] dark:hover:text-white"
        : "bg-[#E32200] text-white hover:bg-[#94122C]";

  return (
    <button
      type={type}
      disabled={isSubmitting || disabled}
      onClick={onClick}
      data-testid={testId}
      className={`inline-flex min-h-[40px] items-center justify-center gap-2 rounded-[6px] px-4 py-2 text-xs font-bold uppercase tracking-wider transition disabled:cursor-not-allowed disabled:opacity-50 ${variantClasses}`}
    >
      {isSubmitting ? <LoadingSpinner size="sm" label="Submitting" /> : null}
      <span>{isSubmitting ? "Processing..." : label}</span>
    </button>
  );
}

export interface FormErrorBannerProps {
  message?: string | null;
}

export function FormErrorBanner({
  message,
}: FormErrorBannerProps): React.ReactElement | null {
  if (!message) return null;
  return (
    <div
      role="alert"
      className="rounded-[8px] border border-[#E32200]/50 bg-[#FBEEDB] px-3.5 py-2.5 text-xs font-semibold text-[#94122C] dark:bg-[#1C1813] dark:text-[#FF9408]"
    >
      {message}
    </div>
  );
}
