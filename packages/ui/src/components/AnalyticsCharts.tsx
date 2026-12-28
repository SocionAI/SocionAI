"use client";

import React from "react";
import type { MetricAvailabilityStatus, MetricCardDTO, TimeSeriesPointDTO } from "@socion/ts-types";

const AVAILABILITY_META: Record<
  MetricAvailabilityStatus,
  { label: string; badgeClass: string }
> = {
  AVAILABLE: {
    label: "Live Data",
    badgeClass: "bg-emerald-100 text-emerald-900 dark:bg-emerald-950/60 dark:text-emerald-200",
  },
  ACTUAL_ZERO: {
    label: "Verified 0",
    badgeClass: "bg-slate-100 text-slate-800 dark:bg-slate-800 dark:text-slate-200",
  },
  NOT_CONNECTED: {
    label: "Not Connected",
    badgeClass: "bg-amber-100 text-amber-900 dark:bg-amber-950/60 dark:text-amber-200",
  },
  PERMISSION_UNAVAILABLE: {
    label: "Permission Needed",
    badgeClass: "bg-rose-100 text-rose-900 dark:bg-rose-950/60 dark:text-rose-200",
  },
  NOT_SYNCHRONIZED: {
    label: "Awaiting Sync",
    badgeClass: "bg-sky-100 text-sky-900 dark:bg-sky-950/60 dark:text-sky-200",
  },
  UNSUPPORTED_BY_PROVIDER: {
    label: "Not Supported",
    badgeClass: "bg-stone-200 text-stone-800 dark:bg-stone-800 dark:text-stone-300",
  },
  SYNC_FAILED: {
    label: "Sync Failed",
    badgeClass: "bg-red-100 text-red-900 dark:bg-red-950/60 dark:text-red-200",
  },
};

export function formatAnalyticsValue(
  value: number | null | undefined,
  unit: string,
  currencyCode?: string | null,
): string {
  if (value === null || value === undefined) return "Unavailable";
  if (unit === "currency") {
    const ccy = currencyCode || "USD";
    try {
      return new Intl.NumberFormat("en-US", {
        style: "currency",
        currency: ccy,
        maximumFractionDigits: 2,
      }).format(value);
    } catch {
      return `${value.toFixed(2)} ${ccy}`;
    }
  }
  if (unit === "percent") return `${value.toFixed(2)}%`;
  if (unit === "rating") return `${value.toFixed(2)} / 5`;
  if (unit === "ratio") return `${value.toFixed(2)}x`;
  if (unit === "minutes") return `${Math.round(value).toLocaleString()} min`;
  return Math.round(value * 100) / 100 === Math.round(value)
    ? Math.round(value).toLocaleString()
    : value.toLocaleString(undefined, { maximumFractionDigits: 2 });
}

export interface AnalyticsMetricCardProps {
  card: MetricCardDTO;
  onSelect?: (metricKey: string) => void;
}

