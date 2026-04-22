from __future__ import annotations

import csv
import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

CONFLICT_FIELDS = ["developer", "highest_phase", "indications", "route_of_admin"]
FIELD_SOURCE_KEYS = {
    "developer": ("adis_value", "globaldata_value"),
    "highest_phase": ("adis_value", "globaldata_value"),
    "indications": ("adis_value", "globaldata_value"),
    "route_of_admin": ("adis_value", "globaldata_value"),
}
SEVERITY_BY_TYPE = {
    "duplicate_match": "high",
    "value_mismatch": "medium",
    "null_vs_populated": "low",
}


def _is_missing(value: Any) -> bool:
    if isinstance(value, list):
        return len(value) == 0
    if pd.isna(value):
        return True
    if isinstance(value, str):
        return value.strip() == ""
    return False


def _normalize_scalar(value: Any) -> Any:
    if _is_missing(value):
        return None
    if isinstance(value, list):
        return [str(item).strip() for item in value if not _is_missing(item)]
    return str(value).strip() if isinstance(value, str) else value


def _normalize_compare_value(value: Any) -> Any:
    normalized = _normalize_scalar(value)
    if normalized is None:
        return None
    if isinstance(normalized, list):
        return tuple(sorted(item.lower() for item in normalized))
    if isinstance(normalized, str):
        return normalized.lower()
    return normalized


def _display_value(value: Any) -> Any:
    normalized = _normalize_scalar(value)
    if normalized is None:
        return None
    return normalized


def _build_conflict_record(
    *,
    import_batch_id: str,
    merged_record_id: str | None,
    field_name: str,
    adis_row: pd.Series | None,
    globaldata_row: pd.Series | None,
    adis_value: Any,
    globaldata_value: Any,
    conflict_type: str,
) -> dict[str, Any]:
    return {
        "import_batch_id": import_batch_id,
        "merged_record_id": merged_record_id,
        "adisinsight_drug_id": None if adis_row is None else _display_value(adis_row.get("adisinsight_drug_id")),
        "globaldata_drug_id": None if globaldata_row is None else _display_value(globaldata_row.get("globaldata_drug_id")),
        "globaldata_sub_drug_id": None if globaldata_row is None else _display_value(globaldata_row.get("globaldata_sub_drug_id")),
        "field_name": field_name,
        "adis_value": _display_value(adis_value),
        "globaldata_value": _display_value(globaldata_value),
        "conflict_type": conflict_type,
        "severity": SEVERITY_BY_TYPE[conflict_type],
    }


def detect_merge_conflicts(
    *,
    standardized_by_source: dict[str, pd.DataFrame],
    merged_df: pd.DataFrame,
    import_batch_id: str,
) -> list[dict[str, Any]]:
    adis_df = standardized_by_source.get("adisinsight")
    global_df = standardized_by_source.get("globaldata")
    if global_df is None:
        global_df = standardized_by_source.get("globaldata_multirow")

    if adis_df is None or global_df is None:
        return []

    conflicts: list[dict[str, Any]] = []

    adis_groups = {
        match_key: group.reset_index(drop=True)
        for match_key, group in adis_df.groupby(adis_df["drug_name"].map(_normalize_compare_value), dropna=False)
    }
    global_groups = {
        match_key: group.reset_index(drop=True)
        for match_key, group in global_df.groupby(global_df["drug_name"].map(_normalize_compare_value), dropna=False)
    }

    for _, merged_row in merged_df.iterrows():
        match_key = _normalize_compare_value(merged_row.get("drug_name"))
        if match_key is None:
            continue

        adis_group = adis_groups.get(match_key)
        global_group = global_groups.get(match_key)

        if adis_group is None or global_group is None:
            continue

        merged_record_id = _display_value(merged_row.get("canonical_record_id"))

        if len(adis_group) > 1 or len(global_group) > 1:
            adis_row = adis_group.iloc[0] if len(adis_group) else None
            global_row = global_group.iloc[0] if len(global_group) else None
            conflicts.append(
                _build_conflict_record(
                    import_batch_id=import_batch_id,
                    merged_record_id=merged_record_id,
                    field_name="match_key",
                    adis_row=adis_row,
                    globaldata_row=global_row,
                    adis_value=len(adis_group),
                    globaldata_value=len(global_group),
                    conflict_type="duplicate_match",
                )
            )

        adis_row = adis_group.iloc[0]
        global_row = global_group.iloc[0]

        for field_name in CONFLICT_FIELDS:
            adis_value = adis_row.get(field_name)
            global_value = global_row.get(field_name)
            adis_missing = _is_missing(adis_value)
            global_missing = _is_missing(global_value)

            if adis_missing and global_missing:
                continue

            if adis_missing != global_missing:
                conflicts.append(
                    _build_conflict_record(
                        import_batch_id=import_batch_id,
                        merged_record_id=merged_record_id,
                        field_name=field_name,
                        adis_row=adis_row,
                        globaldata_row=global_row,
                        adis_value=adis_value,
                        globaldata_value=global_value,
                        conflict_type="null_vs_populated",
                    )
                )
                continue

            if _normalize_compare_value(adis_value) != _normalize_compare_value(global_value):
                conflicts.append(
                    _build_conflict_record(
                        import_batch_id=import_batch_id,
                        merged_record_id=merged_record_id,
                        field_name=field_name,
                        adis_row=adis_row,
                        globaldata_row=global_row,
                        adis_value=adis_value,
                        globaldata_value=global_value,
                        conflict_type="value_mismatch",
                    )
                )

    return conflicts


def build_conflict_report(
    *,
    conflicts: list[dict[str, Any]],
    import_batch_id: str,
    sources: list[str],
) -> dict[str, Any]:
    type_counts = Counter(conflict["conflict_type"] for conflict in conflicts)
    severity_counts = Counter(conflict["severity"] for conflict in conflicts)

    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "import_batch_id": import_batch_id,
        "sources": sources,
        "summary": {
            "total_conflicts": len(conflicts),
            "by_type": dict(type_counts),
            "by_severity": dict(severity_counts),
        },
        "conflicts": conflicts,
    }


def write_conflict_report_json(report: dict[str, Any], destination: Path) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return destination


def write_conflict_report_csv(conflicts: list[dict[str, Any]], destination: Path) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "import_batch_id",
        "merged_record_id",
        "adisinsight_drug_id",
        "globaldata_drug_id",
        "globaldata_sub_drug_id",
        "field_name",
        "adis_value",
        "globaldata_value",
        "conflict_type",
        "severity",
    ]

    with destination.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for conflict in conflicts:
            row = conflict.copy()
            for key in ["adis_value", "globaldata_value"]:
                value = row.get(key)
                if isinstance(value, list):
                    row[key] = "; ".join(str(item) for item in value)
            writer.writerow(row)

    return destination
