"use client";

import type { PaginatedResponse, PaginationMeta } from "@socion/ts-types";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { paginatedRequest, type RequestOptions } from "../api-client";
import { useTableState, type UseTableStateOptions, type UseTableStateResult } from "./useTableState";
import type { FilterPrimitive } from "./useFilters";

export interface UsePaginatedQueryOptions<
  TItem,
  TFilters extends Record<string, FilterPrimitive> = Record<string, FilterPrimitive>,
> extends UseTableStateOptions<TFilters> {
  path?: string;
  requestOptions?: Omit<RequestOptions, "query" | "signal">;
  fetcher?: (
    queryParams: Record<string, unknown>,
    signal: AbortSignal
  ) => Promise<PaginatedResponse<TItem>>;
  clientItems?: TItem[];
  clientSearchMatcher?: (item: TItem, query: string) => boolean;
  enabled?: boolean;
}

export interface UsePaginatedQueryResult<
  TItem,
  TFilters extends Record<string, FilterPrimitive> = Record<string, FilterPrimitive>,
> {
  items: TItem[];
  pagination: PaginationMeta;
  isLoading: boolean;
  isFetching: boolean;
  error: Error | null;
  refetch: () => void;
  table: UseTableStateResult<TFilters>;
}

export function usePaginatedQuery<
  TItem,
  TFilters extends Record<string, FilterPrimitive> = Record<string, FilterPrimitive>,
>(
  options: UsePaginatedQueryOptions<TItem, TFilters>
): UsePaginatedQueryResult<TItem, TFilters> {
  const {
    path,
    requestOptions,
    fetcher,
    clientItems,
    clientSearchMatcher,
    enabled = true,
    ...tableOptions
  } = options;

  const table = useTableState<TFilters>(tableOptions);
  const [serverItems, setServerItems] = useState<TItem[]>([]);
  const [serverMeta, setServerMeta] = useState<PaginationMeta>({
    page: table.pagination.page,
    page_size: table.pagination.pageSize,
    total_items: 0,
    total_pages: 0,
    has_next: false,
    has_previous: false,
  });
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [error, setError] = useState<Error | null>(null);
  const [refreshTick, setRefreshTick] = useState<number>(0);

  const clientItemsMode = Array.isArray(clientItems);
  const { setTotalItems } = table;

  const clientComputed = useMemo(() => {
    if (!clientItemsMode || !clientItems) return null;
    const q = table.search.debouncedQuery.toLowerCase();
    const filtered = q
      ? clientItems.filter((item) =>
          clientSearchMatcher
            ? clientSearchMatcher(item, q)
            : JSON.stringify(item).toLowerCase().includes(q)
        )
      : clientItems;
    const totalItems = filtered.length;
    const pageSize = table.pagination.pageSize;
    const totalPages = totalItems > 0 ? Math.ceil(totalItems / pageSize) : 0;
    const page = totalPages > 0 ? Math.min(table.pagination.page, totalPages) : 1;
    const sliced = filtered.slice((page - 1) * pageSize, page * pageSize);
    return {
      items: sliced,
      meta: {
        page,
        page_size: pageSize,
        total_items: totalItems,
        total_pages: totalPages,
        has_next: totalPages > 0 && page < totalPages,
        has_previous: page > 1 && totalPages > 0,
        sort_by: table.sorting.sortBy,
        sort_order: table.sorting.sortOrder,
      } satisfies PaginationMeta,
    };
  }, [
    clientItemsMode,
    clientItems,
    clientSearchMatcher,
    table.search.debouncedQuery,
    table.pagination.page,
    table.pagination.pageSize,
    table.sorting.sortBy,
    table.sorting.sortOrder,
  ]);

  useEffect(() => {
    if (clientComputed) {
      setTotalItems(clientComputed.meta.total_items);
    }
  }, [clientComputed, setTotalItems]);

  const queryParamsKey = JSON.stringify(table.queryParams);
  const fetcherRef = useRef(fetcher);
  fetcherRef.current = fetcher;
  const reqOptsRef = useRef(requestOptions);
  reqOptsRef.current = requestOptions;

  useEffect(() => {
    if (!enabled || clientItemsMode || (!path && !fetcherRef.current)) return;

    const controller = new AbortController();
    setIsLoading(true);
    setError(null);

    const parsedParams = JSON.parse(queryParamsKey) as Record<string, unknown>;
    const run = async (): Promise<void> => {
      try {
        const res = fetcherRef.current
          ? await fetcherRef.current(parsedParams, controller.signal)
          : await paginatedRequest<TItem>(path!, {
              ...reqOptsRef.current,
              query: parsedParams,
              signal: controller.signal,
            });
        if (!controller.signal.aborted) {
          setServerItems(res.items);
          setServerMeta(res.pagination);
          setTotalItems(res.pagination.total_items);
        }
      } catch (err) {
        if (!controller.signal.aborted) {
          setError(err instanceof Error ? err : new Error("Failed to fetch paginated records."));
        }
      } finally {
        if (!controller.signal.aborted) {
          setIsLoading(false);
        }
      }
    };

    void run();
    return () => controller.abort();
  }, [enabled, clientItemsMode, path, queryParamsKey, refreshTick, setTotalItems]);

  const refetch = useCallback(() => {
    setRefreshTick((t) => t + 1);
  }, []);

  return {
    items: clientComputed ? clientComputed.items : serverItems,
    pagination: clientComputed ? clientComputed.meta : serverMeta,
    isLoading,
    isFetching: isLoading,
    error,
    refetch,
    table,
  };
}
