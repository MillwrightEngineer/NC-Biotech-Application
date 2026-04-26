from __future__ import annotations

import json
import ast
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd


def _is_missing(value: Any) -> bool:
    if isinstance(value, list):
        return len(value) == 0
    if pd.isna(value):
        return True
    if isinstance(value, str):
        return value.strip() == ""
    return False


def _normalize_list_value(value: Any) -> list[str]:
    if _is_missing(value):
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if not _is_missing(item)]
    return [str(value).strip()]


def parse_list_like_value(value: Any) -> list[str]:
    if _is_missing(value):
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if not _is_missing(item)]
    if isinstance(value, str):
        raw_value = value.strip()
        if not raw_value:
            return []
        try:
            parsed = ast.literal_eval(raw_value)
        except (ValueError, SyntaxError):
            parsed = None
        if isinstance(parsed, list):
            return [str(item).strip() for item in parsed if not _is_missing(item)]
        return [part.strip() for part in raw_value.split(";") if part.strip()]
    return [str(value).strip()]


def _normalize_source_bucket(value: Any) -> str:
    values = sorted(set(_normalize_list_value(value)))
    if values == ["Adis"]:
        return "Adis"
    if values == ["GlobalData"]:
        return "GlobalData"
    if values == ["Adis", "GlobalData"]:
        return "Adis+GlobalData"
    if not values:
        return "Unknown"
    return "+".join(values)


def _records_from_value_counts(
    series: pd.Series,
    label: str,
) -> list[dict[str, Any]]:
    if series.empty:
        return []

    counts = (
        series.astype(str)
        .value_counts(dropna=False)
        .rename_axis(label)
        .reset_index(name="count")
    )
    return counts.to_dict(orient="records")


def summarize_scalar_counts(
    df: pd.DataFrame,
    column: str,
    label: str,
) -> list[dict[str, Any]]:
    if column not in df.columns:
        return []

    series = df[column]
    series = series[~series.map(_is_missing)]
    return _records_from_value_counts(series, label)


def summarize_list_counts(
    df: pd.DataFrame,
    column: str,
    label: str,
) -> list[dict[str, Any]]:
    if column not in df.columns:
        return []

    exploded = df[column].map(parse_list_like_value).explode()
    exploded = exploded[~exploded.map(_is_missing)]
    return _records_from_value_counts(exploded, label)


def summarize_field_stats(
    df: pd.DataFrame,
    column: str,
    *,
    is_list: bool,
) -> dict[str, int]:
    total_rows = int(len(df))
    if column not in df.columns:
        return {"rows_present": 0, "rows_missing": total_rows, "value_count": 0}

    if is_list:
        values = df[column].map(parse_list_like_value)
        rows_present = int(values.map(bool).sum())
        value_count = int(values.map(len).sum())
    else:
        present = ~df[column].map(_is_missing)
        rows_present = int(present.sum())
        value_count = rows_present

    return {
        "rows_present": rows_present,
        "rows_missing": total_rows - rows_present,
        "value_count": value_count,
    }


def summarize_source_counts(df: pd.DataFrame) -> list[dict[str, Any]]:
    if "source_datasets" not in df.columns:
        return []

    series = df["source_datasets"].map(parse_list_like_value).map(_normalize_source_bucket)
    return _records_from_value_counts(series, "source")


