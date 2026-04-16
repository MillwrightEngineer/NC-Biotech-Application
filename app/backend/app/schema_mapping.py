from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd
from dateutil import parser

SCHEMA_PATH = Path(__file__).resolve().parents[3] / "config" / "schema.json"


class UnsupportedSourceError(ValueError):
    """Raised when a source name does not exist in schema.json."""


class RequiredFieldValidationError(ValueError):
    """Raised when required canonical fields are missing or empty."""


class RequiredSourceFieldValidationError(ValueError):
    """Raised when required source fields are missing or empty after normalization."""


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


def get_source_schema(source_name: str, schema: dict[str, Any]) -> dict[str, dict[str, Any]]:
    normalized = source_name.strip().lower()
    sources = schema.get("sources", {})

    if normalized not in sources:
        supported = ", ".join(sorted(sources))
        raise UnsupportedSourceError(
            f"Unsupported source '{source_name}'. Supported sources: {supported}"
        )

    source_schema = sources[normalized].get("source_schema", {})
    return source_schema if isinstance(source_schema, dict) else {}


def get_required_source_fields(source_name: str, schema: dict[str, Any]) -> list[str]:
    source_schema = get_source_schema(source_name, schema)
    return [
        field_name
        for field_name, field_config in source_schema.items()
        if isinstance(field_config, dict) and field_config.get("required") is True
    ]


def get_canonical_columns(schema: dict[str, Any]) -> list[str]:
    return list(schema.get("canonical_schema", {}).keys())


def get_source_schema(source_name: str, schema: dict[str, Any]) -> dict[str, dict[str, Any]]:
    normalized = source_name.strip().lower()
    sources = schema.get("sources", {})

    if normalized not in sources:
        supported = ", ".join(sorted(sources))
        raise UnsupportedSourceError(
            f"Unsupported source '{source_name}'. Supported sources: {supported}"
        )

    source_schema = sources[normalized].get("source_schema", {})
    return source_schema if isinstance(source_schema, dict) else {}


def get_merge_rules(schema: dict[str, Any]) -> dict[str, dict[str, Any]]:
    merge_rules = schema.get("merge_rules", {})
    return merge_rules if isinstance(merge_rules, dict) else {}


def get_matching_rules(schema: dict[str, Any]) -> list[dict[str, Any]]:
    matching_rules = schema.get("matching_rules", [])
    return matching_rules if isinstance(matching_rules, list) else []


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
    normalized_source_name = source_name.strip().lower()
    mapping = get_source_mapping(source_name, schema)
    source_schema = get_source_schema(source_name, schema)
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
        field_config = source_schema.get(source_col, {})
        if isinstance(field_config, dict):
            source_series = source_series.map(
                lambda value: _normalize_source_field_value(value, field_config)
            )

        for canonical_col in canonical_targets:
            if canonical_col not in standardized.columns:
                continue

            canonical_config = schema.get("canonical_schema", {}).get(canonical_col, {})
            if (
                isinstance(field_config, dict)
                and field_config.get("type") == "list[string]"
                and isinstance(canonical_config, dict)
                and canonical_config.get("type") == "string"
            ):
                source_values = source_series.map(_extract_first_list_item)
            else:
                source_values = source_series

            existing = standardized[canonical_col]
            standardized[canonical_col] = existing.where(existing.notna(), source_values)

    standardized = normalize_standardized_dataframe(standardized, source_name, schema)
    unmapped_columns = find_unmapped_source_columns(df, source_name, schema)
    return standardized, unmapped_columns


def build_normalized_source_dataframe(
    df: pd.DataFrame,
    source_name: str,
    schema: dict[str, Any] | None = None,
) -> tuple[pd.DataFrame, list[str]]:
    schema = schema or load_schema()
    source_schema = get_source_schema(source_name, schema)
    normalized = pd.DataFrame(index=df.index)

    for source_field in source_schema.keys():
        if source_field in df.columns:
            normalized[source_field] = df[source_field]
        else:
            normalized[source_field] = pd.Series(
                [pd.NA] * len(df),
                index=df.index,
                dtype="object",
            )

    for source_field, field_config in source_schema.items():
        if source_field not in normalized.columns or not isinstance(field_config, dict):
            continue

        normalized[source_field] = normalized[source_field].map(
            lambda value: _normalize_source_field_value(value, field_config)
        )

    unmapped_columns = [col for col in df.columns if col not in source_schema]
    return normalized, unmapped_columns


