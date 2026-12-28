"use client";

import type { DateRangeFilterValue, SelectOption } from "@socion/ts-types";
import React, { useEffect, useId, useMemo, useRef, useState } from "react";

function ChevronIcon({ up }: { up?: boolean }): React.ReactElement {
  return (
    <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="2" className="h-4 w-4 shrink-0 opacity-60" aria-hidden="true">
      <path strokeLinecap="round" strokeLinejoin="round" d={up ? "m15 12-5-5-5 5" : "m5 8 5 5 5-5"} />
    </svg>
  );
}

function CheckIcon(): React.ReactElement {
  return (
    <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="2.2" className="h-3.5 w-3.5 shrink-0" aria-hidden="true">
      <path strokeLinecap="round" strokeLinejoin="round" d="m4.5 10.5 3.5 3.5 7.5-8" />
    </svg>
  );
}

function CloseIcon(): React.ReactElement {
  return (
    <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="2" className="h-3 w-3" aria-hidden="true">
      <path strokeLinecap="round" strokeLinejoin="round" d="m6 6 8 8M14 6l-8 8" />
    </svg>
  );
}
import type { ActiveFilterEntry } from "../hooks/useFilters";

export interface SearchInputProps {
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
  ariaLabel?: string;
  onClear?: () => void;
  className?: string;
  testId?: string;
}

export function SearchInput({
  value,
  onChange,
  placeholder = "Search records...",
  ariaLabel = "Search",
  onClear,
  className = "",
  testId = "search-input",
}: SearchInputProps): React.ReactElement {
  return (
    <div className={`relative flex items-center ${className}`}>
      <input
        type="search"
        value={value}
        aria-label={ariaLabel}
        data-testid={testId}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        className="min-h-[40px] w-full rounded-[6px] border border-[#0F172A]/20 bg-white px-3 py-2 pr-14 text-sm text-[#0F172A] placeholder:text-[#0F172A]/50 focus:border-[#0F766E] focus:outline-none dark:border-white/20 dark:bg-[#1C1813] dark:text-white dark:placeholder:text-white/50"
      />
      {value ? (
        <button
          type="button"
          onClick={() => (onClear ? onClear() : onChange(""))}
          aria-label="Clear search"
          className="absolute right-2 rounded px-2 py-0.5 text-xs font-bold text-[#134E4A] hover:bg-[#F0FDFA] dark:text-[#F59E0B] dark:hover:bg-white/10"
        >
          Clear
        </button>
      ) : null}
    </div>
  );
}

export interface FilterDropdownProps {
  label: string;
  value: string;
  options: SelectOption[];
  onChange: (value: string) => void;
  allLabel?: string;
  testId?: string;
}

export function FilterDropdown({
  label,
  value,
  options,
  onChange,
  allLabel = "All",
  testId,
}: FilterDropdownProps): React.ReactElement {
  return (
    <label className="flex flex-col gap-1 text-xs font-bold uppercase tracking-wide text-[#0F172A]/80 dark:text-white/80">
      <span>{label}</span>
      <select
        value={value}
        data-testid={testId}
        onChange={(e) => onChange(e.target.value)}
        className="min-h-[40px] rounded-[6px] border border-[#0F172A]/20 bg-white px-3 py-1.5 text-sm font-normal normal-case text-[#0F172A] focus:border-[#0F766E] focus:outline-none dark:border-white/20 dark:bg-[#1C1813] dark:text-white"
      >
        <option value="">{allLabel}</option>
        {options.map((opt) => (
          <option key={opt.value} value={opt.value} disabled={opt.disabled}>
            {opt.label}
          </option>
        ))}
      </select>
    </label>
  );
}

export interface MultiSelectFilterProps {
  label: string;
  options: SelectOption[];
  selectedValues: string[];
  onChange: (nextValues: string[]) => void;
  testId?: string;
}

