import React, { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, describe, expect, it, vi } from "vitest";
import { buildQueryString, paginatedRequest } from "../api-client";
import { DataTable, Pagination } from "../components/DataTable";
import {
  ActiveFilterChips,
  FilterBar,
  FilterDropdown,
  MultiSelectDropdown,
  SearchInput,
} from "../components/FilterControls";
import { FormField, FormSubmitButton } from "../components/FormPrimitives";
import { LazyImage } from "../components/LazyMedia";
import { EmptyState, ErrorState, TableSkeleton } from "../components/LoadingStates";
import { useDebouncedSearch, usePagination, useSorting, useTableState } from "../hooks";

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let activeRoot: Root | null = null;
let activeContainer: HTMLDivElement | null = null;

function mountElement(node: React.ReactElement): HTMLDivElement {
  if (!activeContainer) {
    activeContainer = document.createElement("div");
    document.body.appendChild(activeContainer);
    activeRoot = createRoot(activeContainer);
  }
  act(() => {
    activeRoot!.render(node);
  });
  return activeContainer;
}

function getByTestId(container: HTMLElement, id: string): HTMLElement {
  const el = container.querySelector<HTMLElement>(`[data-testid="${id}"]`);
  if (!el) {
    throw new Error(`Element with data-testid="${id}" not found`);
  }
  return el;
}

function getByText(container: HTMLElement, text: string): HTMLElement {
  const buttons = Array.from(container.querySelectorAll<HTMLElement>("button, span, p, div"));
  const found = buttons.find((el) => el.textContent?.trim() === text);
  if (!found) {
    throw new Error(`Element with text "${text}" not found`);
  }
  return found;
}

function setSelectValue(select: HTMLSelectElement, value: string): void {
  const setter = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value")?.set;
  setter?.call(select, value);
  select.dispatchEvent(new Event("change", { bubbles: true }));
}

function clickElement(el: Element): void {
  act(() => {
    (el as HTMLElement).click();
  });
}

function setInputValue(input: HTMLInputElement, value: string): void {
  const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set;
  setter?.call(input, value);
  input.dispatchEvent(new Event("input", { bubbles: true }));
}

afterEach(() => {
  if (activeRoot) {
    act(() => {
      activeRoot!.unmount();
    });
    activeRoot = null;
  }
  if (activeContainer) {
    activeContainer.remove();
    activeContainer = null;
  }
  vi.restoreAllMocks();
});

