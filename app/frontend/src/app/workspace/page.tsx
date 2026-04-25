"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { AppNavigation } from "@/components/AppNavigation";
import {
  readUnifiedDatasetSession,
  type UnifiedDatasetInfo,
} from "@/lib/upload-session";

type DatasetPreview = {
  filename: string;
  row_count: number;
  columns: string[];
  rows: Array<Record<string, unknown>>;
};

export default function WorkspacePage() {
  const backendBaseUrl =
    process.env.NEXT_PUBLIC_BACKEND_BASE_URL ?? "http://127.0.0.1:8000";
  const [dataset, setDataset] = useState<UnifiedDatasetInfo | null>(null);
  const [preview, setPreview] = useState<DatasetPreview | null>(null);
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

    const loadPreview = async () => {
      try {
        const response = await fetch(
          `${backendBaseUrl}/merged/${encodeURIComponent(
            savedDataset.filename
          )}/preview`,
          { signal: controller.signal }
        );

        if (!response.ok) {
          throw new Error("Could not load the merged dataset preview.");
        }

        setPreview((await response.json()) as DatasetPreview);
      } catch (loadError) {
        if ((loadError as Error).name === "AbortError") return;
        setError(
          loadError instanceof Error
            ? loadError.message
            : "Could not load the merged dataset preview."
        );
      } finally {
        setIsLoading(false);
      }
    };

    void loadPreview();

    return () => controller.abort();
  }, [backendBaseUrl]);

  const renderPreviewTable = () => {
    if (!preview) {
      return <p className="muted">No preview data is available.</p>;
    }

    if (preview.columns.length === 0) {
      return <p className="muted">The merged dataset does not expose any columns.</p>;
    }

    return (
      <div className="table-wrap preview-table-wrap">
        <table className="upload-table preview-table">
          <thead>
            <tr>
              {preview.columns.map((column) => (
                <th key={column}>{column}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {preview.rows.map((row, rowIndex) => (
              <tr key={`${preview.filename}-${rowIndex}`}>
                {preview.columns.map((column) => (
                  <td key={column}>{String(row[column] ?? "")}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  };

  return (
    <main className="page workspace-page">
      <section className="panel workspace-panel">
        <AppNavigation />

        {!dataset ? (
          <div className="block-card">
            <div className="section-title">No merged dataset available yet</div>
            <p className="muted">
              Upload and merge source files first, then come back here to inspect the
              unified export in a spreadsheet-style preview.
            </p>
            <div className="report-buttons">
              <Link href="/" className="report-button">
                Go to Main App
              </Link>
            </div>
          </div>
        ) : (
          <div className="summary-card merged-dataset-card">
            <div className="section-title merged-dataset-title">
              <i className="fa-solid fa-table" aria-hidden="true" />
              Merged Dataset Preview
            </div>
            <p className="muted">
              {dataset.record_count.toLocaleString("en-US")} merged rows from{" "}
              {dataset.sources.join(", ")}
            </p>
            {dataset.import_batch_id ? (
              <p className="muted">Batch ID: {dataset.import_batch_id}</p>
            ) : null}
            {dataset.export_timestamp ? (
              <p className="muted">
                Exported: {new Date(dataset.export_timestamp).toLocaleString()}
              </p>
            ) : null}

            {error ? <p className="error">{error}</p> : null}

            {isLoading ? (
              <p className="muted">Loading preview...</p>
            ) : (
              renderPreviewTable()
            )}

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
              <Link href="/dashboard" className="report-button">
                Open Discovery Board
              </Link>
            </div>
          </div>
        )}
      </section>
    </main>
  );
}
