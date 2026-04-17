"""
Module for generating a standardisation report for the NC Biotech data
pipeline.

This module is designed to aggregate information from the validation and
transformation stages of the pipeline into a single, user‑friendly report.
The report can then be written to disk as JSON for downstream use or
displayed in tabular form via pandas.  While this script does not depend
on the existing pipeline code directly, it defines a simple interface
that the pipeline can call at the end of its run to produce the report.

Usage:

    from generate_standardization_report import (
        generate_standardization_report,
        write_report
    )

    # Assume these dictionaries are produced by your pipeline
    validation_outputs = {
        "invalid_rows": 3,
        "failed_columns": {"date": 2, "drug_name": 1},
        "sheet_stats": {
            "bizint": {"rows": 100, "columns": 12},
            "globaldata": {"rows": 95, "columns": 15},
        },
    }
    mappings = {
        "old_field_name": "canonical_field_name",
        "phase": "highest_phase",
    }
    dropped_fields = ["unused_field"]
    unmapped_fields = ["unknown_field"]
    normalization_actions = [
        {
            "field": "highest_phase",
            "original_value": "Phase I/II",
            "normalized_value": "Phase II",
        }
    ]
    missing_values = {
        "bizint": {"mechanisms_of_action": 5, "target_names": 3},
        "globaldata": {"indications": 2},
    }
    merge_stats = {
        "duplicates_removed": 10,
        "records_merged": 90,
    }

    report = generate_standardization_report(
        validation_outputs=validation_outputs,
        mappings=mappings,
        dropped_fields=dropped_fields,
        unmapped_fields=unmapped_fields,
        normalization_actions=normalization_actions,
        missing_values=missing_values,
        merge_stats=merge_stats,
    )
    write_report(report, "standardization_report.json")

"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, Union

import pandas as pd

ReportDict = Dict[str, Union[int, str, Dict, List]]

def generate_standardization_report(
    *,
    validation_outputs: Mapping[str, Union[int, Dict[str, int], Dict[str, Dict[str, int]]]],
    mappings: Mapping[str, str],
    dropped_fields: Iterable[str],
    unmapped_fields: Iterable[str],
    normalization_actions: Iterable[Mapping[str, str]],
    missing_values: Mapping[str, Mapping[str, int]],
    merge_stats: Mapping[str, int],
) -> ReportDict:
    """Aggregate pipeline validation and transformation metadata into a report.

    Parameters
    ----------
    validation_outputs: mapping
        Dictionary containing high‑level validation metrics such as invalid
        row counts, failed columns and sheet statistics. The expected
        structure is flexible but should be serialisable to JSON.

    mappings: mapping
        Dictionary mapping original column names to their canonical names.
        For example, {"phase": "highest_phase"}.

    dropped_fields: iterable of str
        List of field names that were dropped during the cleaning phase.

    unmapped_fields: iterable of str
        List of field names that could not be mapped to a canonical field.

    normalization_actions: iterable of mapping
        Each entry describes a single transformation applied during
        normalization. A typical entry might include keys such as
        ``field``, ``original_value`` and ``normalized_value``.

    missing_values: mapping
        Nested dictionary summarising missing or flagged values per sheet
        and per column. For example:

        {
            "bizint": {"mechanisms_of_action": 5, ...},
            "globaldata": {"indications": 2, ...}
        }

    merge_stats: mapping
        Dictionary summarising merge process metrics such as the number
        of duplicates removed and the number of canonical records created.

    Returns
    -------
    dict
        Combined report structured for JSON serialisation.
    """
    report: ReportDict = {
        "validation_outputs": dict(validation_outputs),
        "field_mappings": dict(mappings),
        "dropped_fields": list(dropped_fields),
        "unmapped_fields": list(unmapped_fields),
        "normalization_actions": [dict(action) for action in normalization_actions],
        "missing_values": {sheet: dict(cols) for sheet, cols in missing_values.items()},
        "merge_stats": dict(merge_stats),
    }
    return report


def report_to_dataframe(report: ReportDict) -> pd.DataFrame:
    """Convert parts of the report into a tabular pandas DataFrame.

    The resulting DataFrame has one row per column with columns summarising
    missing values, mappings and whether the field was dropped or unmapped.
    This function is optional and provided for convenience when a tabular
    summary is easier to read than nested JSON.

    Parameters
    ----------
    report: dict
        The report generated by :func:`generate_standardization_report`.

    Returns
    -------
    pandas.DataFrame
        A DataFrame where each index corresponds to a canonical column name
        (or original name if unmapped) and columns include metrics like
        ``missing_count``, ``mapped_from``, ``dropped``, etc.
    """
    # Flatten missing values per sheet by summing counts across sheets
    missing_sum: Dict[str, int] = {}
    for sheet, cols in report.get("missing_values", {}).items():
        for col, count in cols.items():
            missing_sum[col] = missing_sum.get(col, 0) + count

    # Build rows keyed by canonical or original field
    rows: Dict[str, Dict[str, Union[str, int, bool]]] = {}

    # Add mappings (canonical names)
    for original, canonical in report.get("field_mappings", {}).items():
        rows.setdefault(canonical, {})
        rows[canonical]["mapped_from"] = original
        rows[canonical]["dropped"] = False
        rows[canonical]["unmapped"] = False

    # Mark dropped fields
    for field in report.get("dropped_fields", []):
        rows.setdefault(field, {})
        rows[field]["dropped"] = True

    # Mark unmapped fields
    for field in report.get("unmapped_fields", []):
        rows.setdefault(field, {})
        rows[field]["unmapped"] = True

    # Assign missing counts
    for field, count in missing_sum.items():
        rows.setdefault(field, {})
        rows[field]["missing_count"] = count

    # Default fill values for missing keys
    for field, metrics in rows.items():
        metrics.setdefault("mapped_from", None)
        metrics.setdefault("dropped", False)
        metrics.setdefault("unmapped", False)
        metrics.setdefault("missing_count", 0)

    df = pd.DataFrame.from_dict(rows, orient="index")
    df.index.name = "field"
    return df.reset_index()


def write_report(report: ReportDict, output_path: Union[str, Path]) -> None:
    """Write the report dictionary to a JSON file on disk.

    Parameters
    ----------
    report: dict
        The report generated by :func:`generate_standardization_report`.
    output_path: str or Path
        File path where the JSON report should be written.  Parent
        directories will be created automatically if they do not exist.
    """
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)


def write_report_csv(report: ReportDict, output_path: Union[str, Path]) -> None:
    """Write a CSV representation of the report to disk.

    The CSV contains one row per field with columns summarising key
    metrics.  It is derived from :func:`report_to_dataframe`.

    Parameters
    ----------
    report: dict
        The report generated by :func:`generate_standardization_report`.
    output_path: str or Path
        File path where the CSV report should be written.  Parent
        directories will be created automatically if they do not exist.
    """
    df = report_to_dataframe(report)
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)


def example_usage() -> None:
    """Run a simple example if this module is executed as a script.

    This function demonstrates how to build a mock report and save it to
    JSON and CSV.  It is only executed when you run this file directly.
    """
    # Example mock data
    validation_outputs = {
        "invalid_rows": 3,
        "failed_columns": {"date": 2, "drug_name": 1},
        "sheet_stats": {
            "bizint": {"rows": 100, "columns": 12},
            "globaldata": {"rows": 95, "columns": 15},
        },
    }
    mappings = {"phase": "highest_phase"}
    dropped_fields = ["unused_field"]
    unmapped_fields = ["unknown_field"]
    normalization_actions = [
        {
            "field": "highest_phase",
            "original_value": "Phase I/II",
            "normalized_value": "Phase II",
        }
    ]
    missing_values = {
        "bizint": {"mechanisms_of_action": 5, "target_names": 3},
        "globaldata": {"indications": 2},
    }
    merge_stats = {
        "duplicates_removed": 10,
        "records_merged": 90,
    }

    report = generate_standardization_report(
        validation_outputs=validation_outputs,
        mappings=mappings,
        dropped_fields=dropped_fields,
        unmapped_fields=unmapped_fields,
        normalization_actions=normalization_actions,
        missing_values=missing_values,
        merge_stats=merge_stats,
    )
    # Write to JSON and CSV
    write_report(report, "standardization_report.json")
    write_report_csv(report, "standardization_report.csv")
    print("Example report written to standardization_report.json and .csv")


if __name__ == "__main__":
    example_usage()
