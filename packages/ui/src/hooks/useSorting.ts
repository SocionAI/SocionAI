"use client";

import type { SortColumnSpec, SortDirection } from "@socion/ts-types";
import { useCallback, useMemo, useState } from "react";

export interface UseSortingOptions {
  initialSortBy?: string;
  initialSortOrder?: SortDirection;
  multiColumn?: boolean;
  onSortChange?: () => void;
}

export interface UseSortingResult {
  sortBy: string;
  sortOrder: SortDirection;
  sortColumns: SortColumnSpec[];
  toggleSort: (columnKey: string, additive?: boolean) => void;
  setSort: (columnKey: string, direction: SortDirection) => void;
  resetSorting: () => void;
  getSortDirection: (columnKey: string) => SortDirection | null;
  toSortByParam: () => string;
}

export function useSorting(options: UseSortingOptions = {}): UseSortingResult {
  const {
    initialSortBy = "created_at",
    initialSortOrder = "desc",
    multiColumn = false,
    onSortChange,
  } = options;

  const [sortColumns, setSortColumns] = useState<SortColumnSpec[]>([
    { key: initialSortBy, direction: initialSortOrder },
  ]);

  const toggleSort = useCallback(
    (columnKey: string, additive = false) => {
      setSortColumns((prev) => {
        const existing = prev.find((c) => c.key === columnKey);
        const nextDir: SortDirection = existing
          ? existing.direction === "asc"
            ? "desc"
            : "asc"
          : "asc";
        if (multiColumn && additive) {
          const rest = prev.filter((c) => c.key !== columnKey);
          return [...rest, { key: columnKey, direction: nextDir }];
        }
        return [{ key: columnKey, direction: nextDir }];
      });
      onSortChange?.();
    },
    [multiColumn, onSortChange]
  );

  const setSort = useCallback(
    (columnKey: string, direction: SortDirection) => {
      setSortColumns([{ key: columnKey, direction }]);
      onSortChange?.();
    },
    [onSortChange]
  );

  const resetSorting = useCallback(() => {
    setSortColumns([{ key: initialSortBy, direction: initialSortOrder }]);
    onSortChange?.();
  }, [initialSortBy, initialSortOrder, onSortChange]);

  const getSortDirection = useCallback(
    (columnKey: string): SortDirection | null =>
      sortColumns.find((c) => c.key === columnKey)?.direction ?? null,
    [sortColumns]
  );

  const primary = sortColumns[0] ?? { key: initialSortBy, direction: initialSortOrder };

  const toSortByParam = useCallback(() => {
    if (sortColumns.length <= 1) return primary.key;
    return sortColumns.map((c) => `${c.key}:${c.direction}`).join(",");
  }, [sortColumns, primary.key]);

  return useMemo(
    () => ({
      sortBy: primary.key,
      sortOrder: primary.direction,
      sortColumns,
      toggleSort,
      setSort,
      resetSorting,
      getSortDirection,
      toSortByParam,
    }),
    [primary, sortColumns, toggleSort, setSort, resetSorting, getSortDirection, toSortByParam]
  );
}