export function MultiSelectFilter({
  label,
  options,
  selectedValues,
  onChange,
  testId,
}: MultiSelectFilterProps): React.ReactElement {
  const toggleValue = (val: string): void => {
    if (selectedValues.includes(val)) {
      onChange(selectedValues.filter((v) => v !== val));
    } else {
      onChange([...selectedValues, val]);
    }
  };

  return (
    <div data-testid={testId} className="flex flex-col gap-1">
      <span className="text-xs font-bold uppercase tracking-wide text-[#0F172A]/80 dark:text-white/80">
        {label}
      </span>
      <div className="flex flex-wrap gap-1.5">
        {options.map((opt) => {
          const active = selectedValues.includes(opt.value);
          return (
            <button
              key={opt.value}
              type="button"
              onClick={() => toggleValue(opt.value)}
              aria-pressed={active}
              className={`rounded-[6px] border px-2.5 py-1 text-xs font-semibold transition ${
                active
                  ? "border-[#0F766E] bg-[#0F766E] text-white"
                  : "border-[#0F172A]/20 bg-white text-[#0F172A] hover:border-[#0F766E] dark:border-white/20 dark:bg-[#1C1813] dark:text-white"
              }`}
            >
              {opt.label}
            </button>
          );
        })}
      </div>
    </div>
  );
}

export interface DateRangeFilterProps {
  label?: string;
  value: DateRangeFilterValue;
  onChange: (next: DateRangeFilterValue) => void;
}

export function DateRangeFilter({
  label = "Date Range",
  value,
  onChange,
}: DateRangeFilterProps): React.ReactElement {
  return (
    <div className="flex flex-col gap-1">
      <span className="text-xs font-bold uppercase tracking-wide text-[#0F172A]/80 dark:text-white/80">
        {label}
      </span>
      <div className="flex items-center gap-2">
        <input
          type="date"
          aria-label={`${label} From`}
          value={value.from ?? ""}
          onChange={(e) => onChange({ ...value, from: e.target.value || undefined })}
          className="min-h-[40px] rounded-[6px] border border-[#0F172A]/20 bg-white px-2.5 py-1.5 text-xs text-[#0F172A] dark:border-white/20 dark:bg-[#1C1813] dark:text-white"
        />
        <span className="text-xs text-[#0F172A]/60 dark:text-white/60">to</span>
        <input
          type="date"
          aria-label={`${label} To`}
          value={value.to ?? ""}
          onChange={(e) => onChange({ ...value, to: e.target.value || undefined })}
          className="min-h-[40px] rounded-[6px] border border-[#0F172A]/20 bg-white px-2.5 py-1.5 text-xs text-[#0F172A] dark:border-white/20 dark:bg-[#1C1813] dark:text-white"
        />
      </div>
    </div>
  );
}

export interface ActiveFilterChipsProps {
  filters: ActiveFilterEntry[];
  onRemove: (key: string) => void;
  onClearAll: () => void;
}

export function ActiveFilterChips({
  filters,
  onRemove,
  onClearAll,
}: ActiveFilterChipsProps): React.ReactElement | null {
  if (filters.length === 0) return null;
  return (
    <div data-testid="active-filter-chips" className="flex flex-wrap items-center gap-2 pt-2">
      <span className="text-xs font-bold uppercase tracking-wide text-[#0F172A]/70 dark:text-white/70">
        Active Filters:
      </span>
      {filters.map((f) => (
        <button
          key={f.key}
          type="button"
          onClick={() => onRemove(f.key)}
          className="inline-flex items-center gap-1.5 rounded-[6px] bg-[#F0FDFA] px-2.5 py-1 text-xs font-semibold text-[#0F172A] hover:bg-[#F59E0B] dark:bg-[#241E17] dark:text-white"
        >
          <span>
            {f.key}: {f.value}
          </span>
          <span aria-hidden="true" className="font-bold text-[#134E4A] dark:text-[#F59E0B]">
            x
          </span>
        </button>
      ))}
      <button
        type="button"
        onClick={onClearAll}
        data-testid="clear-all-filters"
        className="rounded-[6px] px-2.5 py-1 text-xs font-bold text-[#0F766E] hover:underline"
      >
        Clear All
      </button>
    </div>
  );
}

export interface FilterBarProps {
  children: React.ReactNode;
  activeFilters?: ActiveFilterEntry[];
  onRemoveFilter?: (key: string) => void;
  onClearAll?: () => void;
  className?: string;
}

