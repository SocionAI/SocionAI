"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

export const STANDARD_PAGE_SIZES = [10, 20, 50, 100] as const;

export interface UsePaginationOptions {
  initialPage?: number;
  initialPageSize?: number;
  totalItems?: number;
  syncToUrl?: boolean;
  paramPrefix?: string;
}

export interface UsePaginationResult {
  page: number;
  pageSize: number;
  totalItems: number;
  totalPages: number;
  hasNext: boolean;
  hasPrevious: boolean;
  startIndex: number;
  endIndex: number;
  setPage: (nextPage: number) => void;
  setPageSize: (nextSize: number) => void;
  goToFirst: () => void;
  goToPrevious: () => void;
  goToNext: () => void;
  goToLast: () => void;
  resetPage: () => void;
}

function readUrlNumber(key: string, fallback: number, min: number, max?: number): number {
  if (typeof window === "undefined") return fallback;
  try {
    const params = new URLSearchParams(window.location.search);
    const raw = params.get(key);
    if (!raw) return fallback;
    const parsed = Number.parseInt(raw, 10);
    if (!Number.isFinite(parsed) || parsed < min) return fallback;
    if (max !== undefined && parsed > max) return max;
    return parsed;
  } catch {
    return fallback;
  }
}

export function usePagination(options: UsePaginationOptions = {}): UsePaginationResult {
  const {
    initialPage = 1,
    initialPageSize = 20,
    totalItems = 0,
    syncToUrl = false,
    paramPrefix = "",
  } = options;

  const pageKey = `${paramPrefix}page`;
  const sizeKey = `${paramPrefix}page_size`;

  const [page, setPageState] = useState<number>(() =>
    syncToUrl ? readUrlNumber(pageKey, initialPage, 1) : initialPage
  );
  const [pageSize, setPageSizeState] = useState<number>(() =>
    syncToUrl ? readUrlNumber(sizeKey, initialPageSize, 1, 100) : initialPageSize
  );

  const totalPages = useMemo(
    () => (totalItems > 0 ? Math.ceil(totalItems / pageSize) : 0),
    [totalItems, pageSize]
  );

  useEffect(() => {
    if (!syncToUrl || typeof window === "undefined") return;
    try {
      const url = new URL(window.location.href);
      url.searchParams.set(pageKey, String(page));
      url.searchParams.set(sizeKey, String(pageSize));
      window.history.replaceState({}, "", url.toString());
    } catch {
      // Ignore read-only URL environments (e.g. jsdom opaque origins)
    }
  }, [page, pageSize, pageKey, sizeKey, syncToUrl]);

  const setPage = useCallback(
    (nextPage: number) => {
      const bounded = Math.max(1, totalPages > 0 ? Math.min(nextPage, totalPages) : nextPage);
      setPageState(bounded);
    },
    [totalPages]
  );

  const setPageSize = useCallback((nextSize: number) => {
    const bounded = Math.max(1, Math.min(100, nextSize));
    setPageSizeState(bounded);
    setPageState(1);
  }, []);

  const resetPage = useCallback(() => setPageState(1), []);
  const goToFirst = useCallback(() => setPageState(1), []);
  const goToPrevious = useCallback(() => setPageState((p) => Math.max(1, p - 1)), []);
  const goToNext = useCallback(
    () => setPageState((p) => (totalPages > 0 ? Math.min(totalPages, p + 1) : p + 1)),
    [totalPages]
  );
  const goToLast = useCallback(
    () => setPageState(totalPages > 0 ? totalPages : 1),
    [totalPages]
  );

  const startIndex = totalItems === 0 ? 0 : (page - 1) * pageSize + 1;
  const endIndex = Math.min(totalItems, page * pageSize);

  return {
    page,
    pageSize,
    totalItems,
    totalPages,
    hasNext: totalPages > 0 && page < totalPages,
    hasPrevious: page > 1 && totalPages > 0,
    startIndex,
    endIndex,
    setPage,
    setPageSize,
    goToFirst,
    goToPrevious,
    goToNext,
    goToLast,
    resetPage,
  };
}