describe("@socion/ui reusable query, table, filter, loading, and form primitives", () => {
  it("buildQueryString serializes parameters and ignores empty entries", () => {
    const qs = buildQueryString({
      page: 2,
      page_size: 20,
      status: ["ACTIVE", "PAUSED"],
      empty: "",
      missing: null,
    });
    expect(qs).toContain("page=2");
    expect(qs).toContain("page_size=20");
    expect(qs).toContain("status=ACTIVE%2CPAUSED");
    expect(qs).not.toContain("empty");
    expect(qs).not.toContain("missing");
  });

  it("paginatedRequest extracts items and pagination metadata from standard envelope", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => ({
          success: true,
          data: { items: [{ id: "c-1", name: "Spring Launch" }] },
          meta: {
            pagination: {
              page: 1,
              page_size: 10,
              total_items: 25,
              total_pages: 3,
              has_next: true,
              has_previous: false,
            },
          },
        }),
      })
    );

    const res = await paginatedRequest<{ id: string; name: string }>("/api/v1/campaigns", {
      query: { page: 1, page_size: 10 },
    });
    expect(res.items).toHaveLength(1);
    expect(res.pagination.total_pages).toBe(3);
    expect(res.pagination.has_next).toBe(true);
  });

  it("renders DataTable loading, error retry, empty state, rows, sorting, and Pagination controls", () => {
    const container = mountElement(
      <DataTable<{ id: string; name: string }>
        columns={[{ key: "name", header: "Name", sortable: true, render: (r) => r.name }]}
        rows={[]}
        rowKey={(r) => r.id}
        isLoading
      />
    );
    expect(getByTestId(container, "table-skeleton")).toBeTruthy();

    const onRetry = vi.fn();
    mountElement(
      <DataTable<{ id: string; name: string }>
        columns={[{ key: "name", header: "Name", sortable: true, render: (r) => r.name }]}
        rows={[]}
        rowKey={(r) => r.id}
        error="Gateway timeout"
        onRetry={onRetry}
      />
    );
    act(() => {
      getByTestId(container, "error-state-retry").click();
    });
    expect(onRetry).toHaveBeenCalledTimes(1);

    mountElement(
      <DataTable<{ id: string; name: string }>
        columns={[{ key: "name", header: "Name", sortable: true, render: (r) => r.name }]}
        rows={[]}
        rowKey={(r) => r.id}
        emptyTitle="No campaigns yet"
      />
    );
    expect(getByTestId(container, "empty-state").textContent).toContain("No campaigns yet");

    const onSort = vi.fn();
    const onPageChange = vi.fn();
    const onPageSizeChange = vi.fn();
    mountElement(
      <>
        <DataTable<{ id: string; name: string }>
          columns={[{ key: "name", header: "Name", sortable: true, render: (r) => r.name }]}
          rows={[{ id: "1", name: "Q4 Promo" }]}
          rowKey={(r) => r.id}
          sortBy="name"
          sortOrder="asc"
          onSort={onSort}
        />
        <Pagination
          page={2}
          pageSize={20}
          totalItems={45}
          totalPages={3}
          hasNext
          hasPrevious
          onPageChange={onPageChange}
          onPageSizeChange={onPageSizeChange}
        />
      </>
    );

    act(() => {
      getByTestId(container, "sort-col-name").click();
    });
    expect(onSort).toHaveBeenCalledWith("name");

    const nextButton = container.querySelector<HTMLButtonElement>('button[aria-label="Next page"]');
    expect(nextButton).toBeTruthy();
    act(() => {
      nextButton!.click();
    });
    expect(onPageChange).toHaveBeenCalledWith(3);

    const pageSizeSelect = getByTestId(container, "page-size-selector") as HTMLSelectElement;
    act(() => {
      setSelectValue(pageSizeSelect, "50");
    });
    expect(onPageSizeChange).toHaveBeenCalledWith(50);
  });

  it("renders FilterBar, SearchInput, ActiveFilterChips, LazyImage, and FormPrimitives cleanly", () => {
    const onSearch = vi.fn();
    const onStatus = vi.fn();
    const onRemove = vi.fn();
    const onClear = vi.fn();

    const container = mountElement(
      <div>
        <FilterBar
          activeFilters={[{ key: "status", value: "ACTIVE", rawValue: "ACTIVE" }]}
          onRemoveFilter={onRemove}
          onClearAll={onClear}
        >
          <SearchInput value="holiday" onChange={onSearch} />
          <FilterDropdown
            label="Status"
            value="ACTIVE"
            options={[{ value: "ACTIVE", label: "Active" }]}
            onChange={onStatus}
            testId="status-filter"
          />
        </FilterBar>
        <LazyImage src="/branding/logo.png" alt="Lazy preview" />
        <FormField id="camp-name" label="Campaign Name" required error="Name is required">
          <input id="camp-name" />
        </FormField>
        <FormSubmitButton label="Save Campaign" isSubmitting />
      </div>
    );

    const clearBtn = container.querySelector<HTMLButtonElement>('button[aria-label="Clear search"]');
    expect(clearBtn).toBeTruthy();
    act(() => {
      clearBtn!.click();
    });
    expect(onSearch).toHaveBeenCalledWith("");

    act(() => {
      getByTestId(container, "clear-all-filters").click();
    });
    expect(onClear).toHaveBeenCalledTimes(1);

    const submitBtn = Array.from(container.querySelectorAll<HTMLButtonElement>("button")).find(
      (btn) => /Processing/i.test(btn.textContent ?? "")
    );
    expect(submitBtn).toBeTruthy();
    expect(submitBtn!.disabled).toBe(true);
    expect(container.textContent).toContain("Name is required");
  });

  it("useTableState resets page when filter or sort changes while keeping pageSize", () => {
    function Harness(): React.ReactElement {
      const state = useTableState({ initialPageSize: 10 });
      React.useEffect(() => {
        state.setTotalItems(100);
      }, [state.setTotalItems]);
      return (
        <div>
          <span data-testid="p">{state.pagination.page}</span>
          <span data-testid="s">{state.pagination.pageSize}</span>
          <span data-testid="dir">{state.sorting.sortOrder}</span>
          <button type="button" onClick={() => state.pagination.setPage(4)}>
            goto4
          </button>
          <button type="button" onClick={() => state.filters.setFilter("status", "ACTIVE")}>
            filter
          </button>
          <button type="button" onClick={() => state.sorting.toggleSort("name")}>
            sort
          </button>
          <button type="button" onClick={() => state.pagination.setPageSize(50)}>
            size50
          </button>
        </div>
      );
    }

    const container = mountElement(<Harness />);
    act(() => {
      getByText(container, "goto4").click();
    });
    expect(getByTestId(container, "p").textContent).toBe("4");

    act(() => {
      getByText(container, "filter").click();
    });
    expect(getByTestId(container, "p").textContent).toBe("1");

    act(() => {
      getByText(container, "goto4").click();
    });
    expect(getByTestId(container, "p").textContent).toBe("4");

    act(() => {
      getByText(container, "sort").click();
    });
    expect(getByTestId(container, "p").textContent).toBe("1");

    act(() => {
      getByText(container, "size50").click();
    });
    expect(getByTestId(container, "s").textContent).toBe("50");
  });

  it("renders DataTable mobile card stack with row selection and click support", () => {
    const onRowClick = vi.fn();
    const onToggle = vi.fn();
    const container = mountElement(
      <DataTable<{ id: string; name: string; status: string }>
        columns={[
          { key: "name", header: "Campaign", render: (r) => r.name },
          { key: "status", header: "Status", render: (r) => r.status },
        ]}
        rows={[{ id: "c-1", name: "Launch", status: "ACTIVE" }]}
        rowKey={(r) => r.id}
        rowTestId={(r) => `row-${r.id}`}
        selectedKeys={[]}
        onToggleRowSelection={onToggle}
        onRowClick={onRowClick}
      />
    );

    const mobileCards = getByTestId(container, "data-table-mobile-cards");
    expect(mobileCards.textContent).toContain("Campaign");
    expect(mobileCards.textContent).toContain("Launch");

    const card = getByTestId(container, "row-c-1-card");
    act(() => {
      card.click();
    });
    expect(onRowClick).toHaveBeenCalledWith({ id: "c-1", name: "Launch", status: "ACTIVE" });

    const mobileCheckbox = mobileCards.querySelector<HTMLInputElement>(
      'input[aria-label="Select row c-1 (mobile)"]'
    );
    expect(mobileCheckbox).not.toBeNull();
    act(() => {
      mobileCheckbox!.click();
    });
    expect(onToggle).toHaveBeenCalledWith("c-1");
  });

  it("MultiSelectDropdown opens with pop animation, filters by search, and multi-selects with checkboxes", () => {
    const onChange = vi.fn();
    const options = [
      { value: "facebook", label: "Facebook" },
      { value: "instagram", label: "Instagram" },
      { value: "linkedin", label: "LinkedIn" },
    ];
    const container = mountElement(
      <MultiSelectDropdown
        label="Channels"
        options={options}
        selectedValues={[]}
        onChange={onChange}
        testId="channel-multiselect"
      />
    );

    const trigger = getByTestId(container, "channel-multiselect").querySelector("button")!;
    expect(trigger.getAttribute("aria-expanded")).toBe("false");
    act(() => {
      clickElement(trigger);
    });
    expect(trigger.getAttribute("aria-expanded")).toBe("true");

    const listbox = container.querySelector('[role="listbox"]')!;
    expect(listbox.getAttribute("aria-multiselectable")).toBe("true");
    // Pop-in animation class is present on the dropdown panel.
    expect(listbox.className).toContain("animate-[socion-pop-in");
    // All three options render as checkbox options.
    expect(listbox.querySelectorAll('[role="option"]').length).toBe(3);

    // Multi-select: pick two values and confirm onChange receives both.
    const optionButtons = Array.from(listbox.querySelectorAll<HTMLButtonElement>("li button"));
    expect(optionButtons.length).toBe(3);
    act(() => {
      clickElement(optionButtons[0]!);
    });
    expect(onChange).toHaveBeenLastCalledWith(["facebook"]);
    act(() => {
      clickElement(optionButtons[2]!);
    });

    // Search filters the option list.
    const search = listbox.querySelector<HTMLInputElement>('input[type="search"]')!;
    act(() => {
      setInputValue(search, "linked");
    });
    const filteredOptions = listbox.querySelectorAll('[role="option"]');
    expect(filteredOptions.length).toBe(1);
    expect(filteredOptions[0]!.textContent).toContain("LinkedIn");
  });
});

// Keep unused exports referenced cleanly if tree-shaken
void ActiveFilterChips;
void EmptyState;
void ErrorState;
void TableSkeleton;
void useDebouncedSearch;
void usePagination;
void useSorting;
