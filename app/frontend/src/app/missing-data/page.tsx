"use client";

import { useEffect, useState } from "react";
import {
  readUnifiedDatasetSession,
  type UnifiedDatasetInfo,
} from "@/lib/upload-session";

type VisualizationSummary = {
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

type MissingField = {
  label: string;
  present: number;
  missing: number;
  total: number;
  missingPct: number;
};

const BACKEND_BASE_URL =
  typeof window !== "undefined"
    ? (process.env.NEXT_PUBLIC_BACKEND_BASE_URL ?? "http://127.0.0.1:8000")
    : "http://127.0.0.1:8000";

export default function MissingDataPage() {
  const [dataset, setDataset] = useState<UnifiedDatasetInfo | null>(null);
  const [summary, setSummary] = useState<VisualizationSummary | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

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
        const res = await fetch(
          `${BACKEND_BASE_URL}/merged/${encodeURIComponent(
            savedDataset.filename
          )}/visualization-summary`,
          { signal: controller.signal }
        );
        if (!res.ok) throw new Error("Failed to load visualization summary.");
        const payload = (await res.json()) as VisualizationSummary;
        setSummary(payload);
      } catch (err) {
        if ((err as Error).name === "AbortError") return;
        setError(err instanceof Error ? err.message : "Failed to load data.");
      } finally {
        setIsLoading(false);
      }
    };

    void loadSummary();
    return () => controller.abort();
  }, []);

  const total = summary?.metrics.total_merged_records ?? 0;

  const missingFields: MissingField[] = summary
    ? [
        {
          label: "Highest Phase",
          present: summary.charts.highest_phase.reduce(
            (s, r) => s + r.count,
            0
          ),
          missing:
            total -
            summary.charts.highest_phase.reduce((s, r) => s + r.count, 0),
          total,
          missingPct:
            total === 0
              ? 0
              : ((total -
                  summary.charts.highest_phase.reduce(
                    (s, r) => s + r.count,
                    0
                  )) /
                  total) *
                100,
        },
        {
          label: "Indication Phases",
          present: summary.charts.indication_phases.reduce(
            (s, r) => s + r.count,
            0
          ),
          missing:
            total -
            summary.charts.indication_phases.reduce((s, r) => s + r.count, 0),
          total,
          missingPct:
            total === 0
              ? 0
              : ((total -
                  summary.charts.indication_phases.reduce(
                    (s, r) => s + r.count,
                    0
                  )) /
                  total) *
                100,
        },
        {
          label: "Mechanism of Action",
          present: summary.charts.mechanisms_of_action.reduce(
            (s, r) => s + r.count,
            0
          ),
          missing:
            total -
            summary.charts.mechanisms_of_action.reduce(
              (s, r) => s + r.count,
              0
            ),
          total,
          missingPct:
            total === 0
              ? 0
              : ((total -
                  summary.charts.mechanisms_of_action.reduce(
                    (s, r) => s + r.count,
                    0
                  )) /
                  total) *
                100,
        },
        {
          label: "Route of Admin",
          present: summary.charts.route_of_admin.reduce(
            (s, r) => s + r.count,
            0
          ),
          missing:
            total -
            summary.charts.route_of_admin.reduce((s, r) => s + r.count, 0),
          total,
          missingPct:
            total === 0
              ? 0
              : ((total -
                  summary.charts.route_of_admin.reduce(
                    (s, r) => s + r.count,
                    0
                  )) /
                  total) *
                100,
        },
      ].filter((f) => f.missing > 0)
    : [];

  const totalMissing = missingFields.reduce((s, f) => s + f.missing, 0);
  const recordsWithAnyMissing =
    summary?.metrics.records_with_missing_key_visualization_fields ?? 0;

  return (
    <div className="content-page">
      <div className="page-header-row">
        <div>
          <h1 className="page-title">Missing Data</h1>
          <p className="page-subtitle">
            Fields with incomplete values across merged records
          </p>
        </div>
      </div>

      {!dataset && !isLoading && (
        <div className="empty-state">
          <i
            className="fa-solid fa-database empty-state-icon"
            aria-hidden="true"
          />
          <div className="empty-state-title">No dataset loaded</div>
          <p className="empty-state-body">
            Upload your datasets to see missing data analysis.
          </p>
          <a href="/" className="btn-primary">
            Go to Upload
          </a>
        </div>
      )}

      {isLoading && (
        <div className="section-card">
          <p className="muted-text">Loading missing data analysis&hellip;</p>
        </div>
      )}

      {error && (
        <div className="upload-error-banner">
          <i className="fa-solid fa-triangle-exclamation" aria-hidden="true" />
          {error}
        </div>
      )}

      {!isLoading && summary && (
        <>
          <div className="stat-cards">
            <div className="stat-card">
              <div className="stat-card-label">Total Records</div>
              <div className="stat-card-value">{total.toLocaleString()}</div>
            </div>
            <div className="stat-card">
              <div className="stat-card-label">Records Missing Key Fields</div>
              <div className="stat-card-value">
                {recordsWithAnyMissing.toLocaleString()}
              </div>
            </div>
            <div className="stat-card">
              <div className="stat-card-label">Total Missing Values</div>
              <div className="stat-card-value">
                {totalMissing.toLocaleString()}
              </div>
            </div>
            <div className="stat-card">
              <div className="stat-card-label">Fields Analyzed</div>
              <div className="stat-card-value">4</div>
            </div>
          </div>

          {missingFields.length > 0 && (
            <div className="section-card">
              <div className="section-card-title">Missing Values by Field</div>
              <div className="hbar-chart">
                {missingFields.map((f) => (
                  <div key={f.label} className="hbar-row">
                    <div className="hbar-label">{f.label}</div>
                    <div className="hbar-track">
                      <div
                        className="hbar-fill hbar-fill-warn"
                        style={{ width: `${Math.min(100, f.missingPct)}%` }}
                      />
                    </div>
                    <div className="hbar-count">
                      {f.missing.toLocaleString()} ({f.missingPct.toFixed(1)}%)
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {missingFields.length > 0 && (
            <div className="section-card">
              <div className="section-card-title">Field Completeness Detail</div>
              <div className="table-scroll">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Field</th>
                      <th>Present</th>
                      <th>Missing</th>
                      <th>Total</th>
                      <th>Completeness</th>
                    </tr>
                  </thead>
                  <tbody>
                    {missingFields.map((f) => (
                      <tr key={f.label}>
                        <td>{f.label}</td>
                        <td>{f.present.toLocaleString()}</td>
                        <td>{f.missing.toLocaleString()}</td>
                        <td>{f.total.toLocaleString()}</td>
                        <td>
                          <span
                            className={`status-badge ${
                              f.missingPct < 10
                                ? "status-ok"
                                : f.missingPct < 30
                                ? "status-warn"
                                : "status-error"
                            }`}
                          >
                            {(100 - f.missingPct).toFixed(1)}%
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {missingFields.length === 0 && (
            <div className="section-card">
              <p className="muted-text">
                No missing values detected in the key visualization fields.
              </p>
            </div>
          )}
        </>
      )}
    </div>
  );
}