def serialize_source_dataframe(
    normalized_df: pd.DataFrame,
    source_name: str,
    schema: dict[str, Any] | None = None,
) -> pd.DataFrame:
    schema = schema or load_schema()
    source_schema = get_source_schema(source_name, schema)
    serialized = normalized_df.copy()

    for source_field, field_config in source_schema.items():
        if source_field not in serialized.columns or not isinstance(field_config, dict):
            continue

        if field_config.get("type") == "list[string]":
            serialized[source_field] = serialized[source_field].map(_serialize_list_value)

    return serialized


def validate_required_source_fields(
    normalized_df: pd.DataFrame,
    source_name: str,
    schema: dict[str, Any] | None = None,
) -> list[str]:
    schema = schema or load_schema()
    required_fields = get_required_source_fields(source_name, schema)
    missing_or_empty: list[str] = []

    for field in required_fields:
        if field not in normalized_df.columns:
            missing_or_empty.append(field)
            continue

        series = normalized_df[field]
        non_empty = series.map(lambda value: not _is_effectively_empty(value))
        if not non_empty.any():
            missing_or_empty.append(field)

    return missing_or_empty


def enforce_required_source_fields(
    normalized_df: pd.DataFrame,
    source_name: str,
    schema: dict[str, Any] | None = None,
) -> None:
    missing_or_empty = validate_required_source_fields(normalized_df, source_name, schema)

    if missing_or_empty:
        raise RequiredSourceFieldValidationError(
            "Required source fields missing or empty: " + ", ".join(missing_or_empty)
        )


def normalize_standardized_dataframe(
    standardized_df: pd.DataFrame,
    source_name: str,
    schema: dict[str, Any] | None = None,
) -> pd.DataFrame:
    schema = schema or load_schema()
    canonical_schema = schema.get("canonical_schema", {})
    normalized = standardized_df.copy()

    for canonical_field, field_config in canonical_schema.items():
        if canonical_field not in normalized.columns or not isinstance(field_config, dict):
            continue

        field_type = field_config.get("type")
        series = normalized[canonical_field]

        if field_type == "string":
            normalized[canonical_field] = series.map(_normalize_string_value)
        elif field_type == "enum":
            normalized[canonical_field] = series.map(
                lambda value: _normalize_enum_value(
                    value=value,
                    source_name=source_name,
                    canonical_field=canonical_field,
                    field_config=field_config,
                )
            )
        elif field_type == "list[string]":
            normalized[canonical_field] = series.map(_normalize_list_value)

    return normalized


def serialize_standardized_dataframe(
    standardized_df: pd.DataFrame,
    schema: dict[str, Any] | None = None,
) -> pd.DataFrame:
    schema = schema or load_schema()
    canonical_schema = schema.get("canonical_schema", {})
    serialized = standardized_df.copy()

    for canonical_field, field_config in canonical_schema.items():
        if canonical_field not in serialized.columns or not isinstance(field_config, dict):
            continue

        if field_config.get("type") == "list[string]":
            serialized[canonical_field] = serialized[canonical_field].map(
                _serialize_list_value
            )

    return serialized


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

def _normalize_join_key(value: Any) -> str:
    normalized = _normalize_string_value(value)
    return "" if pd.isna(normalized) else str(normalized)


def _dedupe_preserve_order(values: list[str]) -> list[str]:
    seen: set[str] = set()
    deduped: list[str] = []

    for value in values:
        key = value.lower()
        if key in seen:
            continue
        seen.add(key)
        deduped.append(value)

    return deduped


def _aggregate_target_names(series: pd.Series) -> Any:
    items: list[str] = []

    for value in series.tolist():
        normalized_items = _coerce_item_to_normalized_strings(value)
        items.extend(normalized_items)

    deduped = _dedupe_preserve_order(items)
    return deduped if deduped else pd.NA


def validate_globaldata_multirow_alignment(
    basic_df: pd.DataFrame,
    description_df: pd.DataFrame,
) -> None:
    if len(basic_df) != len(description_df):
        raise ValueError(
            "GlobalData multirow alignment failed: "
            "Basic Drug Information and Detailed Drug Description "
            "must have the same number of rows."
        )

    if "Drug Id" not in basic_df.columns or "Drug Id" not in description_df.columns:
        raise ValueError(
            "GlobalData multirow alignment failed: "
            "'Drug Id' must exist in both Basic Drug Information "
            "and Detailed Drug Description."
        )

    basic_ids = basic_df["Drug Id"].map(_normalize_join_key).reset_index(drop=True)
    description_ids = description_df["Drug Id"].map(_normalize_join_key).reset_index(drop=True)

    if not basic_ids.equals(description_ids):
        raise ValueError(
            "GlobalData multirow alignment failed: "
            "Drug Id values in Basic Drug Information and "
            "Detailed Drug Description do not match row-by-row."
        )


