"use client";

import { useEffect, useState } from "react";
import {
  readUnifiedDatasetSession,
  readUploadResult,
  type UnifiedDatasetInfo,
  type UploadResultSession,
} from "@/lib/upload-session";

const BACKEND_BASE_URL =
  typeof window !== "undefined"
    ? (process.env.NEXT_PUBLIC_BACKEND_BASE_URL ?? "http://127.0.0.1:8000")
    : "http://127.0.0.1:8000";

export default function OverviewPage() {
  const [dataset, setDataset] = useState<UnifiedDatasetInfo | null>(null);
  const [result, setResult] = useState<UploadResultSession | null>(null);

  useEffect(() => {
    setDataset(readUnifiedDatasetSession());
    setResult(readUploadResult());
  }, []);

  const execSummary = result?.summary_outputs?.executive?.summary;
  const analystSummary = result?.summary_outputs?.analyst?.summary;
  const executiveTxtUrl = result?.summary_outputs?.executive?.txt_download_url;
  const analystTxtUrl = result?.summary_outputs?.analyst?.txt_download_url;

  const mergedCount =
    execSummary?.merged_record_count ??
    analystSummary?.batch_summary?.merged_record_count ??
    dataset?.record_count ??
    0;
  const conflictCount = execSummary?.conflict_count ?? analystSummary?.conflicts?.total_conflicts ?? 0;
  const recordsWithConflicts =
    execSummary?.records_with_conflicts ??
    analystSummary?.conflicts?.records_with_conflicts ??
    0;
  const duplicatesRemoved =
    analystSummary?.batch_summary?.records_collapsed_during_merge ?? 0;
  const sourcesUsed = dataset?.sources?.length ?? 0;

  const topStages = execSummary?.top_stages ?? analystSummary?.counts?.by_stage ?? [];
  const topIndications =
    execSummary?.top_indications ?? analystSummary?.counts?.by_indication ?? [];

  const hasData = dataset !== null || result !== null;

  return (
    <div className="content-page">
      <div className="page-header-row">
        <div>
          <h1 className="page-title">Overview</h1>
          <p className="page-subtitle">
            {dataset
              ? `${dataset.filename} \u00b7 ${dataset.sources?.join(", ") ?? ""}`
              : "No dataset loaded yet"}
          </p>
        </div>
        {dataset && (
          <a
            className="btn-export"
            href={`${BACKEND_BASE_URL}${dataset.download_url}`}
            target="_blank"
            rel="noreferrer"
          >
            <i className="fa-solid fa-download" aria-hidden="true" />
            Export Merged CSV
          </a>
        )}
      </div>

      {!hasData && (
        <div className="empty-state">
          <i className="fa-solid fa-database empty-state-icon" aria-hidden="true" />
          <div className="empty-state-title">No dataset loaded</div>
          <p className="empty-state-body">
            Upload your Adis Insights and GlobalData files to see the overview.
          </p>
          <a href="/" className="btn-primary">
            Go to Upload
          </a>
        </div>
      )}

      {hasData && (
        <>
          {/* Stat cards */}
          <div className="stat-cards">
            <div className="stat-card">
              <div className="stat-card-label">Merged Records</div>
              <div className="stat-card-value">{mergedCount.toLocaleString()}</div>
            </div>
            <div className="stat-card">
              <div className="stat-card-label">Total Conflicts</div>
              <div className="stat-card-value">{conflictCount.toLocaleString()}</div>
            </div>
            <div className="stat-card">
              <div className="stat-card-label">Records with Conflicts</div>
              <div className="stat-card-value">{recordsWithConflicts.toLocaleString()}</div>
            </div>
            <div className="stat-card">
              <div className="stat-card-label">Duplicates Removed</div>
              <div className="stat-card-value">{duplicatesRemoved.toLocaleString()}</div>
            </div>
            <div className="stat-card">
              <div className="stat-card-label">Sources Used</div>
              <div className="stat-card-value">{sourcesUsed}</div>
            </div>
          </div>

          {/* Executive summary text */}
          {execSummary && (
            <div className="section-card">
              <div className="section-card-title">Executive Summary</div>
              <div className="exec-summary-grid">
                {execSummary.import_batch_id && (
                  <div className="exec-summary-row">
                    <span className="exec-summary-key">Import Batch</span>
                    <span className="exec-summary-val">
                      {execSummary.import_batch_id}
                    </span>
                  </div>
                )}
                {execSummary.generated_at && (
                  <div className="exec-summary-row">
                    <span className="exec-summary-key">Generated</span>
                    <span className="exec-summary-val">
                      {new Date(execSummary.generated_at).toLocaleString()}
                    </span>
                  </div>
                )}
                {execSummary.source_record_counts &&
                  Object.entries(execSummary.source_record_counts).map(
                    ([src, cnt]) => (
                      <div key={src} className="exec-summary-row">
                        <span className="exec-summary-key">{src} records</span>
                        <span className="exec-summary-val">
                          {(cnt as number).toLocaleString()}
                        </span>
                      </div>
                    )
                  )}
              </div>
            </div>
          )}

          {/* Distribution Analysis */}
          {(topStages.length > 0 || topIndications.length > 0) && (
            <div className="section-card">
              <div className="section-card-title">Distribution Analysis</div>
              <div className="distribution-grid">
                {topStages.length > 0 && (
                  <div className="distribution-chart">
                    <div className="distribution-chart-title">
                      Records by Development Stage
                    </div>
                    <div className="hbar-chart">
                      {(() => {
                        const max = Math.max(...topStages.map((r) => Number(r.count)), 1);
                        return topStages.slice(0, 10).map((row) => {
                          const pct = Math.round((Number(row.count) / max) * 100);
                          return (
                            <div key={row.highest_phase} className="hbar-row">
                              <div className="hbar-label">{row.highest_phase}</div>
                              <div className="hbar-track">
                                <div
                                  className="hbar-fill"
                                  style={{ width: `${pct}%` }}
                                />
                              </div>
                              <div className="hbar-count">
                                {row.count.toLocaleString()}
                              </div>
                            </div>
                          );
                        });
                      })()}
                    </div>
                  </div>
                )}
                {topIndications.length > 0 && (
                  <div className="distribution-chart">
                    <div className="distribution-chart-title">
                      Top Indications
                    </div>
                    <div className="hbar-chart">
                      {(() => {
                        const max = Math.max(...topIndications.map((r) => Number(r.count)), 1);
                        return topIndications.slice(0, 10).map((row) => {
                          const pct = Math.round((Number(row.count) / max) * 100);
                          return (
                            <div key={row.indication} className="hbar-row">
                              <div className="hbar-label">{row.indication}</div>
                              <div className="hbar-track">
                                <div
                                  className="hbar-fill"
                                  style={{ width: `${pct}%` }}
                                />
                              </div>
                              <div className="hbar-count">
                                {row.count.toLocaleString()}
                              </div>
                            </div>
                          );
                        });
                      })()}
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}

          {(executiveTxtUrl || analystTxtUrl) && (
            <div className="section-card">
              <div className="section-card-title">Summary Exports</div>
              <div className="report-buttons">
                {executiveTxtUrl ? (
                  <a
                    className="btn-export"
                    href={`${BACKEND_BASE_URL}${executiveTxtUrl}`}
                    target="_blank"
                    rel="noreferrer"
                  >
                    <i className="fa-solid fa-file-lines" aria-hidden="true" />
                    Download Executive TXT
                  </a>
                ) : null}

                {analystTxtUrl ? (
                  <a
                    className="btn-export"
                    href={`${BACKEND_BASE_URL}${analystTxtUrl}`}
                    target="_blank"
                    rel="noreferrer"
                  >
                    <i className="fa-solid fa-file-lines" aria-hidden="true" />
                    Download Analyst TXT
                  </a>
                ) : null}
              </div>
            </div>
          )}

          {/* XLSX export if available */}
          {dataset?.xlsx_download_url && (
            <div style={{ marginTop: "12px" }}>
              <a
                className="btn-export"
                href={`${BACKEND_BASE_URL}${dataset.xlsx_download_url}`}
                target="_blank"
                rel="noreferrer"
              >
                <i className="fa-solid fa-file-excel" aria-hidden="true" />
                Export XLSX
              </a>
            </div>
          )}
        </>
      )}
    </div>
  );
}
