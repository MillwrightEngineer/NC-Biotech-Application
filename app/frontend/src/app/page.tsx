"use client";

import type React from "react";
import { useRef, useState } from "react";

type UploadResponse = {
  uploaded_files: Array<{
    filename: string;
    content_type: string | null;
    size: number;
    sheets: Array<{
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
      passed_rows_sample?: Array<{
        row_number: number;
        passed_fields: string[];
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
    sheets?: Array<{
      sheet_name: string | null;
      status: "accepted" | "rejected";
      errors?: string[];
    }>;
  }>;
};

export default function Home() {
  const backendBaseUrl =
    process.env.NEXT_PUBLIC_BACKEND_BASE_URL ?? "http://127.0.0.1:8000";
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [isUploading, setIsUploading] = useState(false);
  const [result, setResult] = useState<UploadResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const handleFileChange = (event: React.ChangeEvent<HTMLInputElement>) => {
    setSelectedFiles(Array.from(event.target.files ?? []));
    setResult(null);
    setError(null);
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
    setError(null);
    setResult(null);

    try {
      const response = await fetch("/api/upload", {
        method: "POST",
        body: formData,
      });

      if (!response.ok) {
        let message = "Upload failed.";

        try {
          const errorData = (await response.json()) as { error?: string };
          message = errorData.error ?? message;
        } catch {
          message = "Upload failed.";
        }

        throw new Error(message);
      }

      const data: UploadResponse = await response.json();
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
    }
  };

  return (
    <main className="page">
      <section className="panel">
        <h1>Dataset Upload</h1>
        <form onSubmit={handleSubmit} className="upload-form">
          <input
            ref={inputRef}
            type="file"
            multiple
            onChange={handleFileChange}
            className="file-input"
          />
          <button
            type="button"
            onClick={() => inputRef.current?.click()}
            disabled={isUploading}
          >
            Browse
          </button>
          <button type="submit" disabled={isUploading}>
            {isUploading ? "Uploading..." : "Upload Files"}
          </button>
        </form>

        {selectedFiles.length > 0 ? (
          <ul className="file-list">
            {selectedFiles.map((file) => (
              <li key={`${file.name}-${file.lastModified}`}>
                {file.name} ({file.size} bytes)
              </li>
            ))}
          </ul>
        ) : null}

        {error ? <p className="error">{error}</p> : null}

        {result ? (
          <div className="result">
            <h2>Accepted Files:</h2>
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
                        <td>{file.size} bytes</td>
                        <td>
                          {file.sheets.filter((s) => s.status === "accepted")
                            .length ?? 0}
                        </td>
                        <td>
                          {file.sheets.filter((s) => s.status === "rejected")
                            .length ?? 0}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p>No files were accepted.</p>
            )}

            <h2>Rejected Files:</h2>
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
                        <td>{file.errors.join(" ")}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p>No files were rejected.</p>
            )}

            {result.uploaded_files.map((file) => (
              <div key={`details-${file.filename}`}>
                <div>Sheet results for {file.filename}:</div>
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
                        <th>Errors</th>
                      </tr>
                    </thead>
                    <tbody>
                      {file.sheets.map((sheet, idx) => (
                        <tr key={`${file.filename}-sheet-${idx}`}>
                          <td>{sheet.sheet_name ?? "CSV"}</td>
                          <td>{sheet.status}</td>
                          <td>
                            {sheet.validation_summary
                              ? `${sheet.validation_summary.valid_rows} / ${sheet.validation_summary.invalid_rows} / ${sheet.validation_summary.total_rows}`
                              : "—"}
                          </td>
                          <td>
                            {sheet.validation_summary?.failed_columns_counts
                              ? Object.entries(
                                  sheet.validation_summary.failed_columns_counts
                                )
                                  .sort((a, b) => b[1] - a[1])
                                  .map(([field, count]) => `${field} (${count})`)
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
                              <>
                                <a
                                  href={`${backendBaseUrl}/reports/${sheet.report_files.json_filename}`}
                                  target="_blank"
                                  rel="noreferrer"
                                >
                                  JSON
                                </a>
                                {" | "}
                                <a
                                  href={`${backendBaseUrl}/reports/${sheet.report_files.csv_filename}`}
                                  target="_blank"
                                  rel="noreferrer"
                                >
                                  CSV
                                </a>
                              </>
                            ) : (
                              "—"
                            )}
                          </td>
                          <td>{sheet.errors ? sheet.errors.join(" ") : "—"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                {file.sheets.map((sheet, idx) => (
                  <div key={`${file.filename}-samples-${idx}`}>
                    {sheet.failed_rows_sample &&
                    sheet.failed_rows_sample.length > 0 ? (
                      <div>
                        <div>
                          Failed rows for {file.filename} /{" "}
                          {sheet.sheet_name ?? "CSV"} (top 50):
                        </div>
                        <ul className="file-list">
                          {sheet.failed_rows_sample.map((row) => (
                            <li
                              key={`row-${file.filename}-${sheet.sheet_name}-${row.row_number}`}
                            >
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
                      </div>
                    ) : null}
                    {sheet.passed_rows_sample &&
                    sheet.passed_rows_sample.length > 0 ? (
                      <div>
                        <div>
                          Passed rows for {file.filename} /{" "}
                          {sheet.sheet_name ?? "CSV"} (top 50):
                        </div>
                        <ul className="file-list">
                          {sheet.passed_rows_sample.map((row) => (
                            <li
                              key={`passed-row-${file.filename}-${sheet.sheet_name}-${row.row_number}`}
                            >
                              Row {row.row_number}: required fields present (
                              {row.passed_fields.join(", ")})
                            </li>
                          ))}
                        </ul>
                      </div>
                    ) : null}
                  </div>
                ))}
              </div>
            ))}
          </div>
        ) : null}
      </section>
    </main>
  );
}