export function FilterBar({
  children,
  activeFilters = [],
  onRemoveFilter,
  onClearAll,
  className = "",
}: FilterBarProps): React.ReactElement {
  return (
    <div
      data-testid="filter-bar"
      className={`rounded-[10px] border border-[#0F172A]/10 bg-white p-3.5 dark:border-white/10 dark:bg-[#0F172A] ${className}`}
    >
      <div className="flex flex-wrap items-end gap-3">{children}</div>
      {onRemoveFilter && onClearAll ? (
        <ActiveFilterChips
          filters={activeFilters}
          onRemove={onRemoveFilter}
          onClearAll={onClearAll}
        />
      ) : null}
    </div>
  );
}

export interface SearchableMultiSelectProps {
  label: string;
  options: SelectOption[];
  selectedValues: string[];
  onChange: (nextValues: string[]) => void;
  placeholder?: string;
  searchPlaceholder?: string;
  disabled?: boolean;
  loading?: boolean;
  error?: string | null;
  showChips?: boolean;
  testId?: string;
  className?: string;
}

/**
 * Accessible searchable multi-select dropdown with Select All, Clear, removable chips, and Escape handling.
 */
export function SearchableMultiSelect({
  label,
  options,
  selectedValues,
  onChange,
  placeholder = "All selected",
  searchPlaceholder = "Search options...",
  disabled = false,
  loading = false,
  error = null,
  showChips = true,
  testId = "searchable-multi-select",
  className = "",
}: SearchableMultiSelectProps): React.ReactElement {
  const [open, setOpen] = useState(false);
  const [search, setSearch] = useState("");
  const containerRef = useRef<HTMLDivElement | null>(null);
  const listboxId = useId();
  const searchInputId = useId();

  useEffect(() => {
    if (!open) return;
    const onPointerDown = (event: MouseEvent): void => {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setOpen(false);
      }
    };
    const onKeyDown = (event: KeyboardEvent): void => {
      if (event.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onPointerDown);
    window.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [open]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return options;
    return options.filter((o) => o.label.toLowerCase().includes(q));
  }, [options, search]);

  const toggle = (val: string): void => {
    if (selectedValues.includes(val)) {
      onChange(selectedValues.filter((v) => v !== val));
    } else {
      onChange([...selectedValues, val]);
    }
  };

  const summary =
    selectedValues.length === 0
      ? placeholder
      : selectedValues.length === 1
        ? options.find((o) => o.value === selectedValues[0])?.label ?? selectedValues[0]
        : `${selectedValues.length} selected`;

  return (
    <div ref={containerRef} className={`relative flex flex-col gap-1 ${className}`}>
      <span className="text-xs font-bold uppercase tracking-wide text-[#0F172A]/80 dark:text-white/80">
        {label}
      </span>
      <button
        type="button"
        data-testid={testId}
        disabled={disabled}
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={open ? listboxId : undefined}
        onClick={() => !disabled && setOpen((prev) => !prev)}
        className={`flex min-h-[40px] w-full items-center justify-between gap-2 rounded-[6px] border bg-white px-3 py-1.5 text-left text-sm text-[#0F172A] focus:border-[#0F766E] focus:outline-none disabled:cursor-not-allowed disabled:opacity-50 dark:bg-[#1C1813] dark:text-white ${
          error ? "border-red-500" : "border-[#0F172A]/20 dark:border-white/20"
        }`}
      >
        <span className="truncate">{loading ? "Loading options..." : summary}</span>
        {open ? <ChevronIcon up /> : <ChevronIcon />}
      </button>
      {error ? (
        <span role="alert" className="text-[11px] font-semibold text-red-600 dark:text-red-400">
          {error}
        </span>
      ) : null}
      {showChips && selectedValues.length > 0 ? (
        <div className="flex flex-wrap gap-1 pt-0.5">
          {selectedValues.map((val) => {
            const chipLabel = options.find((o) => o.value === val)?.label ?? val;
            return (
              <span
                key={val}
                className="inline-flex items-center gap-1 rounded-full bg-[#F0FDFA] px-2 py-0.5 text-[11px] font-semibold text-[#134E4A] dark:bg-teal-950/60 dark:text-teal-200"
              >
                <span className="max-w-[140px] truncate">{chipLabel}</span>
                {!disabled ? (
                  <button
                    type="button"
                    aria-label={`Remove ${chipLabel}`}
                    onClick={() => toggle(val)}
                    className="rounded-full p-0.5 hover:bg-[#0F766E]/15"
                  >
                    <CloseIcon />
                  </button>
                ) : null}
              </span>
            );
          })}
        </div>
      ) : null}

      {open ? (
        <div
          id={listboxId}
          role="listbox"
          aria-multiselectable="true"
          data-testid={`${testId}-popover`}
          className="absolute left-0 top-full z-50 mt-1 w-[min(calc(100vw-2rem),18rem)] rounded-[8px] border border-[#0F172A]/15 bg-white p-2 shadow-xl dark:border-white/15 dark:bg-[#090D16]"
        >
          <input
            id={searchInputId}
            name={`${testId}_search`}
            type="search"
            value={search}
            data-testid={`${testId}-search`}
            onChange={(e) => setSearch(e.target.value)}
            placeholder={searchPlaceholder}
            aria-label={`Search ${label}`}
            className="mb-2 min-h-9 w-full rounded-[6px] border border-[#0F172A]/20 bg-[#F8FAFC] px-2.5 text-xs text-[#0F172A] focus:border-[#0F766E] focus:outline-none dark:border-white/20 dark:bg-[#1E293B] dark:text-white"
          />
          <div className="mb-1.5 flex items-center justify-between px-1 text-[11px] font-bold">
            <button
              type="button"
              onClick={() => onChange(options.filter((o) => !o.disabled).map((o) => o.value))}
              className="text-[#0F766E] hover:underline"
            >
              Select All
            </button>
            <button
              type="button"
              onClick={() => onChange([])}
              className="text-[#0F172A]/70 hover:underline dark:text-white/70"
            >
              Clear
            </button>
          </div>
          <div className="max-h-48 space-y-0.5 overflow-y-auto">
            {filtered.length === 0 ? (
              <p className="px-2 py-2 text-xs opacity-65">No matching options.</p>
            ) : (
              filtered.map((opt) => {
                const checked = selectedValues.includes(opt.value);
                return (
                  <label
                    key={opt.value}
                    role="option"
                    aria-selected={checked}
                    className="flex min-h-8 cursor-pointer items-center gap-2 rounded-[6px] px-2 text-xs hover:bg-[#F0FDFA] dark:hover:bg-[#1E293B]"
                  >
                    <input
                      type="checkbox"
                      checked={checked}
                      disabled={opt.disabled}
                      onChange={() => toggle(opt.value)}
                      className="h-3.5 w-3.5 accent-[#0F766E]"
                    />
                    <span className="truncate">{opt.label}</span>
                  </label>
                );
              })
            )}
          </div>
        </div>
      ) : null}
    </div>
  );
}

