from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd

from app.backend.app.schema_mapping import load_schema


@dataclass
class MatchCandidate:
    adis_index: int
    global_index: int
    rule_name: str
    confidence: float
    matched_conditions: int


def normalize_value(value: Any) -> str | None:
    if pd.isna(value):
        return None

    normalized = str(value).strip().lower()
    if not normalized:
        return None

    return normalized


def values_match(
    adis_value: Any,
    global_value: Any,
    comparison: str,
    schema: dict[str, Any] | None = None,
) -> bool:
    if comparison == "exact":
        return adis_value == global_value

    adis_norm = normalize_value(adis_value)
    global_norm = normalize_value(global_value)

    if adis_norm is None or global_norm is None:
        return False

    if comparison == "cross_source_id_lookup":
        if schema is None:
            return False

        raw_lookup = schema.get("cross_source_id_lookup", {})
        normalized_lookup = {
            normalize_value(k): {normalize_value(v) for v in values}
            for k, values in raw_lookup.items()
        }

        return global_norm in normalized_lookup.get(adis_norm, set())

    if comparison == "normalized_exact":
        return adis_norm == global_norm

    if comparison == "normalized_overlap":
        adis_parts = {part.strip() for part in adis_norm.split(";") if part.strip()}
        global_parts = {part.strip() for part in global_norm.split(";") if part.strip()}
        return len(adis_parts.intersection(global_parts)) > 0

    return False


def get_matching_rules(schema: dict[str, Any] | None = None) -> dict[str, Any]:
    schema = schema or load_schema()
    return schema.get("matching_rules", {})


def evaluate_rule(
    adis_row: pd.Series,
    global_row: pd.Series,
    rule: dict[str, Any],
    schema: dict[str, Any] | None = None,
) -> bool:
    matched_conditions = 0

    for condition in rule.get("conditions", []):
        adis_field = condition["adis_field"]
        global_field = condition["global_field"]
        comparison = condition["comparison"]

        adis_value = adis_row.get(adis_field)
        global_value = global_row.get(global_field)

        if not values_match(adis_value, global_value, comparison, schema):
            return False

        matched_conditions += 1

    return matched_conditions == len(rule.get("conditions", []))


def collect_match_candidates(
    adis_df: pd.DataFrame,
    global_df: pd.DataFrame,
    schema: dict[str, Any] | None = None,
) -> list[MatchCandidate]:
    schema = schema or load_schema()
    matching_rules = get_matching_rules(schema)

    candidates: list[MatchCandidate] = []

    all_rules = []
    all_rules.extend(matching_rules.get("primary_rules", []))
    all_rules.extend(matching_rules.get("fallback_rules", []))

    for adis_index, adis_row in adis_df.iterrows():
        for global_index, global_row in global_df.iterrows():
            for rule in all_rules:
                if not rule.get("enabled", True):
                    continue

                if evaluate_rule(adis_row, global_row, rule, schema):
                    candidates.append(
                        MatchCandidate(
                            adis_index=adis_index,
                            global_index=global_index,
                            rule_name=rule["name"],
                            confidence=rule.get("confidence", 0.0),
                            matched_conditions=len(rule.get("conditions", [])),
                        )
                    )

    return candidates


def rank_match_candidates(candidates: list[MatchCandidate]) -> list[MatchCandidate]:
    return sorted(
        candidates,
        key=lambda c: (
            -c.confidence,
            -c.matched_conditions,
            c.global_index,
        ),
    )


def resolve_matches(
    adis_df: pd.DataFrame,
    global_df: pd.DataFrame,
    schema: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    schema = schema or load_schema()
    matching_rules = get_matching_rules(schema)
    duplicate_rules = matching_rules.get("duplicate_handling", {})

    allow_one_to_many = duplicate_rules.get("allow_one_to_many", False)
    allow_many_to_one = duplicate_rules.get("allow_many_to_one", False)

    candidates = rank_match_candidates(
        collect_match_candidates(adis_df, global_df, schema)
    )

    matched_adis: set[int] = set()
    matched_global: set[int] = set()
    resolved_matches: list[dict[str, Any]] = []

    for candidate in candidates:
        if not allow_one_to_many and candidate.adis_index in matched_adis:
            continue

        if not allow_many_to_one and candidate.global_index in matched_global:
            continue

        resolved_matches.append(
            {
                "adis_index": candidate.adis_index,
                "global_index": candidate.global_index,
                "rule_name": candidate.rule_name,
                "confidence": candidate.confidence,
            }
        )

        matched_adis.add(candidate.adis_index)
        matched_global.add(candidate.global_index)

    return resolved_matches