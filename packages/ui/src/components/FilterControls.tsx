import type { DateRangeFilterValue, SelectOption } from "@damco/ts-types";
import React from "react";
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
