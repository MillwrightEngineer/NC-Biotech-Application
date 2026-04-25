"use client";

import { useEffect, useState, useCallback } from "react";
import {
  readUnifiedDatasetSession,
  type UnifiedDatasetInfo,
} from "@/lib/upload-session";

const BACKEND_BASE_URL =
  typeof window !== "undefined"
    ? (process.env.NEXT_PUBLIC_BACKEND_BASE_URL ?? "http://127.0.0.1:8000")
    : "http://127.0.0.1:8000";

type PreviewResponse = {
  columns: string[];
  rows: Record<string, unknown>[];
  total_count: number;
  page: number;
  page_size: number;
  total_pages: number;
};

export default function ExplorerPage() {
  const [dataset, setDataset] = useState<UnifiedDatasetInfo | null>(null);
  const [preview, setPreview] = useState<PreviewResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [search, setSearch] = useState("");
  const [sourceFilter, setSourceFilter] = useState("");
  const [phaseFilter, setPhaseFilter] = useState("");
  const [indicationFilter, setIndicationFilter] = useState("");
  const [page, setPage] = useState(1);
  const PAGE_SIZE = 25;

  const fetchPreview = useCallback(
    async (
      ds: UnifiedDatasetInfo,
      searchVal: string,
      sourceVal: string,
      phaseVal: string,
      indicationVal: string,
      pageVal: number
    ) => {
      setIsLoading(true);
      setError(null);
      try {
        const params = new URLSearchParams({
          page: String(pageVal),
          page_size: String(PAGE_SIZE),
        });
        if (searchVal.trim()) params.set("search", searchVal.trim());
        if (sourceVal) params.set("source", sourceVal);
        if (phaseVal) params.set("highest_phase", phaseVal);
        if (indicationVal.trim()) params.set("indication", indicationVal.trim());

        const res = await fetch(
          `${BACKEND_BASE_URL}/merged/${encodeURIComponent(
            ds.filename
          )}/preview?${params.toString()}`
        );
        if (!res.ok) throw new Error("Failed to load dataset preview.");
        const data = (await res.json()) as PreviewResponse;
        setPreview(data);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load data.");
      } finally {
        setIsLoading(false);
      }
    },
    []
  );

  useEffect(() => {
    const saved = readUnifiedDatasetSession();
    setDataset(saved);
    if (saved) {
      void fetchPreview(saved, "", "", "", "", 1);
    }
  }, [fetchPreview]);

  const handleSearch = () => {
    setPage(1);
    if (dataset) void fetchPreview(dataset, search, sourceFilter, phaseFilter, indicationFilter, 1);
  };

  const handleFilterChange = (
    newSource: string,
    newPhase: string,
    newIndication: string
  ) => {
    setPage(1);
    if (dataset) void fetchPreview(dataset, search, newSource, newPhase, newIndication, 1);
  };

  const handlePageChange = (newPage: number) => {
    setPage(newPage);
    if (dataset) void fetchPreview(dataset, search, sourceFilter, phaseFilter, indicationFilter, newPage);
  };

  const buildExportUrl = (format: "csv" | "xlsx") => {
    if (!dataset) return "#";
    const params = new URLSearchParams({ format });
    if (sourceFilter) params.set("source", sourceFilter);
    if (phaseFilter) params.set("highest_phase", phaseFilter);
    if (indicationFilter.trim()) params.set("indication", indicationFilter.trim());
    if (search.trim()) params.set("search", search.trim());
    return `${BACKEND_BASE_URL}${dataset.download_url}?${params.toString()}`;
  };

  return (
    <div className="content-page">
      <div className="page-header-row">
        <div>
          <h1 className="page-title">Explorer</h1>
          <p className="page-subtitle">
            {dataset
              ? `${dataset.filename} \u00b7 ${dataset.record_count.toLocaleString()} records`
              : "Browse and filter the merged dataset"}
          </p>
        </div>
        {dataset && (
          <div className="explorer-export-row">
            <a
              className="btn-export"
              href={buildExportUrl("csv")}
              target="_blank"
              rel="noreferrer"
            >
              <i className="fa-solid fa-download" aria-hidden="true" />
              Export CSV
            </a>
            {dataset.xlsx_download_url && (
              <a
                className="btn-export"
                href={buildExportUrl("xlsx")}
                target="_blank"
                rel="noreferrer"
              >
                <i className="fa-solid fa-file-excel" aria-hidden="true" />
                Export XLSX
              </a>
            )}
          </div>
        )}
      </div>

      {!dataset && (
        <div className="empty-state">
          <i
            className="fa-solid fa-magnifying-glass empty-state-icon"
            aria-hidden="true"
          />
          <div className="empty-state-title">No dataset loaded</div>
          <p className="empty-state-body">
            Upload your datasets to explore the merged records.
          </p>
          <a href="/" className="btn-primary">
            Go to Upload
          </a>
        </div>
      )}

      {dataset && (
        <>
          {/* Toolbar */}
          <div className="explorer-toolbar">
            <div className="explorer-search-wrap">
              <i
                className="fa-solid fa-magnifying-glass explorer-search-icon"
                aria-hidden="true"
              />
              <input
                className="explorer-search-input"
                type="text"
                placeholder="Search records…"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") handleSearch();
                }}
              />
            </div>

            <select
              className="explorer-filter-select"
              value={sourceFilter}
              onChange={(e) => {
                setSourceFilter(e.target.value);
                handleFilterChange(e.target.value, phaseFilter, indicationFilter);
              }}
            >
              <option value="">All Sources</option>
              <option value="Adis">Adis Only</option>
              <option value="GlobalData">GlobalData Only</option>
            </select>

            <select
              className="explorer-filter-select"
              value={phaseFilter}
              onChange={(e) => {
                setPhaseFilter(e.target.value);
                handleFilterChange(sourceFilter, e.target.value, indicationFilter);
              }}
            >
              <option value="">All Phases</option>
              <option value="Clinical Phase Unknown">Clinical Phase Unknown</option>
              <option value="Filing rejected/Withdrawn">Filing rejected/Withdrawn</option>
              <option value="IND/CTA Filed">IND/CTA Filed</option>
              <option value="Marketed">Marketed</option>
              <option value="Phase 0">Phase 0</option>
              <option value="Phase I">Phase I</option>
              <option value="Phase I/II">Phase I/II</option>
              <option value="Phase II">Phase II</option>
              <option value="Phase II/III">Phase II/III</option>
              <option value="Phase III">Phase III</option>
              <option value="Pre-registration">Pre-registration</option>
              <option value="Preclinical">Preclinical</option>
              <option value="Preregistration">Preregistration</option>
              <option value="Registered">Registered</option>
            </select>

            <input
              className="explorer-search-input"
              type="text"
              placeholder="Filter by disease / indication…"
              value={indicationFilter}
              onChange={(e) => {
                setIndicationFilter(e.target.value);
              }}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  handleFilterChange(sourceFilter, phaseFilter, e.currentTarget.value);
                }
              }}
            />

            <button
              type="button"
              className="btn-primary explorer-search-btn"
              onClick={handleSearch}
            >
              Search
            </button>
          </div>

          {error && (
            <div className="upload-error-banner">
              <i
                className="fa-solid fa-triangle-exclamation"
                aria-hidden="true"
              />
              {error}
            </div>
          )}

          {isLoading && (
            <div className="section-card">
              <p className="muted-text">Loading records&hellip;</p>
            </div>
          )}

          {!isLoading && preview && (
            <>
              <div className="explorer-results-meta">
                Showing{" "}
                {((preview.page - 1) * preview.page_size + 1).toLocaleString()}
                &ndash;
                {Math.min(
                  preview.page * preview.page_size,
                  preview.total_count
                ).toLocaleString()}{" "}
                of {preview.total_count.toLocaleString()} records
              </div>

              <div className="table-scroll">
                <table className="data-table explorer-table">
                  <thead>
                    <tr>
                      {preview.columns.map((col) => (
                        <th key={col}>{col}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {preview.rows.length === 0 && (
                      <tr>
                        <td
                          colSpan={preview.columns.length}
                          className="explorer-empty-cell"
                        >
                          No records match your filters.
                        </td>
                      </tr>
                    )}
                    {preview.rows.map((row, idx) => (
                      <tr key={idx}>
                        {preview.columns.map((col) => (
                          <td key={col}>
                            {row[col] != null ? String(row[col]) : ""}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {/* Pagination */}
              {preview.total_pages > 1 && (
                <div className="explorer-pagination">
                  <button
                    type="button"
                    className="page-btn"
                    disabled={page <= 1}
                    onClick={() => handlePageChange(page - 1)}
                  >
                    <i className="fa-solid fa-chevron-left" />
                  </button>

                  {Array.from(
                    { length: Math.min(7, preview.total_pages) },
                    (_, i) => {
                      const tp = preview.total_pages;
                      let p: number;
                      if (tp <= 7) {
                        p = i + 1;
                      } else if (page <= 4) {
                        p = i + 1;
                        if (i === 6) p = tp;
                      } else if (page >= tp - 3) {
                        p = tp - 6 + i;
                        if (i === 0) p = 1;
                      } else {
                        const mid = [page - 2, page - 1, page, page + 1, page + 2];
                        p = i === 0 ? 1 : i === 6 ? tp : mid[i - 1];
                      }
                      return (
                        <button
                          key={p}
                          type="button"
                          className={`page-btn${p === page ? " is-active" : ""}`}
                          onClick={() => handlePageChange(p)}
                        >
                          {p}
                        </button>
                      );
                    }
                  )}

                  <button
                    type="button"
                    className="page-btn"
                    disabled={page >= preview.total_pages}
                    onClick={() => handlePageChange(page + 1)}
                  >
                    <i className="fa-solid fa-chevron-right" />
                  </button>
                </div>
              )}
            </>
          )}
        </>
      )}
    </div>
  );
}
