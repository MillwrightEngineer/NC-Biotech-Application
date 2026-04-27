"""
Experimental biotech data standardisation pipeline.

This module is a prototype utility, not the production NC Biotech
backend pipeline. It implements a simple end-to-end flow for loading
small datasets, validating required columns, normalising column names
and values, handling missing values, merging data frames and generating
an experimental standardisation report. It relies on pandas for data
manipulation and uses the report generation logic implemented in
``reports.generate_standardization_report``.

The code is written generically so that it can be adapted to the
specific NC Biotech project.  To use it with your actual data,
define appropriate ``column_mapping`` and ``enum_mappings`` for your
source fields and pass them into the pipeline.

Example usage:

    from src.experimental.biotech_pipeline import run_pipeline

    column_mapping = {
        "Phase": "highest_phase",
        "Mechanism of Action": "mechanisms_of_action",
        # ...
    }
    enum_mappings = {
        "highest_phase": {
            "Phase 0": "Phase 0",
            "Phase I": "Phase I",
            "Phase I/II": "Phase II",
            "Phase II": "Phase II",
            "Phase II/III": "Phase III",
            "Phase III": "Phase III",
            "Clinical Phase Unknown": "Unknown",
            "Marketed": "Marketed",
            "Preclinical": "Preclinical",
            "Preregistration": "Preregistration",
            "Registered": "Registered",
        },
    }
    required_columns = ["highest_phase", "drug_name", "indication"]
    key_columns = ["drug_name"]
    report, merged_df = run_pipeline(
        file_paths={"bizint": "data/bizint.csv", "globaldata": "data/globaldata.csv"},
        column_mapping=column_mapping,
        enum_mappings=enum_mappings,
        required_columns=required_columns,
        key_columns=key_columns,
        report_json_path="outputs/standardization_report.json",
        report_csv_path="outputs/standardization_report.csv",
    )
    print("Pipeline completed.  Merged data has", len(merged_df), "rows")

"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Iterable, List, Mapping, Tuple

import pandas as pd

try:
    from reports.generate_standardization_report import (
        generate_standardization_report,
        write_report,
        write_report_csv,
    )
except ModuleNotFoundError:
    import sys

    package_root = Path(__file__).resolve().parents[2]
    if str(package_root) not in sys.path:
        sys.path.insert(0, str(package_root))
    from reports.generate_standardization_report import (
        generate_standardization_report,
        write_report,
        write_report_csv,
    )


def load_dataset(path: str) -> pd.DataFrame:
    """Load a CSV or Excel file into a DataFrame.

    Parameters
    ----------
    path: str
        The path to the file.  Supports `.csv`, `.xls` and `.xlsx`.

    Returns
    -------
    DataFrame
        The loaded dataset.
    """
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"File not found: {path}")
    if p.suffix.lower() == ".csv":
        return pd.read_csv(p)
    elif p.suffix.lower() in {".xls", ".xlsx"}:
        return pd.read_excel(p)
    else:
        raise ValueError(f"Unsupported file type: {p.suffix}")


def validate_dataframe(
    df: pd.DataFrame, required_columns: Iterable[str]
) -> Tuple[pd.DataFrame, Dict[str, Mapping[str, int]]]:
    """Validate required columns and remove invalid rows.

    Parameters
    ----------
    df: DataFrame
        The input DataFrame.
    required_columns: iterable of str
        List of columns that must be present and non‑missing in every row.

    Returns
    -------
    tuple
        A tuple of (cleaned_df, metrics).  The cleaned DataFrame has
        rows with missing required columns removed.  The metrics
        dictionary contains counts of invalid rows and failed columns.
    """
    metrics: Dict[str, Mapping[str, int]] = {
        "invalid_rows": 0,
        "failed_columns": {},
    }
    required_columns = list(required_columns)
    missing_cols = [col for col in required_columns if col not in df.columns]
    for col in missing_cols:
        metrics["failed_columns"][col] = len(df)

    existing_required = [col for col in required_columns if col in df.columns]
    for col in existing_required:
        null_rows = int(df[col].isna().sum())
        if null_rows > 0:
            metrics["failed_columns"][col] = null_rows

    if missing_cols:
        metrics["invalid_rows"] = len(df)
        return df.iloc[0:0].copy(), metrics

    if existing_required:
        mask = df[existing_required].notna().all(axis=1)
        invalid_rows = len(df) - int(mask.sum())
        metrics["invalid_rows"] = invalid_rows
        df = df[mask].reset_index(drop=True)
    return df, metrics


def normalize_columns(
    df: pd.DataFrame, column_mapping: Mapping[str, str]
) -> Tuple[pd.DataFrame, Dict[str, str], List[str]]:
    """Rename columns and collect dropped/unmapped fields.

    Parameters
    ----------
    df: DataFrame
        The input DataFrame.
    column_mapping: mapping
        Dictionary mapping original column names to canonical names.  Any
        column not present in this mapping will be considered unmapped
        and will be dropped from the DataFrame.

    Returns
    -------
    tuple
        (renamed_df, applied_mappings, unmapped_fields)

        ``applied_mappings`` is a dict of original_name → canonical_name
        for all columns that were renamed.  ``unmapped_fields`` lists
        original names that were not present in the mapping.
    """
    applied_mappings: Dict[str, str] = {}
    unmapped_fields: List[str] = []
    # Determine which columns are to be kept
    keep_cols: Dict[str, str] = {}
    for col in df.columns:
        if col in column_mapping:
            keep_cols[col] = column_mapping[col]
            applied_mappings[col] = column_mapping[col]
        else:
            unmapped_fields.append(col)
    # Rename columns and drop others
    renamed_df = df[list(keep_cols.keys())].rename(columns=keep_cols)
    return renamed_df, applied_mappings, unmapped_fields


def normalize_values_enum(
    df: pd.DataFrame, enum_mappings: Mapping[str, Mapping[str, str]]
) -> Tuple[pd.DataFrame, List[Dict[str, str]]]:
    """Apply enumeration mappings to discrete value columns.

    Parameters
    ----------
    df: DataFrame
        The DataFrame to normalise.
    enum_mappings: mapping
        A nested dictionary where the key is the canonical column name
        and the value is a dictionary mapping original values to
        canonical values.

    Returns
    -------
    tuple
        (normalised_df, actions) where ``actions`` is a list of
        dictionaries describing each individual value transformation.
    """
    actions: List[Dict[str, str]] = []
    normalised_df = df.copy()
    for field, mapping in enum_mappings.items():
        if field not in normalised_df.columns:
            continue
        # Create mapping to canonical values; unknown values remain unchanged
        def _map_value(val):
            if pd.isna(val):
                return val
            original = str(val)
            canonical = mapping.get(original, original)
            if canonical != original:
                actions.append(
                    {
                        "field": field,
                        "original_value": original,
                        "normalized_value": canonical,
                    }
                )
            return canonical

        normalised_df[field] = normalised_df[field].map(_map_value)
    return normalised_df, actions


def handle_missing_values(df: pd.DataFrame) -> Dict[str, int]:
    """Compute counts of missing values per column.

    Parameters
    ----------
    df: DataFrame
        The DataFrame to analyse.

    Returns
    -------
    dict
        Mapping of column name to count of missing (NA) values.
    """
    return df.isna().sum().to_dict()


def merge_dataframes(
    dfs: Iterable[pd.DataFrame], key_columns: Iterable[str]
) -> Tuple[pd.DataFrame, Dict[str, int]]:
    """Merge multiple DataFrames on key columns and deduplicate.

    Parameters
    ----------
    dfs: iterable of DataFrame
        The DataFrames to merge.
    key_columns: iterable of str
        Columns to use as keys for merging and deduplication.

    Returns
    -------
    tuple
        (merged_df, stats) where ``stats`` contains counts for
        duplicates removed and number of records merged.
    """
    stats: Dict[str, int] = {
        "duplicates_removed": 0,
        "records_merged": 0,
    }
    # Start by concatenating all DataFrames
    merged_df = pd.concat(dfs, ignore_index=True)
    stats["records_merged"] = len(merged_df)
    # Deduplicate: keep the first occurrence of each key combination
    before = len(merged_df)
    merged_df = merged_df.drop_duplicates(subset=list(key_columns), keep="first")
    stats["duplicates_removed"] = before - len(merged_df)
    merged_df = merged_df.reset_index(drop=True)
    return merged_df, stats


def run_pipeline(
    *,
    file_paths: Mapping[str, str],
    column_mapping: Mapping[str, str],
    enum_mappings: Mapping[str, Mapping[str, str]],
    required_columns: Iterable[str],
    key_columns: Iterable[str],
    report_json_path: str,
    report_csv_path: str,
) -> Tuple[Dict[str, Mapping], pd.DataFrame]:
    """Run the full standardisation and merge pipeline.

    Parameters
    ----------
    file_paths: mapping
        Dictionary mapping sheet/dataset names to file paths.
    column_mapping: mapping
        Dictionary mapping original column names to canonical names.
    enum_mappings: mapping
        Dictionary mapping canonical column names to enumeration mappings.
    required_columns: iterable of str
        Columns that must be present and non‑missing in every row.
    key_columns: iterable of str
        Columns used to merge datasets and deduplicate rows.
    report_json_path: str
        Path to write the JSON report to.
    report_csv_path: str
        Path to write the CSV report to.

    Returns
    -------
    tuple
        (report, merged_df)
    """
    validation_outputs: Dict[str, Mapping] = {}
    field_mappings: Dict[str, str] = {}
    dropped_fields_total: List[str] = []
    unmapped_fields_total: List[str] = []
    normalization_actions_total: List[Dict[str, str]] = []
    missing_values_total: Dict[str, Dict[str, int]] = {}
    dfs: List[pd.DataFrame] = []

    source_required_columns = list(column_mapping.keys())

    for sheet_name, path in file_paths.items():
        df = load_dataset(path)
        # Validate source columns and remove invalid rows before renaming
        df, metrics = validate_dataframe(df, source_required_columns)
        validation_outputs[sheet_name] = metrics
        # Rename columns and record unmapped
        df, applied_mappings, unmapped_fields = normalize_columns(df, column_mapping)
        field_mappings.update(applied_mappings)
        if unmapped_fields:
            unmapped_fields_total.extend(unmapped_fields)
        # Apply enumeration mappings
        df, actions = normalize_values_enum(df, enum_mappings)
        normalization_actions_total.extend(actions)
        # Record missing values
        missing_values_total[sheet_name] = handle_missing_values(df)
        # Accumulate DataFrame for merging
        dfs.append(df)

    # Determine dropped fields: columns present in original mapping but not produced
    dropped_fields_total = [col for col in column_mapping.values() if col not in field_mappings.values()]

    # Merge DataFrames on key columns
    merged_df, merge_stats = merge_dataframes(dfs, key_columns)

    # Generate report
    report = generate_standardization_report(
        validation_outputs=validation_outputs,
        mappings=field_mappings,
        dropped_fields=dropped_fields_total,
        unmapped_fields=unmapped_fields_total,
        normalization_actions=normalization_actions_total,
        missing_values=missing_values_total,
        merge_stats=merge_stats,
    )
    # Write report to files
    write_report(report, report_json_path)
    write_report_csv(report, report_csv_path)
    return report, merged_df


if __name__ == "__main__":
    # Basic example for manual testing
    import argparse

    parser = argparse.ArgumentParser(description="Run the NC Biotech standardisation pipeline on sample data.")
    parser.add_argument(
        "--bizint", type=str, required=False, help="Path to the BizInt CSV or Excel file"
    )
    parser.add_argument(
        "--globaldata", type=str, required=False, help="Path to the GlobalData CSV or Excel file"
    )
    parser.add_argument(
        "--output_dir", type=str, default="outputs", help="Directory to write report files to"
    )
    args = parser.parse_args()

    # Example mapping and settings; adjust as needed for your data
    column_mapping_example = {
        "Highest Development Phase": "highest_phase",
        "Drug Name": "drug_name",
        "Indication": "indication",
    }
    enum_mappings_example = {
        "highest_phase": {
            "Phase 0": "Phase 0",
            "Phase I": "Phase I",
            "Phase I/II": "Phase II",
            "Phase II": "Phase II",
            "Phase II/III": "Phase III",
            "Phase III": "Phase III",
            "Clinical Phase Unknown": "Unknown",
            "Marketed": "Marketed",
            "Preclinical": "Preclinical",
            "Preregistration": "Preregistration",
            "Registered": "Registered",
        },
    }
    required_cols_example = ["Highest Development Phase", "Drug Name", "Indication"]
    key_columns_example = ["drug_name"]

    file_paths = {}
    if args.bizint:
        file_paths["bizint"] = args.bizint
    if args.globaldata:
        file_paths["globaldata"] = args.globaldata
    if not file_paths:
        raise SystemExit("Please provide at least one input file using --bizint or --globaldata")

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    report_json_path = output_dir / "standardization_report.json"
    report_csv_path = output_dir / "standardization_report.csv"

    report, merged_df = run_pipeline(
        file_paths=file_paths,
        column_mapping=column_mapping_example,
        enum_mappings=enum_mappings_example,
        required_columns=required_cols_example,
        key_columns=key_columns_example,
        report_json_path=str(report_json_path),
        report_csv_path=str(report_csv_path),
    )
    print("Report generated at", report_json_path)
    print("Merged dataset has", len(merged_df), "rows")