export function AnalyticsMetricCard({ card, onSelect }: AnalyticsMetricCardProps) {
  const meta = AVAILABILITY_META[card.availability_status] ?? AVAILABILITY_META.NOT_SYNCHRONIZED;
  const hasNumeric = card.value !== null && card.value !== undefined;
  const deltaPositive = (card.change_percent ?? 0) > 0;
  const deltaNegative = (card.change_percent ?? 0) < 0;

  return (
    <div
      data-testid={`analytics-metric-card-${card.metric_key}`}
      onClick={onSelect ? () => onSelect(card.metric_key) : undefined}
      role={onSelect ? "button" : undefined}
      tabIndex={onSelect ? 0 : undefined}
      onKeyDown={
        onSelect
          ? (e) => {
              if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                onSelect(card.metric_key);
              }
            }
          : undefined
      }
      className={`rounded-[10px] border border-[#CBD5E1] bg-[#FFFFFF] p-4 shadow-sm transition dark:border-[#334155] dark:bg-[#090D16] ${
        onSelect ? "cursor-pointer hover:border-[#0F766E]" : ""
      }`}
    >
      <div className="flex items-start justify-between gap-2">
        <p className="text-xs font-bold uppercase tracking-wider text-[#5C5147] dark:text-[#C5B8AA]">
          {card.display_name}
        </p>
        <span className={`rounded-[4px] px-2 py-0.5 text-[10px] font-bold ${meta.badgeClass}`}>
          {meta.label}
        </span>
      </div>

      <div className="mt-2.5 flex items-baseline justify-between gap-2">
        <p
          className={`text-2xl font-extrabold tracking-tight ${
            hasNumeric
              ? "text-[#0F172A] dark:text-white"
              : "text-base font-semibold text-[#6E6256] dark:text-[#B5A99C]"
          }`}
        >
          {hasNumeric
            ? formatAnalyticsValue(card.value, card.unit, card.currency_code)
            : meta.label}
        </p>

        {card.change_percent !== null && card.change_percent !== undefined && (
          <span
            className={`rounded px-1.5 py-0.5 text-xs font-bold ${
              deltaPositive
                ? "bg-emerald-100 text-emerald-900 dark:bg-emerald-950/60 dark:text-emerald-200"
                : deltaNegative
                  ? "bg-rose-100 text-rose-900 dark:bg-rose-950/60 dark:text-rose-200"
                  : "bg-stone-100 text-stone-700 dark:bg-stone-800 dark:text-stone-300"
            }`}
          >
            {deltaPositive ? "+" : ""}
            {card.change_percent.toFixed(1)}%
          </span>
        )}
      </div>

      {card.status_reason ? (
        <p className="mt-2 text-xs text-[#6E6256] dark:text-[#B5A99C]">{card.status_reason}</p>
      ) : card.previous_value !== null && card.previous_value !== undefined ? (
        <p className="mt-2 text-xs text-[#6E6256] dark:text-[#B5A99C]">
          Prior period: {formatAnalyticsValue(card.previous_value, card.unit, card.currency_code)}
        </p>
      ) : null}
    </div>
  );
}

export interface ResponsiveTrendChartProps {
  title: string;
  points: TimeSeriesPointDTO[];
  metricKey: string;
  showPrevious?: boolean;
  height?: number;
}

