import ast
from pathlib import Path
from io import BytesIO
from typing import Annotated, Any
import json
import logging
import sys
import uuid
from datetime import UTC, datetime

import pandas as pd
from fastapi import FastAPI, File, UploadFile, HTTPException, Query
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware

from .schema_mapping import (
    build_standardized_dataframe,
    build_normalized_source_dataframe,
    enforce_required_canonical_fields,
    enforce_required_source_fields,
    build_globaldata_multirow_dataframe,
    get_canonical_columns,
    load_schema as load_schema_from_mapping,
    merge_standardized_dataframes,
)
from .conflict_report import (
    build_conflict_report,
    detect_merge_conflicts,
    write_conflict_report_csv,
    write_conflict_report_json,
)
from .standardization_report import (
    build_merge_report,
    build_source_report,
    write_standardization_report,
)
from .summary_outputs import (
    build_analyst_summary,
    build_executive_summary,
    build_visualization_summary,
    format_analyst_summary_txt,
    format_executive_summary_txt,
    write_summary_json,
    write_summary_tables_csv,
    write_summary_txt,
)

try:
    from data_profiling_project.data_profiling_project.reports.generate_standardization_report import (
        write_report_csv as write_tabular_standardization_report_csv,
    )
except ModuleNotFoundError:
    repo_root = Path(__file__).resolve().parents[3]
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))
    from data_profiling_project.data_profiling_project.reports.generate_standardization_report import (
        write_report_csv as write_tabular_standardization_report_csv,
    )

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:3000", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR = Path(__file__).resolve().parent.parent / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR = UPLOAD_DIR / "reports"
REPORT_DIR.mkdir(parents=True, exist_ok=True)
STANDARDIZATION_REPORT_DIR = REPORT_DIR / "standardization"
STANDARDIZATION_REPORT_DIR.mkdir(parents=True, exist_ok=True)

SCHEMA_PATH = Path(__file__).resolve().parents[3] / "config" / "schema.json"

SUPPORTED_FILE_TYPES = {
    ".csv": {
        "mime_types": {
            "text/csv",
            "text/plain",
            "application/csv",
            "application/vnd.ms-excel",
        },
    },
    ".xls": {
        "mime_types": {
            "application/vnd.ms-excel",
            "application/octet-stream",
        },
    },
    ".xlsx": {
        "mime_types": {
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "application/octet-stream",
        },
    },
}

SOURCE_LABELS = {
    "adisinsight": "Adis",
    "globaldata": "GlobalData",
    "globaldata_multirow": "GlobalData",
}

# README - This is the file where our API endpoints will live. We can put the logic in other files, but this is where all our endpoints will live.

@app.get("/health")
def health_check():
    return {"status": "ok"}

def load_schema() -> dict:
    try:
        return load_schema_from_mapping(SCHEMA_PATH)
    except FileNotFoundError:
        logger.error("Schema file not found at %s. Pipeline cannot proceed without a schema.", SCHEMA_PATH)
        return {}
    except Exception:
        logger.exception("Failed to load schema from %s.", SCHEMA_PATH)
        return {}

SCHEMA = load_schema()
if not SCHEMA:
    logger.warning(
        "Schema loaded as empty. Source detection and pipeline processing will fail. "
        "Check that %s exists and is valid JSON.",
        SCHEMA_PATH,
    )


def validate_file(file: UploadFile):
    errors = []
    extension = Path(file.filename or "").suffix.lower()

    if extension not in SUPPORTED_FILE_TYPES:
        errors.append("Unsupported file extension. Only .csv, .xls, and .xlsx are allowed.")
        return errors

    allowed_mime_types = SUPPORTED_FILE_TYPES[extension]["mime_types"]
    if file.content_type not in allowed_mime_types:
        errors.append(
            f"Unsupported MIME type '{file.content_type}'. Expected one of: "
            + ", ".join(sorted(allowed_mime_types))
            + "."
        )

    return errors

def _read_preview(
    extension: str, contents: bytes, max_rows: int = 50, sheet_name: str | int | None = 0
) -> pd.DataFrame:
    if extension == ".csv":
        return pd.read_csv(BytesIO(contents), header=None, nrows=max_rows)
    if extension in {".xls", ".xlsx"}:
        return pd.read_excel(
            BytesIO(contents), header=None, nrows=max_rows, sheet_name=sheet_name
        )
    raise ValueError("Unsupported file extension.")

def _normalize_cell(value: Any) -> str:
    if pd.isna(value):
        return ""
    return str(value).strip()

def detect_header_row(
    preview_df: pd.DataFrame, required_fields_map: dict[str, list[str]]
) -> tuple[str | None, int | None]:
    best = (None, None, 0)
    for row_idx in range(preview_df.shape[0]):
        row_values = [_normalize_cell(v) for v in preview_df.iloc[row_idx].tolist()]
        row_set = {v for v in row_values if v}
        for source_name, required_fields in required_fields_map.items():
            if not required_fields:
                continue
            match_count = sum(1 for field in required_fields if field in row_set)
            if match_count == len(required_fields) and match_count > best[2]:
                best = (source_name, row_idx, match_count)
    return best[0], best[1]