def build_globaldata_multirow_dataframe(
    basic_df: pd.DataFrame,
    description_df: pd.DataFrame,
    targets_df: pd.DataFrame,
) -> pd.DataFrame:
    validate_globaldata_multirow_alignment(basic_df, description_df)

    merged = basic_df.copy().reset_index(drop=True)
    description_aligned = description_df.reset_index(drop=True)

    if "Drug Description" in description_aligned.columns:
        if "Drug Description" not in merged.columns:
            merged["Drug Description"] = description_aligned["Drug Description"]
        else:
            merged["Drug Description"] = merged["Drug Description"].where(
                merged["Drug Description"].notna(),
                description_aligned["Drug Description"],
            )

    if {"Drug Id", "Official Target Name"}.issubset(targets_df.columns):
        merged["_globaldata_join_drug_id"] = merged["Drug Id"].map(_normalize_join_key)

        targets_normalized = targets_df.copy()
        targets_normalized["_globaldata_join_drug_id"] = targets_normalized["Drug Id"].map(
            _normalize_join_key
        )

        targets_grouped = (
            targets_normalized.groupby("_globaldata_join_drug_id", dropna=False)[
                "Official Target Name"
            ]
            .apply(_aggregate_target_names)
            .reset_index(name="Target")
        )

        merged = merged.merge(
            targets_grouped,
            on="_globaldata_join_drug_id",
            how="left",
            suffixes=("", "_from_targets"),
        )

        if "Target_from_targets" in merged.columns:
            merged["Target"] = merged["Target_from_targets"]
            merged = merged.drop(columns=["Target_from_targets"])

        merged = merged.drop(columns=["_globaldata_join_drug_id"])

    return merged

def _normalize_whitespace(value: str) -> str:
    return " ".join(value.split())


def _value_is_na(value: Any) -> bool:
    if isinstance(value, list) or isinstance(value, tuple) or isinstance(value, set):
        return False
    return bool(pd.isna(value))


def _normalize_string_value(value: Any) -> Any:
    if isinstance(value, list):
        for item in value:
            normalized_item = _normalize_string_value(item)
            if not pd.isna(normalized_item):
                return normalized_item
        return pd.NA
    if isinstance(value, tuple) or isinstance(value, set):
        return _normalize_string_value(list(value))
    if _value_is_na(value):
        return pd.NA

    text = _normalize_whitespace(str(value).strip())
    return text if text else pd.NA


def _normalize_source_field_value(value: Any, field_config: dict[str, Any]) -> Any:
    field_type = field_config.get("type")

    if field_type == "string":
        normalized = _normalize_string_value(value)
        normalized_format = field_config.get("normalized_format")
        accepted_formats = field_config.get("accepted_formats")
        if normalized_format and accepted_formats:
            return _normalize_date_string_value(
                normalized,
                normalized_format=normalized_format,
            )
        return normalized

    if field_type == "enum":
        return _normalize_enum_to_allowed_values(value, field_config)

    if field_type == "list[string]":
        return _normalize_list_value(value)

    return _normalize_string_value(value)


def _normalize_enum_key(value: str) -> str:
    return _normalize_whitespace(value.strip().lower()).replace("-", " ")


def _normalize_enum_value(
    value: Any,
    source_name: str,
    canonical_field: str,
    field_config: dict[str, Any],
) -> Any:
    normalized_value = _normalize_string_value(value)
    if pd.isna(normalized_value):
        return pd.NA

    allowed_values = field_config.get("allowed_values", [])
    if normalized_value in allowed_values:
        return normalized_value

    for allowed in allowed_values:
        if _normalize_enum_key(str(allowed)) == _normalize_enum_key(str(normalized_value)):
            return allowed

    return pd.NA


def _normalize_enum_to_allowed_values(value: Any, field_config: dict[str, Any]) -> Any:
    normalized_value = _normalize_string_value(value)
    if pd.isna(normalized_value):
        return pd.NA

    allowed_values = field_config.get("allowed_values", [])
    if not allowed_values:
        return normalized_value

    for allowed in allowed_values:
        if _normalize_enum_key(str(allowed)) == _normalize_enum_key(str(normalized_value)):
            return allowed

    return pd.NA


