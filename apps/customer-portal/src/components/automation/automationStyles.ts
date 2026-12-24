/** Shared automation surfaces use the global GBS AI tokens in both themes. */
export const automationStyles = {
  panel:
    "min-w-0 rounded-[var(--gbs-radius-control)] border border-[var(--gbs-border)] bg-[var(--gbs-surface)] p-4 text-[var(--gbs-text-primary)] sm:p-6",
  muted: "text-sm text-[var(--gbs-text-secondary)]",
  input:
    "min-h-[var(--gbs-control-height)] w-full min-w-0 rounded-[var(--gbs-radius-control)] border border-[var(--gbs-border)] bg-[var(--gbs-surface)] px-3 py-2 text-sm text-[var(--gbs-text-primary)] focus-visible:[outline:var(--gbs-focus-width)_solid_var(--gbs-focus)] focus-visible:[outline-offset:var(--gbs-focus-offset)] disabled:cursor-not-allowed disabled:opacity-60",
  button:
    "inline-flex min-h-[var(--gbs-control-height)] items-center justify-center gap-2 rounded-[var(--gbs-radius-control)] border border-[var(--gbs-border)] bg-[var(--gbs-surface-secondary)] px-3 py-2 text-sm font-semibold text-[var(--gbs-text-primary)] hover:bg-[var(--gbs-surface-hover)] focus-visible:[outline:var(--gbs-focus-width)_solid_var(--gbs-focus)] focus-visible:[outline-offset:var(--gbs-focus-offset)] disabled:cursor-not-allowed disabled:opacity-60",
  primary:
    "inline-flex min-h-[var(--gbs-control-height)] items-center justify-center rounded-[var(--gbs-radius-control)] border border-[var(--gbs-primary)] bg-[var(--gbs-text-primary)] px-4 py-2 text-sm font-semibold text-[var(--gbs-surface)] hover:opacity-90 active:opacity-80 focus-visible:[outline:var(--gbs-focus-width)_solid_var(--gbs-focus)] focus-visible:[outline-offset:var(--gbs-focus-offset)] disabled:cursor-not-allowed disabled:opacity-60",
};
