from __future__ import annotations

import json
import logging
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from .schema_mapping import get_matching_rules, get_merge_rules

logger = logging.getLogger(__name__)


def _is_missing(value: Any) -> bool:
    if isinstance(value, list):
        return len(value) == 0
    if pd.isna(value):
        return True
    if isinstance(value, str):
        return value.strip() == ""
    return False


def _safe_value(value: Any) -> Any:
    if isinstance(value, list):
        return value
    if pd.isna(value):
        return None
    return value


def _safe_count(value: Any) -> int:
    return int(value)


def _column_metrics(df: pd.DataFrame) -> dict[str, dict[str, int]]:
    metrics: dict[str, dict[str, int]] = {}
    for column in df.columns:
        series = df[column]
        missing_count = int(series.map(_is_missing).sum())
        non_missing = series[~series.map(_is_missing)]
        metrics[column] = {
            "missing": missing_count,
            "present": int(len(series) - missing_count),
            "distinct_non_missing": int(non_missing.map(lambda v: tuple(v) if isinstance(v, list) else v).nunique(dropna=True)),
        }
    return metrics


def _duplicate_counts(df: pd.DataFrame) -> dict[str, int]:
    duplicates: dict[str, int] = {}
    for column in df.columns:
        if df[column].map(lambda v: isinstance(v, list)).any():
            continue
        non_missing = df[column][~df[column].map(_is_missing)]
        duplicates[column] = int(non_missing.duplicated().sum())
    return duplicates


def build_source_report(
    *,
    filename: str,
    source_name: str,
    original_df: pd.DataFrame,
    valid_df: pd.DataFrame,
    normalized_df: pd.DataFrame,
    standardized_df: pd.DataFrame,
    schema: dict[str, Any],
    required_fields: list[str],
    invalid_row_numbers: list[int],
    failed_column_counts: dict[str, int],
    failed_rows_full: list[dict[str, Any]],
    unmapped_source_columns: list[str],
    processed_sheet_name: str | None = None,
) -> dict[str, Any]:
    source_schema = schema.get("sources", {}).get(source_name, {}).get("source_schema", {})
    mapping_to_canonical = schema.get("sources", {}).get(source_name, {}).get("mapping_to_canonical", {})
    canonical_schema = schema.get("canonical_schema", {})

    renamed_fields = [
        {
            "source_field": source_field,
            "canonical_fields": canonical_fields,
        }
        for source_field, canonical_fields in mapping_to_canonical.items()
    ]

    normalization_actions: list[dict[str, Any]] = []
    enum_mappings: dict[str, dict[str, str]] = {}

    for field_name, field_config in source_schema.items():
        if not isinstance(field_config, dict):
            continue
        action: dict[str, Any] = {
            "field": field_name,
            "type": field_config.get("type"),
        }
        if field_config.get("type") == "enum":
            allowed_values = field_config.get("allowed_values", [])
            action["allowed_values"] = allowed_values
            enum_map = {str(value).strip().lower().replace('-', ' '): value for value in allowed_values}
            enum_mappings[field_name] = enum_map
        if field_config.get("accepted_formats"):
            action["accepted_formats"] = field_config.get("accepted_formats")
        if field_config.get("normalized_format"):
            action["normalized_format"] = field_config.get("normalized_format")
        normalization_actions.append(action)

    dropped_fields = [column for column in original_df.columns if column not in normalized_df.columns]

    canonical_missing_counts = {
        column: int(standardized_df[column].map(_is_missing).sum())
        for column in standardized_df.columns
    }

    source_field_metrics = _column_metrics(normalized_df)
    canonical_field_metrics = _column_metrics(standardized_df)
    duplicate_counts = _duplicate_counts(normalized_df)

    flagged_value_counts = Counter()
    for row in failed_rows_full:
        for error in row.get("errors", []):
            field = error.get("field")
            if field:
                flagged_value_counts[field] += 1

    return {
        "source": source_name,
        "dataset_file": filename,
        "processed_sheet_name": processed_sheet_name,
        "generated_at": datetime.now(UTC).isoformat(),
        "row_counts": {
            "input_rows": _safe_count(len(original_df)),
            "validated_rows": _safe_count(len(valid_df)),
            "invalid_rows": _safe_count(len(invalid_row_numbers)),
            "post_normalization_rows": _safe_count(len(normalized_df)),
            "post_standardization_rows": _safe_count(len(standardized_df)),
        },
        "required_fields": required_fields,
        "invalid_row_numbers": invalid_row_numbers,
        "failed_columns_counts": failed_column_counts,
        "flagged_value_counts": dict(flagged_value_counts),
        "field_mappings": {
            "renamed_fields": renamed_fields,
            "dropped_fields": dropped_fields,
            "unmapped_source_fields": unmapped_source_columns,
            "source_to_canonical_count": len(mapping_to_canonical),
        },
        "normalization": {
            "actions": normalization_actions,
            "enum_mappings": enum_mappings,
            "source_field_metrics": source_field_metrics,
            "canonical_field_metrics": canonical_field_metrics,
            "canonical_missing_counts": canonical_missing_counts,
            "duplicate_value_counts": duplicate_counts,
        },
        "canonical_schema_fields": list(canonical_schema.keys()),
    }


def build_merge_report(
    *,
    standardized_by_source: dict[str, pd.DataFrame],
    merged_df: pd.DataFrame,
    schema: dict[str, Any],
) -> dict[str, Any]:
    matching_rules = get_matching_rules(schema)
    merge_rules = get_merge_rules(schema)
    input_row_count = sum(len(df) for df in standardized_by_source.values())
    output_row_count = len(merged_df)

    source_record_counts = {
        source_name: int(len(df)) for source_name, df in standardized_by_source.items()
    }

    canonical_duplicates = {}
    for column in ["drug_name", "common_drug_name", "adisinsight_drug_id", "globaldata_drug_id"]:
        if column in merged_df.columns:
            non_missing = merged_df[column][~merged_df[column].map(_is_missing)]
            canonical_duplicates[column] = int(non_missing.duplicated().sum())

    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "sources": list(standardized_by_source.keys()),
        "matching_rules": matching_rules,
        "merge_rules": merge_rules,
        "source_record_counts": source_record_counts,
        "input_record_count": int(input_row_count),
        "merged_record_count": int(output_row_count),
        "records_collapsed_during_merge": int(max(input_row_count - output_row_count, 0)),
        "post_merge_duplicate_counts": canonical_duplicates,
        "post_merge_missing_counts": {
            column: int(merged_df[column].map(_is_missing).sum())
            for column in merged_df.columns
        },
    }


def write_standardization_report(report: dict[str, Any], destination: Path) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        destination.write_text(json.dumps(report, indent=2), encoding="utf-8")
    except PermissionError:
        logger.error(
            "Permission denied writing report to %s. The file may be open in another application.",
            destination,
        )
        raise
    except OSError as exc:
        logger.exception("Failed to write standardization report to %s: %s", destination, exc)
        raise
    return destination