def _normalize_date_string_value(value: Any, normalized_format: str) -> Any:
    normalized_value = _normalize_string_value(value)
    if pd.isna(normalized_value):
        return pd.NA

    try:
        parsed = parser.parse(str(normalized_value), dayfirst=False, yearfirst=False)
    except (ValueError, TypeError, OverflowError):
        try:
            parsed = parser.parse(str(normalized_value), dayfirst=True, yearfirst=False)
        except (ValueError, TypeError, OverflowError):
            return pd.NA

    date_format_map = {
        "YYYY-MM-DD": "%Y-%m-%d",
        "YYYY/MM/DD": "%Y/%m/%d",
    }
    strftime_format = date_format_map.get(normalized_format, "%Y-%m-%d")
    return parsed.strftime(strftime_format)


def _split_list_string(value: str) -> list[str]:
    separators = [";", "|", ","]
    for separator in separators:
        if separator in value:
            return [part.strip() for part in value.split(separator)]
    return [value.strip()]


def _normalize_list_value(value: Any) -> Any:
    raw_items: list[Any]
    if isinstance(value, list):
        raw_items = value
    elif isinstance(value, tuple) or isinstance(value, set):
        raw_items = list(value)
    elif _value_is_na(value):
        return pd.NA
    else:
        text = _normalize_string_value(value)
        if pd.isna(text):
            return pd.NA
        raw_items = _split_list_string(str(text))

    normalized_items: list[str] = []
    seen: set[str] = set()

    for item in raw_items:
        candidate_items = _coerce_item_to_normalized_strings(item)
        for candidate in candidate_items:
            dedupe_key = candidate.lower()
            if dedupe_key in seen:
                continue

            seen.add(dedupe_key)
            normalized_items.append(candidate)

    return normalized_items if normalized_items else pd.NA


def _serialize_list_value(value: Any) -> Any:
    if isinstance(value, list):
        return "; ".join(value)
    if _value_is_na(value):
        return pd.NA
    return value


def _merge_series_as_lists(existing_series: pd.Series, source_series: pd.Series) -> pd.Series:
    return pd.Series(
        [
            _merge_list_like_values(existing, source)
            for existing, source in zip(existing_series.tolist(), source_series.tolist())
        ],
        index=existing_series.index,
        dtype="object",
    )


def _merge_list_like_values(existing: Any, incoming: Any) -> Any:
    existing_items = _coerce_to_list(existing)
    incoming_items = _coerce_to_list(incoming)
    merged_items = existing_items + incoming_items
    return merged_items if merged_items else pd.NA


def _coerce_to_list(value: Any) -> list[Any]:
    if isinstance(value, list):
        return value
    if isinstance(value, tuple) or isinstance(value, set):
        return list(value)
    if _value_is_na(value):
        return []
    return [value]


def _extract_first_list_item(value: Any) -> Any:
    normalized_items = _normalize_list_value(value)
    if _value_is_na(normalized_items):
        return pd.NA
    return normalized_items[0]


def _coerce_item_to_normalized_strings(item: Any) -> list[str]:
    if isinstance(item, list) or isinstance(item, tuple) or isinstance(item, set):
        flattened: list[str] = []
        for nested_item in item:
            flattened.extend(_coerce_item_to_normalized_strings(nested_item))
        return flattened

    normalized_item = _normalize_string_value(item)
    if pd.isna(normalized_item):
        return []

    split_items = _split_list_string(str(normalized_item))
    normalized_split_items: list[str] = []

    for split_item in split_items:
        normalized_split_item = _normalize_string_value(split_item)
        if pd.isna(normalized_split_item):
            continue
        normalized_split_items.append(str(normalized_split_item))

    return normalized_split_items


def _is_effectively_empty(value: Any) -> bool:
    if _value_is_na(value):
        return True
    if isinstance(value, list):
        return len(value) == 0
    if isinstance(value, str):
        return value.strip() == ""
    return False