def parse_file(
    extension: str,
    contents: bytes,
    header_row: int | None = None,
    sheet_name: str | int | None = 0,
) -> pd.DataFrame:
    if extension == ".csv":
        return pd.read_csv(BytesIO(contents), header=header_row)
    if extension in {".xls", ".xlsx"}:
        return pd.read_excel(BytesIO(contents), header=header_row, sheet_name=sheet_name)
    raise ValueError("Unsupported file extension.")

def detect_source_and_required_fields(
    df: pd.DataFrame,
    eligible_sources: set[str] | None = None,
) -> tuple[str | None, list[str]]:
    sources = SCHEMA.get("sources", {})
    candidates: list[tuple[str, int, int, int]] = []
    df_columns = set(df.columns)

    for source_name, source in sources.items():
        if eligible_sources is not None and source_name not in eligible_sources:
            continue

        source_schema = source.get("source_schema", {})
        required_fields = [
            field
            for field, spec in source_schema.items()
            if isinstance(spec, dict) and spec.get("required") is True
        ]
        if not (required_fields and all(field in df.columns for field in required_fields)):
            continue

        schema_fields = set(source_schema.keys())
        overlap = len(schema_fields.intersection(df_columns))
        unmapped_count = len(df_columns - schema_fields)
        candidates.append((source_name, unmapped_count, overlap, len(required_fields)))

    if not candidates:
        return None, []

    candidates.sort(key=lambda item: (item[1], -item[2], -item[3]))
    best_source = candidates[0][0]
    source_schema = sources[best_source]["source_schema"]
    required_fields = [
        field
        for field, spec in source_schema.items()
        if isinstance(spec, dict) and spec.get("required") is True
    ]
    return best_source, required_fields

def required_fields_map() -> dict[str, list[str]]:
    sources = SCHEMA.get("sources", {})
    out: dict[str, list[str]] = {}
    for source_name, source in sources.items():
        source_schema = source.get("source_schema", {})
        out[source_name] = [
            field
            for field, spec in source_schema.items()
            if isinstance(spec, dict) and spec.get("required") is True
        ]
    return out

def _is_missing(value: Any) -> bool:
    if pd.isna(value):
        return True
    if isinstance(value, str) and value.strip() == "":
        return True
    return False

def validate_rows(
    df: pd.DataFrame,
    required_fields: list[str],
    max_failed_rows: int = 50,
    max_passed_rows: int = 50,
) -> tuple[pd.DataFrame, list[int], list[dict], list[dict], dict[str, int], list[dict]]:
    if not required_fields:
        return df.copy(), [], [], [], {}, []

    required_df = df[required_fields]
    missing_mask = required_df.map(_is_missing).any(axis=1)
    invalid_indices = df.index[missing_mask].tolist()
    valid_df = df.loc[~missing_mask].copy()
    invalid_row_numbers = [int(idx) + 1 for idx in invalid_indices]

    failed_rows_sample = []
    passed_rows_sample = []
    failed_column_counts: dict[str, int] = {}
    failed_rows_full = []

    if invalid_indices:
        for idx in invalid_indices:
            row_errors = []
            row = df.loc[idx]
            for field in required_fields:
                value = row.get(field, None)
                if _is_missing(value):
                    row_errors.append(
                        {
                            "field": field,
                            "error_code": "missing_required_value",
                            "message": "Required value is missing or empty.",
                            "value": None if pd.isna(value) else value,
                            "required": True,
                        }
                    )
                    failed_column_counts[field] = failed_column_counts.get(field, 0) + 1
            if row_errors:
                failed_rows_full.append(
                    {
                        "row_number": int(idx) + 1,
                        "errors": row_errors,
                    }
                )
                if len(failed_rows_sample) < max_failed_rows:
                    failed_rows_sample.append(
                        {
                            "row_number": int(idx) + 1,
                            "errors": row_errors,
                        }
                    )

    valid_indices = df.index[~missing_mask].tolist()
    for idx in valid_indices[:max_passed_rows]:
        passed_rows_sample.append(
            {
                "row_number": int(idx) + 1,
                "passed_fields": required_fields,
            }
        )

    return (
        valid_df,
        invalid_row_numbers,
        failed_rows_sample,
        passed_rows_sample,
        failed_column_counts,
        failed_rows_full,
    )

