"use client";

import { useEffect, useMemo, useState, type ReactNode } from "react";
import Link from "next/link";

import {
  readUnifiedDatasetSession,
  type UnifiedDatasetInfo,
} from "@/lib/upload-session";

type CountRow = {
  label: string;
  count: number;
};

type VisualizationSummary = {
  dataset: {
    filename: string;
    record_count: number;
  };
  metrics: {
    total_merged_records: number;
    unique_drugs: number;
    unique_highest_phases: number;
    records_with_missing_key_visualization_fields: number;
  };
  field_stats?: Record<
    string,
    {
      rows_present: number;
      rows_missing: number;
      value_count: number;
    }
  >;
  charts: {
    highest_phase: Array<{ highest_phase: string; count: number }>;
    indication_phases: Array<{ indication_phase: string; count: number }>;
    mechanisms_of_action: Array<{ mechanism_of_action: string; count: number }>;
    route_of_admin: Array<{ route_of_admin: string; count: number }>;
  };
};

const PHASE_COLORS = [
  "#1f77b4",
  "#2a9d8f",
  "#8ecf9f",
  "#d9ed92",
  "#f4d35e",
  "#ee964b",
  "#f95738",
  "#7b8cff",
];

type ChartType = "bullseye" | "pie" | "bar" | "histogram";

const CHART_TYPES: Array<{ key: ChartType; label: string }> = [
  { key: "pie", label: "Pie" },
  { key: "bullseye", label: "Bullseye" },
  { key: "bar", label: "Bar" },
  { key: "histogram", label: "Histogram" },
];

function formatCount(value: number) {
  return new Intl.NumberFormat("en-US").format(value);
}

function normalizeRows<T extends Record<string, string | number>>(
  rows: T[],
  labelKey: keyof T
): CountRow[] {
  return rows.map((row) => ({
    label: String(row[labelKey] ?? "Unknown"),
    count: Number(row.count ?? 0),
  }));
}

function topNWithOthers(rows: CountRow[], n: number): CountRow[] {
  if (rows.length <= n) return rows;
  const top = rows.slice(0, n);
  const othersCount = rows.slice(n).reduce((sum, r) => sum + r.count, 0);
  return [...top, { label: "Others", count: othersCount }];
}

function MetricCard({
  title,
  value,
  detail,
  compact = false,
}: {
  title: string;
  value: number;
  detail?: string;
  compact?: boolean;
}) {
  return (
    <div className={`summary-card metric-card ${compact ? "metric-card-compact" : ""}`}>
      <div className="metric-label">{title}</div>
      <p>{formatCount(value)}</p>
      {detail ? <div className="metric-detail">{detail}</div> : null}
    </div>
  );
}

function BoardTile({
  title,
  eyebrow,
  children,
  className = "",
  headerActions,
}: {
  title: string;
  eyebrow?: string;
  children: ReactNode;
  className?: string;
  headerActions?: ReactNode;
}) {
  return (
    <section className={`board-tile ${className}`.trim()}>
      <div className="board-tile-header">
        <div>
          {eyebrow ? <p className="board-tile-eyebrow">{eyebrow}</p> : null}
          <h3>{title}</h3>
        </div>
        {headerActions}
      </div>
      {children}
    </section>
  );
}