def merge_standardized_dataframes(
    standardized_by_source: dict[str, pd.DataFrame],
    schema: dict[str, Any] | None = None,
) -> pd.DataFrame:
    schema = schema or load_schema()
    canonical_columns = get_canonical_columns(schema)
    merge_rules = get_merge_rules(schema)
    matching_rules = get_matching_rules(schema)

    frames: list[pd.DataFrame] = []
    source_order = list(standardized_by_source.keys())

    for source_name, df in standardized_by_source.items():
        prepared = df.copy()

        for canonical_col in canonical_columns:
            if canonical_col not in prepared.columns:
                prepared[canonical_col] = pd.Series(
                    [pd.NA] * len(prepared),
                    index=prepared.index,
                    dtype="object",
                )

        prepared["__source_name"] = source_name
        prepared["__source_row_index"] = range(len(prepared))
        prepared["__match_key"] = prepared.apply(
            lambda row: _build_match_key(row, source_name, matching_rules),
            axis=1,
        )
        frames.append(prepared[canonical_columns + ["__source_name", "__source_row_index", "__match_key"]])

    if not frames:
        return pd.DataFrame(columns=canonical_columns)

    combined = pd.concat(frames, ignore_index=True)

    unmatched_mask = combined["__match_key"].isna()
    if unmatched_mask.any():
        combined.loc[unmatched_mask, "__match_key"] = combined.loc[unmatched_mask].apply(
            lambda row: f"unmatched::{row['__source_name']}::{row['__source_row_index']}",
            axis=1,
        )

    merged_rows = []
    for _, group in combined.groupby("__match_key", sort=False, dropna=False):
        merged_row = _merge_group(group, canonical_columns, merge_rules, source_order)
        merged_rows.append(merged_row)

    merged_df = pd.DataFrame(merged_rows, columns=canonical_columns)

    if "canonical_record_id" in merged_df.columns:
        merged_df["canonical_record_id"] = [
            f"canonical-{index + 1}" for index in range(len(merged_df))
        ]

    return merged_df


def _build_match_key(
    row: pd.Series,
    source_name: str,
    matching_rules: list[dict[str, Any]],
) -> Any:
    for rule in matching_rules:
        if not isinstance(rule, dict):
            continue

        rule_sources = rule.get("sources")
        if isinstance(rule_sources, list) and source_name not in rule_sources:
            continue

        fields = rule.get("fields", [])
        values = []
        for field in fields:
            normalized = _normalize_match_value(row.get(field, pd.NA))
            if normalized is None:
                values = []
                break
            values.append(normalized)

        if values:
            return "|".join(values)

    return pd.NA


def _merge_group(
    group: pd.DataFrame,
    canonical_columns: list[str],
    merge_rules: dict[str, dict[str, Any]],
    source_order: list[str],
) -> dict[str, Any]:
    merged: dict[str, Any] = {}

    for canonical_col in canonical_columns:
        if canonical_col == "canonical_record_id":
            merged[canonical_col] = pd.NA
            continue

        field_rule = merge_rules.get(canonical_col, {})
        precedence = field_rule.get("source_precedence", source_order)
        merge_lists = bool(field_rule.get("merge_lists"))

        ordered_group = _order_group_by_precedence(group, precedence)
        sample_value = _first_non_empty_series_value(ordered_group[canonical_col])

        if _is_list_like_value(sample_value) or merge_lists:
            merged[canonical_col] = _merge_list_field(ordered_group[canonical_col], precedence)
        else:
            merged[canonical_col] = _pick_first_scalar_value(ordered_group[canonical_col], precedence)

    return merged


def _order_group_by_precedence(group: pd.DataFrame, precedence: list[str]) -> pd.DataFrame:
    precedence_map = {source: index for index, source in enumerate(precedence)}
    ordered = group.copy()
    ordered["__precedence_rank"] = ordered["__source_name"].map(
        lambda source: precedence_map.get(source, len(precedence_map))
    )
    ordered = ordered.sort_values(["__precedence_rank", "__source_row_index"], kind="stable")
    return ordered.drop(columns="__precedence_rank")


def _pick_first_scalar_value(series: pd.Series, precedence: list[str]) -> Any:
    for value in series.tolist():
        if not _is_effectively_empty(value):
            return value
    return pd.NA


def _merge_list_field(series: pd.Series, precedence: list[str]) -> Any:
    items: list[str] = []
    seen: set[str] = set()

    for value in series.tolist():
        for normalized_item in _coerce_list_items(value):
            key = normalized_item.lower()
            if key in seen:
                continue
            seen.add(key)
            items.append(normalized_item)

    return items if items else pd.NA


def _coerce_list_items(value: Any) -> list[str]:
    if _is_effectively_empty(value):
        return []
    if isinstance(value, list):
        return [str(item) for item in value if not _is_effectively_empty(item)]
    return [str(value)]