def write_failure_report(
    filename: str, failed_rows_full: list[dict]
) -> dict[str, str]:
    import json

    safe_name = Path(filename).stem
    json_path = REPORT_DIR / f"{safe_name}_validation_report.json"
    csv_path = REPORT_DIR / f"{safe_name}_validation_report.csv"

    json_path.write_text(json.dumps({"failed_rows": failed_rows_full}, indent=2))

    csv_rows = []
    for row in failed_rows_full:
        row_number = row.get("row_number")
        for err in row.get("errors", []):
            csv_rows.append(
                {
                    "row_number": row_number,
                    "field": err.get("field"),
                    "error_code": err.get("error_code"),
                    "message": err.get("message"),
                    "value": err.get("value"),
                }
            )
    pd.DataFrame(csv_rows).to_csv(csv_path, index=False)

    return {
        "json": str(json_path),
        "csv": str(csv_path),
        "json_filename": json_path.name,
        "csv_filename": csv_path.name,
    }

def _safe_write_failure_report(report_name: str, failed_rows_full: list[dict]) -> dict | None:
    try:
        return write_failure_report(report_name, failed_rows_full)
    except Exception as exc:
        logger.exception("Failed to write failure report for '%s': %s", report_name, exc)
        return None


def _validate_export(path: Path, expected_rows: int, expected_columns: list[str]) -> list[str]:
    issues: list[str] = []
    if not path.exists():
        issues.append("Export file was not created.")
        return issues
    if path.stat().st_size == 0:
        issues.append("Export file is empty.")
        return issues
    try:
        df = pd.read_csv(path) if path.suffix == ".csv" else pd.read_excel(path)
        if len(df) != expected_rows:
            issues.append(f"Row count mismatch: expected {expected_rows}, got {len(df)}.")
        missing_cols = [c for c in expected_columns if c not in df.columns]
        if missing_cols:
            issues.append(f"Missing columns: {', '.join(missing_cols)}.")
    except Exception as exc:
        issues.append(f"Could not validate export file: {exc}")
    return issues


def _normalize_filter_text(value: Any) -> str:
    if value is None or pd.isna(value):
        return ""
    return str(value).strip().lower()


def _parse_list_like_cell(value: Any) -> list[str]:
    if value is None or pd.isna(value):
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str):
        raw_value = value.strip()
        if not raw_value:
            return []
        try:
            parsed = ast.literal_eval(raw_value)
        except (ValueError, SyntaxError):
            parsed = None
        if isinstance(parsed, list):
            return [str(item).strip() for item in parsed if str(item).strip()]
        return [part.strip() for part in raw_value.split(";") if part.strip()]
    return [str(value).strip()]


def _matches_drug_name_filter(row: pd.Series, drug_name_query: str) -> bool:
    normalized_query = _normalize_filter_text(drug_name_query)
    if not normalized_query:
        return True

    return normalized_query in _normalize_filter_text(row.get("drug_name"))


def _matches_indication_filter(row: pd.Series, indication_query: str) -> bool:
    normalized_query = _normalize_filter_text(indication_query)
    if not normalized_query:
        return True

    for indication in _parse_list_like_cell(row.get("indications")):
        if normalized_query in indication.lower():
            return True

    return False


def _matches_source_filter(row: pd.Series, source_query: str) -> bool:
    normalized_query = _normalize_filter_text(source_query)
    if not normalized_query:
        return True

    sources = {
        _normalize_filter_text(source)
        for source in _parse_list_like_cell(row.get("source_datasets"))
    }
    if normalized_query in {"adis", "globaldata"}:
        return sources == {normalized_query}
    if normalized_query in {"adis+globaldata", "adis,globaldata"}:
        return sources == {"adis", "globaldata"}

    return normalized_query in sources


@app.get("/reports/{report_filename}")
def get_report(report_filename: str):
    candidate_paths = [
        REPORT_DIR / report_filename,
        STANDARDIZATION_REPORT_DIR / report_filename,
    ]
    for report_path in candidate_paths:
        if report_path.exists():
            return FileResponse(report_path)
    raise HTTPException(status_code=404, detail="Report not found.")


