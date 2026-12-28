"use client";

import { useCallback, useEffect, useState } from "react";

export interface UseDebouncedSearchResult {
  query: string;
  debouncedQuery: string;
  setQuery: (value: string) => void;
  clearSearch: () => void;
  isDebouncing: boolean;
}

export function useDebouncedSearch(
  initialValue = "",
  delayMs = 300
): UseDebouncedSearchResult {
  const [query, setQuery] = useState(initialValue);
  const [debouncedQuery, setDebouncedQuery] = useState(initialValue.trim());

  useEffect(() => {
    const trimmed = query.trim();
    if (trimmed === debouncedQuery) {
      return;
    }
    const timer = setTimeout(() => {
      setDebouncedQuery(trimmed);
    }, delayMs);
    return () => clearTimeout(timer);
  }, [query, delayMs, debouncedQuery]);

  const clearSearch = useCallback(() => {
    setQuery("");
    setDebouncedQuery("");
  }, []);

  return {
    query,
    debouncedQuery,
    setQuery,
    clearSearch,
    isDebouncing: query.trim() !== debouncedQuery,
  };
}
