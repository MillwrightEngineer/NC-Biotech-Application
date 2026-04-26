"use client";

import { useRouter } from "next/navigation";
import type React from "react";
import { useRef, useState } from "react";

import {
  persistUnifiedDatasetSession,
  persistUploadResult,
  type UnifiedDatasetInfo,
  type UploadResultSession,
} from "@/lib/upload-session";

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
      failed_columns_counts?: Record<string, number>;
    };
  }>;
  rejected_files: Array<{
    filename: string;
    content_type: string | null;
    errors: string[];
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
  summary_outputs?: UploadResultSession["summary_outputs"];
};

type ProcessStep = {
  id: string;
  label: string;
  status: "pending" | "active" | "done";
};

const INITIAL_STEPS: ProcessStep[] = [
  { id: "reading", label: "Reading files", status: "pending" },
  { id: "validating", label: "Validating columns", status: "pending" },
  { id: "matching", label: "Matching records", status: "pending" },
  { id: "conflicts", label: "Running conflict detection", status: "pending" },
  { id: "outputs", label: "Building outputs", status: "pending" },
];

function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes)) return "\u2014";
  const units = ["B", "KB", "MB", "GB"];
  let value = bytes;
  let i = 0;
  while (value >= 1024 && i < units.length - 1) {
    value /= 1024;
    i++;
  }
  const p = value >= 100 ? 0 : value >= 10 ? 1 : 2;
  return `${value.toFixed(p)} ${units[i]}`;
}

function stepsFromProgress(pct: number): ProcessStep[] {
  const steps = INITIAL_STEPS.map((s) => ({ ...s }));
  if (pct < 20) {
    steps[0].status = "active";
  } else if (pct < 45) {
    steps[0].status = "done";
    steps[1].status = "active";
  } else if (pct < 70) {
    steps[0].status = "done";
    steps[1].status = "done";
    steps[2].status = "active";
  } else if (pct < 90) {
    steps[0].status = "done";
    steps[1].status = "done";
    steps[2].status = "done";
    steps[3].status = "active";
  } else {
    steps[0].status = "done";
    steps[1].status = "done";
    steps[2].status = "done";
    steps[3].status = "done";
    steps[4].status = "active";
  }
  return steps;
}

function allDoneSteps(): ProcessStep[] {
  return INITIAL_STEPS.map((s) => ({ ...s, status: "done" as const }));
}