export interface SearchableSelectProps {
  label: string;
  options: SelectOption[];
  value: string;
  onChange: (nextValue: string) => void;
  placeholder?: string;
  searchPlaceholder?: string;
  testId?: string;
  className?: string;
}

/**
 * Accessible searchable single-select dropdown with Escape handling and viewport-safe popover.
 */
export function SearchableSelect({
  label,
  options,
  value,
  onChange,
  placeholder = "Select...",
  searchPlaceholder = "Search...",
  testId = "searchable-select",
  className = "",
}: SearchableSelectProps): React.ReactElement {
  const [open, setOpen] = useState(false);
  const [search, setSearch] = useState("");
  const containerRef = useRef<HTMLDivElement | null>(null);
  const listboxId = useId();

  useEffect(() => {
    if (!open) return;
    const onPointerDown = (event: MouseEvent): void => {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setOpen(false);
      }
    };
    const onKeyDown = (event: KeyboardEvent): void => {
      if (event.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onPointerDown);
    window.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [open]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return options;
    return options.filter((o) => o.label.toLowerCase().includes(q));
  }, [options, search]);

  const activeLabel = options.find((o) => o.value === value)?.label ?? placeholder;

  return (
    <div ref={containerRef} className={`relative flex flex-col gap-1 ${className}`}>
      <span className="text-xs font-bold uppercase tracking-wide text-[#0F172A]/80 dark:text-white/80">
        {label}
      </span>
      <button
        type="button"
        data-testid={testId}
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={open ? listboxId : undefined}
        onClick={() => setOpen((prev) => !prev)}
        className="flex min-h-[40px] w-full items-center justify-between gap-2 rounded-[6px] border border-[#0F172A]/20 bg-white px-3 py-1.5 text-left text-sm text-[#0F172A] focus:border-[#0F766E] focus:outline-none dark:border-white/20 dark:bg-[#1C1813] dark:text-white"
      >
        <span className="truncate">{activeLabel}</span>
        {open ? <ChevronIcon up /> : <ChevronIcon />}
      </button>
      {open ? (
        <div
          id={listboxId}
          role="listbox"
          data-testid={`${testId}-popover`}
          className="absolute left-0 top-full z-50 mt-1 w-[min(calc(100vw-2rem),18rem)] rounded-[8px] border border-[#0F172A]/15 bg-white p-2 shadow-xl dark:border-white/15 dark:bg-[#090D16]"
        >
          <input
            id={`${listboxId}-search`}
            name={`${testId}_search`}
            type="search"
            value={search}
            data-testid={`${testId}-search`}
            onChange={(e) => setSearch(e.target.value)}
            placeholder={searchPlaceholder}
            aria-label={`Search ${label}`}
            className="mb-2 min-h-9 w-full rounded-[6px] border border-[#0F172A]/20 bg-[#F8FAFC] px-2.5 text-xs text-[#0F172A] focus:border-[#0F766E] focus:outline-none dark:border-white/20 dark:bg-[#1E293B] dark:text-white"
          />
          <div className="max-h-48 space-y-0.5 overflow-y-auto">
            {filtered.length === 0 ? (
              <p className="px-2 py-2 text-xs opacity-65">No matching options.</p>
            ) : (
              filtered.map((opt) => {
                const selected = opt.value === value;
                return (
                  <button
                    key={opt.value}
                    type="button"
                    role="option"
                    aria-selected={selected}
                    disabled={opt.disabled}
                    onClick={() => {
                      onChange(opt.value);
                      setOpen(false);
                    }}
                    className={`flex min-h-8 w-full items-center justify-between rounded-[6px] px-2 text-left text-xs ${
                      selected
                        ? "bg-[#0F766E] font-bold text-white"
                        : "hover:bg-[#F0FDFA] dark:hover:bg-[#1E293B]"
                    }`}
                  >
                    <span className="truncate">{opt.label}</span>
                    {selected ? <CheckIcon /> : null}
                  </button>
                );
              })
            )}
          </div>
        </div>
      ) : null}
    </div>
  );
}

