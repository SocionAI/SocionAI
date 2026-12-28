"use client";

import React from "react";
import { useLazyLoad } from "../hooks/useLazyLoad";
import { LoadingSpinner } from "./LoadingStates";

export interface LazyImageProps {
  src: string;
  alt: string;
  className?: string;
  width?: number;
  height?: number;
}

export function LazyImage({
  src,
  alt,
  className = "",
  width,
  height,
}: LazyImageProps): React.ReactElement {
  const { ref, hasBeenVisible } = useLazyLoad<HTMLDivElement>();

  return (
    <div
      ref={ref}
      className={`overflow-hidden rounded-[6px] bg-[#F0FDFA] dark:bg-[#1C1813] ${className}`}
    >
      {hasBeenVisible ? (
        <img
          src={src}
          alt={alt}
          loading="lazy"
          width={width}
          height={height}
          className="h-full w-full object-cover"
        />
      ) : (
        <div
          aria-label={`Preparing image: ${alt}`}
          className="h-full w-full min-h-[64px] animate-pulse bg-[#F0FDFA] dark:bg-[#241E17]"
        />
      )}
    </div>
  );
}

export interface InfiniteScrollProps {
  hasMore: boolean;
  isLoading: boolean;
  onLoadMore: () => void;
  children: React.ReactNode;
  endMessage?: string;
}

export function InfiniteScroll({
  hasMore,
  isLoading,
  onLoadMore,
  children,
  endMessage = "All items loaded.",
}: InfiniteScrollProps): React.ReactElement {
  const { ref, isVisible } = useLazyLoad<HTMLDivElement>({ once: false });

  React.useEffect(() => {
    if (isVisible && hasMore && !isLoading) {
      onLoadMore();
    }
  }, [isVisible, hasMore, isLoading, onLoadMore]);

  return (
    <div>
      {children}
      <div ref={ref} className="flex items-center justify-center py-4 text-xs text-[#0F172A]/70 dark:text-white/70">
        {isLoading ? (
          <span className="inline-flex items-center gap-2">
            <LoadingSpinner size="sm" label="Loading more items" />
            Loading more...
          </span>
        ) : hasMore ? (
          <button
            type="button"
            onClick={onLoadMore}
            className="rounded-[6px] border border-[#0F172A]/20 px-3 py-1.5 font-semibold hover:border-[#0F766E] dark:border-white/20"
          >
            Load more
          </button>
        ) : (
          <span>{endMessage}</span>
        )}
      </div>
    </div>
  );
}