def build_visualization_summary(
    *,
    merged_df: pd.DataFrame,
    merged_filename: str,
    top_n: int = 12,
) -> dict[str, Any]:
    key_fields = [
        "highest_phase",
        "indication_phases",
        "mechanisms_of_action",
        "route_of_admin",
    ]
    available_fields = [field for field in key_fields if field in merged_df.columns]

    unique_drug_column = "drug_name" if "drug_name" in merged_df.columns else None
    unique_drugs = (
        int(
            merged_df[unique_drug_column]
            .dropna()
            .astype(str)
            .str.strip()
            .replace("", pd.NA)
            .dropna()
            .nunique()
        )
        if unique_drug_column
        else 0
    )

    unique_highest_phases = (
        int(
            merged_df["highest_phase"]
            .dropna()
            .astype(str)
            .str.strip()
            .replace("", pd.NA)
            .dropna()
            .nunique()
        )
        if "highest_phase" in merged_df.columns
        else 0
    )

    missing_key_field_count = 0
    if available_fields:
        missing_columns = {}
        for field in available_fields:
            if field in {"indication_phases", "mechanisms_of_action", "route_of_admin"}:
                missing_columns[field] = merged_df[field].map(
                    lambda value: len(parse_list_like_value(value)) == 0
                )
            else:
                missing_columns[field] = merged_df[field].map(_is_missing)
        missing_mask_df = pd.DataFrame(missing_columns)
        missing_key_field_count = int(
            missing_mask_df.any(axis=1).sum()
        )

    phase_counts = summarize_scalar_counts(merged_df, "highest_phase", "highest_phase")
    indication_phase_counts = summarize_list_counts(
        merged_df, "indication_phases", "indication_phase"
    )
    mechanism_counts = summarize_list_counts(
        merged_df, "mechanisms_of_action", "mechanism_of_action"
    )
    route_counts = summarize_list_counts(merged_df, "route_of_admin", "route_of_admin")
    field_stats = {
        "highest_phase": summarize_field_stats(
            merged_df, "highest_phase", is_list=False
        ),
        "indication_phases": summarize_field_stats(
            merged_df, "indication_phases", is_list=True
        ),
        "mechanisms_of_action": summarize_field_stats(
            merged_df, "mechanisms_of_action", is_list=True
        ),
        "route_of_admin": summarize_field_stats(
            merged_df, "route_of_admin", is_list=True
        ),
    }

    return {
        "dataset": {
            "filename": merged_filename,
            "record_count": int(len(merged_df)),
        },
        "metrics": {
            "total_merged_records": int(len(merged_df)),
            "unique_drugs": unique_drugs,
            "unique_highest_phases": unique_highest_phases,
            "records_with_missing_key_visualization_fields": missing_key_field_count,
        },
        "field_stats": field_stats,
        "charts": {
            "highest_phase": phase_counts,
            "indication_phases": indication_phase_counts[:top_n],
            "mechanisms_of_action": mechanism_counts[:top_n],
            "route_of_admin": route_counts[:top_n],
        },
    }


def summarize_conflicts(conflicts: list[dict[str, Any]]) -> dict[str, Any]:
    if not conflicts:
        return {
            "total_conflicts": 0,
            "records_with_conflicts": 0,
            "by_field": [],
            "by_type": [],
            "by_severity": [],
        }

    conflict_df = pd.DataFrame(conflicts)

    by_field = _records_from_value_counts(conflict_df["field_name"], "field_name")
    by_type = _records_from_value_counts(conflict_df["conflict_type"], "conflict_type")
    by_severity = _records_from_value_counts(conflict_df["severity"], "severity")

    records_with_conflicts = 0
    if "merged_record_id" in conflict_df.columns:
        records_with_conflicts = int(
            conflict_df["merged_record_id"].dropna().astype(str).nunique()
        )

    return {
        "total_conflicts": int(len(conflicts)),
        "records_with_conflicts": records_with_conflicts,
        "by_field": by_field,
        "by_type": by_type,
        "by_severity": by_severity,
    }


def build_executive_summary(
    *,
    merged_df: pd.DataFrame,
    conflicts: list[dict[str, Any]],
    import_batch_id: str,
    source_record_counts: dict[str, int] | None = None,
) -> dict[str, Any]:
    conflict_summary = summarize_conflicts(conflicts)
    source_mix = summarize_source_counts(merged_df)
    top_stages = summarize_scalar_counts(merged_df, "highest_phase", "highest_phase")
    top_indications = summarize_list_counts(merged_df, "indications", "indication")
    top_companies = summarize_scalar_counts(merged_df, "developer", "developer")

    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "import_batch_id": import_batch_id,
        "merged_record_count": int(len(merged_df)),
        "conflict_count": conflict_summary["total_conflicts"],
        "records_with_conflicts": conflict_summary["records_with_conflicts"],
        "source_record_counts": source_record_counts or {},
        "source_mix": source_mix,
        "top_stages": top_stages[:10],
        "top_indications": top_indications[:10],
        "top_companies": top_companies[:10],
    }


