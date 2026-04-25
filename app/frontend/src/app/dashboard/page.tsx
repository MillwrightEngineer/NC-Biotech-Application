"use client";

import Link from "next/link";
import { useEffect, useMemo, useState, type ReactNode } from "react";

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
}: {
  title: string;
  eyebrow?: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`board-tile ${className}`.trim()}>
      <div className="board-tile-header">
        <div>
          {eyebrow ? <p className="board-tile-eyebrow">{eyebrow}</p> : null}
          <h3>{title}</h3>
        </div>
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
            <p className="muted chart-subtitle">Share of merged records by clean `highest_phase`.</p>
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
                const anchor = angleDeg < -10 ? "end" : angleDeg > 10 ? "start" : "middle";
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
  const [activeField, setActiveField] = useState("Highest Phase");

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
    () => normalizeRows(summary?.charts.mechanisms_of_action ?? [], "mechanism_of_action"),
    [summary]
  );
  const routeRows = useMemo(
    () => normalizeRows(summary?.charts.route_of_admin ?? [], "route_of_admin"),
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
      },
      {
        key: "Indication Phases",
        label: "Indication Phases",
        detail: `${summary?.charts.indication_phases.length ?? 0} chart buckets`,
        swatch: PHASE_COLORS[1],
        rows: indicationPhaseRows,
      },
      {
        key: "Mechanisms of Action",
        label: "Mechanisms of Action",
        detail: `${summary?.charts.mechanisms_of_action.length ?? 0} chart buckets`,
        swatch: PHASE_COLORS[2],
        rows: mechanismRows,
      },
      {
        key: "Route of Admin",
        label: "Route of Admin",
        detail: `${summary?.charts.route_of_admin.length ?? 0} chart buckets`,
        swatch: PHASE_COLORS[3],
        rows: routeRows,
      },
    ],
    [highestPhaseRows, indicationPhaseRows, mechanismRows, routeRows, summary]
  );

  const activeFieldConfig =
    fieldItems.find((field) => field.key === activeField) ?? fieldItems[0];
  const activeRows = activeFieldConfig?.rows ?? [];
  const activeLegendRows = activeRows.slice(0, 7);
  const selectedFieldTotal = activeRows.reduce((sum, row) => sum + row.count, 0);
  const selectedFieldCoverage =
    summary && summary.metrics.total_merged_records > 0
      ? (selectedFieldTotal / summary.metrics.total_merged_records) * 100
      : 0;
  const selectedFieldTopValue = activeRows[0];
  const fieldTotals = fieldItems.map((field) => ({
    label: field.label,
    count: field.rows.reduce((sum, row) => sum + row.count, 0),
  }));

  return (
    <main className="page dashboard-page">
      <section className="panel dashboard-panel board-panel">
        <AppNavigation />

        {!dataset ? (
          <div className="empty-dashboard">
            <div className="block-card">
              <div className="section-title">No merged dataset available yet</div>
              <p className="muted">
                Upload and merge source files from the main app first, then this dashboard
                will visualize the latest unified dataset.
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
            <div className="dashboard-hero-card">
              <div>
                <p className="eyebrow">Discovery Board</p>
                <h2 className="dashboard-title">Merged dataset insights</h2>
                <p className="subtitle">
                  Click a field on the left to change the main visual. Export prints the
                  full board with charts and summary tables.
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
                    value={summary.metrics.records_with_missing_key_visualization_fields}
                    detail="Missing one or more of highest phase, indication phases, mechanism, or route."
                    compact
                  />
                </div>

                <div className="board-layout">
                  <aside className="board-sidebar board-sidebar-left">
                    <BoardTile title="Data Source Fields" eyebrow="Field browser">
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
                              <span className="field-swatch" style={{ backgroundColor: field.swatch }} />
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
                          <p className="muted">No fields are available from the merged dataset.</p>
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
                      >
                        <HighestPhaseBullseye rows={activeRows} compact />
                        <div className="selected-field-summary">
                          <div>
                            <span className="muted">Records represented</span>
                            <strong>{formatCount(selectedFieldTotal)}</strong>
                          </div>
                          <div>
                            <span className="muted">Coverage</span>
                            <strong>{selectedFieldCoverage.toFixed(1)}%</strong>
                          </div>
                          <div>
                            <span className="muted">Top value</span>
                            <strong>{selectedFieldTopValue?.label ?? "No data"}</strong>
                          </div>
                          <div>
                            <span className="muted">Top count</span>
                            <strong>
                              {selectedFieldTopValue ? formatCount(selectedFieldTopValue.count) : "0"}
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
                                  <th>{activeFieldConfig?.label ?? "Field"}</th>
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
                          The field browser drives the main chart, the summary table, and the
                          compact drill-down panels.
                        </p>
                        <div className="field-focus-pill">{activeFieldConfig?.label}</div>
                        <div className="selected-field-summary selected-field-summary-compact">
                          <div>
                            <span className="muted">Records</span>
                            <strong>{formatCount(selectedFieldTotal)}</strong>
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
                          const total = activeRows.reduce((sum, item) => sum + item.count, 0);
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
      </section>
    </main>
  );
}
