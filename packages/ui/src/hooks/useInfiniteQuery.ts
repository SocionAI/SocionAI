"use client";

import type { PaginatedResponse } from "@socion/ts-types";
import { useCallback, useEffect, useRef, useState } from "react";
import { paginatedRequest, type RequestOptions } from "../api-client";

export interface UseInfiniteQueryOptions<TItem> {
  path?: string;
  pageSize?: number;
  query?: Record<string, unknown>;
  requestOptions?: Omit<RequestOptions, "query" | "signal">;
  fetcher?: (
    params: { page: number; page_size: number } & Record<string, unknown>,
    signal: AbortSignal
  ) => Promise<PaginatedResponse<TItem>>;
  enabled?: boolean;
}

export interface UseInfiniteQueryResult<TItem> {
  items: TItem[];
  isLoading: boolean;
  isLoadingMore: boolean;
  hasMore: boolean;
  totalItems: number;
  error: Error | null;
  loadMore: () => void;
  reset: () => void;
}

export function useInfiniteQuery<TItem>(
  options: UseInfiniteQueryOptions<TItem>
): UseInfiniteQueryResult<TItem> {
  const { path, pageSize = 20, query = {}, requestOptions, fetcher, enabled = true } = options;

  const [items, setItems] = useState<TItem[]>([]);
  const [page, setPage] = useState<number>(1);
  const [hasMore, setHasMore] = useState<boolean>(false);
  const [totalItems, setTotalItems] = useState<number>(0);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [isLoadingMore, setIsLoadingMore] = useState<boolean>(false);
  const [error, setError] = useState<Error | null>(null);
  const [resetTick, setResetTick] = useState<number>(0);

  const queryKey = JSON.stringify(query);
  const fetcherRef = useRef(fetcher);
  fetcherRef.current = fetcher;
  const reqOptsRef = useRef(requestOptions);
  reqOptsRef.current = requestOptions;

  useEffect(() => {
    setPage(1);
    setItems([]);
  }, [queryKey, pageSize]);

  useEffect(() => {
    if (!enabled || (!path && !fetcherRef.current)) return;

    const controller = new AbortController();
    if (page === 1) {
      setIsLoading(true);
    } else {
      setIsLoadingMore(true);
    }
    setError(null);

    const parsedQuery = JSON.parse(queryKey) as Record<string, unknown>;
    const params = { ...parsedQuery, page, page_size: pageSize };

    const run = async (): Promise<void> => {
      try {
        const res = fetcherRef.current
          ? await fetcherRef.current(params, controller.signal)
          : await paginatedRequest<TItem>(path!, {
              ...reqOptsRef.current,
              query: params,
              signal: controller.signal,
            });
        if (!controller.signal.aborted) {
          setItems((prev) => (page === 1 ? res.items : [...prev, ...res.items]));
          setHasMore(res.pagination.has_next);
          setTotalItems(res.pagination.total_items);
        }
      } catch (err) {
        if (!controller.signal.aborted) {
          setError(err instanceof Error ? err : new Error("Failed to load items."));
        }
      } finally {
        if (!controller.signal.aborted) {
          setIsLoading(false);
          setIsLoadingMore(false);
        }
      }
    };

    void run();
    return () => controller.abort();
  }, [enabled, path, page, pageSize, queryKey, resetTick]);

  const loadMore = useCallback(() => {
    if (!isLoading && !isLoadingMore && hasMore) {
      setPage((p) => p + 1);
    }
  }, [isLoading, isLoadingMore, hasMore]);

  const reset = useCallback(() => {
    setPage(1);
    setItems([]);
    setResetTick((t) => t + 1);
  }, []);

  return {
    items,
    isLoading,
    isLoadingMore,
    hasMore,
    totalItems,
    error,
    loadMore,
    reset,
  };
}