def build_analyst_summary(
    *,
    merged_df: pd.DataFrame,
    conflicts: list[dict[str, Any]],
    import_batch_id: str,
    merge_report_payload: dict[str, Any],
) -> dict[str, Any]:
    conflict_summary = summarize_conflicts(conflicts)

    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "import_batch_id": import_batch_id,
        "batch_summary": {
            "source_record_counts": merge_report_payload.get("source_record_counts", {}),
            "input_record_count": int(merge_report_payload.get("input_record_count", 0)),
            "merged_record_count": int(merge_report_payload.get("merged_record_count", 0)),
            "records_collapsed_during_merge": int(
                merge_report_payload.get("records_collapsed_during_merge", 0)
            ),
        },
        "counts": {
            "by_stage": summarize_scalar_counts(
                merged_df, "highest_phase", "highest_phase"
            ),
            "by_indication": summarize_list_counts(
                merged_df, "indications", "indication"
            ),
            "by_company": summarize_scalar_counts(merged_df, "developer", "developer"),
            "by_source": summarize_source_counts(merged_df),
        },
        "conflicts": conflict_summary,
    }


def write_summary_json(summary: dict[str, Any], destination: Path) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return destination


def _table_to_csv(df: pd.DataFrame, destination: Path) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(destination, index=False)
    return destination


def write_summary_tables_csv(
    *,
    merged_df: pd.DataFrame,
    conflicts: list[dict[str, Any]],
    output_dir: Path,
) -> dict[str, dict[str, str]]:
    output_dir.mkdir(parents=True, exist_ok=True)

    by_stage_df = pd.DataFrame(
        summarize_scalar_counts(merged_df, "highest_phase", "highest_phase")
    )
    by_indication_df = pd.DataFrame(
        summarize_list_counts(merged_df, "indications", "indication")
    )
    by_company_df = pd.DataFrame(
        summarize_scalar_counts(merged_df, "developer", "developer")
    )
    by_source_df = pd.DataFrame(summarize_source_counts(merged_df))

    conflict_summary = summarize_conflicts(conflicts)
    conflict_by_field_df = pd.DataFrame(conflict_summary["by_field"])
    conflict_by_type_df = pd.DataFrame(conflict_summary["by_type"])
    conflict_by_severity_df = pd.DataFrame(conflict_summary["by_severity"])

    files = {
        "by_stage": output_dir / "summary_by_stage.csv",
        "by_indication": output_dir / "summary_by_indication.csv",
        "by_company": output_dir / "summary_by_company.csv",
        "by_source": output_dir / "summary_by_source.csv",
        "conflicts_by_field": output_dir / "summary_conflicts_by_field.csv",
        "conflicts_by_type": output_dir / "summary_conflicts_by_type.csv",
        "conflicts_by_severity": output_dir / "summary_conflicts_by_severity.csv",
    }

    _table_to_csv(by_stage_df, files["by_stage"])
    _table_to_csv(by_indication_df, files["by_indication"])
    _table_to_csv(by_company_df, files["by_company"])
    _table_to_csv(by_source_df, files["by_source"])
    _table_to_csv(conflict_by_field_df, files["conflicts_by_field"])
    _table_to_csv(conflict_by_type_df, files["conflicts_by_type"])
    _table_to_csv(conflict_by_severity_df, files["conflicts_by_severity"])

    return {
        key: {
            "path": str(path),
            "filename": path.name,
            "download_url": f"/reports/{path.name}",
        }
        for key, path in files.items()
    }

    