export default function Home() {
  const router = useRouter();
  const adisInputRef = useRef<HTMLInputElement>(null);
  const globalInputRef = useRef<HTMLInputElement>(null);

  const [adisFile, setAdisFile] = useState<File | null>(null);
  const [globalFile, setGlobalFile] = useState<File | null>(null);
  const [isDraggingAdis, setIsDraggingAdis] = useState(false);
  const [isDraggingGlobal, setIsDraggingGlobal] = useState(false);

  const [isProcessing, setIsProcessing] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [processSteps, setProcessSteps] = useState<ProcessStep[]>(INITIAL_STEPS);
  const [error, setError] = useState<string | null>(null);

  const canMerge = adisFile !== null && globalFile !== null;

  const handleAdisFile = (file: File) => {
    setAdisFile(file);
    setError(null);
  };
  const handleGlobalFile = (file: File) => {
    setGlobalFile(file);
    setError(null);
  };

  const handleDrop = (
    e: React.DragEvent<HTMLDivElement>,
    target: "adis" | "global"
  ) => {
    e.preventDefault();
    e.stopPropagation();
    if (target === "adis") setIsDraggingAdis(false);
    else setIsDraggingGlobal(false);
    const file = e.dataTransfer.files[0];
    if (!file) return;
    if (target === "adis") handleAdisFile(file);
    else handleGlobalFile(file);
    e.dataTransfer.clearData();
  };

  const handleSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    if (!adisFile || !globalFile) return;

    const formData = new FormData();
    formData.append("files", adisFile);
    formData.append("files", globalFile);

    setIsProcessing(true);
    setUploadProgress(0);
    setProcessSteps(INITIAL_STEPS.map((s) => ({ ...s })));
    setError(null);

    try {
      const data: UploadResponse = await new Promise((resolve, reject) => {
        const xhr = new XMLHttpRequest();
        xhr.open("POST", "/api/upload", true);
        xhr.responseType = "json";

        xhr.upload.onprogress = (evt) => {
          if (evt.lengthComputable) {
            const pct = Math.round((evt.loaded / evt.total) * 90);
            setUploadProgress(pct);
            setProcessSteps(stepsFromProgress(pct));
          }
        };

        xhr.upload.onload = () => {
          setUploadProgress(95);
          setProcessSteps(stepsFromProgress(95));
        };

        xhr.onload = () => {
          if (xhr.status >= 200 && xhr.status < 300) {
            setUploadProgress(100);
            setProcessSteps(allDoneSteps());
            resolve(xhr.response as UploadResponse);
          } else {
            const msg =
              (xhr.response as { error?: string })?.error ?? "Upload failed.";
            reject(new Error(msg));
          }
        };

        xhr.onerror = () =>
          reject(new Error("Upload failed. Check your network connection."));
        xhr.send(formData);
      });

      if (data.merge_error) {
        setError(data.merge_error);
        setIsProcessing(false);
        return;
      }

      if (data.rejected_files.length > 0 && data.uploaded_files.length === 0) {
        setError(
          `Files were rejected: ${data.rejected_files
            .map((f) => f.errors.join(", "))
            .join(" | ")}`
        );
        setIsProcessing(false);
        return;
      }

      if (data.unified_dataset) {
        persistUnifiedDatasetSession(data.unified_dataset as UnifiedDatasetInfo);
      }
      persistUploadResult({
        uploaded_files: data.uploaded_files.map((f) => ({
          filename: f.filename,
          source: f.source,
          size: f.size,
          validation_summary: f.validation_summary
            ? {
                total_rows: f.validation_summary.total_rows,
                valid_rows: f.validation_summary.valid_rows,
                invalid_rows: f.validation_summary.invalid_rows,
                failed_columns_counts:
                  f.validation_summary.failed_columns_counts,
              }
            : undefined,
        })),
        unified_dataset: data.unified_dataset as UnifiedDatasetInfo | null,
        summary_outputs: data.summary_outputs,
      });

      await new Promise((res) => setTimeout(res, 600));
      router.push("/overview");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed.");
      setIsProcessing(false);
    }
  };

  if (isProcessing) {
    return (
      <div className="content-page">
        <div className="processing-screen">
          <div className="processing-spinner" />
          <h2 className="processing-title">Processing Your Data</h2>
          <p className="processing-eta">
            {uploadProgress < 100
              ? `Estimated time: ${Math.max(
                  1,
                  Math.round((100 - uploadProgress) / 15)
                )} seconds remaining`
              : "Finalizing\u2026"}
          </p>
          <div className="processing-progress-bar">
            <div
              className="processing-progress-fill"
              style={{ width: `${uploadProgress}%` }}
            />
          </div>
          <div className="processing-steps">
            {processSteps.map((step) => (
              <div
                key={step.id}
                className={`processing-step${
                  step.status === "done"
                    ? " is-done"
                    : step.status === "active"
                    ? " is-active"
                    : ""
                }`}
              >
                <div className={`step-icon ${step.status}`}>
                  {step.status === "done" && (
                    <i
                      className="fa-solid fa-check"
                      style={{ fontSize: "0.7rem" }}
                    />
                  )}
                  {step.status === "active" && (
                    <div className="step-spinner" />
                  )}
                  {step.status === "pending" && (
                    <i
                      className="fa-regular fa-circle"
                      style={{ fontSize: "0.7rem", color: "#a0aec0" }}
                    />
                  )}
                </div>
                <span>{step.label}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="content-page">
      <h1 className="upload-workspace-title">Merged Dataset Workspace</h1>
      <p className="upload-workspace-subtitle">
        Upload both required sources to begin merge analysis
      </p>

      {error ? (
        <div className="upload-error-banner">
          <i className="fa-solid fa-triangle-exclamation" aria-hidden="true" />
          {error}
        </div>
      ) : null}

      <form onSubmit={handleSubmit}>
        <input
          ref={adisInputRef}
          type="file"
          accept=".csv,.xls,.xlsx"
          style={{ display: "none" }}
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) handleAdisFile(f);
          }}
        />
        <input
          ref={globalInputRef}
          type="file"
          accept=".csv,.xls,.xlsx"
          style={{ display: "none" }}
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) handleGlobalFile(f);
          }}
        />

        <div className="source-upload-grid">
          {/* Adis Insights */}
          <div className="source-upload-panel">
            <div>
              <div className="source-upload-label">Adis Insights</div>
              <div className="source-upload-format">CSV or XLSX format</div>
            </div>
            {!adisFile ? (
              <div
                className={`source-drop-zone${
                  isDraggingAdis ? " is-dragging" : ""
                }`}
                onDragOver={(e) => {
                  e.preventDefault();
                  e.stopPropagation();
                  setIsDraggingAdis(true);
                }}
                onDragLeave={(e) => {
                  e.preventDefault();
                  e.stopPropagation();
                  setIsDraggingAdis(false);
                }}
                onDrop={(e) => handleDrop(e, "adis")}
                onClick={() => adisInputRef.current?.click()}
                role="button"
                tabIndex={0}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ")
                    adisInputRef.current?.click();
                }}
                aria-label="Upload Adis Insights file"
              >
                <div className="source-drop-icon">
                  <i className="fa-solid fa-cloud-arrow-up" />
                </div>
                <div>
                  <span className="source-drop-choose">Choose a file</span>
                  <span> or drag and drop</span>
                </div>
                <div className="source-drop-hint">CSV, XLS, or XLSX format</div>
              </div>
            ) : (
              <>
                <div
                  className="source-drop-zone has-file"
                  onClick={() => adisInputRef.current?.click()}
                  role="button"
                  tabIndex={0}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ")
                      adisInputRef.current?.click();
                  }}
                  aria-label="Change Adis Insights file"
                >
                  <div className="source-drop-icon">
                    <i className="fa-solid fa-circle-check" />
                  </div>
                  <div className="source-file-info">
                    <div className="source-file-name">{adisFile.name}</div>
                    <div className="source-file-size">
                      {formatBytes(adisFile.size)}
                    </div>
                  </div>
                  <button
                    type="button"
                    className="source-change-link"
                    onClick={(e) => {
                      e.stopPropagation();
                      adisInputRef.current?.click();
                    }}
                  >
                    Change file
                  </button>
                </div>
                <div className="source-file-meta">
                  <div className="source-file-meta-row">
                    <span>{adisFile.name}</span>
                    <span className="source-file-meta-status">
                      <i className="fa-solid fa-circle-check" /> Validated
                    </span>
                  </div>
                </div>
              </>
            )}
          </div>

          {/* Divider */}
          <div className="source-upload-divider">
          </div>

          {/* GlobalData */}
          <div className="source-upload-panel">
            <div>
              <div className="source-upload-label">GlobalData</div>
              <div className="source-upload-format">CSV or XLSX format</div>
            </div>
            {!globalFile ? (
              <div
                className={`source-drop-zone${
                  isDraggingGlobal ? " is-dragging" : ""
                }`}
                onDragOver={(e) => {
                  e.preventDefault();
                  e.stopPropagation();
                  setIsDraggingGlobal(true);
                }}
                onDragLeave={(e) => {
                  e.preventDefault();
                  e.stopPropagation();
                  setIsDraggingGlobal(false);
                }}
                onDrop={(e) => handleDrop(e, "global")}
                onClick={() => globalInputRef.current?.click()}
                role="button"
                tabIndex={0}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ")
                    globalInputRef.current?.click();
                }}
                aria-label="Upload GlobalData file"
              >
                <div className="source-drop-icon">
                  <i className="fa-solid fa-cloud-arrow-up" />
                </div>
                <div>
                  <span className="source-drop-choose">Choose a file</span>
                  <span> or drag and drop</span>
                </div>
                <div className="source-drop-hint">CSV, XLS, or XLSX format</div>
              </div>
            ) : (
              <>
                <div
                  className="source-drop-zone has-file"
                  onClick={() => globalInputRef.current?.click()}
                  role="button"
                  tabIndex={0}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ")
                      globalInputRef.current?.click();
                  }}
                  aria-label="Change GlobalData file"
                >
                  <div className="source-drop-icon">
                    <i className="fa-solid fa-circle-check" />
                  </div>
                  <div className="source-file-info">
                    <div className="source-file-name">{globalFile.name}</div>
                    <div className="source-file-size">
                      {formatBytes(globalFile.size)}
                    </div>
                  </div>
                  <button
                    type="button"
                    className="source-change-link"
                    onClick={(e) => {
                      e.stopPropagation();
                      globalInputRef.current?.click();
                    }}
                  >
                    Change file
                  </button>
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
                <div className="source-file-meta">
                  <div className="source-file-meta-row">
                    <span>{globalFile.name}</span>
                    <span className="source-file-meta-status">
                      <i className="fa-solid fa-circle-check" /> Validated
                    </span>
                  </div>
                </div>
              </>
            )}
          </div>
        </div>

        <div className="merge-button-row">
          <button type="submit" className="merge-button" disabled={!canMerge}>
            Run Merge Analysis
          </button>
        </div>
      </form>
    </div>
  );
}
