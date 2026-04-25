"use client";

import Link from "next/link";
import type React from "react";
import { useEffect, useRef, useState } from "react";

import { AppNavigation } from "@/components/AppNavigation";
import {
  persistUnifiedDatasetSession,
  type UnifiedDatasetInfo,
} from "@/lib/upload-session";

const MAX_COUNT_ROWS = 10;

type UploadResponse = {
  uploaded_files: Array<{
    filename: string;
    content_type: string | null;
    size: number;
    processed_sheet_name?: string | null;
    source?: string;
    validation_summary?: {
      total_rows: number;
      valid_rows: number;
      invalid_rows: number;
      required_fields?: string[];
      failed_columns_counts?: Record<string, number>;
    };
    unmapped_source_columns?: string[];
    invalid_row_numbers?: number[];
    failed_rows_sample?: Array<{
      row_number: number;
      errors: Array<{
        field: string;
        error_code: string;
        message: string;
        value: unknown;
        required: boolean;
      }>;
    }>;
    passed_rows_sample?: Array<{
      row_number: number;
      passed_fields: string[];
    }>;
    report_files?: {
      json_filename: string;
      csv_filename: string;
    } | null;
    path?: string;
  }>;
  rejected_files: Array<{
    filename: string;
    content_type: string | null;
    errors: string[];
    processed_sheet_name?: string | null;
  }>;
  unified_dataset: null | {
    filename: string;
    path: string;
    download_url: string;
    xlsx_filename?: string;
    xlsx_download_url?: string;
    batch_manifest_url?: string;
    record_count: number;
    sources: string[];
    import_batch_id?: string;
    export_timestamp?: string;
  };
  merge_error?: string | null;
  summary_outputs?: {
    executive?: {
      path?: string;
      filename?: string;
      download_url?: string;
      txt_filename?: string;
      txt_download_url?: string;
      summary?: {
        generated_at?: string;
        import_batch_id?: string;
        merged_record_count?: number;
        conflict_count?: number;
        records_with_conflicts?: number;
        source_record_counts?: Record<string, number>;
        source_mix?: Array<{
          source: string;
          count: number;
        }>;
        top_stages?: Array<{
          highest_phase: string;
          count: number;
        }>;
        top_indications?: Array<{
          indication: string;
          count: number;
        }>;
        top_companies?: Array<{
          developer: string;
          count: number;
        }>;
      };
    };
    analyst?: {
      path?: string;
      filename?: string;
      download_url?: string;
      txt_filename?: string;
      txt_download_url?: string;
      summary?: {
        generated_at?: string;
        import_batch_id?: string;
        batch_summary?: {
          source_record_counts?: Record<string, number>;
          input_record_count?: number;
          merged_record_count?: number;
          records_collapsed_during_merge?: number;
        };
        counts?: {
          by_stage?: Array<{
            highest_phase: string;
            count: number;
          }>;
          by_indication?: Array<{
            indication: string;
            count: number;
          }>;
          by_company?: Array<{
            developer: string;
            count: number;
          }>;
          by_source?: Array<{
            source: string;
            count: number;
          }>;
        };
        conflicts?: {
          total_conflicts?: number;
          records_with_conflicts?: number;
          by_field?: Array<{
            field_name: string;
            count: number;
          }>;
          by_type?: Array<{
            conflict_type: string;
            count: number;
          }>;
          by_severity?: Array<{
            severity: string;
            count: number;
          }>;
        };
      };
    };
    tables?: Record<
      string,
      {
        path?: string;
        filename?: string;
        download_url?: string;
      }
    >;
  };
};

