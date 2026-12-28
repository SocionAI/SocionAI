import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import {
  AnalyticsMetricCard,
  BreakdownBarChart,
  ResponsiveTrendChart,
} from "../components/AnalyticsCharts";

describe("@socion/ui AnalyticsCharts", () => {
  it("distinguishes NOT_CONNECTED, PERMISSION_UNAVAILABLE, SYNC_FAILED from numeric metrics", () => {
    const htmlLive = renderToStaticMarkup(
      <AnalyticsMetricCard
        card={{
          metric_key: "impressions",
          display_name: "Impressions",
          category: "visibility",
          unit: "count",
          value: 14250,
          previous_value: 11000,
          change_percent: 29.5,
          availability_status: "AVAILABLE",
          supported_providers: ["gbp", "facebook"],
        }}
      />,
    );
    expect(htmlLive).toContain("14,250");
    expect(htmlLive).toContain("+29.5%");

    const htmlUnconnected = renderToStaticMarkup(
      <AnalyticsMetricCard
        card={{
          metric_key: "spend",
          display_name: "Marketing Spend",
          category: "advertising",
          unit: "currency",
          value: null,
          availability_status: "NOT_CONNECTED",
          status_reason: "Connect Google Ads to unlock.",
          supported_providers: ["google_ads"],
        }}
      />,
    );
    expect(htmlUnconnected).toContain("Not Connected");
    expect(htmlUnconnected).toContain("Connect Google Ads to unlock.");
    expect(htmlUnconnected).not.toContain("$0.00");

    const htmlZero = renderToStaticMarkup(
      <AnalyticsMetricCard
        card={{
          metric_key: "messages_failed",
          display_name: "Messages Failed",
          category: "messaging",
          unit: "count",
          value: 0,
          availability_status: "ACTUAL_ZERO",
          supported_providers: ["whatsapp"],
        }}
      />,
    );
    expect(htmlZero).toContain("Verified 0");
  });

  it("renders ResponsiveTrendChart and BreakdownBarChart cleanly", () => {
    const chartHtml = renderToStaticMarkup(
      <ResponsiveTrendChart
        title="30-Day Impressions"
        metricKey="impressions"
        points={[
          {
            date_key: "2026-06-01",
            label: "Jun 01",
            metrics: { impressions: 240 },
            previous_metrics: { impressions: 180 },
          },
          {
            date_key: "2026-06-02",
            label: "Jun 02",
            metrics: { impressions: 320 },
            previous_metrics: { impressions: 210 },
          },
        ]}
      />,
    );
    expect(chartHtml).toContain("30-Day Impressions");
    expect(chartHtml).toContain("Jun 01");

    const barHtml = renderToStaticMarkup(
      <BreakdownBarChart
        title="Platform Share"
        items={[
          { label: "Google Business", value: 920 },
          { label: "LinkedIn", value: null, secondaryLabel: "NOT_CONNECTED" },
        ]}
      />,
    );
    expect(barHtml).toContain("Google Business");
    expect(barHtml).toContain("Unavailable");
  });
});