export function ResponsiveTrendChart({
  title,
  points,
  metricKey,
  showPrevious = true,
  height = 220,
}: ResponsiveTrendChartProps) {
  const width = 680;
  const padX = 36;
  const padY = 20;
  const plotW = width - padX * 2;
  const plotH = height - padY * 2;

  const curVals = points.map((p) => Number(p.metrics[metricKey] ?? 0));
  const prevVals = showPrevious
    ? points.map((p) => Number(p.previous_metrics[metricKey] ?? 0))
    : [];
  const maxVal = Math.max(1, ...curVals, ...prevVals);

  const hasAny = points.some(
    (p) => p.metrics[metricKey] !== undefined && p.metrics[metricKey] !== null,
  );

  const buildPolyline = (vals: number[]): string => {
    if (vals.length === 0) return "";
    if (vals.length === 1) {
      const y = padY + plotH - ((vals[0] ?? 0) / maxVal) * plotH;
      return `${padX},${y.toFixed(1)} ${padX + plotW},${y.toFixed(1)}`;
    }
    return vals
      .map((v, i) => {
        const x = padX + (i / (vals.length - 1)) * plotW;
        const y = padY + plotH - (v / maxVal) * plotH;
        return `${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(" ");
  };

  return (
    <div
      data-testid={`trend-chart-${metricKey}`}
      className="rounded-[10px] border border-[#CBD5E1] bg-[#FFFFFF] p-4 dark:border-[#334155] dark:bg-[#090D16]"
    >
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-bold text-[#0F172A] dark:text-white">{title}</h3>
        <div className="flex items-center gap-4 text-xs font-semibold text-[#5C5147] dark:text-[#C5B8AA]">
          <span className="inline-flex items-center gap-1.5">
            <span className="inline-block h-2.5 w-2.5 rounded-sm bg-[#0F766E]" />
            Current Period
          </span>
          {showPrevious && (
            <span className="inline-flex items-center gap-1.5">
              <span className="inline-block h-2.5 w-2.5 rounded-sm bg-[#F59E0B]" />
              Previous Period
            </span>
          )}
        </div>
      </div>

      {!hasAny || points.length === 0 ? (
        <div className="flex h-36 items-center justify-center rounded-[6px] border border-dashed border-[#CBD5E1] text-xs text-[#6E6256] dark:border-[#334155] dark:text-[#B5A99C]">
          No synchronized time-series data for this metric in the selected period.
        </div>
      ) : (
        <svg
          viewBox={`0 0 ${width} ${height}`}
          role="img"
          aria-label={title}
          className="w-full overflow-visible"
        >
          {[0, 0.25, 0.5, 0.75, 1].map((tick) => {
            const y = padY + plotH - tick * plotH;
            return (
              <g key={tick}>
                <line
                  x1={padX}
                  x2={width - padX}
                  y1={y}
                  y2={y}
                  stroke="currentColor"
                  strokeOpacity={0.12}
                />
                <text
                  x={padX - 6}
                  y={y + 3}
                  textAnchor="end"
                  fontSize="9"
                  fill="currentColor"
                  opacity={0.65}
                >
                  {Math.round(maxVal * tick).toLocaleString()}
                </text>
              </g>
            );
          })}
          {showPrevious && prevVals.length > 0 && (
            <polyline
              fill="none"
              stroke="#F59E0B"
              strokeWidth="2"
              strokeDasharray="4 4"
              points={buildPolyline(prevVals)}
            />
          )}
          <polyline
            fill="none"
            stroke="#0F766E"
            strokeWidth="2.5"
            points={buildPolyline(curVals)}
          />
          {points.map((p, idx) => {
            if (points.length > 10 && idx % Math.ceil(points.length / 6) !== 0 && idx !== points.length - 1) {
              return null;
            }
            const x =
              points.length === 1
                ? padX + plotW / 2
                : padX + (idx / (points.length - 1)) * plotW;
            return (
              <text
                key={p.date_key}
                x={x}
                y={height - 4}
                textAnchor="middle"
                fontSize="9"
                fill="currentColor"
                opacity={0.7}
              >
                {p.label}
              </text>
            );
          })}
        </svg>
      )}
    </div>
  );
}

export interface BreakdownBarItem {
  label: string;
  value: number | null | undefined;
  secondaryLabel?: string;
}

export function BreakdownBarChart({
  title,
  items,
  unit = "count",
}: {
  title: string;
  items: BreakdownBarItem[];
  unit?: string;
}) {
  const validNums = items.map((i) => i.value ?? 0);
  const maxVal = Math.max(1, ...validNums);

  return (
    <div className="rounded-[10px] border border-[#CBD5E1] bg-[#FFFFFF] p-4 dark:border-[#334155] dark:bg-[#090D16]">
      <h3 className="mb-3 text-sm font-bold text-[#0F172A] dark:text-white">{title}</h3>
      {items.length === 0 ? (
        <p className="text-xs text-[#6E6256] dark:text-[#B5A99C]">No comparison rows available.</p>
      ) : (
        <div className="space-y-2.5">
          {items.map((item) => {
            const pct =
              item.value !== null && item.value !== undefined
                ? Math.min(100, Math.max(2, (item.value / maxVal) * 100))
                : 0;
            return (
              <div key={item.label}>
                <div className="mb-1 flex items-center justify-between text-xs font-semibold">
                  <span className="truncate text-[#0F172A] dark:text-white">{item.label}</span>
                  <span className="text-[#5C5147] dark:text-[#C5B8AA]">
                    {item.value !== null && item.value !== undefined
                      ? formatAnalyticsValue(item.value, unit)
                      : "Unavailable"}
                    {item.secondaryLabel ? ` · ${item.secondaryLabel}` : ""}
                  </span>
                </div>
                <div className="h-2.5 w-full overflow-hidden rounded-full bg-[#F0FDFA] dark:bg-[#1E293B]">
                  {pct > 0 && (
                    <div
                      className="h-full rounded-full bg-[#0F766E]"
                      style={{ width: `${pct}%` }}
                    />
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