export default function Home() {
  const backendBaseUrl =
    process.env.NEXT_PUBLIC_BACKEND_BASE_URL ?? "http://127.0.0.1:8000";
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState<number>(0);
  const [result, setResult] = useState<UploadResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [filterSource, setFilterSource] = useState("");
  const [filterPhase, setFilterPhase] = useState("");
  const [filterDeveloper, setFilterDeveloper] = useState("");
  const [filterDrugName, setFilterDrugName] = useState("");
  const [filterIndication, setFilterIndication] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!result?.unified_dataset) return;
    persistUnifiedDatasetSession(result.unified_dataset as UnifiedDatasetInfo);
  }, [result]);

  const handleFileChange = (event: React.ChangeEvent<HTMLInputElement>) => {
    setSelectedFiles(Array.from(event.target.files ?? []));
    setResult(null);
    setError(null);
  };

  const handleDrop = (event: React.DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    event.stopPropagation();
    setIsDragging(false);
    if (event.dataTransfer.files && event.dataTransfer.files.length > 0) {
      setSelectedFiles(Array.from(event.dataTransfer.files));
      setResult(null);
      setError(null);
      event.dataTransfer.clearData();
    }
  };

  const handleRemoveFile = (index: number) => {
    const removedFile = selectedFiles[index];
    setSelectedFiles((prev) => prev.filter((_, i) => i !== index));
    if (!removedFile) return;

    setResult((prev) => {
      if (!prev) return prev;
      const uploaded_files = prev.uploaded_files.filter(
        (file) => file.filename !== removedFile.name
      );
      const rejected_files = prev.rejected_files.filter(
        (file) => file.filename !== removedFile.name
      );

      if (uploaded_files.length === 0 && rejected_files.length === 0) {
        return null;
      }

      return {
        ...prev,
        uploaded_files,
        rejected_files,
      };
    });
  };

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    if (selectedFiles.length === 0) {
      setError("Select at least one file to upload.");
      return;
    }

    const formData = new FormData();
    selectedFiles.forEach((file) => formData.append("files", file));

    setIsUploading(true);
    setUploadProgress(0);
    setError(null);
    setResult(null);

    try {
      const data: UploadResponse = await new Promise((resolve, reject) => {
        const xhr = new XMLHttpRequest();
        xhr.open("POST", "/api/upload", true);
        xhr.responseType = "json";

        xhr.upload.onprogress = (event) => {
          if (event.lengthComputable) {
            const percent = Math.round((event.loaded / event.total) * 100);
            setUploadProgress(percent);
          }
        };

        xhr.onload = () => {
          if (xhr.status >= 200 && xhr.status < 300) {
            resolve(xhr.response as UploadResponse);
          } else {
            const message =
              (xhr.response as { error?: string })?.error ?? "Upload failed.";
            reject(new Error(message));
          }
        };

        xhr.onerror = () =>
          reject(new Error("Upload failed. Check your network connection and try again."));
        xhr.send(formData);
      });

      setResult(data);
      const bannerParts: string[] = [];
      if (data.rejected_files.length > 0) {
        bannerParts.push(
          `${data.rejected_files.length} file${data.rejected_files.length !== 1 ? "s were" : " was"} rejected during validation.`
        );
      }
      if (data.merge_error) {
        bannerParts.push(data.merge_error);
      }
      setError(bannerParts.length > 0 ? bannerParts.join(" ") : null);
    } catch (uploadError) {
      setError(
        uploadError instanceof Error ? uploadError.message : "Upload failed."
      );
    } finally {
      setIsUploading(false);
      setUploadProgress(0);
    }
  };

  const formatBytes = (bytes: number) => {
    if (!Number.isFinite(bytes)) return "—";
    const units = ["B", "KB", "MB", "GB", "TB"];
    let value = bytes;
    let unitIndex = 0;
    while (value >= 1024 && unitIndex < units.length - 1) {
      value /= 1024;
      unitIndex += 1;
    }
    const precision = value >= 100 ? 0 : value >= 10 ? 1 : 2;
    return `${value.toFixed(precision)} ${units[unitIndex]}`;
  };

  const executiveSummary = result?.summary_outputs?.executive?.summary;
  const analystSummary = result?.summary_outputs?.analyst?.summary;
  const summaryTables = result?.summary_outputs?.tables ?? {};
  const limitedExecutiveSourceMix = executiveSummary?.source_mix?.slice(
    0,
    MAX_COUNT_ROWS
  );
  const limitedExecutiveTopStages = executiveSummary?.top_stages?.slice(
    0,
    MAX_COUNT_ROWS
  );
  const limitedExecutiveTopIndications = executiveSummary?.top_indications?.slice(
    0,
    MAX_COUNT_ROWS
  );
  const limitedExecutiveTopCompanies = executiveSummary?.top_companies?.slice(
    0,
    MAX_COUNT_ROWS
  );
  const limitedAnalystByStage = analystSummary?.counts?.by_stage?.slice(
    0,
    MAX_COUNT_ROWS
  );
  const limitedAnalystByIndication = analystSummary?.counts?.by_indication?.slice(
    0,
    MAX_COUNT_ROWS
  );
  const limitedAnalystByCompany = analystSummary?.counts?.by_company?.slice(
    0,
    MAX_COUNT_ROWS
  );
  const limitedAnalystBySource = analystSummary?.counts?.by_source?.slice(
    0,
    MAX_COUNT_ROWS
  );
  const limitedConflictsByField = analystSummary?.conflicts?.by_field?.slice(
    0,
    MAX_COUNT_ROWS
  );
  const limitedConflictsByType = analystSummary?.conflicts?.by_type?.slice(
    0,
    MAX_COUNT_ROWS
  );
  const limitedConflictsBySeverity = analystSummary?.conflicts?.by_severity?.slice(
    0,
    MAX_COUNT_ROWS
  );

  const buildMergedDatasetDownloadUrl = (
    downloadUrl: string,
    format: "csv" | "xlsx"
  ) => {
    const params = new URLSearchParams({ format });
    if (filterSource) params.set("source", filterSource);
    if (filterPhase) params.set("highest_phase", filterPhase);
    if (filterDeveloper) params.set("developer", filterDeveloper);
    if (filterDrugName) params.set("drug_name", filterDrugName);
    if (filterIndication) params.set("indication", filterIndication);
    return `${backendBaseUrl}${downloadUrl}?${params.toString()}`;
  };

  const renderKeyValueRows = (rows: Record<string, number> | undefined) => {
    if (!rows || Object.keys(rows).length === 0) {
      return <p className="muted">No data available.</p>;
    }

    return (
      <div className="table-wrap">
        <table className="upload-table">
          <thead>
            <tr>
              <th>Label</th>
              <th>Count</th>
            </tr>
          </thead>
          <tbody>
            {Object.entries(rows).map(([label, count]) => (
              <tr key={label}>
                <td>{label}</td>
                <td>{count}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  };

  return (
    <main className="page">
      <section className="panel">
        <AppNavigation />
        <div className="layout-grid">
          <div className="upload-card">
            <div className="upload-card-header">
              <div className="header-left">
                <div className="upload-icon">
                  <i className="fa-solid fa-cloud-arrow-up" aria-hidden="true" />
                </div>
                <div>
                  <div className="upload-title">Upload files</div>
                  <div className="upload-subtitle">
                    Select and upload the files of your choice
                  </div>
                </div>
              </div>
              <button type="button" className="close-button" aria-label="Close">
                <i className="fa-solid fa-xmark" aria-hidden="true" />
              </button>
            </div>

            <form onSubmit={handleSubmit} className="upload-form">
              <input
                ref={inputRef}
                type="file"
                multiple
                accept=".csv,.xls,.xlsx"
                onChange={handleFileChange}
                className="file-input"
              />
              <div
                className={`upload-row ${
                  selectedFiles.length === 0 ? "center-single" : ""
                }`}
              >
                <div
                  className={`drop-zone ${isDragging ? "is-dragging" : ""}`}
                  onDragOver={(event) => {
                    event.preventDefault();
                    event.stopPropagation();
                    setIsDragging(true);
                  }}
                  onDragLeave={(event) => {
                    event.preventDefault();
                    event.stopPropagation();
                    setIsDragging(false);
                  }}
                  onDrop={handleDrop}
                >
                  <div className="drop-icon">
                    <i
                      className="fa-solid fa-cloud-arrow-up"
                      aria-hidden="true"
                    />
                  </div>
                  <div className="drop-title">
                    Choose a file or drag &amp; drop it here
                  </div>
                  <div className="drop-subtitle">
                    CSV, XLS, or XLSX formats, up to 50MB each
                  </div>
                  <button
                    type="button"
                    className="browse-button"
                    onClick={() => inputRef.current?.click()}
                    disabled={isUploading}
                  >
                    Browse File
                  </button>
                </div>

                {selectedFiles.length > 0 ? (
                  <div className="file-list-card">
                    <div className="file-list-title">Selected files</div>
                    <div className="file-list-items scrollable">
                    {selectedFiles.map((file, index) => (
                      <div
                        key={`${file.name}-${file.lastModified}`}
                        className="file-item"
                      >
                        <div className="file-item-name">{file.name}</div>
                        <div className="file-item-meta">
                          {formatBytes(file.size)}
                        </div>
                        <span
                          className="remove-file"
                          role="button"
                          tabIndex={0}
                          onClick={() => handleRemoveFile(index)}
                          onKeyDown={(event) => {
                            if (event.key === "Enter" || event.key === " ") {
                              event.preventDefault();
                              handleRemoveFile(index);
                            }
                          }}
                          aria-label={`Remove ${file.name}`}
                        >
                         x <i className="fa-solid fa-xmark" aria-hidden="true" />
                        </span>
                      </div>
                    ))}
                    </div>
                  </div>
                ) : null}
              </div>
              {selectedFiles.length > 0 ? (
                <div className="upload-action-row">
                  <button
                    type="submit"
                    className="primary-button"
                    disabled={isUploading}
                  >
                    {isUploading ? "Uploading..." : "Upload Files"}
                  </button>
                </div>
              ) : null}
            </form>
          </div>

          <div className="summary-pane">
            {error ? <p className="error">{error}</p> : null}

            {result ? (
              <div className="result">
                <div className="summary-grid">
                  <div className="summary-card">
                    <div className="section-title">Accepted Files</div>
                    {result.uploaded_files.length > 0 ? (
                      <div className="table-wrap">
                        <table className="upload-table">
                          <thead>
                            <tr>
                              <th>File</th>
                              <th>Source</th>
                              <th>Sheet</th>
                              <th>Rows</th>
                              <th>Invalid rows</th>
                              <th>Report</th>
                            </tr>
                          </thead>
                          <tbody>
                            {result.uploaded_files.map((file) => (
                              <tr key={file.filename}>
                                <td>{file.filename}</td>
                                <td>
                                  {file.source ?? "—"}
                                </td>
                                <td>
                                  {file.processed_sheet_name ?? "CSV"}
                                </td>
                                <td>
                                  {file.validation_summary
                                    ? `${file.validation_summary.valid_rows} / ${file.validation_summary.invalid_rows} / ${file.validation_summary.total_rows}`
                                    : "—"}
                                </td>
                                <td>
                                  {file.invalid_row_numbers &&
                                  file.invalid_row_numbers.length > 0
                                    ? file.invalid_row_numbers.join(", ")
                                    : "—"}
                                </td>
                                <td>
                                  {file.report_files ? (
                                    <div className="report-buttons">
                                      <a
                                        className="report-button"
                                        href={`${backendBaseUrl}/reports/${file.report_files.json_filename}`}
                                        target="_blank"
                                        rel="noreferrer"
                                      >
                                        JSON
                                      </a>
                                      <a
                                        className="report-button"
                                        href={`${backendBaseUrl}/reports/${file.report_files.csv_filename}`}
                                        target="_blank"
                                        rel="noreferrer"
                                      >
                                        CSV
                                      </a>
                                    </div>
                                  ) : (
                                    "—"
                                  )}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    ) : (
                      <p className="muted">No files were accepted.</p>
                    )}
                  </div>

                  <div className="summary-card">
                    <div className="section-title">Rejected Files</div>
                    {result.rejected_files.length > 0 ? (
                      <div className="table-wrap">
                        <table className="upload-table">
                          <thead>
                            <tr>
                              <th>File</th>
                              <th>Errors</th>
                            </tr>
                          </thead>
                          <tbody>
                            {result.rejected_files.map((file) => (
                              <tr key={file.filename}>
                                <td>{file.filename}</td>
                                <td>
                                  {file.errors.join(" ")}
                                  {file.processed_sheet_name
                                    ? ` (sheet: ${file.processed_sheet_name})`
                                    : ""}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    ) : (
                      <p className="muted">No files were rejected.</p>
                    )}
                  </div>
                </div>

                {result.uploaded_files.map((file) => (
                  <div key={`details-${file.filename}`} className="block-card">
                    <div className="section-title">
                      Validation details for {file.filename}
                    </div>
                    <div className="table-wrap">
                      <table className="upload-table">
                        <tbody>
                          <tr>
                            <th>File size</th>
                            <td>{formatBytes(file.size)}</td>
                          </tr>
                          <tr>
                            <th>Processed sheet</th>
                            <td>{file.processed_sheet_name ?? "CSV"}</td>
                          </tr>
                          <tr>
                            <th>Top failed columns</th>
                            <td>
                              {file.validation_summary?.failed_columns_counts
                                ? Object.entries(
                                    file.validation_summary.failed_columns_counts
                                  )
                                    .sort((a, b) => b[1] - a[1])
                                    .map(([field, count]) => `${field} (${count})`)
                                    .join(", ")
                                : "—"}
                            </td>
                          </tr>
                        </tbody>
                      </table>
                    </div>

                    {file.failed_rows_sample &&
                    file.failed_rows_sample.length > 0 ? (
                      <details className="block-card subtle">
                        <summary>
                          Failed rows for {file.filename} (top 50)
                        </summary>
                        <ul className="file-list">
                          {file.failed_rows_sample.map((row) => (
                            <li key={`row-${file.filename}-${row.row_number}`}>
                              Row {row.row_number}:{" "}
                              {row.errors
                                .map(
                                  (err) =>
                                    `${err.field} - ${err.message}${
                                      err.value !== null &&
                                      err.value !== undefined
                                        ? ` (value: ${String(err.value)})`
                                        : ""
                                    }`
                                )
                                .join("; ")}
                            </li>
                          ))}
                        </ul>
                      </details>
                    ) : null}

                    {file.passed_rows_sample &&
                    file.passed_rows_sample.length > 0 ? (
                      <details className="block-card subtle">
                        <summary>
                          Passed rows for {file.filename} (top 50)
                        </summary>
                        <ul className="file-list">
                          {file.passed_rows_sample.map((row) => (
                            <li key={`passed-${file.filename}-${row.row_number}`}>
                              Row {row.row_number}: {row.passed_fields.join(", ")}
                            </li>
                          ))}
                        </ul>
                      </details>
                    ) : null}
                  </div>
                ))}
              </div>
            ) : null}

            {isUploading ? (
              <div className="progress">
                <div className="progress-label">
                  Uploading... {uploadProgress}%
                </div>
                <div className="progress-bar">
                  <div
                    className="progress-fill"
                    style={{ width: `${uploadProgress}%` }}
                  />
                </div>
              </div>
            ) : null}

                        {executiveSummary ? (
              <div className="block-card">
                <div className="section-title">Executive Summary</div>

                <div className="summary-grid">
                  <div className="summary-card">
                    <div className="section-title">Merged Records</div>
                    <p>{executiveSummary.merged_record_count ?? 0}</p>
                  </div>

                  <div className="summary-card">
                    <div className="section-title">Total Conflicts</div>
                    <p>{executiveSummary.conflict_count ?? 0}</p>
                  </div>

                  <div className="summary-card">
                    <div className="section-title">Records with Conflicts</div>
                    <p>{executiveSummary.records_with_conflicts ?? 0}</p>
                  </div>

                  <div className="summary-card">
                    <div className="section-title">Import Batch</div>
                    <p>{executiveSummary.import_batch_id ?? "—"}</p>
                  </div>
                </div>

                <div className="block-card subtle">
                  <div className="section-title">Source Record Counts</div>
                  {renderKeyValueRows(executiveSummary.source_record_counts)}
                </div>

                <div className="block-card subtle">
                  <div className="section-title">Source Mix</div>
                    {limitedExecutiveSourceMix &&
                    limitedExecutiveSourceMix.length > 0 ? (
                      <div className="table-wrap">
                        <table className="upload-table">
                        <thead>
                          <tr>
                            <th>Source</th>
                            <th>Count</th>
                          </tr>
                        </thead>
                        <tbody>
                            {limitedExecutiveSourceMix.map((row) => (
                              <tr key={row.source}>
                                <td>{row.source}</td>
                                <td>{row.count}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  ) : (
                    <p className="muted">No source mix available.</p>
                  )}
                </div>

                <div className="summary-grid">
                  <div className="summary-card">
                    <div className="section-title">Top Stages</div>
                    {limitedExecutiveTopStages &&
                    limitedExecutiveTopStages.length > 0 ? (
                      <div className="table-wrap">
                        <table className="upload-table">
                          <thead>
                            <tr>
                              <th>Stage</th>
                              <th>Count</th>
                            </tr>
                          </thead>
                          <tbody>
                            {limitedExecutiveTopStages.map((row) => (
                              <tr key={row.highest_phase}>
                                <td>{row.highest_phase}</td>
                                <td>{row.count}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    ) : (
                      <p className="muted">No stage data available.</p>
                    )}
                  </div>

                  <div className="summary-card">
                    <div className="section-title">Top Indications</div>
                    {limitedExecutiveTopIndications &&
                    limitedExecutiveTopIndications.length > 0 ? (
                      <div className="table-wrap">
                        <table className="upload-table">
                          <thead>
                            <tr>
                              <th>Indication</th>
                              <th>Count</th>
                            </tr>
                          </thead>
                          <tbody>
                            {limitedExecutiveTopIndications.map((row) => (
                              <tr key={row.indication}>
                                <td>{row.indication}</td>
                                <td>{row.count}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    ) : (
                      <p className="muted">No indication data available.</p>
                    )}
                  </div>

                  <div className="summary-card">
                    <div className="section-title">Top Companies</div>
                    {limitedExecutiveTopCompanies &&
                    limitedExecutiveTopCompanies.length > 0 ? (
                      <div className="table-wrap">
                        <table className="upload-table">
                          <thead>
                            <tr>
                              <th>Company</th>
                              <th>Count</th>
                            </tr>
                          </thead>
                          <tbody>
                            {limitedExecutiveTopCompanies.map((row) => (
                              <tr key={row.developer}>
                                <td>{row.developer}</td>
                                <td>{row.count}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    ) : (
                      <p className="muted">No company data available.</p>
                    )}
                  </div>
                </div>

                <div className="report-buttons">
                  {result?.summary_outputs?.executive?.download_url ? (
                    <a
                      className="report-button"
                      href={`${backendBaseUrl}${result.summary_outputs.executive.download_url}`}
                      target="_blank"
                      rel="noreferrer"
                    >
                      Download Executive JSON
                    </a>
                  ) : null}
                  {result?.summary_outputs?.executive?.txt_download_url ? (
                    <a
                      className="report-button"
                      href={`${backendBaseUrl}${result.summary_outputs.executive.txt_download_url}`}
                      target="_blank"
                      rel="noreferrer"
                    >
                      Download Executive TXT
                    </a>
                  ) : null}
                </div>
              </div>
            ) : null}

                        {analystSummary ? (
              <div className="block-card">
                <div className="section-title">Analyst Summary</div>

                <div className="summary-grid">
                  <div className="summary-card">
                    <div className="section-title">Input Records</div>
                    <p>{analystSummary.batch_summary?.input_record_count ?? 0}</p>
                  </div>

                  <div className="summary-card">
                    <div className="section-title">Merged Records</div>
                    <p>{analystSummary.batch_summary?.merged_record_count ?? 0}</p>
                  </div>

                  <div className="summary-card">
                    <div className="section-title">Collapsed During Merge</div>
                    <p>
                      {analystSummary.batch_summary?.records_collapsed_during_merge ?? 0}
                    </p>
                  </div>

                  <div className="summary-card">
                    <div className="section-title">Conflict Count</div>
                    <p>{analystSummary.conflicts?.total_conflicts ?? 0}</p>
                  </div>
                </div>

                <div className="block-card subtle">
                  <div className="section-title">Batch Source Record Counts</div>
                  {renderKeyValueRows(
                    analystSummary.batch_summary?.source_record_counts
                  )}
                </div>

                <div className="summary-grid">
                  <div className="summary-card">
                    <div className="section-title">Counts by Stage</div>
                    {limitedAnalystByStage?.length ? (
                      <div className="table-wrap">
                        <table className="upload-table">
                          <thead>
                            <tr>
                              <th>Stage</th>
                              <th>Count</th>
                            </tr>
                          </thead>
                          <tbody>
                            {limitedAnalystByStage.map((row) => (
                              <tr key={row.highest_phase}>
                                <td>{row.highest_phase}</td>
                                <td>{row.count}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    ) : (
                      <p className="muted">No stage data available.</p>
                    )}
                  </div>

                  <div className="summary-card">
                    <div className="section-title">Counts by Indication</div>
                    {limitedAnalystByIndication?.length ? (
                      <div className="table-wrap">
                        <table className="upload-table">
                          <thead>
                            <tr>
                              <th>Indication</th>
                              <th>Count</th>
                            </tr>
                          </thead>
                          <tbody>
                            {limitedAnalystByIndication.map((row) => (
                              <tr key={row.indication}>
                                <td>{row.indication}</td>
                                <td>{row.count}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    ) : (
                      <p className="muted">No indication data available.</p>
                    )}
                  </div>
                </div>

                <div className="summary-grid">
                  <div className="summary-card">
                    <div className="section-title">Counts by Company</div>
                    {limitedAnalystByCompany?.length ? (
                      <div className="table-wrap">
                        <table className="upload-table">
                          <thead>
                            <tr>
                              <th>Company</th>
                              <th>Count</th>
                            </tr>
                          </thead>
                          <tbody>
                            {limitedAnalystByCompany.map((row) => (
                              <tr key={row.developer}>
                                <td>{row.developer}</td>
                                <td>{row.count}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    ) : (
                      <p className="muted">No company data available.</p>
                    )}
                  </div>

                  <div className="summary-card">
                    <div className="section-title">Counts by Source</div>
                    {limitedAnalystBySource?.length ? (
                      <div className="table-wrap">
                        <table className="upload-table">
                          <thead>
                            <tr>
                              <th>Source</th>
                              <th>Count</th>
                            </tr>
                          </thead>
                          <tbody>
                            {limitedAnalystBySource.map((row) => (
                              <tr key={row.source}>
                                <td>{row.source}</td>
                                <td>{row.count}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    ) : (
                      <p className="muted">No source data available.</p>
                    )}
                  </div>
                </div>

                <div className="summary-grid">
                  <div className="summary-card">
                    <div className="section-title">Conflicts by Field</div>
                    {limitedConflictsByField?.length ? (
                      <div className="table-wrap">
                        <table className="upload-table">
                          <thead>
                            <tr>
                              <th>Field</th>
                              <th>Count</th>
                            </tr>
                          </thead>
                          <tbody>
                            {limitedConflictsByField.map((row) => (
                              <tr key={row.field_name}>
                                <td>{row.field_name}</td>
                                <td>{row.count}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    ) : (
                      <p className="muted">No conflict-by-field data available.</p>
                    )}
                  </div>

                  <div className="summary-card">
                    <div className="section-title">Conflicts by Type</div>
                    {limitedConflictsByType?.length ? (
                      <div className="table-wrap">
                        <table className="upload-table">
                          <thead>
                            <tr>
                              <th>Type</th>
                              <th>Count</th>
                            </tr>
                          </thead>
                          <tbody>
                            {limitedConflictsByType.map((row) => (
                              <tr key={row.conflict_type}>
                                <td>{row.conflict_type}</td>
                                <td>{row.count}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    ) : (
                      <p className="muted">No conflict-by-type data available.</p>
                    )}
                  </div>

                  <div className="summary-card">
                    <div className="section-title">Conflicts by Severity</div>
                    {limitedConflictsBySeverity?.length ? (
                      <div className="table-wrap">
                        <table className="upload-table">
                          <thead>
                            <tr>
                              <th>Severity</th>
                              <th>Count</th>
                            </tr>
                          </thead>
                          <tbody>
                            {limitedConflictsBySeverity.map((row) => (
                              <tr key={row.severity}>
                                <td>{row.severity}</td>
                                <td>{row.count}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    ) : (
                      <p className="muted">No conflict-by-severity data available.</p>
                    )}
                  </div>
                </div>

                <div className="report-buttons">
                  {result?.summary_outputs?.analyst?.download_url ? (
                    <a
                      className="report-button"
                      href={`${backendBaseUrl}${result.summary_outputs.analyst.download_url}`}
                      target="_blank"
                      rel="noreferrer"
                    >
                      Download Analyst JSON
                    </a>
                  ) : null}
                  {result?.summary_outputs?.analyst?.txt_download_url ? (
                    <a
                      className="report-button"
                      href={`${backendBaseUrl}${result.summary_outputs.analyst.txt_download_url}`}
                      target="_blank"
                      rel="noreferrer"
                    >
                      Download Analyst TXT
                    </a>
                  ) : null}

                  {Object.entries(summaryTables).map(([key, table]) =>
                    table.download_url ? (
                      <a
                        key={key}
                        className="report-button"
                        href={`${backendBaseUrl}${table.download_url}`}
                        target="_blank"
                        rel="noreferrer"
                      >
                        {table.filename ?? key}
                      </a>
                    ) : null
                  )}
                </div>
              </div>
            ) : null}

            {result?.unified_dataset ? (
              <div className="summary-card">
                <div className="section-title">Merged Dataset</div>
                <p className="muted">
                  {result.unified_dataset.record_count} merged rows from{" "}
                  {result.unified_dataset.sources.join(", ")}
                </p>
                {result.unified_dataset.import_batch_id && (
                  <p className="muted">
                    Batch ID: {result.unified_dataset.import_batch_id}
                  </p>
                )}
                {result.unified_dataset.export_timestamp && (
                  <p className="muted">
                    Exported:{" "}
                    {new Date(result.unified_dataset.export_timestamp).toLocaleString()}
                  </p>
                )}

                <div className="filter-row">
                  <label htmlFor="filter-source">Source</label>
                  <select
                    id="filter-source"
                    value={filterSource}
                    onChange={(e) => setFilterSource(e.target.value)}
                  >
                    <option value="">All sources</option>
                    <option value="Adis">Adis only</option>
                    <option value="GlobalData">GlobalData only</option>
                  </select>

                  <label htmlFor="filter-phase">Highest phase</label>
                  <input
                    id="filter-phase"
                    type="text"
                    value={filterPhase}
                    onChange={(e) => setFilterPhase(e.target.value)}
                    placeholder="e.g. Phase 3"
                  />

                  <label htmlFor="filter-developer">Developer</label>
                  <input
                    id="filter-developer"
                    type="text"
                    value={filterDeveloper}
                    onChange={(e) => setFilterDeveloper(e.target.value)}
                    placeholder="e.g. Pfizer"
                  />

                  <label htmlFor="filter-drug-name">Drug name</label>
                  <input
                    id="filter-drug-name"
                    type="text"
                    value={filterDrugName}
                    onChange={(e) => setFilterDrugName(e.target.value)}
                    placeholder="e.g. Ozempic"
                  />

                  <label htmlFor="filter-indication">Indication</label>
                  <input
                    id="filter-indication"
                    type="text"
                    value={filterIndication}
                    onChange={(e) => setFilterIndication(e.target.value)}
                    placeholder="e.g. diabetes, obesity, oncology"
                  />
                </div>

                <div className="report-buttons">
                  <Link href="/dashboard" className="report-button">
                    Open Visualizations
                  </Link>
                  <a
                    className="report-button"
                    href={buildMergedDatasetDownloadUrl(
                      result.unified_dataset.download_url,
                      "csv"
                    )}
                    target="_blank"
                    rel="noreferrer"
                  >
                    Download CSV
                  </a>
                  {result.unified_dataset.xlsx_download_url && (
                    <a
                      className="report-button"
                      href={buildMergedDatasetDownloadUrl(
                        result.unified_dataset.xlsx_download_url,
                        "xlsx"
                      )}
                      target="_blank"
                      rel="noreferrer"
                    >
                      Download XLSX
                    </a>
                  )}
                  {result.unified_dataset.batch_manifest_url && (
                    <a
                      className="report-button"
                      href={`${backendBaseUrl}${result.unified_dataset.batch_manifest_url}`}
                      target="_blank"
                      rel="noreferrer"
                    >
                      Batch Manifest
                    </a>
                  )}
                </div>
              </div>
            ) : null}
          </div>
        </div>
      </section>
    </main>
  );
}
