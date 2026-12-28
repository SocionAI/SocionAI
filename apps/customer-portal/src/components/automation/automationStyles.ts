/** Shared automation surfaces use the global SocionAI tokens in both themes. */
export const automationStyles = {
  panel:
    "min-w-0 rounded-[var(--socion-radius-control)] border border-[var(--socion-border)] bg-[var(--socion-surface)] p-4 text-[var(--socion-text-primary)] sm:p-6",
  muted: "text-sm text-[var(--socion-text-secondary)]",
  input:
    "min-h-[var(--socion-control-height)] w-full min-w-0 rounded-[var(--socion-radius-control)] border border-[var(--socion-border)] bg-[var(--socion-surface)] px-3 py-2 text-sm text-[var(--socion-text-primary)] focus-visible:[outline:var(--socion-focus-width)_solid_var(--socion-focus)] focus-visible:[outline-offset:var(--socion-focus-offset)] disabled:cursor-not-allowed disabled:opacity-60",
  button:
    "inline-flex min-h-[var(--socion-control-height)] items-center justify-center gap-2 rounded-[var(--socion-radius-control)] border border-[var(--socion-border)] bg-[var(--socion-surface-secondary)] px-3 py-2 text-sm font-semibold text-[var(--socion-text-primary)] hover:bg-[var(--socion-surface-hover)] focus-visible:[outline:var(--socion-focus-width)_solid_var(--socion-focus)] focus-visible:[outline-offset:var(--socion-focus-offset)] disabled:cursor-not-allowed disabled:opacity-60",
  primary:
    "inline-flex min-h-[var(--socion-control-height)] items-center justify-center rounded-[var(--socion-radius-control)] border border-[var(--socion-primary)] bg-[var(--socion-text-primary)] px-4 py-2 text-sm font-semibold text-[var(--socion-surface)] hover:opacity-90 active:opacity-80 focus-visible:[outline:var(--socion-focus-width)_solid_var(--socion-focus)] focus-visible:[outline-offset:var(--socion-focus-offset)] disabled:cursor-not-allowed disabled:opacity-60",
};
