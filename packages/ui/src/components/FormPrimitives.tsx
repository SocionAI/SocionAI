"use client";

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
        className="text-xs font-bold uppercase tracking-wide text-[#0F172A] dark:text-white"
      >
        {label}
        {required ? <span className="ml-1 text-[#0F766E]">*</span> : null}
      </label>
      {children}
      {error ? (
        <p role="alert" className="text-xs font-semibold text-[#0F766E]">
          {error}
        </p>
      ) : helperText ? (
        <p className="text-xs text-[#0F172A]/65 dark:text-white/65">{helperText}</p>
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
      ? "bg-[#134E4A] text-white hover:bg-[#0F766E]"
      : variant === "dark"
        ? "bg-[#0F172A] text-white hover:bg-[#0F766E] dark:bg-white dark:text-[#0F172A] dark:hover:bg-[#0F766E] dark:hover:text-white"
        : "bg-[#0F766E] text-white hover:bg-[#134E4A]";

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
      className="rounded-[8px] border border-[#0F766E]/50 bg-[#F0FDFA] px-3.5 py-2.5 text-xs font-semibold text-[#134E4A] dark:bg-[#1C1813] dark:text-[#F59E0B]"
    >
      {message}
    </div>
  );
}
