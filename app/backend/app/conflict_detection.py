from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from app.schema_mapping import load_schema, _is_effectively_empty


SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}


@dataclass
class ConflictRecord:
    batch_id: str
    canonical_field: str
    adis_source_id: str | None
    global_source_id: str | None
    adis_value: Any
    global_value: Any
    conflict_type: str
    severity: str
    rule_name: str
    match_rule: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "batch_id": self.batch_id,
            "canonical_field": self.canonical_field,
            "adis_source_id": self.adis_source_id,
            "global_source_id": self.global_source_id,
            "adis_value": _serialize(self.adis_value),
            "global_value": _serialize(self.global_value),
            "conflict_type": self.conflict_type,
            "severity": self.severity,
            "rule_name": self.rule_name,
            "match_rule": self.match_rule,
            **self.extra,
        }


def _serialize(value: Any) -> Any:
    if isinstance(value, list):
        return "; ".join(str(v) for v in value)
    if pd.isna(value) if not isinstance(value, (list, dict)) else False:
        return None
    return value


def _normalize_for_compare(value: Any) -> str | None:
    if _is_effectively_empty(value):
        return None
    if isinstance(value, list):
        return "; ".join(sorted(str(v).strip().lower() for v in value if v))
    return str(value).strip().lower()


def get_conflict_rules(schema: dict[str, Any]) -> list[dict[str, Any]]:
    return schema.get("conflict_rules", [])


def _check_value_mismatch(
    adis_val: Any,
    global_val: Any,
    rule: dict[str, Any],
    adis_id: str | None,
    global_id: str | None,
    batch_id: str,
    match_rule: str,
) -> ConflictRecord | None:
    adis_norm = _normalize_for_compare(adis_val)
    global_norm = _normalize_for_compare(global_val)

    adis_missing = adis_norm is None
    global_missing = global_norm is None

    conflict_type: str | None = None

    if adis_missing and not global_missing:
        conflict_type = "null_vs_populated"
    elif not adis_missing and global_missing:
        conflict_type = "populated_vs_null"
    elif not adis_missing and not global_missing and adis_norm != global_norm:
        conflict_type = "value_mismatch"

    if conflict_type is None:
        return None

    # Only flag null mismatches if rule opts in
    if conflict_type in ("null_vs_populated", "populated_vs_null"):
        if not rule.get("flag_null_mismatch", False):
            return None

    return ConflictRecord(
        batch_id=batch_id,
        canonical_field=rule["field"],
        adis_source_id=adis_id,
        global_source_id=global_id,
        adis_value=adis_val,
        global_value=global_val,
        conflict_type=conflict_type,
        severity=rule.get("severity", "medium"),
        rule_name=rule["name"],
        match_rule=match_rule,
    )


def detect_merge_conflicts(
    adis_df: pd.DataFrame,
    global_df: pd.DataFrame,
    resolved_matches: list[dict[str, Any]],
    batch_id: str,
    schema: dict[str, Any] | None = None,
) -> list[ConflictRecord]:
    schema = schema or load_schema()
    conflict_rules = get_conflict_rules(schema)

    if not conflict_rules or not resolved_matches:
        return []

    conflicts: list[ConflictRecord] = []

    # Detect one-to-many / many-to-one structural conflicts
    adis_match_counts: dict[int, int] = {}
    global_match_counts: dict[int, int] = {}
    for m in resolved_matches:
        adis_match_counts[m["adis_index"]] = adis_match_counts.get(m["adis_index"], 0) + 1
        global_match_counts[m["global_index"]] = global_match_counts.get(m["global_index"], 0) + 1

    for match in resolved_matches:
        adis_idx = match["adis_index"]
        global_idx = match["global_index"]
        match_rule = match.get("rule_name", "")

        adis_row = adis_df.loc[adis_idx] if adis_idx in adis_df.index else None
        global_row = global_df.loc[global_idx] if global_idx in global_df.index else None

        if adis_row is None or global_row is None:
            continue

        adis_id = _serialize(adis_row.get("adisinsight_drug_id"))
        global_id = _serialize(global_row.get("globaldata_drug_id"))

        # Structural: one-to-many
        if adis_match_counts.get(adis_idx, 0) > 1:
            conflicts.append(ConflictRecord(
                batch_id=batch_id,
                canonical_field="canonical_record_id",
                adis_source_id=adis_id,
                global_source_id=global_id,
                adis_value=adis_id,
                global_value=global_id,
                conflict_type="one_to_many",
                severity="high",
                rule_name="structural_duplicate",
                match_rule=match_rule,
                extra={"adis_match_count": adis_match_counts[adis_idx]},
            ))

        if global_match_counts.get(global_idx, 0) > 1:
            conflicts.append(ConflictRecord(
                batch_id=batch_id,
                canonical_field="canonical_record_id",
                adis_source_id=adis_id,
                global_source_id=global_id,
                adis_value=adis_id,
                global_value=global_id,
                conflict_type="many_to_one",
                severity="high",
                rule_name="structural_duplicate",
                match_rule=match_rule,
                extra={"global_match_count": global_match_counts[global_idx]},
            ))

        # Field-level conflicts
        for rule in conflict_rules:
            if not rule.get("enabled", True):
                continue

            field = rule["field"]
            adis_val = adis_row.get(field)
            global_val = global_row.get(field)

            conflict = _check_value_mismatch(
                adis_val, global_val, rule, adis_id, global_id, batch_id, match_rule
            )
            if conflict:
                conflicts.append(conflict)

    return sorted(conflicts, key=lambda c: SEVERITY_ORDER.get(c.severity, 99))


def summarize_conflicts(conflicts: list[ConflictRecord]) -> dict[str, Any]:
    if not conflicts:
        return {"total": 0, "by_severity": {}, "by_field": {}, "by_type": {}}

    by_severity: dict[str, int] = {}
    by_field: dict[str, int] = {}
    by_type: dict[str, int] = {}

    for c in conflicts:
        by_severity[c.severity] = by_severity.get(c.severity, 0) + 1
        by_field[c.canonical_field] = by_field.get(c.canonical_field, 0) + 1
        by_type[c.conflict_type] = by_type.get(c.conflict_type, 0) + 1

    return {
        "total": len(conflicts),
        "by_severity": by_severity,
        "by_field": by_field,
        "by_type": by_type,
    }
