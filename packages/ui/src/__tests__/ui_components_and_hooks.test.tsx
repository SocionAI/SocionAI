import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { FormField, FormSubmitButton } from "../components/FormPrimitives";
import { InfiniteScroll, LazyImage } from "../components/LazyMedia";
import { useInfiniteQuery } from "../hooks/useInfiniteQuery";
import { usePaginatedQuery } from "../hooks/usePaginatedQuery";
import { useUnsavedChangesWarning } from "../hooks/useUnsavedChangesWarning";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

async function flushMicrotasks(): Promise<void> {
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 40));
  });
}

describe("@socion/ui ConfirmDialog, LazyMedia, Forms & Remaining Hooks", () => {
  let root: Root | null = null;
  let container: HTMLDivElement | null = null;

  afterEach(() => {
    if (root) {
      act(() => {
        root?.unmount();
      });
      root = null;
    }
    if (container) {
      container.remove();
      container = null;
    }
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  function mount(node: React.ReactElement): HTMLDivElement {
    container = document.createElement("div");
    document.body.appendChild(container);
    const el = container;
    act(() => {
      root = createRoot(el);
      root.render(node);
    });
    return el;
  }

  it("ConfirmDialog handles open/close, Escape key, busy guard and action callbacks", () => {
    const onConfirm = vi.fn();
    const onCancel = vi.fn();

    const closed = mount(
      <ConfirmDialog
        open={false}
        title="Delete Post"
        description="Permanent"
        onConfirm={onConfirm}
        onCancel={onCancel}
      />
    );
    expect(closed.querySelector('[data-testid="socion-confirm-dialog"]')).toBeNull();

    act(() => {
      root!.render(
        <ConfirmDialog
          open={true}
          title="Delete Post"
          description="This action cannot be undone."
          destructive={true}
          confirmLabel="Delete Now"
          onConfirm={onConfirm}
          onCancel={onCancel}
        />
      );
    });
    expect(closed.textContent).toContain("Delete Post");
    expect(closed.textContent).toContain("This action cannot be undone.");

    act(() => {
      window.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" }));
    });
    expect(onCancel).toHaveBeenCalledTimes(1);

    act(() => {
      closed.querySelector<HTMLButtonElement>('[data-testid="confirm-dialog-confirm"]')!.click();
    });
    expect(onConfirm).toHaveBeenCalledTimes(1);

    // Busy disables buttons & suppresses Escape close
    act(() => {
      root!.render(
        <ConfirmDialog
          open={true}
          title="Delete Post"
          description="Busy state"
          busy={true}
          onConfirm={onConfirm}
          onCancel={onCancel}
        />
      );
    });
    act(() => {
      window.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" }));
    });
    expect(onCancel).toHaveBeenCalledTimes(1);
    expect(closed.textContent).toContain("Working...");
  });

  it("FormField and FormSubmitButton render validation errors and loading state", () => {
    const onClick = vi.fn();
    const el = mount(
      <form>
        <FormField id="campaign-name" label="Campaign Name" required error="Name is required">
          <input id="campaign-name" defaultValue="" />
        </FormField>
        <FormSubmitButton
          label="Save Campaign"
          isSubmitting={true}
          testId="submit-btn"
          onClick={onClick}
        />
      </form>
    );
    expect(el.textContent).toContain("Campaign Name*");
    expect(el.querySelector('[role="alert"]')?.textContent).toContain("Name is required");
    const btn = el.querySelector<HTMLButtonElement>('[data-testid="submit-btn"]')!;
    expect(btn.disabled).toBe(true);
    expect(btn.textContent).toContain("Processing...");
  });

  it("LazyImage and InfiniteScroll render fallback cleanly and load more on trigger", () => {
    vi.stubGlobal("IntersectionObserver", undefined);
    const onLoadMore = vi.fn();

    const el = mount(
      <div>
        <LazyImage src="https://cdn.example.com/hero.png" alt="Hero preview" />
        <InfiniteScroll hasMore={true} isLoading={false} onLoadMore={onLoadMore}>
          <p>Row 1</p>
        </InfiniteScroll>
      </div>
    );

    const img = el.querySelector<HTMLImageElement>("img");
    expect(img).toBeTruthy();
    expect(img?.alt).toBe("Hero preview");
    expect(onLoadMore).toHaveBeenCalled();

    act(() => {
      root!.render(
        <InfiniteScroll hasMore={false} isLoading={false} onLoadMore={onLoadMore} endMessage="End reached.">
          <p>Row 1</p>
        </InfiniteScroll>
      );
    });
    expect(el.textContent).toContain("End reached.");
  });

  it("useInfiniteQuery fetches sequential pages and supports reset", async () => {
    const fetcher = vi.fn(async (params: { page: number; page_size: number }) => ({
      items: [{ id: `item-${params.page}` }],
      pagination: {
        page: params.page,
        page_size: params.page_size,
        total_items: 2,
        total_pages: 2,
        has_next: params.page < 2,
        has_previous: params.page > 1,
      },
    }));

    function InfiniteProbe() {
      const { items, hasMore, totalItems, loadMore, reset } = useInfiniteQuery<{ id: string }>({
        fetcher,
        pageSize: 1,
      });
      return (
        <div>
          <span data-testid="items">{items.map((i) => i.id).join(",")}</span>
          <span data-testid="total">{String(totalItems)}</span>
          <button data-testid="more-btn" disabled={!hasMore} onClick={loadMore}>
            More
          </button>
          <button data-testid="reset-btn" onClick={reset}>
            Reset
          </button>
        </div>
      );
    }

    const el = mount(<InfiniteProbe />);
    await flushMicrotasks();

    expect(el.querySelector('[data-testid="items"]')?.textContent).toBe("item-1");
    expect(el.querySelector('[data-testid="total"]')?.textContent).toBe("2");

    act(() => {
      el.querySelector<HTMLButtonElement>('[data-testid="more-btn"]')!.click();
    });
    await flushMicrotasks();
    expect(el.querySelector('[data-testid="items"]')?.textContent).toBe("item-1,item-2");

    act(() => {
      el.querySelector<HTMLButtonElement>('[data-testid="reset-btn"]')!.click();
    });
    await flushMicrotasks();
    expect(fetcher).toHaveBeenCalled();
  });

  it("usePaginatedQuery filters and paginates clientItems and useUnsavedChangesWarning binds beforeunload", async () => {
    const addSpy = vi.spyOn(window, "addEventListener");
    const dataset = [
      { id: "1", title: "Alpha Launch" },
      { id: "2", title: "Beta Promo" },
      { id: "3", title: "Gamma Review" },
    ];

    function PaginatedProbe({ dirty }: { dirty: boolean }) {
      useUnsavedChangesWarning(dirty);
      const q = usePaginatedQuery({
        clientItems: dataset,
        initialPageSize: 2,
        clientSearchMatcher: (item, query) => item.title.toLowerCase().includes(query),
      });
      return (
        <div>
          <span data-testid="page-items">{q.items.map((i) => i.title).join("|")}</span>
          <span data-testid="total-pages">{String(q.pagination.total_pages)}</span>
          <button data-testid="next-page" onClick={() => q.table.pagination.setPage(2)}>
            Next
          </button>
        </div>
      );
    }

    const el = mount(<PaginatedProbe dirty={true} />);
    await flushMicrotasks();

    expect(el.querySelector('[data-testid="page-items"]')?.textContent).toBe("Alpha Launch|Beta Promo");
    expect(el.querySelector('[data-testid="total-pages"]')?.textContent).toBe("2");
    expect(addSpy.mock.calls.some((c) => c[0] === "beforeunload")).toBe(true);

    act(() => {
      el.querySelector<HTMLButtonElement>('[data-testid="next-page"]')!.click();
    });
    await flushMicrotasks();
    expect(el.querySelector('[data-testid="page-items"]')?.textContent).toBe("Gamma Review");
  });
});
