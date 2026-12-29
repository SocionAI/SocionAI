"use client";

import type { SortDirection } from "@socion/ts-types";
import React from "react";
import { STANDARD_PAGE_SIZES } from "../hooks/usePagination";
import { EmptyState, ErrorState, TableSkeleton } from "./LoadingStates";

export interface PageSizeSelectorProps {
  pageSize: number;
  onPageSizeChange: (size: number) => void;
  options?: readonly number[];
  testId?: string;
}

export function PageSizeSelector({
  pageSize,
  onPageSizeChange,
  options = STANDARD_PAGE_SIZES,
  testId = "page-size-selector",
}: PageSizeSelectorProps): React.ReactElement {
  return (
    <label className="inline-flex items-center gap-2 text-xs font-semibold text-[#0F172A]/80 dark:text-white/80">
      <span>Rows:</span>
      <select
        aria-label="Rows per page"
        data-testid={testId}
        value={pageSize}
        onChange={(e) => onPageSizeChange(Number.parseInt(e.target.value, 10))}
        className="min-h-[40px] rounded-[6px] border border-[#CBD5E1] bg-white px-2.5 py-1 text-xs font-bold text-[#0F172A] focus:border-[#0F766E] focus:outline-none dark:border-[#334155] dark:bg-[#1E293B] dark:text-[#F8FAFC]"
      >
        {options.map((opt) => (
          <option key={opt} value={opt}>
            {opt}
          </option>
        ))}
      </select>
    </label>
  );
}

export interface PaginationProps {
  page: number;
  pageSize: number;
  totalItems: number;
  totalPages: number;
  hasNext: boolean;
  hasPrevious: boolean;
  onPageChange: (nextPage: number) => void;
  onPageSizeChange?: (nextSize: number) => void;
  pageSizeOptions?: readonly number[];
}

export function Pagination({
  page,
  pageSize,
  totalItems,
  totalPages,
  hasNext,
  hasPrevious,
  onPageChange,
  onPageSizeChange,
  pageSizeOptions = STANDARD_PAGE_SIZES,
}: PaginationProps): React.ReactElement {
  const start = totalItems === 0 ? 0 : (page - 1) * pageSize + 1;
  const end = Math.min(totalItems, page * pageSize);

  const visiblePages: number[] = [];
  const startPage = Math.max(1, page - 2);
  const endPage = Math.min(Math.max(1, totalPages), page + 2);
  for (let p = startPage; p <= endPage; p += 1) {
    visiblePages.push(p);
  }

  return (
    <nav
      aria-label="Pagination Controls"
      data-testid="pagination-controls"
      className="flex flex-wrap items-center justify-between gap-3 rounded-[8px] border border-[#0F172A]/10 bg-white px-4 py-3 text-xs dark:border-white/10 dark:bg-[#0F172A]"
    >
      <div className="flex flex-wrap items-center gap-3">
        <span data-testid="pagination-summary" className="font-semibold text-[#0F172A]/80 dark:text-white/80">
          Showing {start}-{end} of {totalItems} ({totalPages} {totalPages === 1 ? "page" : "pages"})
        </span>
        {onPageSizeChange ? (
          <PageSizeSelector
            pageSize={pageSize}
            onPageSizeChange={onPageSizeChange}
            options={pageSizeOptions}
          />
        ) : null}
      </div>

      <div className="flex flex-wrap items-center gap-1.5">
        <button
          type="button"
          disabled={!hasPrevious}
          onClick={() => onPageChange(1)}
          aria-label="First page"
          className="min-h-[40px] rounded-[6px] border border-[#0F172A]/20 px-2.5 py-1 font-bold text-[#0F172A] transition hover:border-[#0F766E] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0F766E] disabled:cursor-not-allowed disabled:opacity-40 dark:border-white/20 dark:text-white"
        >
          First
        </button>
        <button
          type="button"
          disabled={!hasPrevious}
          onClick={() => onPageChange(page - 1)}
          aria-label="Previous page"
          className="min-h-[40px] rounded-[6px] border border-[#0F172A]/20 px-2.5 py-1 font-bold text-[#0F172A] transition hover:border-[#0F766E] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0F766E] disabled:cursor-not-allowed disabled:opacity-40 dark:border-white/20 dark:text-white"
        >
          Prev
        </button>
        {visiblePages.map((p) => (
          <button
            key={p}
            type="button"
            onClick={() => onPageChange(p)}
            aria-current={p === page ? "page" : undefined}
            className={`min-h-[40px] min-w-[40px] rounded-[6px] px-2.5 py-1 font-bold transition focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0F766E] ${
              p === page
                ? "bg-[#0F766E] text-white"
                : "border border-[#0F172A]/20 text-[#0F172A] hover:border-[#0F766E] dark:border-white/20 dark:text-white"
            }`}
          >
            {p}
          </button>
        ))}
        <button
          type="button"
          disabled={!hasNext}
          onClick={() => onPageChange(page + 1)}
          aria-label="Next page"
          className="min-h-[40px] rounded-[6px] border border-[#0F172A]/20 px-2.5 py-1 font-bold text-[#0F172A] transition hover:border-[#0F766E] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0F766E] disabled:cursor-not-allowed disabled:opacity-40 dark:border-white/20 dark:text-white"
        >
          Next
        </button>
        <button
          type="button"
          disabled={!hasNext}
          onClick={() => onPageChange(totalPages)}
          aria-label="Last page"
          className="min-h-[40px] rounded-[6px] border border-[#0F172A]/20 px-2.5 py-1 font-bold text-[#0F172A] transition hover:border-[#0F766E] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0F766E] disabled:cursor-not-allowed disabled:opacity-40 dark:border-white/20 dark:text-white"
        >
          Last
        </button>
      </div>
    </nav>
  );
}

