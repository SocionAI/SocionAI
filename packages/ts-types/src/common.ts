export type SortDirection = "asc" | "desc";

export interface SortColumnSpec {
  key: string;
  direction: SortDirection;
}

export interface DateRangeFilterValue {
  from?: string;
  to?: string;
}

export interface SelectOption {
  value: string;
  label: string;
  disabled?: boolean;
}

export interface PaginationMeta {
  page: number;
  page_size: number;
  total_items: number;
  total_pages: number;
  has_next: boolean;
  has_previous: boolean;
  sort_by?: string | null;
  sort_order?: SortDirection;
  allowed_page_sizes?: number[];
  filters_applied?: Record<string, unknown>;
}

export interface PaginatedResponse<T> {
  items: T[];
  pagination: PaginationMeta;
}
