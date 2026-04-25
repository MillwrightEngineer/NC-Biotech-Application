"use client";

import { useEffect, useState } from "react";
import {
  readUploadResult,
  type UploadResultSession,
} from "@/lib/upload-session";

export default function ConflictsPage() {
  const [result, setResult] = useState<UploadResultSession | null>(null);

  useEffect(() => {
    setResult(readUploadResult());
  }, []);

  const conflicts = result?.summary_outputs?.analyst?.summary?.conflicts;
  const hasData = conflicts !== undefined;

  const totalConflicts = conflicts?.total_conflicts ?? 0;
  const recordsWithConflicts = conflicts?.records_with_conflicts ?? 0;
  const byField = conflicts?.by_field ?? [];
  const byType = conflicts?.by_type ?? [];
  const bySeverity = conflicts?.by_severity ?? [];

  function severityClass(severity: string): string {
    const s = severity.toLowerCase();
    if (s === "high" || s === "critical") return "severity-badge high";
    if (s === "medium" || s === "moderate") return "severity-badge medium";
    return "severity-badge low";
  }

  return (
    <div className="content-page">
      <div className="page-header-row">
        <div>
          <h1 className="page-title">Conflicts</h1>
          <p className="page-subtitle">
            Data conflicts detected between source files
          </p>
        </div>
      </div>

      {!hasData && (
        <div className="empty-state">
          <i
            className="fa-solid fa-triangle-exclamation empty-state-icon"
            aria-hidden="true"
          />
          <div className="empty-state-title">No conflict data available</div>
          <p className="empty-state-body">
            Upload your datasets to see conflict detection results.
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
              <div className="stat-card-label">Total Conflicts</div>
              <div className="stat-card-value">
                {totalConflicts.toLocaleString()}
              </div>
            </div>
            <div className="stat-card">
              <div className="stat-card-label">Records with Conflicts</div>
              <div className="stat-card-value">
                {recordsWithConflicts.toLocaleString()}
              </div>
            </div>
            <div className="stat-card">
              <div className="stat-card-label">Fields Affected</div>
              <div className="stat-card-value">{byField.length}</div>
            </div>
          </div>

          {/* Conflicts by severity */}
          {bySeverity.length > 0 && (
            <div className="section-card">
              <div className="section-card-title">By Severity</div>
              <div className="conflicts-severity-list">
                {bySeverity.map((row) => (
                  <div key={row.severity} className="conflicts-severity-row">
                    <span className={severityClass(row.severity)}>
                      {row.severity}
                    </span>
                    <span className="conflicts-severity-count">
                      {row.count.toLocaleString()} conflicts
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Conflicts by field */}
          {byField.length > 0 && (
            <div className="section-card">
              <div className="section-card-title">By Field</div>
              <div className="table-scroll">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Field Name</th>
                      <th>Conflict Count</th>
                    </tr>
                  </thead>
                  <tbody>
                    {byField.map((row) => (
                      <tr key={row.field_name}>
                        <td>{row.field_name}</td>
                        <td>{row.count.toLocaleString()}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* Conflicts by type */}
          {byType.length > 0 && (
            <div className="section-card">
              <div className="section-card-title">By Type</div>
              <div className="table-scroll">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Conflict Type</th>
                      <th>Count</th>
                    </tr>
                  </thead>
                  <tbody>
                    {byType.map((row) => (
                      <tr key={row.conflict_type}>
                        <td>{row.conflict_type}</td>
                        <td>{row.count.toLocaleString()}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