export interface TableToolbarProps {
  title?: string;
  subtitle?: string;
  leftSlot?: React.ReactNode;
  rightSlot?: React.ReactNode;
}

export function TableToolbar({
  title,
  subtitle,
  leftSlot,
  rightSlot,
}: TableToolbarProps): React.ReactElement {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div>
        {title ? (
          <h3 className="text-base font-bold text-[#0F172A] dark:text-white">{title}</h3>
        ) : null}
        {subtitle ? (
          <p className="text-xs text-[#0F172A]/70 dark:text-white/70">{subtitle}</p>
        ) : null}
        {leftSlot}
      </div>
      {rightSlot ? <div className="flex flex-wrap items-center gap-2">{rightSlot}</div> : null}
    </div>
  );
}

export interface DataTableColumn<T> {
  key: string;
  header: string;
  sortable?: boolean;
  align?: "left" | "right" | "center";
  hideOnMobile?: boolean;
  render: (row: T) => React.ReactNode;
  exportValue?: (row: T) => string | number | boolean | null | undefined;
}

function escapeCsvCell(value: unknown): string {
  const raw = value == null ? "" : String(value);
  return `"${raw.replace(/"/g, '""')}"`;
}

export function exportRowsToCsv<T>(
  filename: string,
  columns: DataTableColumn<T>[],
  rows: T[],
): void {
  const header = columns.map((c) => escapeCsvCell(c.header)).join(",");
  const body = rows.map((row) =>
    columns
      .map((col) => {
        if (col.exportValue) return escapeCsvCell(col.exportValue(row));
        const rendered = col.render(row);
        return escapeCsvCell(
          typeof rendered === "string" || typeof rendered === "number" ? rendered : "",
        );
      })
      .join(","),
  );
  const blob = new Blob([[header, ...body].join("\n")], {
    type: "text/csv;charset=utf-8;",
  });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename.endsWith(".csv") ? filename : `${filename}.csv`;
  anchor.click();
  URL.revokeObjectURL(url);
}

export interface DataTableProps<T> {
  columns: DataTableColumn<T>[];
  rows: T[];
  rowKey: (row: T) => string;
  isLoading?: boolean;
  error?: Error | string | null;
  onRetry?: () => void;
  emptyTitle?: string;
  emptyDescription?: string;
  onEmptyAction?: () => void;
  emptyActionLabel?: string;
  sortBy?: string;
  sortOrder?: SortDirection;
  onSort?: (columnKey: string) => void;
  selectedKeys?: string[];
  onToggleRowSelection?: (key: string) => void;
  onToggleSelectAll?: (allSelected: boolean) => void;
  onRowClick?: (row: T) => void;
  rowTestId?: (row: T) => string;
  exportFilename?: string;
  mobileCardMode?: boolean;
  testId?: string;
}

