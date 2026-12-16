import type { DateRangeFilterValue, SelectOption } from "@damco/ts-types";
import React, { useEffect, useId, useMemo, useRef, useState } from "react";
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
        className="min-h-[40px] w-full rounded-[6px] border border-[#100D08]/20 bg-white px-3 py-2 pr-14 text-sm text-[#100D08] placeholder:text-[#100D08]/50 focus:border-[#E32200] focus:outline-none dark:border-white/20 dark:bg-[#1C1813] dark:text-white dark:placeholder:text-white/50"
      />
      {value ? (
        <button
          type="button"
          onClick={() => (onClear ? onClear() : onChange(""))}
          aria-label="Clear search"
          className="absolute right-2 rounded px-2 py-0.5 text-xs font-bold text-[#94122C] hover:bg-[#FBEEDB] dark:text-[#FF9408] dark:hover:bg-white/10"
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
    <label className="flex flex-col gap-1 text-xs font-bold uppercase tracking-wide text-[#100D08]/80 dark:text-white/80">
      <span>{label}</span>
      <select
        value={value}
        data-testid={testId}
        onChange={(e) => onChange(e.target.value)}
        className="min-h-[40px] rounded-[6px] border border-[#100D08]/20 bg-white px-3 py-1.5 text-sm font-normal normal-case text-[#100D08] focus:border-[#E32200] focus:outline-none dark:border-white/20 dark:bg-[#1C1813] dark:text-white"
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
      <span className="text-xs font-bold uppercase tracking-wide text-[#100D08]/80 dark:text-white/80">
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
                  ? "border-[#E32200] bg-[#E32200] text-white"
                  : "border-[#100D08]/20 bg-white text-[#100D08] hover:border-[#E32200] dark:border-white/20 dark:bg-[#1C1813] dark:text-white"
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
      <span className="text-xs font-bold uppercase tracking-wide text-[#100D08]/80 dark:text-white/80">
        {label}
      </span>
      <div className="flex items-center gap-2">
        <input
          type="date"
          aria-label={`${label} From`}
          value={value.from ?? ""}
          onChange={(e) => onChange({ ...value, from: e.target.value || undefined })}
          className="min-h-[40px] rounded-[6px] border border-[#100D08]/20 bg-white px-2.5 py-1.5 text-xs text-[#100D08] dark:border-white/20 dark:bg-[#1C1813] dark:text-white"
        />
        <span className="text-xs text-[#100D08]/60 dark:text-white/60">to</span>
        <input
          type="date"
          aria-label={`${label} To`}
          value={value.to ?? ""}
          onChange={(e) => onChange({ ...value, to: e.target.value || undefined })}
          className="min-h-[40px] rounded-[6px] border border-[#100D08]/20 bg-white px-2.5 py-1.5 text-xs text-[#100D08] dark:border-white/20 dark:bg-[#1C1813] dark:text-white"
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
      <span className="text-xs font-bold uppercase tracking-wide text-[#100D08]/70 dark:text-white/70">
        Active Filters:
      </span>
      {filters.map((f) => (
        <button
          key={f.key}
          type="button"
          onClick={() => onRemove(f.key)}
          className="inline-flex items-center gap-1.5 rounded-[6px] bg-[#FBEEDB] px-2.5 py-1 text-xs font-semibold text-[#100D08] hover:bg-[#FF9408] dark:bg-[#241E17] dark:text-white"
        >
          <span>
            {f.key}: {f.value}
          </span>
          <span aria-hidden="true" className="font-bold text-[#94122C] dark:text-[#FF9408]">
            x
          </span>
        </button>
      ))}
      <button
        type="button"
        onClick={onClearAll}
        data-testid="clear-all-filters"
        className="rounded-[6px] px-2.5 py-1 text-xs font-bold text-[#E32200] hover:underline"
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
      className={`rounded-[10px] border border-[#100D08]/10 bg-white p-3.5 dark:border-white/10 dark:bg-[#100D08] ${className}`}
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
  testId?: string;
  className?: string;
}

/**
 * Accessible searchable multi-select dropdown with Select All, Clear, and Escape handling.
 */
export function SearchableMultiSelect({
  label,
  options,
  selectedValues,
  onChange,
  placeholder = "All selected",
  searchPlaceholder = "Search options...",
  testId = "searchable-multi-select",
  className = "",
}: SearchableMultiSelectProps): React.ReactElement {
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
      <span className="text-xs font-bold uppercase tracking-wide text-[#100D08]/80 dark:text-white/80">
        {label}
      </span>
      <button
        type="button"
        data-testid={testId}
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={open ? listboxId : undefined}
        onClick={() => setOpen((prev) => !prev)}
        className="flex min-h-[40px] w-full items-center justify-between gap-2 rounded-[6px] border border-[#100D08]/20 bg-white px-3 py-1.5 text-left text-sm text-[#100D08] focus:border-[#E32200] focus:outline-none dark:border-white/20 dark:bg-[#1C1813] dark:text-white"
      >
        <span className="truncate">{summary}</span>
        <span aria-hidden="true" className="text-xs opacity-60">
          {open ? "▲" : "▼"}
        </span>
      </button>

      {open ? (
        <div
          id={listboxId}
          role="listbox"
          aria-multiselectable="true"
          data-testid={`${testId}-popover`}
          className="absolute left-0 top-full z-50 mt-1 w-[min(calc(100vw-2rem),18rem)] rounded-[8px] border border-[#100D08]/15 bg-white p-2 shadow-xl dark:border-white/15 dark:bg-[#181410]"
        >
          <input
            type="search"
            value={search}
            data-testid={`${testId}-search`}
            onChange={(e) => setSearch(e.target.value)}
            placeholder={searchPlaceholder}
            aria-label={`Search ${label}`}
            className="mb-2 min-h-9 w-full rounded-[6px] border border-[#100D08]/20 bg-[#FAF8F5] px-2.5 text-xs text-[#100D08] focus:border-[#E32200] focus:outline-none dark:border-white/20 dark:bg-[#26201A] dark:text-white"
          />
          <div className="mb-1.5 flex items-center justify-between px-1 text-[11px] font-bold">
            <button
              type="button"
              onClick={() => onChange(options.filter((o) => !o.disabled).map((o) => o.value))}
              className="text-[#E32200] hover:underline"
            >
              Select All
            </button>
            <button
              type="button"
              onClick={() => onChange([])}
              className="text-[#100D08]/70 hover:underline dark:text-white/70"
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
                    className="flex min-h-8 cursor-pointer items-center gap-2 rounded-[6px] px-2 text-xs hover:bg-[#FBEEDB] dark:hover:bg-[#26201A]"
                  >
                    <input
                      type="checkbox"
                      checked={checked}
                      disabled={opt.disabled}
                      onChange={() => toggle(opt.value)}
                      className="h-3.5 w-3.5 accent-[#E32200]"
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
      <span className="text-xs font-bold uppercase tracking-wide text-[#100D08]/80 dark:text-white/80">
        {label}
      </span>
      <button
        type="button"
        data-testid={testId}
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={open ? listboxId : undefined}
        onClick={() => setOpen((prev) => !prev)}
        className="flex min-h-[40px] w-full items-center justify-between gap-2 rounded-[6px] border border-[#100D08]/20 bg-white px-3 py-1.5 text-left text-sm text-[#100D08] focus:border-[#E32200] focus:outline-none dark:border-white/20 dark:bg-[#1C1813] dark:text-white"
      >
        <span className="truncate">{activeLabel}</span>
        <span aria-hidden="true" className="text-xs opacity-60">
          {open ? "▲" : "▼"}
        </span>
      </button>
      {open ? (
        <div
          id={listboxId}
          role="listbox"
          data-testid={`${testId}-popover`}
          className="absolute left-0 top-full z-50 mt-1 w-[min(calc(100vw-2rem),18rem)] rounded-[8px] border border-[#100D08]/15 bg-white p-2 shadow-xl dark:border-white/15 dark:bg-[#181410]"
        >
          <input
            type="search"
            value={search}
            data-testid={`${testId}-search`}
            onChange={(e) => setSearch(e.target.value)}
            placeholder={searchPlaceholder}
            aria-label={`Search ${label}`}
            className="mb-2 min-h-9 w-full rounded-[6px] border border-[#100D08]/20 bg-[#FAF8F5] px-2.5 text-xs text-[#100D08] focus:border-[#E32200] focus:outline-none dark:border-white/20 dark:bg-[#26201A] dark:text-white"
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
                        ? "bg-[#E32200] font-bold text-white"
                        : "hover:bg-[#FBEEDB] dark:hover:bg-[#26201A]"
                    }`}
                  >
                    <span className="truncate">{opt.label}</span>
                    {selected ? <span aria-hidden="true">✓</span> : null}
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