def _first_non_empty_series_value(series: pd.Series) -> Any:
    for value in series.tolist():
        if not _is_effectively_empty(value):
            return value
    return pd.NA


def _normalize_match_value(value: Any) -> str | None:
    if _is_effectively_empty(value):
        return None

    if isinstance(value, list):
        parts = [str(item).strip().lower() for item in value if not _is_effectively_empty(item)]
        return "|".join(parts) if parts else None

    return " ".join(str(value).strip().lower().split())


def _is_effectively_empty(value: Any) -> bool:
    if isinstance(value, list):
        return len(value) == 0
    return bool(pd.isna(value)) or (isinstance(value, str) and value.strip() == "")


def _is_list_like_value(value: Any) -> bool:
    return isinstance(value, list)


def _extract_first_list_item(value: Any) -> Any:
    if _is_effectively_empty(value):
        return pd.NA
    if isinstance(value, list):
        return value[0] if value else pd.NA
    return value


def _normalize_source_field_value(value: Any, field_config: dict[str, Any]) -> Any:
    field_type = field_config.get("type")

    if field_type == "string":
        normalized = _normalize_string_value(value)
        accepted_formats = field_config.get("accepted_formats")
        normalized_format = field_config.get("normalized_format")

        if accepted_formats and normalized_format:
            return _normalize_date_string_value(normalized, normalized_format)

        return normalized

    if field_type == "enum":
        return _normalize_enum_to_allowed_values(value, field_config)

    if field_type == "list[string]":
        return _normalize_list_value(value)

    return _normalize_string_value(value)


def _normalize_string_value(value: Any) -> Any:
    if _is_effectively_empty(value):
        return pd.NA

    text = " ".join(str(value).strip().split())
    return text if text else pd.NA


def _normalize_enum_to_allowed_values(value: Any, field_config: dict[str, Any]) -> Any:
    normalized_value = _normalize_string_value(value)
    if pd.isna(normalized_value):
        return pd.NA

    allowed_values = field_config.get("allowed_values", [])
    if not allowed_values:
        return normalized_value

    for allowed in allowed_values:
        if _normalize_enum_key(str(allowed)) == _normalize_enum_key(str(normalized_value)):
            return allowed

    return pd.NA


def _normalize_enum_key(value: str) -> str:
    return " ".join(value.strip().lower().replace("-", " ").split())


def _normalize_date_string_value(value: Any, normalized_format: str) -> Any:
    normalized_value = _normalize_string_value(value)
    if pd.isna(normalized_value):
        return pd.NA

    try:
        parsed = pd.to_datetime(normalized_value, errors="raise", dayfirst=False)
    except Exception:
        try:
            parsed = pd.to_datetime(normalized_value, errors="raise", dayfirst=True)
        except Exception:
            return pd.NA

    date_format_map = {
        "YYYY-MM-DD": "%Y-%m-%d",
        "YYYY/MM/DD": "%Y/%m/%d",
    }
    strftime_format = date_format_map.get(normalized_format, "%Y-%m-%d")
    return parsed.strftime(strftime_format)


def _split_list_string(value: str) -> list[str]:
    separators = [";", "|", ","]
    for separator in separators:
        if separator in value:
            return [part.strip() for part in value.split(separator)]
    return [value.strip()]


def _normalize_list_value(value: Any) -> Any:
    if isinstance(value, list):
        raw_items = value
    elif isinstance(value, tuple) or isinstance(value, set):
        raw_items = list(value)
    elif _is_effectively_empty(value):
        return pd.NA
    else:
        text = _normalize_string_value(value)
        if pd.isna(text):
            return pd.NA
        raw_items = _split_list_string(str(text))

    normalized_items: list[str] = []
    seen: set[str] = set()

    for item in raw_items:
        candidate = _normalize_string_value(item)
        if pd.isna(candidate):
            continue

        candidate_str = str(candidate)
        dedupe_key = candidate_str.lower()
        if dedupe_key in seen:
            continue

        seen.add(dedupe_key)
        normalized_items.append(candidate_str)

    return normalized_items if normalized_items else pd.NA


if __name__ == "__main__":
    schema = load_schema()
    print("Loaded schema successfully.")
    print("Supported sources:", ", ".join(schema.get("sources", {}).keys()))
    print("Required canonical fields:", get_required_canonical_fields(schema))