export function DataTable<T>({
  columns,
  rows,
  rowKey,
  isLoading = false,
  error = null,
  onRetry,
  emptyTitle,
  emptyDescription,
  onEmptyAction,
  emptyActionLabel,
  sortBy,
  sortOrder,
  onSort,
  selectedKeys,
  onToggleRowSelection,
  onToggleSelectAll,
  onRowClick,
  rowTestId,
  exportFilename,
  mobileCardMode = true,
  testId = "data-table",
}: DataTableProps<T>): React.ReactElement {
  if (isLoading) {
    return <TableSkeleton rows={5} columns={Math.max(3, Math.min(6, columns.length))} />;
  }
  if (error) {
    const errMsg = typeof error === "string" ? error : error.message;
    return <ErrorState message={errMsg} onRetry={onRetry} />;
  }
  if (rows.length === 0) {
    return (
      <EmptyState
        title={emptyTitle}
        description={emptyDescription}
        actionLabel={emptyActionLabel}
        onAction={onEmptyAction}
      />
    );
  }

  const selectable = Array.isArray(selectedKeys) && Boolean(onToggleRowSelection);
  const allKeys = rows.map((r) => rowKey(r));
  const allChecked = selectable && allKeys.length > 0 && allKeys.every((k) => selectedKeys!.includes(k));
  const mobileColumns = columns.filter((col) => !col.hideOnMobile);

  return (
    <div
      data-testid={testId}
      className="w-full overflow-hidden rounded-[10px] border border-[#CBD5E1] bg-white dark:border-[#334155] dark:bg-[#111827]"
    >
      {exportFilename ? (
        <div className="flex items-center justify-end border-b border-[#CBD5E1] px-3 py-2 dark:border-[#334155]">
          <button
            type="button"
            data-testid={`${testId}-export-csv`}
            onClick={() => exportRowsToCsv(exportFilename, columns, rows)}
            className="inline-flex min-h-9 items-center rounded-[6px] border border-[#CBD5E1] bg-[#F8FAFC] px-3 text-xs font-bold text-[#0F172A] hover:border-[#0F766E] hover:bg-[#F0FDFA] dark:border-[#334155] dark:bg-[#1E293B] dark:text-[#F8FAFC]"
          >
            Export CSV
          </button>
        </div>
      ) : null}

      {mobileCardMode ? (
        <div
          data-testid={`${testId}-mobile-cards`}
          className="divide-y divide-[#CBD5E1] md:hidden dark:divide-[#334155]"
        >
          {selectable ? (
            <div className="flex items-center gap-2 bg-[#F0FDFA] px-4 py-2.5 text-xs font-bold text-[#0F172A] dark:bg-[#1E293B] dark:text-[#F8FAFC]">
              <input
                type="checkbox"
                aria-label="Select all visible rows (mobile)"
                checked={allChecked}
                onChange={(e) => onToggleSelectAll?.(e.target.checked)}
                className="h-4 w-4 accent-[#0F766E]"
              />
              <span>Select all ({rows.length})</span>
            </div>
          ) : null}
          {rows.map((row) => {
            const key = rowKey(row);
            const checked = selectable ? selectedKeys!.includes(key) : false;
            return (
              <div
                key={key}
                data-testid={rowTestId ? `${rowTestId(row)}-card` : undefined}
                role={onRowClick ? "button" : undefined}
                tabIndex={onRowClick ? 0 : undefined}
                onClick={onRowClick ? () => onRowClick(row) : undefined}
                onKeyDown={
                  onRowClick
                    ? (e) => {
                        if (e.key === "Enter" || e.key === " ") {
                          e.preventDefault();
                          onRowClick(row);
                        }
                      }
                    : undefined
                }
                className={`space-y-2.5 p-4 text-sm transition ${
                  onRowClick
                    ? "cursor-pointer hover:bg-[#F0FDFA]/40 focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#0F766E] dark:hover:bg-[#1E293B]"
                    : ""
                }`}
              >
                {selectable ? (
                  <div
                    className="flex items-center justify-between border-b border-[#CBD5E1]/60 pb-2 dark:border-[#334155]/60"
                    onClick={(e) => e.stopPropagation()}
                  >
                    <label className="inline-flex min-h-8 items-center gap-2 text-xs font-semibold text-[#475569] dark:text-[#94A3B8]">
                      <input
                        type="checkbox"
                        aria-label={`Select row ${key} (mobile)`}
                        checked={checked}
                        onChange={() => onToggleRowSelection!(key)}
                        className="h-4 w-4 accent-[#0F766E]"
                      />
                      <span>Select</span>
                    </label>
                  </div>
                ) : null}
                <dl className="grid grid-cols-1 gap-2">
                  {mobileColumns.map((col) => (
                    <div
                      key={col.key}
                      className="flex items-baseline justify-between gap-3"
                    >
                      <dt className="shrink-0 text-[11px] font-bold tracking-wider text-[#475569] uppercase dark:text-[#94A3B8]">
                        {col.header}
                      </dt>
                      <dd className="min-w-0 text-right font-medium text-[#0F172A] dark:text-[#F8FAFC]">
                        {col.render(row)}
                      </dd>
                    </div>
                  ))}
                </dl>
              </div>
            );
          })}
        </div>
      ) : null}

      <div className={mobileCardMode ? "hidden overflow-x-auto md:block" : "overflow-x-auto"}>
      <table className="min-w-full border-collapse text-left text-sm">
        <thead>
          <tr className="bg-[#F0FDFA] text-xs font-bold uppercase tracking-wider text-[#0F172A] dark:bg-[#1E293B] dark:text-[#F8FAFC]">
            {selectable ? (
              <th className="w-10 px-3 py-3">
                <input
                  type="checkbox"
                  aria-label="Select all visible rows"
                  checked={allChecked}
                  onChange={(e) => onToggleSelectAll?.(e.target.checked)}
                />
              </th>
            ) : null}
            {columns.map((col) => {
              const isSorted = sortBy === col.key;
              const alignClass =
                col.align === "right"
                  ? "text-right"
                  : col.align === "center"
                    ? "text-center"
                    : "text-left";
              return (
                <th key={col.key} className={`whitespace-nowrap px-4 py-3 ${alignClass}`}>
                  {col.sortable && onSort ? (
                    <button
                      type="button"
                      onClick={() => onSort(col.key)}
                      data-testid={`sort-col-${col.key}`}
                      className="inline-flex items-center gap-1 font-bold hover:text-[#0F766E]"
                    >
                      <span>{col.header}</span>
                      <span aria-hidden="true">
                        {isSorted ? (sortOrder === "asc" ? "^" : "v") : "-"}
                      </span>
                    </button>
                  ) : (
                    col.header
                  )}
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody className="divide-y divide-[#0F172A]/10 dark:divide-white/10">
          {rows.map((row) => {
            const key = rowKey(row);
            const checked = selectable ? selectedKeys!.includes(key) : false;
            return (
              <tr
                key={key}
                data-testid={rowTestId ? rowTestId(row) : undefined}
                onClick={onRowClick ? () => onRowClick(row) : undefined}
                className={`transition hover:bg-[#F0FDFA]/35 dark:hover:bg-[#1E293B] ${
                  onRowClick ? "cursor-pointer" : ""
                }`}
              >
                {selectable ? (
                  <td
                    className="px-3 py-3"
                    onClick={(e) => e.stopPropagation()}
                  >
                    <input
                      type="checkbox"
                      aria-label={`Select row ${key}`}
                      checked={checked}
                      onChange={() => onToggleRowSelection!(key)}
                    />
                  </td>
                ) : null}
                {columns.map((col) => {
                  const alignClass =
                    col.align === "right"
                      ? "text-right"
                      : col.align === "center"
                        ? "text-center"
                        : "text-left";
                  return (
                    <td
                      key={col.key}
                      className={`px-4 py-3 text-[#0F172A] dark:text-white ${alignClass}`}
                    >
                      {col.render(row)}
                    </td>
                  );
                })}
              </tr>
            );
          })}
        </tbody>
      </table>
      </div>
    </div>
  );
}
