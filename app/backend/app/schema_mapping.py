from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

SCHEMA_PATH = Path(__file__).resolve().parents[3] / "config" / "schema.json"


class UnsupportedSourceError(ValueError):
    """Raised when a source name does not exist in schema.json."""


class RequiredFieldValidationError(ValueError):
    """Raised when required canonical fields are missing or empty."""


def load_schema(schema_path: Path | None = None) -> dict[str, Any]:
    path = schema_path or SCHEMA_PATH
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def get_source_mapping(source_name: str, schema: dict[str, Any]) -> dict[str, list[str]]:
    normalized = source_name.strip().lower()
    sources = schema.get("sources", {})

    if normalized not in sources:
        supported = ", ".join(sorted(sources))
        raise UnsupportedSourceError(
            f"Unsupported source '{source_name}'. Supported sources: {supported}"
        )

    return sources[normalized].get("mapping_to_canonical", {})


def get_canonical_columns(schema: dict[str, Any]) -> list[str]:
    return list(schema.get("canonical_schema", {}).keys())


def get_required_canonical_fields(schema: dict[str, Any]) -> list[str]:
    canonical_schema = schema.get("canonical_schema", {})
    required_fields: list[str] = []

    for field_name, field_config in canonical_schema.items():
        if isinstance(field_config, dict) and field_config.get("required") is True:
            required_fields.append(field_name)

    return required_fields


def find_unmapped_source_columns(
    df: pd.DataFrame,
    source_name: str,
    schema: dict[str, Any] | None = None,
) -> list[str]:
    schema = schema or load_schema()
    mapping = get_source_mapping(source_name, schema)
    mapped_source_columns = set(mapping.keys())

    return [col for col in df.columns if col not in mapped_source_columns]


def build_standardized_dataframe(
    df: pd.DataFrame,
    source_name: str,
    schema: dict[str, Any] | None = None,
) -> tuple[pd.DataFrame, list[str]]:
    schema = schema or load_schema()
    mapping = get_source_mapping(source_name, schema)
    canonical_columns = get_canonical_columns(schema)

    standardized = pd.DataFrame(index=df.index)

    for canonical_col in canonical_columns:
        standardized[canonical_col] = pd.Series(
            [pd.NA] * len(df),
            index=df.index,
            dtype="object",
        )

    for source_col, canonical_targets in mapping.items():
        if source_col not in df.columns:
            continue

        source_series = df[source_col]

        for canonical_col in canonical_targets:
            if canonical_col not in standardized.columns:
                continue

            existing = standardized[canonical_col]
            standardized[canonical_col] = existing.where(existing.notna(), source_series)

    unmapped_columns = find_unmapped_source_columns(df, source_name, schema)
    return standardized, unmapped_columns


def validate_required_canonical_fields(
    standardized_df: pd.DataFrame,
    schema: dict[str, Any] | None = None,
) -> list[str]:
    schema = schema or load_schema()
    required_fields = get_required_canonical_fields(schema)

    missing_or_empty: list[str] = []

    for field in required_fields:
        if field not in standardized_df.columns:
            missing_or_empty.append(field)
            continue

        series = standardized_df[field]

        non_empty = series.notna() & (series.astype(str).str.strip() != "")
        if not non_empty.any():
            missing_or_empty.append(field)

    return missing_or_empty


def enforce_required_canonical_fields(
    standardized_df: pd.DataFrame,
    schema: dict[str, Any] | None = None,
) -> None:
    missing_or_empty = validate_required_canonical_fields(standardized_df, schema)

    if missing_or_empty:
        raise RequiredFieldValidationError(
            "Required canonical fields missing or empty: "
            + ", ".join(missing_or_empty)
        )


if __name__ == "__main__":
    schema = load_schema()
    print("Loaded schema successfully.")
    print("Supported sources:", ", ".join(schema.get("sources", {}).keys()))
    print("Required canonical fields:", get_required_canonical_fields(schema))