@app.get("/merged/{merged_filename}")
def get_merged_dataset(
    merged_filename: str,
    format: str = Query(default="csv", pattern="^(csv|xlsx)$"),
    source: str | None = Query(default=None),
    highest_phase: str | None = Query(default=None),
    developer: str | None = Query(default=None),
    drug_name: str | None = Query(default=None),
    indication: str | None = Query(default=None),
):
    merged_path = UPLOAD_DIR / merged_filename
    if not merged_path.exists():
        raise HTTPException(status_code=404, detail="Merged dataset not found.")

    requested_suffix = merged_path.suffix.lower()
    effective_format = "xlsx" if requested_suffix == ".xlsx" else format

    filters_active = any([source, highest_phase, developer, drug_name, indication])
    if not filters_active:
        media_type = (
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            if effective_format == "xlsx"
            else "text/csv"
        )
        return FileResponse(merged_path, media_type=media_type)

    try:
        if requested_suffix == ".xlsx":
            df = pd.read_excel(merged_path)
        else:
            df = pd.read_csv(merged_path)
    except Exception as exc:
        logger.exception("Failed to read merged dataset '%s': %s", merged_filename, exc)
        raise HTTPException(status_code=500, detail="Failed to read merged dataset.")

    original_count = len(df)

    if source:
        df = df[df.apply(lambda row: _matches_source_filter(row, source), axis=1)]
    if highest_phase:
        df = df[df["highest_phase"].astype(str).str.lower() == highest_phase.strip().lower()]
    if developer:
        df = df[df["developer"].astype(str).str.lower() == developer.strip().lower()]
    if drug_name:
        df = df[df.apply(lambda row: _matches_drug_name_filter(row, drug_name), axis=1)]
    if indication:
        df = df[df.apply(lambda row: _matches_indication_filter(row, indication), axis=1)]

    logger.info(
        "Filtered merged dataset '%s': %d -> %d rows (source=%r, highest_phase=%r, developer=%r, drug_name=%r, indication=%r)",
        merged_filename,
        original_count,
        len(df),
        source,
        highest_phase,
        developer,
        drug_name,
        indication,
    )

    stem = Path(merged_filename).stem
    if effective_format == "xlsx":
        buffer = BytesIO()
        df.to_excel(buffer, index=False, engine="openpyxl")
        buffer.seek(0)
        return StreamingResponse(
            buffer,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{stem}_export.xlsx"'},
        )

    buffer = BytesIO()
    df.to_csv(buffer, index=False)
    buffer.seek(0)
    return StreamingResponse(
        buffer,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{stem}_filtered.csv"'},
    )


@app.get("/merged/{merged_filename}/visualization-summary")
def get_merged_visualization_summary(merged_filename: str):
    merged_path = UPLOAD_DIR / merged_filename
    if not merged_path.exists():
        raise HTTPException(status_code=404, detail="Merged dataset not found.")

    try:
        if merged_path.suffix.lower() == ".xlsx":
            df = pd.read_excel(merged_path)
        else:
            df = pd.read_csv(merged_path)
    except Exception as exc:
        logger.exception(
            "Failed to read merged dataset '%s' for visualization summary: %s",
            merged_filename,
            exc,
        )
        raise HTTPException(
            status_code=500,
            detail="Failed to read merged dataset for visualization summary.",
        )

    return build_visualization_summary(
        merged_df=df,
        merged_filename=merged_filename,
    )


@app.get("/merged/{merged_filename}/preview")
def get_merged_preview(
    merged_filename: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    search: str | None = Query(default=None),
    source: str | None = Query(default=None),
    highest_phase: str | None = Query(default=None),
    indication: str | None = Query(default=None),
):
    merged_path = UPLOAD_DIR / merged_filename
    if not merged_path.exists():
        raise HTTPException(status_code=404, detail="Merged dataset not found.")

    try:
        if merged_path.suffix.lower() == ".xlsx":
            df = pd.read_excel(merged_path)
        else:
            df = pd.read_csv(merged_path)
    except Exception as exc:
        logger.exception(
            "Failed to read merged dataset '%s' for preview: %s",
            merged_filename,
            exc,
        )
        raise HTTPException(status_code=500, detail="Failed to read merged dataset for preview.")

    if source:
        df = df[df.apply(lambda row: _matches_source_filter(row, source), axis=1)]

    if highest_phase:
        phase_col = next((c for c in df.columns if c.lower() == "highest_phase"), None)
        if phase_col:
            df = df[df[phase_col].astype(str).str.lower() == highest_phase.lower()]

    if indication:
        df = df[df.apply(lambda row: _matches_indication_filter(row, indication), axis=1)]

    if search:
        mask = df.apply(
            lambda col: col.astype(str).str.contains(search, case=False, na=False)
        ).any(axis=1)
        df = df[mask]

    total_count = len(df)
    start = (page - 1) * page_size
    end = start + page_size
    page_df = df.iloc[start:end]

    columns = list(page_df.columns)
    rows = page_df.astype(object).where(pd.notna(page_df), other=None).to_dict(orient="records")

    return {
        "columns": columns,
        "rows": rows,
        "total_count": total_count,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (total_count + page_size - 1) // page_size),
    }


def write_validated_file(extension: str, df: pd.DataFrame, destination: Path):
    if extension == ".csv":
        df.to_csv(destination, index=False)
        return
    if extension == ".xlsx":
        df.to_excel(destination, index=False)
        return
    raise ValueError("Unsupported file extension.")


def resolve_writable_destination(destination: Path) -> Path:
    if not destination.exists():
        return destination

    stem = destination.stem
    suffix = destination.suffix
    parent = destination.parent

    for counter in range(1, 1000):
        candidate = parent / f"{stem}__{counter}{suffix}"
        if not candidate.exists():
            return candidate

    raise RuntimeError("Unable to find a writable destination filename.")

def list_sheet_names(contents: bytes) -> list[str]:
    try:
        xls = pd.ExcelFile(BytesIO(contents))
        return xls.sheet_names
    except Exception:
        return []


