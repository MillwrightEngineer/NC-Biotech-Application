"use client";

import type React from "react";
import { useRef, useState } from "react";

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
    report_files?: {
      json_filename: string;
      csv_filename: string;
    };
    path?: string;
    sheets?: Array<{
      sheet_name: string | null;
      status: "accepted" | "rejected";
      errors?: string[];
      source?: string;
      validation_summary?: {
        total_rows: number;
        valid_rows: number;
        invalid_rows: number;
        required_fields?: string[];
        failed_columns_counts?: Record<string, number>;
      };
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
      report_files?: {
        json_filename: string;
        csv_filename: string;
      };
      path?: string;
    }>;
  }>;
  rejected_files: Array<{
    filename: string;
    content_type: string | null;
    errors: string[];
    processed_sheet_name?: string | null;
  }>;
};

type UploadSheetResult = NonNullable<UploadResponse["uploaded_files"][number]["sheets"]>[number];

const getSheetResults = (
  file: UploadResponse["uploaded_files"][number]
): UploadSheetResult[] => {
  if (file.sheets) {
    return file.sheets;
  }

  return [
    {
      sheet_name: file.processed_sheet_name ?? null,
      status: "accepted",
      source: file.source,
      validation_summary: file.validation_summary,
      invalid_row_numbers: file.invalid_row_numbers,
      failed_rows_sample: file.failed_rows_sample,
      report_files: file.report_files,
      path: file.path,
    },
  ];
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
  const inputRef = useRef<HTMLInputElement>(null);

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

        xhr.onerror = () => reject(new Error("Upload failed."));
        xhr.send(formData);
      });

      setResult(data);
      setError(
        data.rejected_files.length > 0
          ? "Some files were rejected during validation."
          : null
      );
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

  return (
    <main className="page">
      <section className="panel">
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
                    CSV or XLSX formats, up to 50MB each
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
                              <th>Size</th>
                              <th>Accepted sheets</th>
                              <th>Rejected sheets</th>
                            </tr>
                          </thead>
                          <tbody>
                            {result.uploaded_files.map((file) => (
                              <tr key={file.filename}>
                                <td>{file.filename}</td>
                                <td>{formatBytes(file.size)}</td>
                                <td>
                                  {
                                    getSheetResults(file).filter(
                                      (s) => s.status === "accepted"
                                    ).length
                                  }
                                </td>
                                <td>
                                  {
                                    getSheetResults(file).filter(
                                      (s) => s.status === "rejected"
                                    ).length
                                  }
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
                      Results for {file.filename}
                    </div>
                    <div className="table-wrap">
                      <table className="upload-table">
                        <thead>
                          <tr>
                            <th>Sheet</th>
                            <th>Status</th>
                            <th>Rows (valid/invalid/total)</th>
                            <th>Top failed columns</th>
                            <th>Invalid rows</th>
                            <th>Report</th>
                          </tr>
                        </thead>
                        <tbody>
                          {getSheetResults(file).map((sheet, idx) => (
                            <tr key={`${file.filename}-sheet-${idx}`}>
                              <td>{sheet.sheet_name ?? "CSV"}</td>
                              <td>
                                <span
                                  className={`status-pill ${
                                    sheet.status === "accepted"
                                      ? "status-accepted"
                                      : "status-rejected"
                                  }`}
                                >
                                  {sheet.status}
                                </span>
                              </td>
                              <td>
                                {sheet.validation_summary
                                  ? `${sheet.validation_summary.valid_rows} / ${sheet.validation_summary.invalid_rows} / ${sheet.validation_summary.total_rows}`
                                  : "—"}
                              </td>
                              <td>
                                {sheet.validation_summary?.failed_columns_counts
                                  ? Object.entries(
                                      sheet.validation_summary
                                        .failed_columns_counts
                                    )
                                      .sort((a, b) => b[1] - a[1])
                                      .map(
                                        ([field, count]) =>
                                          `${field} (${count})`
                                      )
                                      .join(", ")
                                  : "—"}
                              </td>
                              <td>
                                {sheet.invalid_row_numbers &&
                                sheet.invalid_row_numbers.length > 0
                                  ? sheet.invalid_row_numbers.join(", ")
                                  : "—"}
                              </td>
                              <td>
                                {sheet.report_files ? (
                                  <div className="report-buttons">
                                    <a
                                      className="report-button"
                                      href={`${backendBaseUrl}/reports/${sheet.report_files.json_filename}`}
                                      target="_blank"
                                      rel="noreferrer"
                                    >
                                      JSON
                                    </a>
                                    <a
                                      className="report-button"
                                      href={`${backendBaseUrl}/reports/${sheet.report_files.csv_filename}`}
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

                    {getSheetResults(file).map((sheet, idx) => (
                      <div key={`${file.filename}-samples-${idx}`}>
                        {sheet.failed_rows_sample &&
                        sheet.failed_rows_sample.length > 0 ? (
                          <details className="block-card subtle">
                            <summary>
                              Failed rows for {file.filename} /{" "}
                              {sheet.sheet_name ?? "CSV"} (top 50)
                            </summary>
                            <ul className="file-list">
                              {sheet.failed_rows_sample.map((row) => (
                                <li
                                  key={`row-${file.filename}-${sheet.sheet_name}-${row.row_number}`}
                                >
                                  Row {row.row_number}: {row.errors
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
                      </div>
                    ))}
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
          </div>
        </div>
      </section>
    </main>
  );
}