export interface MultiSelectDropdownProps {
  label: string;
  options: SelectOption[];
  selectedValues: string[];
  onChange: (nextValues: string[]) => void;
  placeholder?: string;
  searchPlaceholder?: string;
  testId?: string;
}

/**
 * Animated multi-select dropdown with in-panel search, checkbox selection,
 * select-all / clear, and pop-in animation. For filter/search facets where
 * several values may be active at once. Form fields that store a single value
 * should keep using the single-select `FilterDropdown`.
 */
export function MultiSelectDropdown({
  label,
  options,
  selectedValues,
  onChange,
  placeholder = "Select…",
  searchPlaceholder = "Search…",
  testId,
}: MultiSelectDropdownProps): React.ReactElement {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const containerRef = useRef<HTMLDivElement | null>(null);
  const listboxId = useId();

  useEffect(() => {
    if (!open) return;
    const onPointerDown = (event: MouseEvent): void => {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setOpen(false);
        setQuery("");
      }
    };
    const onKeyDown = (event: KeyboardEvent): void => {
      if (event.key === "Escape") {
        setOpen(false);
        setQuery("");
      }
    };
    document.addEventListener("mousedown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [open]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return options;
    return options.filter((opt) => opt.label.toLowerCase().includes(q));
  }, [options, query]);

  const toggleValue = (val: string): void => {
    if (selectedValues.includes(val)) {
      onChange(selectedValues.filter((v) => v !== val));
    } else {
      onChange([...selectedValues, val]);
    }
  };

  const summary =
    selectedValues.length === 0
      ? placeholder
      : selectedValues.length === 1
        ? (options.find((o) => o.value === selectedValues[0])?.label ?? placeholder)
        : `${selectedValues.length} selected`;

  return (
    <div ref={containerRef} data-testid={testId} className="relative flex flex-col gap-1">
      <span className="text-xs font-bold uppercase tracking-wide text-[#0F172A]/80 dark:text-white/80">
        {label}
      </span>
      <button
        type="button"
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={listboxId}
        onClick={() => setOpen((cur) => !cur)}
        className={`flex min-h-[40px] w-full items-center justify-between gap-2 rounded-[6px] border bg-white px-3 py-1.5 text-left text-sm transition-colors dark:bg-[#1C1813] dark:text-white ${
          open
            ? "border-[#0F766E] ring-1 ring-[#0F766E]"
            : "border-[#0F172A]/20 hover:border-[#0F766E] dark:border-white/20"
        }`}
      >
        <span className={selectedValues.length === 0 ? "opacity-60" : ""}>{summary}</span>
        <span className={`transition-transform duration-200 ${open ? "rotate-180" : ""}`}>
          <ChevronIcon />
        </span>
      </button>

      {open ? (
        <div
          id={listboxId}
          role="listbox"
          aria-multiselectable="true"
          className="absolute left-0 right-0 top-full z-30 mt-1 origin-top overflow-hidden rounded-[8px] border border-[#0F172A]/15 bg-white shadow-lg animate-[socion-pop-in_140ms_ease-out] dark:border-white/15 dark:bg-[#1C1813]"
        >
          <div className="border-b border-[#0F172A]/10 p-2 dark:border-white/10">
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={searchPlaceholder}
              aria-label={searchPlaceholder}
              autoFocus
              className="min-h-9 w-full rounded-[6px] border border-[#0F172A]/15 bg-transparent px-2.5 text-sm text-[#0F172A] focus:border-[#0F766E] focus:outline-none dark:border-white/15 dark:text-white"
            />
          </div>

          <div className="flex items-center justify-between gap-2 border-b border-[#0F172A]/10 px-2.5 py-1.5 text-xs dark:border-white/10">
            <button
              type="button"
              onClick={() => onChange(options.map((o) => o.value))}
              className="font-semibold text-[#0F766E] hover:underline dark:text-[#2DD4BF]"
            >
              Select all
            </button>
            <button
              type="button"
              onClick={() => onChange([])}
              disabled={selectedValues.length === 0}
              className="font-semibold text-[#0F172A]/70 hover:underline disabled:opacity-40 dark:text-white/70"
            >
              Clear
            </button>
          </div>

          <ul className="max-h-60 overflow-y-auto py-1">
            {filtered.length === 0 ? (
              <li className="px-3 py-2 text-sm opacity-60">No matches</li>
            ) : (
              filtered.map((opt) => {
                const checked = selectedValues.includes(opt.value);
                return (
                  <li key={opt.value} role="option" aria-selected={checked}>
                    <button
                      type="button"
                      onClick={() => toggleValue(opt.value)}
                      disabled={opt.disabled}
                      className="flex w-full items-center gap-2.5 px-2.5 py-1.5 text-left text-sm transition-colors hover:bg-[#F0FDFA] disabled:opacity-40 dark:hover:bg-white/10"
                    >
                      <span
                        className={`inline-flex h-4 w-4 shrink-0 items-center justify-center rounded-[4px] border transition-colors ${
                          checked
                            ? "border-[#0F766E] bg-[#0F766E] text-white"
                            : "border-[#0F172A]/30 dark:border-white/30"
                        }`}
                      >
                        {checked ? <CheckIcon /> : null}
                      </span>
                      <span>{opt.label}</span>
                    </button>
                  </li>
                );
              })
            )}
          </ul>
        </div>
      ) : null}
    </div>
  );
}
