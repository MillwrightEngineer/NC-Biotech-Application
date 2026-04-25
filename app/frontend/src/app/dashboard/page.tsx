"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import { AppNavigation } from "@/components/AppNavigation";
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
}: {
  title: string;
  value: number;
  detail?: string;
}) {
  return (
    <div className="summary-card metric-card">
      <div className="metric-label">{title}</div>
      <p>{formatCount(value)}</p>
      {detail ? <div className="metric-detail">{detail}</div> : null}
    </div>
  );
}

function HorizontalBarChart({
  title,
  rows,
  emptyMessage,
}: {
  title: string;
  rows: CountRow[];
  emptyMessage: string;
}) {
  const maxCount = Math.max(...rows.map((row) => row.count), 0);

  return (
    <div className="block-card chart-card">
      <div className="chart-card-header">
        <div>
          <div className="section-title">{title}</div>
          <p className="muted chart-subtitle">Top values across merged records.</p>
        </div>
      </div>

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

function HighestPhaseBullseye({ rows }: { rows: CountRow[] }) {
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
    <div className="block-card chart-card">
      <div className="chart-card-header">
        <div>
          <div className="section-title">Highest Phase Distribution</div>
          <p className="muted chart-subtitle">
            Share of merged records by clean `highest_phase`.
          </p>
        </div>
      </div>

      {rows.length === 0 ? (
        <p className="muted">No highest phase values are available.</p>
      ) : (
        <div className="donut-layout">
          <div className="donut-shell" aria-hidden="true">
            <svg viewBox="0 0 280 220" style={{ width: "100%", height: "100%", transform: "none", overflow: "visible" }}>
              {rows.map((row, idx) => {
                const r = innerR + idx * step;
                return (
                  <circle
                    key={row.label}
                    cx={cx} cy={cy} r={r}
                    fill="none"
                    stroke={PHASE_COLORS[idx % PHASE_COLORS.length]}
                    strokeWidth={ringThickness}
                  />
                );
              })}

              {/* Center label */}
              <text x={cx} y={cy + 1} textAnchor="middle" dominantBaseline="middle"
                fontSize="8" fontWeight="bold" fill="#111">
                {formatCount(total)}
              </text>

              {/* Lines first */}
              {rows.map((row, idx) => {
                const r = innerR + idx * step;
                const angleDeg = -80 + idx * angleStep;
                const angleRad = (angleDeg * Math.PI) / 180;
                const x1 = cx + (r + ringThickness / 2) * Math.cos(angleRad);
                const y1 = cy + (r + ringThickness / 2) * Math.sin(angleRad);
                const x2 = cx + (r + ringThickness / 2 + 16) * Math.cos(angleRad);
                const y2 = cy + (r + ringThickness / 2 + 16) * Math.sin(angleRad);
                return <line key={row.label} x1={x1} y1={y1} x2={x2} y2={y2} stroke="#6b7280" strokeWidth={1} />;
              })}

              {/* Labels on top of everything */}
              {rows.map((row, idx) => {
                const r = innerR + idx * step;
                const angleDeg = -80 + idx * angleStep;
                const angleRad = (angleDeg * Math.PI) / 180;
                const labelX = cx + (r + ringThickness / 2 + 20) * Math.cos(angleRad);
                const labelY = cy + (r + ringThickness / 2 + 20) * Math.sin(angleRad);
                const anchor = angleDeg < -10 ? "end" : angleDeg > 10 ? "start" : "middle";
                const label = formatCount(row.count);
                return (
                  <g key={row.label}>
                    <text
                      x={labelX} y={labelY}
                      textAnchor={anchor}
                      dominantBaseline="middle"
                      fontSize="8.5" fontWeight="600"
                      stroke="white" strokeWidth={3} paintOrder="stroke"
                      fill="#111"
                    >
                      {label}
                    </text>
                  </g>
                );
              })}
            </svg>
          </div>

          <div className="donut-legend">
            {rows.map((row, index) => {
              const percentage = total === 0 ? 0 : (row.count / total) * 100;
              return (
                <div key={row.label} className="legend-row">
                  <span
                    className="legend-swatch"
                    style={{ backgroundColor: PHASE_COLORS[index % PHASE_COLORS.length] }}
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

export default function DashboardPage() {
  const backendBaseUrl =
    process.env.NEXT_PUBLIC_BACKEND_BASE_URL ?? "http://127.0.0.1:8000";
  const [dataset, setDataset] = useState<UnifiedDatasetInfo | null>(null);
  const [summary, setSummary] = useState<VisualizationSummary | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const handleExportDashboard = () => {
    if (typeof window === "undefined") return;
    window.print();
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
          `${backendBaseUrl}/merged/${encodeURIComponent(
            savedDataset.filename
          )}/visualization-summary`,
          { signal: controller.signal }
        );

        if (!response.ok) {
          throw new Error("Could not load dashboard data for the merged dataset.");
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
    () => topNWithOthers(normalizeRows(summary?.charts.highest_phase ?? [], "highest_phase"), 6),
    [summary]
  );
  const indicationPhaseRows = useMemo(
    () => normalizeRows(summary?.charts.indication_phases ?? [], "indication_phase"),
    [summary]
  );
  const mechanismRows = useMemo(
    () =>
      normalizeRows(summary?.charts.mechanisms_of_action ?? [], "mechanism_of_action"),
    [summary]
  );
  const routeRows = useMemo(
    () => normalizeRows(summary?.charts.route_of_admin ?? [], "route_of_admin"),
    [summary]
  );

  return (
    <main className="page">
      <section className="panel dashboard-panel">
        <AppNavigation />

        {!dataset ? (
          <div className="empty-dashboard">
            <div className="block-card">
              <div className="section-title">No merged dataset available yet</div>
              <p className="muted">
                Upload and merge source files from the main app first, then this
                dashboard will visualize the latest unified dataset.
              </p>
              <div className="report-buttons">
                <Link href="/" className="report-button">
                  Go to Main App
                </Link>
              </div>
            </div>
          </div>
        ) : (
          <>
            <div className="dashboard-header-card">
              <div>
                <p className="eyebrow">Visualization Dashboard</p>
                <h2 className="dashboard-title">Merged dataset insights</h2>
                <p className="subtitle">
                  Counts below are calculated from the latest merged dataset export.
                </p>
              </div>
              <div className="dashboard-meta dashboard-actions">
                <span className="status-pill status-accepted">
                  {formatCount(dataset.record_count)} merged rows
                </span>
                {dataset.export_timestamp ? (
                  <span className="muted">
                    Exported{" "}
                    {new Date(dataset.export_timestamp).toLocaleString("en-US")}
                  </span>
                ) : null}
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
                <div className="summary-grid">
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
                      summary.metrics.records_with_missing_key_visualization_fields
                    }
                    detail="Missing one or more of highest phase, indication phases, mechanism, or route."
                  />
                </div>

                <div className="summary-grid dashboard-main-grid">
                  <HighestPhaseBullseye rows={highestPhaseRows} />
                  <div className="block-card chart-card dataset-info-card">
                    <div className="section-title">Dataset context</div>
                    <div className="dataset-meta-list">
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
                    <div className="report-buttons">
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
                  </div>
                </div>

                <div className="dashboard-chart-grid">
                  <HorizontalBarChart
                    title="Indication Phases"
                    rows={indicationPhaseRows}
                    emptyMessage="No indication phase values are available."
                  />
                  <HorizontalBarChart
                    title="Mechanisms of Action"
                    rows={mechanismRows}
                    emptyMessage="No mechanism values are available."
                  />
                  <HorizontalBarChart
                    title="Routes of Administration"
                    rows={routeRows}
                    emptyMessage="No route values are available."
                  />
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
      </section>
    </main>
  );
}
