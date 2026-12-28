"use client";

import { useEffect, useRef, useState, type RefObject } from "react";

export interface UseLazyLoadOptions {
  rootMargin?: string;
  threshold?: number;
  once?: boolean;
  defaultVisible?: boolean;
}

export interface UseLazyLoadResult<T extends Element> {
  ref: RefObject<T | null>;
  isVisible: boolean;
  hasBeenVisible: boolean;
}

export function useLazyLoad<T extends Element = HTMLDivElement>(
  options: UseLazyLoadOptions = {}
): UseLazyLoadResult<T> {
  const { rootMargin = "120px", threshold = 0.05, once = true, defaultVisible = false } = options;
  const ref = useRef<T | null>(null);
  const [isVisible, setIsVisible] = useState<boolean>(defaultVisible);
  const [hasBeenVisible, setHasBeenVisible] = useState<boolean>(defaultVisible);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;

    if (typeof IntersectionObserver === "undefined") {
      setIsVisible(true);
      setHasBeenVisible(true);
      return;
    }

    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) {
            setIsVisible(true);
            setHasBeenVisible(true);
            if (once) {
              observer.disconnect();
            }
          } else if (!once) {
            setIsVisible(false);
          }
        }
      },
      { rootMargin, threshold }
    );

    observer.observe(el);
    return () => observer.disconnect();
  }, [rootMargin, threshold, once]);

  return { ref, isVisible, hasBeenVisible };
}
