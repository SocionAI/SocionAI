"use client";

import type { DateRangeFilterValue } from "@socion/ts-types";
import { useCallback, useEffect, useMemo, useState } from "react";

export type FilterPrimitive = string | string[] | DateRangeFilterValue | boolean | null | undefined;

export interface ActiveFilterEntry {
  key: string;
  value: string;
  rawValue: FilterPrimitive;
}

export interface UseFiltersOptions<TFilters extends Record<string, FilterPrimitive>> {
  initialFilters?: TFilters;
  syncToUrl?: boolean;
  onFiltersChange?: () => void;
}

export interface UseFiltersResult<TFilters extends Record<string, FilterPrimitive>> {
  filters: TFilters;
  setFilter: <K extends keyof TFilters>(key: K, value: TFilters[K]) => void;
  setMultipleFilters: (patch: Partial<TFilters>) => void;
  removeFilter: (key: keyof TFilters) => void;
  clearFilters: () => void;
  activeFilters: ActiveFilterEntry[];
  activeCount: number;
  toQueryParams: () => Record<string, unknown>;
}

function isEmptyFilterValue(val: FilterPrimitive): boolean {
  if (val === undefined || val === null || val === "" || val === false) return true;
  if (Array.isArray(val)) return val.length === 0;
  if (typeof val === "object") {
    return !val.from && !val.to;
  }
  return false;
}

function formatFilterValue(val: FilterPrimitive): string {
  if (Array.isArray(val)) return val.join(", ");
  if (typeof val === "object" && val !== null) {
    return `${val.from || "..."} -> ${val.to || "..."}`;
  }
  return String(val);
}

export function useFilters<TFilters extends Record<string, FilterPrimitive>>(
  options: UseFiltersOptions<TFilters> = {}
): UseFiltersResult<TFilters> {
  const { initialFilters = {} as TFilters, syncToUrl = false, onFiltersChange } = options;

  const [filters, setFilters] = useState<TFilters>(() => initialFilters);

  const setFilter = useCallback(
    <K extends keyof TFilters>(key: K, value: TFilters[K]) => {
      setFilters((prev) => ({ ...prev, [key]: value }));
      onFiltersChange?.();
    },
    [onFiltersChange]
  );

  const setMultipleFilters = useCallback(
    (patch: Partial<TFilters>) => {
      setFilters((prev) => ({ ...prev, ...patch }));
      onFiltersChange?.();
    },
    [onFiltersChange]
  );

  const removeFilter = useCallback(
    (key: keyof TFilters) => {
      setFilters((prev) => {
        const next = { ...prev };
        delete next[key];
        return next;
      });
      onFiltersChange?.();
    },
    [onFiltersChange]
  );

  const clearFilters = useCallback(() => {
    setFilters({} as TFilters);
    onFiltersChange?.();
  }, [onFiltersChange]);

  const toQueryParams = useCallback((): Record<string, unknown> => {
    const out: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(filters)) {
      if (isEmptyFilterValue(v)) continue;
      if (Array.isArray(v)) {
        out[k] = v.join(",");
      } else if (typeof v === "object" && v !== null) {
        if (v.from) out[`${k}_from`] = v.from;
        if (v.to) out[`${k}_to`] = v.to;
      } else {
        out[k] = v;
      }
    }
    return out;
  }, [filters]);

  useEffect(() => {
    if (!syncToUrl || typeof window === "undefined") return;
    try {
      const url = new URL(window.location.href);
      for (const [k, v] of Object.entries(filters)) {
        if (isEmptyFilterValue(v)) {
          url.searchParams.delete(k);
        } else if (Array.isArray(v)) {
          url.searchParams.set(k, v.join(","));
        } else if (typeof v !== "object") {
          url.searchParams.set(k, String(v));
        }
      }
      window.history.replaceState({}, "", url.toString());
    } catch {
      // Ignore non-writable location
    }
  }, [filters, syncToUrl]);

  const activeFilters = useMemo<ActiveFilterEntry[]>(() => {
    const list: ActiveFilterEntry[] = [];
    for (const [key, value] of Object.entries(filters)) {
      if (!isEmptyFilterValue(value)) {
        list.push({ key, value: formatFilterValue(value), rawValue: value });
      }
    }
    return list;
  }, [filters]);

  return {
    filters,
    setFilter,
    setMultipleFilters,
    removeFilter,
    clearFilters,
    activeFilters,
    activeCount: activeFilters.length,
    toQueryParams,
  };
}

export const useFilterQuery = useFilters;