def _format_count_rows(
    title: str,
    rows: list[dict[str, Any]],
    label_key: str,
) -> list[str]:
    lines = [title]
    if not rows:
        lines.append("  None")
        return lines

    for row in rows:
        label = row.get(label_key, "Unknown")
        count = row.get("count", 0)
        lines.append(f"  - {label}: {count}")
    return lines


def _format_key_value_rows(
    title: str,
    rows: dict[str, int] | None,
) -> list[str]:
    lines = [title]
    if not rows:
        lines.append("  None")
        return lines

    for key, value in rows.items():
        lines.append(f"  - {key}: {value}")
    return lines


def format_executive_summary_txt(summary: dict[str, Any]) -> str:
    lines: list[str] = [
        "EXECUTIVE SUMMARY",
        "=================",
        f"Generated At: {summary.get('generated_at', 'Unknown')}",
        f"Import Batch ID: {summary.get('import_batch_id', 'Unknown')}",
        "",
        "Key Metrics",
        "-----------",
        f"Merged Record Count: {summary.get('merged_record_count', 0)}",
        f"Conflict Count: {summary.get('conflict_count', 0)}",
        f"Records With Conflicts: {summary.get('records_with_conflicts', 0)}",
        "",
    ]

    lines.extend(_format_key_value_rows("Source Record Counts", summary.get("source_record_counts")))
    lines.append("")
    lines.extend(_format_count_rows("Source Mix", summary.get("source_mix", []), "source"))
    lines.append("")
    lines.extend(_format_count_rows("Top Stages", summary.get("top_stages", []), "highest_phase"))
    lines.append("")
    lines.extend(_format_count_rows("Top Indications", summary.get("top_indications", []), "indication"))
    lines.append("")
    lines.extend(_format_count_rows("Top Companies", summary.get("top_companies", []), "developer"))
    lines.append("")

    return "\n".join(lines)


def format_analyst_summary_txt(summary: dict[str, Any]) -> str:
    batch = summary.get("batch_summary", {})
    counts = summary.get("counts", {})
    conflicts = summary.get("conflicts", {})

    lines: list[str] = [
        "ANALYST SUMMARY",
        "===============",
        f"Generated At: {summary.get('generated_at', 'Unknown')}",
        f"Import Batch ID: {summary.get('import_batch_id', 'Unknown')}",
        "",
        "Batch Summary",
        "-------------",
        f"Input Record Count: {batch.get('input_record_count', 0)}",
        f"Merged Record Count: {batch.get('merged_record_count', 0)}",
        f"Records Collapsed During Merge: {batch.get('records_collapsed_during_merge', 0)}",
        "",
    ]

    lines.extend(_format_key_value_rows("Batch Source Record Counts", batch.get("source_record_counts")))
    lines.append("")
    lines.extend(_format_count_rows("Counts By Stage", counts.get("by_stage", []), "highest_phase"))
    lines.append("")
    lines.extend(_format_count_rows("Counts By Indication", counts.get("by_indication", []), "indication"))
    lines.append("")
    lines.extend(_format_count_rows("Counts By Company", counts.get("by_company", []), "developer"))
    lines.append("")
    lines.extend(_format_count_rows("Counts By Source", counts.get("by_source", []), "source"))
    lines.append("")
    lines.append("Conflict Summary")
    lines.append("----------------")
    lines.append(f"Total Conflicts: {conflicts.get('total_conflicts', 0)}")
    lines.append(f"Records With Conflicts: {conflicts.get('records_with_conflicts', 0)}")
    lines.append("")
    lines.extend(_format_count_rows("Conflicts By Field", conflicts.get("by_field", []), "field_name"))
    lines.append("")
    lines.extend(_format_count_rows("Conflicts By Type", conflicts.get("by_type", []), "conflict_type"))
    lines.append("")
    lines.extend(_format_count_rows("Conflicts By Severity", conflicts.get("by_severity", []), "severity"))
    lines.append("")

    return "\n".join(lines)


def write_summary_txt(summary_text: str, destination: Path) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(summary_text, encoding="utf-8")
    return destination