def choose_sheet_name(sheet_names: list[str]) -> str | None:
    if not sheet_names:
        return None

    for sheet_name in sheet_names:
        if sheet_name.strip().lower() == "basic drug information":
            return sheet_name

    return sheet_names[0]

def read_globaldata_multirow_sheets(contents: bytes) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    xls = pd.ExcelFile(BytesIO(contents))

    def _read(sheet_name: str) -> pd.DataFrame:
        preview = pd.read_excel(xls, sheet_name=sheet_name, header=None, nrows=50)
        _, header_row = detect_header_row(preview, required_fields_map())
        return pd.read_excel(xls, sheet_name=sheet_name, header=header_row)

    basic_df = _read("Basic Drug Information")
    description_df = _read("Detailed Drug Description")
    targets_df = _read("Drug Target Details")

    return basic_df, description_df, targets_df

@app.post("/upload")
async def upload_files(files: Annotated[list[UploadFile], File(...)]):
    uploaded_files = []
    rejected_files = []
    standardized_by_source: dict[str, list[pd.DataFrame]] = {}
    source_reports: list[dict[str, Any]] = []
    import_batch_id = str(uuid.uuid4())

    for file in files:
        contents = await file.read()
        errors = validate_file(file)
        source_detection_candidates = set(SCHEMA.get("sources", {})) - {"globaldata_multirow"}

        if errors:
            rejected_files.append(
                {
                    "filename": file.filename,
                    "content_type": file.content_type,
                    "errors": errors,
                }
            )
            await file.close()
            continue

        extension = Path(file.filename or "").suffix.lower()
        sheet_name = (
            choose_sheet_name(list_sheet_names(contents))
            if extension in {".xls", ".xlsx"}
            else None
        )

        try:
            preview_df = _read_preview(extension, contents, sheet_name=sheet_name)
            _, header_row = detect_header_row(
                preview_df, required_fields_map()
            )

            if extension in {".xls", ".xlsx"}:
                try:
                    # Try multi-sheet GlobalData path first
                    basic_df, description_df, targets_df = read_globaldata_multirow_sheets(contents)

                    df = build_globaldata_multirow_dataframe(
                        basic_df,
                        description_df,
                        targets_df,
                    )

                    sheet_name = "Basic Drug Information"
                    source_detection_candidates = {"globaldata_multirow"}
                except Exception:
                    # fallback to normal single-sheet behavior
                    df = parse_file(
                        extension, contents, header_row=header_row, sheet_name=sheet_name
                    )
            else:
                df = parse_file(
                    extension, contents, header_row=header_row, sheet_name=sheet_name
                )
        except Exception as exc:
            logger.exception("Failed to parse file '%s': %s", file.filename, exc)
            rejected_files.append(
                {
                    "filename": file.filename,
                    "content_type": file.content_type,
                    "errors": [
                        "File could not be parsed. The file may be corrupted or in an unsupported format."
                    ],
                }
            )
            await file.close()
            continue

        source_name, required_fields = detect_source_and_required_fields(
            df,
            eligible_sources=source_detection_candidates,
        )
        if source_name is None:
            expected = required_fields_map()
            expected_str = "; ".join(
                f"{k}: {', '.join(v)}" for k, v in expected.items() if v
            )
            rejected_files.append(
                {
                    "filename": file.filename,
                    "content_type": file.content_type,
                    "errors": [
                        "Missing required columns for any known source schema.",
                        f"Expected required columns by source: {expected_str}",
                    ],
                    "processed_sheet_name": sheet_name,
                }
            )
            await file.close()
            continue

        (
            valid_df,
            invalid_row_numbers,
            failed_rows_sample,
            passed_rows_sample,
            failed_column_counts,
            failed_rows_full,
        ) = validate_rows(df, required_fields)
        total_rows = int(df.shape[0])
        valid_rows = int(valid_df.shape[0])
        invalid_rows = total_rows - valid_rows

        if valid_rows == 0:
            rejected_files.append(
                {
                    "filename": file.filename,
                    "content_type": file.content_type,
                    "errors": ["No valid rows after required-field validation."],
                    "processed_sheet_name": sheet_name,
                }
            )
            await file.close()
            continue

        normalized_df, unmapped_columns = build_normalized_source_dataframe(
            valid_df,
            source_name,
            SCHEMA,
        )

        try:
            enforce_required_source_fields(normalized_df, source_name, SCHEMA)
        except Exception as exc:
            logger.exception(
                "Source normalization failed for '%s' (source=%s): %s",
                file.filename, source_name, exc,
            )
            rejected_files.append(
                {
                    "filename": file.filename,
                    "content_type": file.content_type,
                    "errors": [
                        "Rows passed source validation but failed source normalization requirements.",
                        str(exc),
                    ],
                    "processed_sheet_name": sheet_name,
                }
            )
            await file.close()
            continue

        try:
            standardized_df, _ = build_standardized_dataframe(
                valid_df,
                source_name,
                SCHEMA,
            )

            standardized_df["source_datasets"] = [
                [SOURCE_LABELS[source_name]] for _ in range(len(standardized_df))
            ]
            standardized_df["import_batch_id"] = import_batch_id

            enforce_required_canonical_fields(standardized_df, SCHEMA)
            standardized_by_source.setdefault(source_name, []).append(standardized_df)
        except Exception as exc:
            logger.exception(
                "Standardization failed for '%s' (source=%s): %s",
                file.filename, source_name, exc,
            )
            rejected_files.append(
                {
                    "filename": file.filename,
                    "content_type": file.content_type,
                    "errors": [
                        "Validated rows could not be standardized to the canonical schema.",
                        str(exc),
                    ],
                    "processed_sheet_name": sheet_name,
                }
            )
            await file.close()
            continue

        output_df = normalized_df.copy()
        source_schema = SCHEMA.get("sources", {}).get(source_name, {}).get("source_schema", {})
        for field_name, field_config in source_schema.items():
            if field_name in output_df.columns and isinstance(field_config, dict):
                if field_config.get("type") == "list[string]":
                    output_df[field_name] = output_df[field_name].map(
                        lambda value: "; ".join(value) if isinstance(value, list) else value
                    )

        output_extension = ".xlsx" if extension == ".xls" else extension
        if extension == ".xls":
            dest_name = f"{Path(file.filename or 'dataset').stem}.xlsx"
        else:
            dest_name = file.filename or ("dataset.xlsx" if extension == ".xlsx" else "dataset.csv")
        report_name = Path(file.filename or "dataset").stem
        destination = resolve_writable_destination(UPLOAD_DIR / dest_name)

        try:
            write_validated_file(output_extension, output_df, destination)
        except PermissionError:
            rejected_files.append(
                {
                    "filename": file.filename,
                    "content_type": file.content_type,
                    "errors": [
                        "The output file could not be written because it is open or locked. Close the existing file and try again."
                    ],
                    "processed_sheet_name": sheet_name,
                }
            )
            await file.close()
            continue

        size_bytes = len(contents)
        standardization_report = build_source_report(
            filename=file.filename or "dataset",
            source_name=source_name,
            original_df=df,
            valid_df=valid_df,
            normalized_df=normalized_df,
            standardized_df=standardized_df,
            schema=SCHEMA,
            required_fields=required_fields,
            invalid_row_numbers=invalid_row_numbers,
            failed_column_counts=failed_column_counts,
            failed_rows_full=failed_rows_full,
            unmapped_source_columns=unmapped_columns,
            processed_sheet_name=sheet_name,
        )
        standardization_report_path = write_standardization_report(
            standardization_report,
            resolve_writable_destination(
                STANDARDIZATION_REPORT_DIR / f"{report_name}_standardization_report.json"
            ),
        )
        standardization_report_csv_path = resolve_writable_destination(
            STANDARDIZATION_REPORT_DIR / f"{report_name}_standardization_report.csv"
        )
        helper_report_payload = {
            "validation_outputs": {
                "invalid_rows": invalid_rows,
                "failed_columns": failed_column_counts,
                "sheet_stats": {
                    source_name: {
                        "rows": total_rows,
                        "valid_rows": valid_rows,
                        "invalid_rows": invalid_rows,
                    }
                },
            },
            "field_mappings": {
                item["source_field"]: ", ".join(item["canonical_fields"])
                for item in standardization_report["field_mappings"]["renamed_fields"]
            },
            "dropped_fields": standardization_report["field_mappings"]["dropped_fields"],
            "unmapped_fields": standardization_report["field_mappings"]["unmapped_source_fields"],
            "normalization_actions": standardization_report["normalization"]["actions"],
            "missing_values": {
                source_name: {
                    column: metrics["missing"]
                    for column, metrics in standardization_report["normalization"]["canonical_field_metrics"].items()
                }
            },
            "merge_stats": {},
        }
        try:
            write_tabular_standardization_report_csv(
                helper_report_payload,
                standardization_report_csv_path,
            )
        except Exception as exc:
            logger.exception(
                "Failed to write CSV standardization report for '%s': %s",
                file.filename, exc,
            )
        source_reports.append(standardization_report)

        uploaded_files.append(
            {
                "filename": file.filename,
                "content_type": file.content_type,
                "size": size_bytes,
                "processed_sheet_name": sheet_name,
                "source": source_name,
                "validation_summary": {
                    "total_rows": total_rows,
                    "valid_rows": valid_rows,
                    "invalid_rows": invalid_rows,
                    "required_fields": required_fields,
                    "failed_columns_counts": failed_column_counts,
                },
                "unmapped_source_columns": unmapped_columns,
                "invalid_row_numbers": invalid_row_numbers,
                "failed_rows_sample": failed_rows_sample,
                "passed_rows_sample": passed_rows_sample,
                "report_files": _safe_write_failure_report(report_name, failed_rows_full),
                "standardization_report": {
                    "path": str(standardization_report_path),
                    "filename": standardization_report_path.name,
                    "download_url": f"/reports/{standardization_report_path.name}",
                    "csv_path": str(standardization_report_csv_path),
                    "csv_filename": standardization_report_csv_path.name,
                    "csv_download_url": f"/reports/{standardization_report_csv_path.name}",
                },
                "path": str(destination),
                "import_batch_id": import_batch_id,
            }
        )

        await file.close()

    unified_dataset = None
    merge_report = None
    conflict_report = None
    summary_outputs = None
    has_adis = "adisinsight" in standardized_by_source
    has_globaldata = any(
        source_name in standardized_by_source
        for source_name in ("globaldata", "globaldata_multirow")
    )

    merge_error: str | None = None

    if uploaded_files and not (has_adis and has_globaldata):
        missing = []
        if not has_adis:
            missing.append("Adis Insights")
        if not has_globaldata:
            missing.append("GlobalData")
        merge_error = (
            f"Merge requires one file from each source. "
            f"Missing source(s): {', '.join(missing)}."
        )

    if has_adis and has_globaldata:
        try:
            prepared_sources = {
                source_name: pd.concat(source_frames, ignore_index=True)
                for source_name, source_frames in standardized_by_source.items()
                if source_frames
            }

            merged_df = merge_standardized_dataframes(prepared_sources, SCHEMA)

            # Add export timestamp and enforce consistent column ordering
            export_timestamp = datetime.now(UTC).isoformat()
            export_df = merged_df.copy()
            export_df["export_timestamp"] = export_timestamp
            canonical_cols = [c for c in get_canonical_columns(SCHEMA) if c in export_df.columns]
            extra_cols = [c for c in export_df.columns if c not in canonical_cols and c != "export_timestamp"]
            ordered_cols = canonical_cols + extra_cols + ["export_timestamp"]
            export_df = export_df[[c for c in ordered_cols if c in export_df.columns]]

            unified_path = resolve_writable_destination(UPLOAD_DIR / "unified_dataset.csv")
            export_df.to_csv(unified_path, index=False)

            unified_xlsx_path = resolve_writable_destination(UPLOAD_DIR / "unified_dataset.xlsx")
            export_df.to_excel(unified_xlsx_path, index=False, engine="openpyxl")

            canonical_columns_for_validation = get_canonical_columns(SCHEMA)
            for export_path in (unified_path, unified_xlsx_path):
                issues = _validate_export(export_path, len(export_df), canonical_columns_for_validation)
                if issues:
                    logger.warning("Export validation issues for '%s': %s", export_path.name, "; ".join(issues))

            manifest = {
                "import_batch_id": import_batch_id,
                "generated_at": export_timestamp,
                "sources": list(prepared_sources.keys()),
                "record_count": int(len(export_df)),
                "source_record_counts": {s: int(len(df)) for s, df in prepared_sources.items()},
                "export_files": {
                    "csv": unified_path.name,
                    "xlsx": unified_xlsx_path.name,
                },
            }
            manifest_path = resolve_writable_destination(
                REPORT_DIR / f"batch_manifest_{import_batch_id}.json"
            )
            manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

            merge_report_payload = build_merge_report(
                standardized_by_source=prepared_sources,
                merged_df=merged_df,
                schema=SCHEMA,
            )
            merge_conflicts = detect_merge_conflicts(
                standardized_by_source=prepared_sources,
                merged_df=merged_df,
                import_batch_id=import_batch_id,
            )
            conflict_report_payload = build_conflict_report(
                conflicts=merge_conflicts,
                import_batch_id=import_batch_id,
                sources=list(prepared_sources.keys()),
            )

            executive_summary_payload = build_executive_summary(
                merged_df=merged_df,
                conflicts=merge_conflicts,
                import_batch_id=import_batch_id,
                source_record_counts=merge_report_payload.get("source_record_counts", {}),
            )
            analyst_summary_payload = build_analyst_summary(
                merged_df=merged_df,
                conflicts=merge_conflicts,
                import_batch_id=import_batch_id,
                merge_report_payload=merge_report_payload,
            )

            merge_report_path = write_standardization_report(
                merge_report_payload,
                resolve_writable_destination(
                    STANDARDIZATION_REPORT_DIR / "merged_standardization_report.json"
                ),
            )
            merge_report_csv_path = resolve_writable_destination(
                STANDARDIZATION_REPORT_DIR / "merged_standardization_report.csv"
            )

            conflict_report_path = write_conflict_report_json(
                conflict_report_payload,
                resolve_writable_destination(
                    STANDARDIZATION_REPORT_DIR / "merged_conflict_report.json"
                ),
            )
            conflict_report_csv_path = write_conflict_report_csv(
                merge_conflicts,
                resolve_writable_destination(
                    STANDARDIZATION_REPORT_DIR / "merged_conflict_report.csv"
                ),
            )

            executive_summary_path = write_summary_json(
                executive_summary_payload,
                resolve_writable_destination(
                    STANDARDIZATION_REPORT_DIR / "executive_summary.json"
                ),
            )
            analyst_summary_path = write_summary_json(
                analyst_summary_payload,
                resolve_writable_destination(
                    STANDARDIZATION_REPORT_DIR / "analyst_summary.json"
                ),
            )
            executive_summary_txt_path = write_summary_txt(
                format_executive_summary_txt(executive_summary_payload),
                resolve_writable_destination(
                    STANDARDIZATION_REPORT_DIR / "executive_summary.txt"
                ),
            )

            analyst_summary_txt_path = write_summary_txt(
                format_analyst_summary_txt(analyst_summary_payload),
                resolve_writable_destination(
                    STANDARDIZATION_REPORT_DIR / "analyst_summary.txt"
                ),
            )
            summary_table_files = write_summary_tables_csv(
                merged_df=merged_df,
                conflicts=merge_conflicts,
                output_dir=STANDARDIZATION_REPORT_DIR,
            )

            merge_helper_payload = {
                "validation_outputs": {
                    "invalid_rows": 0,
                    "failed_columns": {},
                    "sheet_stats": {
                        source_name: {"rows": len(df)}
                        for source_name, df in prepared_sources.items()
                    },
                },
                "field_mappings": {},
                "dropped_fields": [],
                "unmapped_fields": [],
                "normalization_actions": [],
                "missing_values": {
                    "merged": merge_report_payload["post_merge_missing_counts"]
                },
                "merge_stats": {
                    "input_record_count": merge_report_payload["input_record_count"],
                    "merged_record_count": merge_report_payload["merged_record_count"],
                    "records_collapsed_during_merge": merge_report_payload["records_collapsed_during_merge"],
                },
            }
            try:
                write_tabular_standardization_report_csv(
                    merge_helper_payload,
                    merge_report_csv_path,
                )
            except Exception as exc:
                logger.exception("Failed to write CSV merge report: %s", exc)

            unified_dataset = {
                "filename": unified_path.name,
                "path": str(unified_path),
                "download_url": f"/merged/{unified_path.name}",
                "xlsx_filename": unified_xlsx_path.name,
                "xlsx_download_url": f"/merged/{unified_xlsx_path.name}",
                "batch_manifest_url": f"/reports/{manifest_path.name}",
                "record_count": int(export_df.shape[0]),
                "sources": list(prepared_sources.keys()),
                "import_batch_id": import_batch_id,
                "export_timestamp": export_timestamp,
            }

            merge_report = {
                "path": str(merge_report_path),
                "filename": merge_report_path.name,
                "download_url": f"/reports/{merge_report_path.name}",
                "csv_path": str(merge_report_csv_path),
                "csv_filename": merge_report_csv_path.name,
                "csv_download_url": f"/reports/{merge_report_csv_path.name}",
                "summary": merge_report_payload,
            }

            conflict_report = {
                "path": str(conflict_report_path),
                "filename": conflict_report_path.name,
                "download_url": f"/reports/{conflict_report_path.name}",
                "csv_path": str(conflict_report_csv_path),
                "csv_filename": conflict_report_csv_path.name,
                "csv_download_url": f"/reports/{conflict_report_csv_path.name}",
                "summary": conflict_report_payload["summary"],
                "conflicts": conflict_report_payload["conflicts"],
            }

            summary_outputs = {
                "executive": {
                    "path": str(executive_summary_path),
                    "filename": executive_summary_path.name,
                    "download_url": f"/reports/{executive_summary_path.name}",
                    "txt_filename": executive_summary_txt_path.name,
                    "txt_download_url": f"/reports/{executive_summary_txt_path.name}",
                    "summary": executive_summary_payload,
                },
                "analyst": {
                    "path": str(analyst_summary_path),
                    "filename": analyst_summary_path.name,
                    "download_url": f"/reports/{analyst_summary_path.name}",
                    "txt_filename": analyst_summary_txt_path.name,
                    "txt_download_url": f"/reports/{analyst_summary_txt_path.name}",
                    "summary": analyst_summary_payload,
                },
                "tables": summary_table_files,
            }

        except Exception as exc:
            logger.exception(
                "Merge stage failed for sources %s: %s",
                list(standardized_by_source.keys()), exc,
            )
            merge_error = (
                "Merging uploaded files failed and no unified dataset was produced. "
                f"Individual files were processed successfully. Detail: {exc}"
            )

    return {
        "uploaded_files": uploaded_files,
        "rejected_files": rejected_files,
        "unified_dataset": unified_dataset,
        "merge_error": merge_error,
        "standardization_reports": {
            "per_source": source_reports,
            "merge": merge_report,
        },
        "conflict_reports": {
            "merge": conflict_report,
        },
        "summary_outputs": summary_outputs,
        "import_batch": {
            "import_batch_id": import_batch_id,
            "sources": list(standardized_by_source.keys()),
            "file_count": len(uploaded_files),
        },
    }
