"use client";

import type { SortDirection } from "@socion/ts-types";
import { useCallback, useEffect, useState } from "react";
import { useDebouncedSearch, type UseDebouncedSearchResult } from "./useDebouncedSearch";
import { useFilters, type FilterPrimitive, type UseFiltersResult } from "./useFilters";
import { usePagination, type UsePaginationResult } from "./usePagination";
import { useSorting, type UseSortingResult } from "./useSorting";

export interface UseTableStateOptions<TFilters extends Record<string, FilterPrimitive>> {
  initialFilters?: TFilters;
  initialSearch?: string;
  debounceMs?: number;
  initialPageSize?: number;
  defaultSortBy?: string;
  defaultSortOrder?: SortDirection;
  multiSort?: boolean;
  syncToUrl?: boolean;
}

export interface UseTableStateResult<TFilters extends Record<string, FilterPrimitive>> {
  search: UseDebouncedSearchResult;
  filters: UseFiltersResult<TFilters>;
  sorting: UseSortingResult;
  pagination: UsePaginationResult;
  setTotalItems: (total: number) => void;
  queryParams: Record<string, unknown>;
  resetAll: () => void;
}

export function useTableState<
  TFilters extends Record<string, FilterPrimitive> = Record<string, FilterPrimitive>,
>(options: UseTableStateOptions<TFilters> = {}): UseTableStateResult<TFilters> {
  const {
    initialFilters,
    initialSearch = "",
    debounceMs = 300,
    initialPageSize = 20,
    defaultSortBy = "created_at",
    defaultSortOrder = "desc",
    multiSort = false,
    syncToUrl = false,
  } = options;

  const [totalItems, setTotalItems] = useState(0);
  const pagination = usePagination({
    initialPageSize,
    totalItems,
    syncToUrl,
  });
  const search = useDebouncedSearch(initialSearch, debounceMs);

  const { resetPage } = pagination;
  const handleStateResetPage = useCallback(() => {
    resetPage();
  }, [resetPage]);

  const filters = useFilters<TFilters>({
    initialFilters,
    syncToUrl,
    onFiltersChange: handleStateResetPage,
  });

  const sorting = useSorting({
    initialSortBy: defaultSortBy,
    initialSortOrder: defaultSortOrder,
    multiColumn: multiSort,
    onSortChange: handleStateResetPage,
  });

  useEffect(() => {
    resetPage();
  }, [search.debouncedQuery, resetPage]);

  const queryParams: Record<string, unknown> = {
    page: pagination.page,
    page_size: pagination.pageSize,
    sort_by: sorting.toSortByParam(),
    sort_order: sorting.sortOrder,
    ...(search.debouncedQuery ? { search: search.debouncedQuery } : {}),
    ...filters.toQueryParams(),
  };

  const resetAll = useCallback(() => {
    search.clearSearch();
    filters.clearFilters();
    sorting.resetSorting();
    pagination.resetPage();
  }, [search, filters, sorting, pagination]);

  return {
    search,
    filters,
    sorting,
    pagination,
    setTotalItems,
    queryParams,
    resetAll,
  };
}