function HorizontalBarChart({
  rows,
  emptyMessage,
  compact = false,
}: {
  rows: CountRow[];
  emptyMessage: string;
  compact?: boolean;
}) {
  const maxCount = Math.max(...rows.map((row) => row.count), 0);

  return (
    <div className={compact ? "chart-compact" : "block-card chart-card"}>
      {!compact ? (
        <div className="chart-card-header">
          <div>
            <div className="section-title">Top values</div>
            <p className="muted chart-subtitle">Ranked counts across merged records.</p>
          </div>
        </div>
      ) : null}

      {rows.length === 0 ? (
        <p className="muted">{emptyMessage}</p>
      ) : (
        <div className="bar-chart">
          {rows.map((row) => (
            <div key={row.label} className="bar-row">
              <div className="bar-label" title={row.label}>
                {row.label}
              </div>
              <div className="bar-track">
                <div
                  className="bar-fill"
                  style={{
                    width: `${maxCount === 0 ? 0 : (row.count / maxCount) * 100}%`,
                  }}
                />
              </div>
              <div className="bar-value">{formatCount(row.count)}</div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function HighestPhaseBullseye({
  rows,
  compact = false,
}: {
  rows: CountRow[];
  compact?: boolean;
}) {
  const total = rows.reduce((sum, row) => sum + row.count, 0);
  const cx = 110;
  const cy = 110;
  const outerR = 90;
  const innerR = 16;
  const n = rows.length;
  const step = n > 1 ? (outerR - innerR) / (n - 1) : 0;
  const ringThickness = step * 0.7;
  const angleStep = n > 1 ? 160 / (n - 1) : 0;

  return (
    <div className={compact ? "chart-compact" : "block-card chart-card"}>
      {!compact ? (
        <div className="chart-card-header">
          <div>
            <div className="section-title">Highest Phase Distribution</div>
            <p className="muted chart-subtitle">Share of merged records by clean highest_phase.</p>
          </div>
        </div>
      ) : null}

      {rows.length === 0 ? (
        <p className="muted">No highest phase values are available.</p>
      ) : (
        <div className="donut-layout">
          <div className="donut-shell" aria-hidden="true">
            <svg
              viewBox="0 0 280 220"
              style={{ width: "100%", height: "100%", transform: "none", overflow: "visible" }}
            >
              {rows.map((row, idx) => {
                const r = innerR + idx * step;
                return (
                  <circle
                    key={row.label}
                    cx={cx}
                    cy={cy}
                    r={r}
                    fill="none"
                    stroke={PHASE_COLORS[idx % PHASE_COLORS.length]}
                    strokeWidth={ringThickness}
                  />
                );
              })}

              <text
                x={cx}
                y={cy + 1}
                textAnchor="middle"
                dominantBaseline="middle"
                fontSize="8"
                fontWeight="bold"
                fill="#111"
              >
                {formatCount(total)}
              </text>

              {rows.map((row, idx) => {
                const r = innerR + idx * step;
                const angleDeg = -80 + idx * angleStep;
                const angleRad = (angleDeg * Math.PI) / 180;
                const x1 = cx + (r + ringThickness / 2) * Math.cos(angleRad);
                const y1 = cy + (r + ringThickness / 2) * Math.sin(angleRad);
                const x2 = cx + (r + ringThickness / 2 + 16) * Math.cos(angleRad);
                const y2 = cy + (r + ringThickness / 2 + 16) * Math.sin(angleRad);
                return (
                  <line
                    key={row.label}
                    x1={x1}
                    y1={y1}
                    x2={x2}
                    y2={y2}
                    stroke="#6b7280"
                    strokeWidth={1}
                  />
                );
              })}

              {rows.map((row, idx) => {
                const r = innerR + idx * step;
                const angleDeg = -80 + idx * angleStep;
                const angleRad = (angleDeg * Math.PI) / 180;
                const labelX = cx + (r + ringThickness / 2 + 20) * Math.cos(angleRad);
                const labelY = cy + (r + ringThickness / 2 + 20) * Math.sin(angleRad);
                const anchor =
                  angleDeg < -10 ? "end" : angleDeg > 10 ? "start" : "middle";
                return (
                  <g key={row.label}>
                    <text
                      x={labelX}
                      y={labelY}
                      textAnchor={anchor}
                      dominantBaseline="middle"
                      fontSize="8.5"
                      fontWeight="600"
                      stroke="white"
                      strokeWidth={3}
                      paintOrder="stroke"
                      fill="#111"
                    >
                      {formatCount(row.count)}
                    </text>
                  </g>
                );
              })}
            </svg>
          </div>

          <div className="donut-legend">
            {rows.map((row, index) => {
              const percentage =
                total === 0 ? 0 : (row.count / total) * 100;
              return (
                <div key={row.label} className="legend-row">
                  <span
                    className="legend-swatch"
                    style={{
                      backgroundColor: PHASE_COLORS[index % PHASE_COLORS.length],
                    }}
                  />
                  <span className="legend-label">{row.label}</span>
                  <span className="legend-value">
                    {formatCount(row.count)} ({percentage.toFixed(0)}%)
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}

function polarToCartesian(
  cx: number,
  cy: number,
  radius: number,
  angleDeg: number
) {
  const rad = (angleDeg * Math.PI) / 180;
  return { x: cx + radius * Math.cos(rad), y: cy + radius * Math.sin(rad) };
}

function PieChart({ rows }: { rows: CountRow[] }) {
  const total = rows.reduce((sum, r) => sum + r.count, 0);
  const cx = 130,
    cy = 130,
    outerR = 110,
    innerR = 54;
  const slices = rows.map((row, idx) => {
    const frac = total === 0 ? 0 : row.count / total;
    const sweep = frac * 360;
    const start =
      -90 +
      rows
        .slice(0, idx)
        .reduce((sum, prior) => sum + (total === 0 ? 0 : prior.count / total) * 360, 0);
    return { row, idx, start, end: start + sweep, frac };
  });

  return (
    <div className="donut-layout">
      <div className="donut-shell" aria-hidden="true">
        <svg
          viewBox="0 0 260 260"
          style={{ width: "100%", height: "100%", overflow: "visible" }}
        >
          {slices.map(({ row, idx, start, end, frac }) => {
            if (frac === 0) return null;
            const large = end - start > 180 ? 1 : 0;
            const o1 = polarToCartesian(cx, cy, outerR, start);
            const o2 = polarToCartesian(cx, cy, outerR, end);
            const i1 = polarToCartesian(cx, cy, innerR, end);
            const i2 = polarToCartesian(cx, cy, innerR, start);
            return (
              <path
                key={row.label}
                d={`M ${o1.x} ${o1.y} A ${outerR} ${outerR} 0 ${large} 1 ${o2.x} ${o2.y} L ${i1.x} ${i1.y} A ${innerR} ${innerR} 0 ${large} 0 ${i2.x} ${i2.y} Z`}
                fill={PHASE_COLORS[idx % PHASE_COLORS.length]}
                stroke="white"
                strokeWidth={2}
              />
            );
          })}
          <text
            x={cx}
            y={cy - 5}
            textAnchor="middle"
            dominantBaseline="middle"
            fontSize="20"
            fontWeight="800"
            fill="#111"
          >
            {formatCount(total)}
          </text>
          <text x={cx} y={cy + 14} textAnchor="middle" fontSize="10" fill="#66708a">
            records
          </text>
        </svg>
      </div>
      <div className="donut-legend">
        {rows.map((row, idx) => {
          const pct = total === 0 ? 0 : (row.count / total) * 100;
          return (
            <div key={row.label} className="legend-row">
              <span
                className="legend-swatch"
                style={{
                  backgroundColor: PHASE_COLORS[idx % PHASE_COLORS.length],
                }}
              />
              <span className="legend-label">{row.label}</span>
              <span className="legend-value">
                {formatCount(row.count)} ({pct.toFixed(0)}%)
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

function HistogramChart({ rows }: { rows: CountRow[] }) {
  const maxCount = Math.max(...rows.map((r) => r.count), 0);
  const chartH = 180;
  const labelH = 60;
  const totalW = 480;
  const barSlot =
    rows.length > 0 ? Math.floor(totalW / rows.length) : 40;
  const barW = Math.max(16, Math.min(52, barSlot - 10));

  return (
    <div style={{ overflowX: "auto" }}>
      <svg
        viewBox={`0 0 ${totalW} ${chartH + labelH}`}
        style={{ width: "100%", minWidth: 260 }}
        aria-label="Histogram chart"
      >
        <line
          x1={0}
          y1={chartH}
          x2={totalW}
          y2={chartH}
          stroke="#e2ebfb"
          strokeWidth={1}
        />
        {rows.map((row, idx) => {
          const barH =
            maxCount === 0 ? 0 : Math.max(2, (row.count / maxCount) * chartH);
          const x = idx * barSlot + (barSlot - barW) / 2;
          const y = chartH - barH;
          const midX = x + barW / 2;
          const label =
            row.label.length > 11 ? `${row.label.slice(0, 11)}\u2026` : row.label;
          return (
            <g key={row.label}>
              <rect
                x={x}
                y={y}
                width={barW}
                height={barH}
                rx={4}
                fill={PHASE_COLORS[idx % PHASE_COLORS.length]}
              />
              <text
                x={midX}
                y={y - 5}
                textAnchor="middle"
                fontSize="9"
                fontWeight="700"
                fill="#111"
              >
                {formatCount(row.count)}
              </text>
              <text
                x={midX}
                y={chartH + 10}
                textAnchor="end"
                fontSize="9"
                fill="#66708a"
                transform={`rotate(-40 ${midX} ${chartH + 10})`}
              >
                {label}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}

function svgPt(cx: number, cy: number, r: number, angleDeg: number) {
  const rad = (angleDeg * Math.PI) / 180;
  return { x: cx + r * Math.cos(rad), y: cy + r * Math.sin(rad) };
}

function buildChartSvg(
  rows: CountRow[],
  chartType: ChartType,
  stats: {
    rowsPresent: number;
    valueCount: number;
    coverage: number;
    topLabel: string;
    topCount: number;
  }
): string {
  const N = new Intl.NumberFormat("en-US");
  const fmt = (n: number) => N.format(n);
  const W = 900,
    pad = 24;
  const footerH = 80;

  function statsRow(y: number): string {
    const items = [
      ["Rows with values", fmt(stats.rowsPresent)],
      ["Coverage", `${stats.coverage.toFixed(1)}%`],
      ["Values counted", fmt(stats.valueCount)],
      ["Top value", `${stats.topLabel} (${fmt(stats.topCount)})`],
    ];
    const colW = W / items.length;
    return [
      `<line x1="0" y1="${y}" x2="${W}" y2="${y}" stroke="#e2ebfb" stroke-width="1"/>`,
      ...items.map(
        ([label, val], i) => `
        <text x="${i * colW + pad}" y="${y + 22}" font-size="12" fill="#66708a" font-family="system-ui,sans-serif">${label}</text>
        <text x="${i * colW + pad}" y="${y + 46}" font-size="16" font-weight="800" fill="#0f1b2d" font-family="system-ui,sans-serif">${val}</text>`
      ),
    ].join("");
  }

  function legendBlock(
    rows: CountRow[],
    total: number,
    startX: number,
    startY: number
  ): string {
    return rows
      .map((row, idx) => {
        const pct = total === 0 ? 0 : (row.count / total) * 100;
        const y = startY + idx * 38;
        const color = PHASE_COLORS[idx % PHASE_COLORS.length];
        return `
        <circle cx="${startX + 10}" cy="${y + 10}" r="9" fill="${color}"/>
        <text x="${startX + 28}" y="${y + 15}" font-size="14" fill="#222" font-family="system-ui,sans-serif">${row.label}</text>
        <text x="${W - pad}" y="${y + 15}" text-anchor="end" font-size="14" font-weight="700" fill="#111" font-family="system-ui,sans-serif">${fmt(row.count)} (${pct.toFixed(0)}%)</text>`;
      })
      .join("");
  }

  if (chartType === "bullseye" || chartType === "pie") {
    const total = rows.reduce((s, r) => s + r.count, 0);
    const chartAreaW = 430;
    const legendX = chartAreaW + pad;
    const chartH = Math.max(420, rows.length * 38 + 60);
    const totalH = chartH + footerH + 16;
    const cx = 210,
      cy = chartH / 2;
    let chartShapes = "";

    if (chartType === "bullseye") {
      const outerR = 165,
        innerR = 26;
      const n = rows.length;
      const step = n > 1 ? (outerR - innerR) / (n - 1) : 0;
      const thick = step * 0.7;
      const aStep = n > 1 ? 160 / (n - 1) : 0;
      const rings = rows
        .map(
          (_row, idx) =>
            `<circle cx="${cx}" cy="${cy}" r="${(innerR + idx * step).toFixed(1)}" fill="none" stroke="${PHASE_COLORS[idx % PHASE_COLORS.length]}" stroke-width="${thick.toFixed(1)}"/>`
        )
        .join("");
      const leaders = rows
        .map((row, idx) => {
          const r = innerR + idx * step;
          const deg = -80 + idx * aStep;
          const p1 = svgPt(cx, cy, r + thick / 2, deg);
          const p2 = svgPt(cx, cy, r + thick / 2 + 18, deg);
          const pl = svgPt(cx, cy, r + thick / 2 + 26, deg);
          const anchor = deg < -10 ? "end" : deg > 10 ? "start" : "middle";
          return `<line x1="${p1.x.toFixed(1)}" y1="${p1.y.toFixed(1)}" x2="${p2.x.toFixed(1)}" y2="${p2.y.toFixed(1)}" stroke="#9aa7bd" stroke-width="1"/>
        <text x="${pl.x.toFixed(1)}" y="${(pl.y + 4).toFixed(1)}" text-anchor="${anchor}" font-size="11" font-weight="700" fill="#111" stroke="white" stroke-width="3" paint-order="stroke" font-family="system-ui,sans-serif">${fmt(row.count)}</text>`;
        })
        .join("");
      chartShapes = `${rings}<circle cx="${cx}" cy="${cy}" r="21" fill="white"/>
        <text x="${cx}" y="${cy + 1}" text-anchor="middle" dominant-baseline="middle" font-size="15" font-weight="800" fill="#111" font-family="system-ui,sans-serif">${fmt(total)}</text>
        ${leaders}`;
    } else {
      const outerR = 165,
        innerR = 84;
      let cursor = -90;
      const slices = rows
        .map((row, idx) => {
          const frac = total === 0 ? 0 : row.count / total;
          const sweep = frac * 360;
          const start = cursor;
          cursor += sweep;
          if (frac === 0) return "";
          const large = sweep > 180 ? 1 : 0;
          const o1 = svgPt(cx, cy, outerR, start),
            o2 = svgPt(cx, cy, outerR, start + sweep);
          const i1 = svgPt(cx, cy, innerR, start + sweep),
            i2 = svgPt(cx, cy, innerR, start);
          return `<path d="M ${o1.x.toFixed(1)} ${o1.y.toFixed(1)} A ${outerR} ${outerR} 0 ${large} 1 ${o2.x.toFixed(1)} ${o2.y.toFixed(1)} L ${i1.x.toFixed(1)} ${i1.y.toFixed(1)} A ${innerR} ${innerR} 0 ${large} 0 ${i2.x.toFixed(1)} ${i2.y.toFixed(1)} Z" fill="${PHASE_COLORS[idx % PHASE_COLORS.length]}" stroke="white" stroke-width="2"/>`;
        })
        .join("");
      chartShapes = `${slices}
        <text x="${cx}" y="${cy - 6}" text-anchor="middle" dominant-baseline="middle" font-size="20" font-weight="800" fill="#111" font-family="system-ui,sans-serif">${fmt(total)}</text>
        <text x="${cx}" y="${cy + 16}" text-anchor="middle" font-size="11" fill="#66708a" font-family="system-ui,sans-serif">records</text>`;
    }

    return `<?xml version="1.0" encoding="utf-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${totalH}">
  <rect width="${W}" height="${totalH}" fill="white"/>
  ${chartShapes}
  ${legendBlock(rows, total, legendX, 40)}
  ${statsRow(chartH + 8)}
</svg>`;
  }

  if (chartType === "bar") {
    const maxCount = Math.max(...rows.map((r) => r.count), 0);
    const barH = 28,
      gap = 12,
      labelW = 220,
      barMaxW = 380;
    const topPad = 16;
    const chartH = topPad + rows.length * (barH + gap);
    const totalH = chartH + footerH + 24;
    const bars = rows
      .map((row, i) => {
        const fillW =
          maxCount === 0 ? 0 : (row.count / maxCount) * barMaxW;
        const y = topPad + i * (barH + gap);
        const label =
          row.label.length > 28
            ? `${row.label.slice(0, 28)}\u2026`
            : row.label;
        const color = PHASE_COLORS[i % PHASE_COLORS.length];
        return `<text x="${pad + labelW - 8}" y="${y + barH / 2 + 5}" font-size="13" fill="#444" text-anchor="end" font-family="system-ui,sans-serif">${label}</text>
      <rect x="${pad + labelW + 4}" y="${y}" width="${fillW.toFixed(1)}" height="${barH}" rx="4" fill="${color}"/>
      <text x="${pad + labelW + 4 + fillW + 8}" y="${y + barH / 2 + 5}" font-size="13" fill="#333" font-weight="600" font-family="system-ui,sans-serif">${fmt(row.count)}</text>`;
      })
      .join("");
    return `<?xml version="1.0" encoding="utf-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${totalH}">
  <rect width="${W}" height="${totalH}" fill="white"/>
  ${bars}
  ${statsRow(chartH + 8)}
</svg>`;
  }

  // Histogram
  const maxCount = Math.max(...rows.map((r) => r.count), 0);
  const chartH = 240,
    labelH = 70;
  const barSlot =
    rows.length > 0 ? Math.floor((W - pad * 2) / rows.length) : 40;
  const barW = Math.max(16, Math.min(60, barSlot - 10));
  const totalH = chartH + labelH + footerH + 24;
  const bars = rows
    .map((row, idx) => {
      const bH =
        maxCount === 0 ? 0 : Math.max(2, (row.count / maxCount) * chartH);
      const x = pad + idx * barSlot + (barSlot - barW) / 2;
      const y = chartH - bH;
      const midX = x + barW / 2;
      const label =
        row.label.length > 11 ? `${row.label.slice(0, 11)}\u2026` : row.label;
      return `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${barW}" height="${bH.toFixed(1)}" rx="4" fill="${PHASE_COLORS[idx % PHASE_COLORS.length]}"/>
    <text x="${midX.toFixed(1)}" y="${(y - 5).toFixed(1)}" text-anchor="middle" font-size="10" font-weight="700" fill="#111" font-family="system-ui,sans-serif">${fmt(row.count)}</text>
    <text x="${midX.toFixed(1)}" y="${(chartH + 14).toFixed(1)}" text-anchor="end" font-size="10" fill="#66708a" font-family="system-ui,sans-serif" transform="rotate(-40 ${midX.toFixed(1)} ${(chartH + 14).toFixed(1)})">${label}</text>`;
    })
    .join("");
  return `<?xml version="1.0" encoding="utf-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${totalH}">
  <rect width="${W}" height="${totalH}" fill="white"/>
  <line x1="${pad}" y1="${chartH}" x2="${W - pad}" y2="${chartH}" stroke="#e2ebfb" stroke-width="1"/>
  ${bars}
  ${statsRow(chartH + labelH + 8)}
</svg>`;
}

function triggerSvgDownload(svgContent: string, filename: string): void {
  const blob = new Blob([svgContent], { type: "image/svg+xml" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `${filename}.svg`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

export default function VisualizationsPage() {
  const backendBaseUrl =
    process.env.NEXT_PUBLIC_BACKEND_BASE_URL ?? "http://127.0.0.1:8000";
  const [dataset, setDataset] = useState<UnifiedDatasetInfo | null>(null);
  const [summary, setSummary] = useState<VisualizationSummary | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [activeField, setActiveField] = useState("Highest Phase");
  const [chartType, setChartType] = useState<ChartType>("pie");

  const handleDownloadChart = () => {
    const label = activeFieldConfig?.label ?? "chart";
    const filename = `${label.toLowerCase().replace(/\s+/g, "-")}-${chartType}`;
    const svg = buildChartSvg(activeRows, chartType, {
      rowsPresent: selectedFieldRowsPresent,
      valueCount: selectedFieldValueCount,
      coverage: selectedFieldCoverage,
      topLabel: selectedFieldTopValue?.label ?? "\u2014",
      topCount: selectedFieldTopValue?.count ?? 0,
    });
    triggerSvgDownload(svg, filename);
  };

  const handleExportDashboard = () => {
    if (typeof window === "undefined") return;
    window.print();
  };

  const handleSelectField = (fieldKey: string) => {
    setActiveField(fieldKey);
  };

  useEffect(() => {
    const savedDataset = readUnifiedDatasetSession();
    setDataset(savedDataset);

    if (!savedDataset) {
      setIsLoading(false);
      return;
    }

    const controller = new AbortController();

    const loadSummary = async () => {
      try {
        const response = await fetch(
          `${backendBaseUrl}/merged/${encodeURIComponent(savedDataset.filename)}/visualization-summary`,
          { signal: controller.signal }
        );

        if (!response.ok) {
          throw new Error(
            "Could not load dashboard data for the merged dataset."
          );
        }

        const payload = (await response.json()) as VisualizationSummary;
        setSummary(payload);
      } catch (loadError) {
        if ((loadError as Error).name === "AbortError") return;
        setError(
          loadError instanceof Error
            ? loadError.message
            : "Could not load dashboard data."
        );
      } finally {
        setIsLoading(false);
      }
    };

    void loadSummary();

    return () => controller.abort();
  }, [backendBaseUrl]);

  const highestPhaseRows = useMemo(
    () =>
      topNWithOthers(
        normalizeRows(summary?.charts.highest_phase ?? [], "highest_phase"),
        6
      ),
    [summary]
  );
  const indicationPhaseRows = useMemo(
    () =>
      normalizeRows(
        summary?.charts.indication_phases ?? [],
        "indication_phase"
      ),
    [summary]
  );
  const mechanismRows = useMemo(
    () =>
      normalizeRows(
        summary?.charts.mechanisms_of_action ?? [],
        "mechanism_of_action"
      ),
    [summary]
  );
  const routeRows = useMemo(
    () =>
      normalizeRows(summary?.charts.route_of_admin ?? [], "route_of_admin"),
    [summary]
  );

  const fieldItems = useMemo(
    () => [
      {
        key: "Highest Phase",
        label: "Highest Phase",
        detail: `${summary?.metrics.unique_highest_phases ?? 0} distinct values`,
        swatch: PHASE_COLORS[0],
        rows: highestPhaseRows,
        statsKey: "highest_phase",
      },
      {
        key: "Indication Phases",
        label: "Indication Phases",
        detail: `${summary?.charts.indication_phases.length ?? 0} chart buckets`,
        swatch: PHASE_COLORS[1],
        rows: indicationPhaseRows,
        statsKey: "indication_phases",
      },
      {
        key: "Mechanisms of Action",
        label: "Mechanisms of Action",
        detail: `${summary?.charts.mechanisms_of_action.length ?? 0} chart buckets`,
        swatch: PHASE_COLORS[2],
        rows: mechanismRows,
        statsKey: "mechanisms_of_action",
      },
      {
        key: "Route of Admin",
        label: "Route of Admin",
        detail: `${summary?.charts.route_of_admin.length ?? 0} chart buckets`,
        swatch: PHASE_COLORS[3],
        rows: routeRows,
        statsKey: "route_of_admin",
      },
    ],
    [highestPhaseRows, indicationPhaseRows, mechanismRows, routeRows, summary]
  );

  const activeFieldConfig =
    fieldItems.find((field) => field.key === activeField) ?? fieldItems[0];
  const activeRows = activeFieldConfig?.rows ?? [];
  const activeLegendRows = activeRows.slice(0, 7);
  const selectedFieldBucketTotal = activeRows.reduce(
    (sum, row) => sum + row.count,
    0
  );
  const selectedFieldStats =
    summary?.field_stats?.[activeFieldConfig?.statsKey ?? ""];
  const selectedFieldRowsPresent =
    selectedFieldStats?.rows_present ?? selectedFieldBucketTotal;
  const selectedFieldValueCount =
    selectedFieldStats?.value_count ?? selectedFieldBucketTotal;
  const selectedFieldCoverage =
    summary && summary.metrics.total_merged_records > 0
      ? (selectedFieldRowsPresent / summary.metrics.total_merged_records) * 100
      : 0;
  const selectedFieldTopValue = activeRows[0];
  const fieldTotals = fieldItems.map((field) => ({
    label: field.label,
    count:
      summary?.field_stats?.[field.statsKey]?.rows_present ??
      field.rows.reduce((sum, row) => sum + row.count, 0),
  }));

  return (
    <div className="content-page dashboard-page">
      {!dataset ? (
        <div className="empty-state">
          <i className="fa-solid fa-chart-bar empty-state-icon" aria-hidden="true" />
          <div className="empty-state-title">No merged dataset available yet</div>
          <p className="empty-state-body">
            Upload and merge source files first, then this page will visualize
            the unified dataset.
          </p>
          <Link href="/" className="btn-primary">
            Go to Upload
          </Link>
        </div>
      ) : (
        <>
          <div className="dashboard-hero-card">
            <div>
              <p className="eyebrow">Discovery Board</p>
              <h2 className="dashboard-title">Merged dataset insights</h2>
              <p className="subtitle">
                Click a field on the left to change the main visual. Export
                prints the full board with charts and summary tables.
              </p>
            </div>
            <div className="dashboard-hero-actions">
              <button
                type="button"
                className="report-button export-button"
                onClick={handleExportDashboard}
              >
                Export Dashboard
              </button>
            </div>
          </div>

          {error ? <p className="error">{error}</p> : null}

          {isLoading ? (
            <div className="block-card">
              <p className="muted">Loading dashboard data...</p>
            </div>
          ) : summary ? (
            <>
              <div className="dashboard-status-row">
                <MetricCard
                  title="Total merged records"
                  value={summary.metrics.total_merged_records}
                />
                <MetricCard
                  title="Unique drugs"
                  value={summary.metrics.unique_drugs}
                />
                <MetricCard
                  title="Unique highest phases"
                  value={summary.metrics.unique_highest_phases}
                />
                <MetricCard
                  title="Records missing key fields"
                  value={
                    summary.metrics
                      .records_with_missing_key_visualization_fields
                  }
                  detail="Missing one or more of highest phase, indication phases, mechanism, or route."
                  compact
                />
              </div>

              <div className="board-layout">
                <aside className="board-sidebar board-sidebar-left">
                  <BoardTile
                    title="Data Source Fields"
                    eyebrow="Field browser"
                  >
                    <div className="field-dropdown-wrap">
                      <label
                        className="field-dropdown-label"
                        htmlFor="field-select"
                      >
                        Select a field to visualize
                      </label>
                      <div className="disease-select-wrapper">
                        <select
                          id="field-select"
                          className="disease-focus-select"
                          value={activeField}
                          onChange={(e) => handleSelectField(e.target.value)}
                        >
                          {fieldItems.map((field) => (
                            <option key={field.key} value={field.key}>
                              {field.label} — {field.detail}
                            </option>
                          ))}
                        </select>
                      </div>
                    </div>
                    <div className="field-list">
                      {fieldItems.length > 0 ? (
                        fieldItems.map((field) => (
                          <button
                            key={field.key}
                            type="button"
                            className={`field-row field-row-button ${
                              activeField === field.key ? "is-active" : ""
                            }`}
                            onClick={() => handleSelectField(field.key)}
                            aria-pressed={activeField === field.key}
                          >
                            <span
                              className="field-swatch"
                              style={{ backgroundColor: field.swatch }}
                            />
                            <div className="field-row-body">
                              <strong>{field.label}</strong>
                              <span>{field.detail}</span>
                            </div>
                            {activeField === field.key ? (
                              <span className="field-row-chip">Selected</span>
                            ) : null}
                          </button>
                        ))
                      ) : (
                        <p className="muted">
                          No fields are available from the merged dataset.
                        </p>
                      )}
                    </div>
                  </BoardTile>

                  <BoardTile title="Dataset Context" eyebrow="Source info">
                    <div className="dataset-meta-list board-dataset-meta">
                      <div>
                        <span className="muted">File</span>
                        <strong>{dataset.filename}</strong>
                      </div>
                      <div>
                        <span className="muted">Sources</span>
                        <strong>{dataset.sources.join(", ")}</strong>
                      </div>
                      {dataset.import_batch_id ? (
                        <div>
                          <span className="muted">Batch ID</span>
                          <strong>{dataset.import_batch_id}</strong>
                        </div>
                      ) : null}
                    </div>
                    <div className="report-buttons board-actions">
                      <a
                        className="report-button"
                        href={`${backendBaseUrl}${dataset.download_url}`}
                        target="_blank"
                        rel="noreferrer"
                      >
                        Download CSV
                      </a>
                      {dataset.xlsx_download_url ? (
                        <a
                          className="report-button"
                          href={`${backendBaseUrl}${dataset.xlsx_download_url}`}
                          target="_blank"
                          rel="noreferrer"
                        >
                          Download XLSX
                        </a>
                      ) : null}
                    </div>
                  </BoardTile>
                </aside>

                <section className="board-canvas">
                  <div className="board-canvas-grid">
                    <BoardTile
                      title={`Focus: ${activeFieldConfig?.label ?? "Field"}`}
                      eyebrow="Primary chart"
                      className="board-tile-large"
                      headerActions={
                        <div className="chart-tile-actions">
                          <div className="chart-type-toggle">
                            {CHART_TYPES.map((ct) => (
                              <button
                                key={ct.key}
                                type="button"
                                className={`chart-type-btn${
                                  chartType === ct.key ? " is-active" : ""
                                }`}
                                onClick={() => setChartType(ct.key)}
                              >
                                {ct.label}
                              </button>
                            ))}
                          </div>
                          <button
                            type="button"
                            className="chart-download-btn"
                            onClick={handleDownloadChart}
                            title="Download chart"
                          >
                            ↓ Download
                          </button>
                        </div>
                      }
                    >
                      <div>
                        {chartType === "bullseye" && (
                          <HighestPhaseBullseye rows={activeRows} compact />
                        )}
                        {chartType === "pie" && (
                          <PieChart rows={activeRows} />
                        )}
                        {chartType === "bar" && (
                          <HorizontalBarChart
                            rows={activeRows}
                            emptyMessage="No values available for the selected field."
                            compact
                          />
                        )}
                        {chartType === "histogram" && (
                          <HistogramChart rows={activeRows} />
                        )}
                      </div>
                      <div className="selected-field-summary">
                        <div>
                          <span className="muted">Rows with values</span>
                          <strong>{formatCount(selectedFieldRowsPresent)}</strong>
                        </div>
                        <div>
                          <span className="muted">Coverage</span>
                          <strong>{selectedFieldCoverage.toFixed(1)}%</strong>
                        </div>
                        <div>
                          <span className="muted">Values counted</span>
                          <strong>{formatCount(selectedFieldValueCount)}</strong>
                        </div>
                        <div>
                          <span className="muted">Top value</span>
                          <strong>
                            {selectedFieldTopValue
                              ? `${selectedFieldTopValue.label} (${formatCount(
                                  selectedFieldTopValue.count
                                )})`
                              : "No data"}
                          </strong>
                        </div>
                      </div>
                    </BoardTile>

                    <BoardTile
                      title={`Top ${activeFieldConfig?.label ?? "Rows"}`}
                      eyebrow="Summary table"
                      className="board-tile-large"
                    >
                      {activeRows.length > 0 ? (
                        <div className="table-wrap board-preview-wrap">
                          <table className="upload-table board-preview-table">
                            <thead>
                              <tr>
                                <th>
                                  {activeFieldConfig?.label ?? "Field"}
                                </th>
                                <th>Count</th>
                              </tr>
                            </thead>
                            <tbody>
                              {activeRows.map((row) => (
                                <tr key={row.label}>
                                  <td>{row.label}</td>
                                  <td>{formatCount(row.count)}</td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      ) : (
                        <p className="muted">No phase rows available.</p>
                      )}
                    </BoardTile>

                    <BoardTile
                      title={`Selected ${activeFieldConfig?.label ?? "field"} breakdown`}
                      eyebrow="Field drill-down"
                      className="board-tile-medium"
                    >
                      <HorizontalBarChart
                        rows={activeRows}
                        emptyMessage="No values are available for the selected field."
                        compact
                      />
                    </BoardTile>

                    <BoardTile
                      title="Field totals"
                      eyebrow="Browser summary"
                      className="board-tile-medium"
                    >
                      <HorizontalBarChart
                        rows={topNWithOthers(fieldTotals, 4)}
                        emptyMessage="No field totals are available."
                        compact
                      />
                    </BoardTile>

                    <BoardTile
                      title="Route of Admin"
                      eyebrow="Breakdown"
                      className="board-tile-medium"
                    >
                      <HorizontalBarChart
                        rows={routeRows}
                        emptyMessage="No route values are available."
                        compact
                      />
                    </BoardTile>
                  </div>
                </section>

                <aside className="board-sidebar board-sidebar-right">
                  <BoardTile title="Active Focus" eyebrow="Selected field">
                    <div className="sheet-filters">
                      <p className="muted">
                        The field browser drives the main chart, the summary
                        table, and the compact drill-down panels.
                      </p>
                      <div className="field-focus-pill">
                        {activeFieldConfig?.label}
                      </div>
                      <div className="selected-field-summary selected-field-summary-compact">
                        <div>
                          <span className="muted">Rows</span>
                          <strong>{formatCount(selectedFieldRowsPresent)}</strong>
                        </div>
                        <div>
                          <span className="muted">Coverage</span>
                          <strong>{selectedFieldCoverage.toFixed(1)}%</strong>
                        </div>
                      </div>
                    </div>
                  </BoardTile>

                  <BoardTile title="Legends" eyebrow="Color key">
                    <div className="donut-legend">
                      {activeLegendRows.map((row, index) => {
                        const total = activeRows.reduce(
                          (sum, item) => sum + item.count,
                          0
                        );
                        const percentage =
                          total === 0 ? 0 : (row.count / total) * 100;
                        return (
                          <div key={row.label} className="legend-row">
                            <span
                              className="legend-swatch"
                              style={{
                                backgroundColor:
                                  PHASE_COLORS[index % PHASE_COLORS.length],
                              }}
                            />
                            <span className="legend-label">{row.label}</span>
                            <span className="legend-value">
                              {formatCount(row.count)} ({percentage.toFixed(0)}
                              %)
                            </span>
                          </div>
                        );
                      })}
                    </div>
                  </BoardTile>

                  <BoardTile title="Dataset Actions" eyebrow="Exports">
                    <div className="report-buttons board-actions">
                      <button
                        type="button"
                        className="report-button export-button"
                        onClick={handleExportDashboard}
                      >
                        Export Dashboard
                      </button>
                      <button
                        type="button"
                        className="report-button"
                        onClick={handleDownloadChart}
                      >
                        Download Chart SVG
                      </button>
                    </div>
                  </BoardTile>
                </aside>
              </div>
            </>
          ) : (
            <div className="block-card">
              <p className="muted">
                No visualization summary is available for this merged dataset.
              </p>
            </div>
          )}
        </>
      )}
    </div>
  );
}
