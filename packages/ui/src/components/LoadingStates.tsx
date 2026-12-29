"use client";

import React from "react";

export interface LoadingSpinnerProps {
  size?: "sm" | "md" | "lg";
  label?: string;
  className?: string;
}

export function LoadingSpinner({
  size = "md",
  label = "Loading",
  className = "",
}: LoadingSpinnerProps): React.ReactElement {
  const sizeClass =
    size === "sm" ? "h-4 w-4 border-2" : size === "lg" ? "h-8 w-8 border-[3px]" : "h-5 w-5 border-2";
  return (
    <span
      role="status"
      aria-label={label}
      className={`inline-block animate-spin rounded-full border-[#0F766E] border-t-transparent ${sizeClass} ${className}`}
    />
  );
}

export interface SkeletonLoaderProps {
  className?: string;
  lines?: number;
}

export function SkeletonLoader({
  className = "",
  lines = 3,
}: SkeletonLoaderProps): React.ReactElement {
  return (
    <div aria-hidden="true" className={`space-y-2.5 ${className}`}>
      {Array.from({ length: lines }).map((_, idx) => (
        <div
          key={idx}
          className={`h-4 animate-pulse rounded-[6px] bg-[#F0FDFA] dark:bg-[#241E17] ${
            idx === lines - 1 ? "w-2/3" : "w-full"
          }`}
        />
      ))}
    </div>
  );
}

export interface TableSkeletonProps {
  rows?: number;
  columns?: number;
}

export function TableSkeleton({
  rows = 5,
  columns = 5,
}: TableSkeletonProps): React.ReactElement {
  return (
    <div
      data-testid="table-skeleton"
      aria-busy="true"
      aria-label="Loading table data"
      className="w-full overflow-hidden rounded-[8px] border border-[#0F172A]/10 bg-white dark:border-white/10 dark:bg-[#0F172A]"
    >
      <div className="grid grid-cols-5 gap-3 bg-[#F0FDFA] px-4 py-3 dark:bg-[#1C1813]">
        {Array.from({ length: columns }).map((_, idx) => (
          <div key={idx} className="h-3.5 animate-pulse rounded bg-[#0F172A]/15 dark:bg-white/15" />
        ))}
      </div>
      <div className="divide-y divide-[#0F172A]/10 dark:divide-white/10">
        {Array.from({ length: rows }).map((_, rIdx) => (
          <div key={rIdx} className="grid grid-cols-5 gap-3 px-4 py-3.5">
            {Array.from({ length: columns }).map((__, cIdx) => (
              <div
                key={cIdx}
                className="h-4 animate-pulse rounded bg-[#F0FDFA]/80 dark:bg-[#241E17]"
              />
            ))}
          </div>
        ))}
      </div>
    </div>
  );
}

export interface PageLoaderProps {
  title?: string;
  subtitle?: string;
  /** Covers the viewport while a session or route is hydrating. */
  fullscreen?: boolean;
}

export function PageLoader({
  title = "Loading workspace...",
  subtitle = "Fetching latest platform telemetry",
  fullscreen = false,
}: PageLoaderProps): React.ReactElement {
  return (
    <div
      data-testid="page-loader"
      role="status"
      aria-live="polite"
      className={
        fullscreen
          ? "flex min-h-screen w-full flex-col items-center justify-center gap-3 bg-[#F0FDFA] p-8 text-center text-[#0F172A] dark:bg-[#0F172A] dark:text-white"
          : "flex min-h-[240px] flex-col items-center justify-center gap-3 rounded-[10px] border border-[#0F172A]/10 bg-white p-8 text-center dark:border-white/10 dark:bg-[#0F172A]"
      }
    >
      <LoadingSpinner size="lg" label={title} />
      <p className="text-base font-bold text-[#0F172A] dark:text-white">{title}</p>
      <p className="text-sm text-[#0F172A]/70 dark:text-white/70">{subtitle}</p>
    </div>
  );
}

export interface LoadingStateProps {
  message?: string;
  compact?: boolean;
}

export function LoadingState({
  message = "Loading records...",
  compact = false,
}: LoadingStateProps): React.ReactElement {
  return (
    <div
      data-testid="loading-state"
      role="status"
      aria-live="polite"
      className={`flex items-center justify-center gap-2.5 rounded-[8px] border border-[#0F172A]/10 bg-white text-sm font-medium text-[#0F172A] dark:border-white/10 dark:bg-[#0F172A] dark:text-white ${
        compact ? "px-4 py-4" : "px-6 py-10"
      }`}
    >
      <LoadingSpinner size="sm" label={message} />
      <span>{message}</span>
    </div>
  );
}

export interface EmptyStateProps {
  title?: string;
  description?: string;
  actionLabel?: string;
  onAction?: () => void;
}

export function EmptyState({
  title = "No records found",
  description = "Adjust your search or filters, or create a new item.",
  actionLabel,
  onAction,
}: EmptyStateProps): React.ReactElement {
  return (
    <div
      data-testid="empty-state"
      className="flex flex-col items-center justify-center gap-2.5 rounded-[10px] border border-dashed border-[#0F172A]/20 bg-[#F0FDFA]/40 px-6 py-10 text-center dark:border-white/20 dark:bg-[#1C1813]"
    >
      <p className="text-base font-bold text-[#0F172A] dark:text-white">{title}</p>
      <p className="max-w-md text-sm text-[#0F172A]/75 dark:text-white/75">{description}</p>
      {actionLabel && onAction ? (
        <button
          type="button"
          onClick={onAction}
          className="mt-2 rounded-[6px] bg-[#0F766E] px-4 py-2 text-xs font-bold uppercase tracking-wider text-white hover:bg-[#134E4A]"
        >
          {actionLabel}
        </button>
      ) : null}
    </div>
  );
}

export interface ErrorStateProps {
  title?: string;
  message?: string;
  onRetry?: () => void;
}

export function ErrorState({
  title = "Unable to load data",
  message = "An unexpected error occurred while communicating with the server.",
  onRetry,
}: ErrorStateProps): React.ReactElement {
  return (
    <div
      data-testid="error-state"
      role="alert"
      className="flex flex-col items-center justify-center gap-2 rounded-[10px] border border-[#0F766E]/40 bg-[#F0FDFA] px-6 py-8 text-center dark:border-[#0F766E]/60 dark:bg-[#1C1813]"
    >
      <p className="text-base font-bold text-[#134E4A] dark:text-[#F59E0B]">{title}</p>
      <p className="max-w-lg text-sm text-[#0F172A] dark:text-white/90">{message}</p>
      {onRetry ? (
        <button
          type="button"
          onClick={onRetry}
          data-testid="error-state-retry"
          className="mt-2 rounded-[6px] bg-[#0F172A] px-4 py-2 text-xs font-bold uppercase tracking-wider text-white hover:bg-[#0F766E] dark:bg-white dark:text-[#0F172A] dark:hover:bg-[#0F766E] dark:hover:text-white"
        >
          Retry
        </button>
      ) : null}
    </div>
  );
}
