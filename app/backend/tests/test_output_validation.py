from __future__ import annotations

import ast
import json
from collections import Counter
from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import Any, Callable

import pandas as pd
import pytest
from fastapi.testclient import TestClient

import app.main as main_module
from app.schema_mapping import get_canonical_columns, load_schema


VALIDATION_ADIS_CSV = """Drug ID,Drug Name,Highest Development Phase,Indication,Mechanism Of Action,Organisation,Route Of Administration,Therapeutic Class (WHO),Synonyms/Brand Names,Last Significant Update Date,Targets
ADI-1,Drug Alpha,Phase II,Oncology,MOA Alpha,Alpha Bio,Oral,Antineoplastic,Alpha Syn,03/15/2024,Target Alpha
ADI-2,Drug Beta,Phase II,Neurology,MOA Beta,Beta Bio,Subcutaneous,Neurology,Beta Syn,03/20/2024,Target Beta
"""

VALIDATION_GLOBAL_CSV = """Drug Id,Sub Drug Id,Drug Name,Indication,Development Stage,Generic Name,Alias Name,Route of Administration,Target,Mechanism of Action,Highest Development Stage,Drug Description
GLB-1,SUB-1,Drug Alpha,Cardiology,Phase I,Alpha Generic,Alpha Alias,IV,Target Alpha,MOA Alpha,Phase I,Desc Alpha
GLB-3,SUB-3,Drug Gamma,Oncology,Phase III,Gamma Generic,Gamma Alias,Oral,Target Gamma,MOA Gamma,Phase III,Desc Gamma
"""


@pytest.fixture()
def client(tmp_path, monkeypatch):
    upload_dir = tmp_path / "uploads"
    report_dir = upload_dir / "reports"
    standardization_dir = report_dir / "standardization"

    upload_dir.mkdir(parents=True, exist_ok=True)
    report_dir.mkdir(parents=True, exist_ok=True)
    standardization_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr(main_module, "UPLOAD_DIR", upload_dir)
    monkeypatch.setattr(main_module, "REPORT_DIR", report_dir)
    monkeypatch.setattr(main_module, "STANDARDIZATION_REPORT_DIR", standardization_dir)

    return TestClient(main_module.app)


def _post_validation_upload(client: TestClient) -> dict[str, Any]:
    response = client.post(
        "/upload",
        files=[
            (
                "files",
                (
                    "adis_validation.csv",
                    BytesIO(VALIDATION_ADIS_CSV.encode("utf-8")),
                    "text/csv",
                ),
            ),
            (
                "files",
                (
                    "global_validation.csv",
                    BytesIO(VALIDATION_GLOBAL_CSV.encode("utf-8")),
                    "text/csv",
                ),
            ),
        ],
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["rejected_files"] == []
    assert payload["merge_error"] is None
    return payload


def _read_csv_download(client: TestClient, download_url: str) -> pd.DataFrame:
    response = client.get(download_url)
    assert response.status_code == 200
    return pd.read_csv(BytesIO(response.content))


def _read_xlsx_download(client: TestClient, download_url: str) -> pd.DataFrame:
    response = client.get(download_url)
    assert response.status_code == 200
    assert "spreadsheetml" in response.headers["content-type"]
    return pd.read_excel(BytesIO(response.content))


def _read_json_download(client: TestClient, download_url: str) -> dict[str, Any]:
    response = client.get(download_url)
    assert response.status_code == 200
    return json.loads(response.content)


def _normalize_frame_for_compare(df: pd.DataFrame) -> pd.DataFrame:
    return df.fillna("").astype(str).reset_index(drop=True)


def _assert_same_rows(left: pd.DataFrame, right: pd.DataFrame) -> None:
    left = left.sort_values("canonical_record_id").reset_index(drop=True)
    right = right.sort_values("canonical_record_id").reset_index(drop=True)
    pd.testing.assert_frame_equal(
        _normalize_frame_for_compare(left),
        _normalize_frame_for_compare(right),
        check_dtype=False,
    )


def _parse_list_cell(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if value is None or pd.isna(value):
        return []

    text = str(value).strip()
    if not text:
        return []

    try:
        parsed = ast.literal_eval(text)
    except (ValueError, SyntaxError):
        parsed = None

    if isinstance(parsed, list):
        return [str(item).strip() for item in parsed if str(item).strip()]

    return [part.strip() for part in text.split(";") if part.strip()]


def _scalar(value: Any) -> str | None:
    if value is None or pd.isna(value):
        return None
    return str(value)


def _row_for_drug(df: pd.DataFrame, drug_name: str) -> pd.Series:
    matches = df.loc[df["drug_name"] == drug_name]
    assert len(matches) == 1
    return matches.iloc[0]


def _assert_record(
    df: pd.DataFrame,
    drug_name: str,
    *,
    scalars: dict[str, str | None],
    lists: dict[str, list[str]],
) -> None:
    row = _row_for_drug(df, drug_name)

    for column, expected in scalars.items():
        assert _scalar(row[column]) == expected

    for column, expected in lists.items():
        assert _parse_list_cell(row[column]) == expected


def _contains_list_value(value: Any, expected: str) -> bool:
    expected = expected.lower()
    return expected in {item.lower() for item in _parse_list_cell(value)}


def _matches_source_filter_value(value: Any, query: str) -> bool:
    sources = {item.lower() for item in _parse_list_cell(value)}
    normalized_query = query.strip().lower()

    if normalized_query in {"adis", "globaldata"}:
        return sources == {normalized_query}
    if normalized_query in {"adis+globaldata", "adis,globaldata"}:
        return sources == {"adis", "globaldata"}

    return normalized_query in sources


def _matches_list_substring(value: Any, query: str) -> bool:
    query = query.lower()
    return any(query in item.lower() for item in _parse_list_cell(value))


def _count_list_values(df: pd.DataFrame, column: str) -> dict[str, int]:
    counter: Counter[str] = Counter()
    for value in df[column].tolist():
        counter.update(_parse_list_cell(value))
    return dict(counter)


def _count_scalar_values(df: pd.DataFrame, column: str) -> dict[str, int]:
    series = df[column].dropna()
    return {str(label): int(count) for label, count in series.value_counts().items()}


def _record_counts(records: list[dict[str, Any]], label: str) -> dict[str, int]:
    return {str(row[label]): int(row["count"]) for row in records}


def _table_counts(df: pd.DataFrame, label: str) -> dict[str, int]:
    return {str(row[label]): int(row["count"]) for _, row in df.iterrows()}


def test_final_dataset_exports_match_trusted_reference_samples(client: TestClient):
    payload = _post_validation_upload(client)
    unified = payload["unified_dataset"]

    csv_df = _read_csv_download(client, unified["download_url"])
    xlsx_df = _read_xlsx_download(client, unified["xlsx_download_url"])
    expected_columns = get_canonical_columns(load_schema()) + ["export_timestamp"]

    assert unified["record_count"] == 3
    assert len(csv_df) == unified["record_count"]
    assert len(xlsx_df) == unified["record_count"]
    assert list(csv_df.columns) == expected_columns
    assert list(xlsx_df.columns) == expected_columns
    assert csv_df.columns.is_unique
    assert not any(column.startswith("Unnamed") for column in csv_df.columns)
    _assert_same_rows(csv_df, xlsx_df)

    assert csv_df["canonical_record_id"].tolist() == [
        "canonical-1",
        "canonical-2",
        "canonical-3",
    ]
    assert csv_df["export_timestamp"].nunique() == 1
    assert csv_df["export_timestamp"].iloc[0] == unified["export_timestamp"]
    datetime.fromisoformat(unified["export_timestamp"])

    _assert_record(
        csv_df,
        "Drug Alpha",
        scalars={
            "canonical_record_id": "canonical-1",
            "common_drug_name": "Alpha Generic",
            "adisinsight_drug_id": "ADI-1",
            "globaldata_drug_id": "GLB-1",
            "globaldata_sub_drug_id": "SUB-1",
            "developer": "Alpha Bio",
            "highest_phase": "Phase II",
            "product_description": "Desc Alpha",
            "update_date": "2024/03/15",
        },
        lists={
            "source_datasets": ["Adis", "GlobalData"],
            "indications": ["Oncology", "Cardiology"],
            "mechanisms_of_action": ["MOA Alpha"],
            "route_of_admin": ["Oral", "IV"],
            "target_names": ["Target Alpha"],
        },
    )
    _assert_record(
        csv_df,
        "Drug Beta",
        scalars={
            "canonical_record_id": "canonical-2",
            "common_drug_name": "Drug Beta",
            "adisinsight_drug_id": "ADI-2",
            "globaldata_drug_id": None,
            "globaldata_sub_drug_id": None,
            "developer": "Beta Bio",
            "highest_phase": "Phase II",
            "product_description": None,
            "update_date": "2024/03/20",
        },
        lists={
            "source_datasets": ["Adis"],
            "indications": ["Neurology"],
            "mechanisms_of_action": ["MOA Beta"],
            "route_of_admin": ["Subcutaneous"],
            "target_names": ["Target Beta"],
        },
    )
    _assert_record(
        csv_df,
        "Drug Gamma",
        scalars={
            "canonical_record_id": "canonical-3",
            "common_drug_name": "Gamma Generic",
            "adisinsight_drug_id": None,
            "globaldata_drug_id": "GLB-3",
            "globaldata_sub_drug_id": "SUB-3",
            "developer": None,
            "highest_phase": "Phase III",
            "product_description": "Desc Gamma",
            "update_date": None,
        },
        lists={
            "source_datasets": ["GlobalData"],
            "indications": ["Oncology"],
            "mechanisms_of_action": ["MOA Gamma"],
            "route_of_admin": ["Oral"],
            "target_names": ["Target Gamma"],
        },
    )

    manifest = _read_json_download(client, unified["batch_manifest_url"])
    assert manifest["import_batch_id"] == unified["import_batch_id"]
    assert manifest["record_count"] == len(csv_df)
    assert manifest["source_record_counts"] == {"adisinsight": 2, "globaldata": 2}
    assert manifest["export_files"] == {
        "csv": unified["filename"],
        "xlsx": unified["xlsx_filename"],
    }
    assert Path(unified["path"]).exists()


def test_filtered_exports_are_exact_subsets_of_merged_dataset(client: TestClient):
    payload = _post_validation_upload(client)
    filename = payload["unified_dataset"]["filename"]
    merged_df = _read_csv_download(client, payload["unified_dataset"]["download_url"])

    filter_cases: list[tuple[str, Callable[[pd.DataFrame], pd.Series]]] = [
        (
            "source=Adis",
            lambda df: df["source_datasets"].map(
                lambda value: _matches_source_filter_value(value, "Adis")
            ),
        ),
        (
            "source=GlobalData",
            lambda df: df["source_datasets"].map(
                lambda value: _matches_source_filter_value(value, "GlobalData")
            ),
        ),
        (
            "source=Adis,GlobalData",
            lambda df: df["source_datasets"].map(
                lambda value: _matches_source_filter_value(value, "Adis,GlobalData")
            ),
        ),
        (
            "highest_phase=Phase II",
            lambda df: df["highest_phase"].str.lower() == "phase ii",
        ),
        (
            "developer=Beta Bio",
            lambda df: df["developer"].str.lower() == "beta bio",
        ),
        (
            "drug_name=gamma",
            lambda df: df["drug_name"].str.lower().str.contains("gamma"),
        ),
        (
            "indication=cardio",
            lambda df: df["indications"].map(
                lambda value: _matches_list_substring(value, "cardio")
            ),
        ),
        (
            "source=Adis&highest_phase=Phase II&indication=Oncology",
            lambda df: (
                df["source_datasets"].map(
                    lambda value: _matches_source_filter_value(value, "Adis")
                )
                & (df["highest_phase"].str.lower() == "phase ii")
                & df["indications"].map(
                    lambda value: _matches_list_substring(value, "Oncology")
                )
            ),
        ),
        (
            "developer=Nobody Corp",
            lambda df: df["developer"].str.lower() == "nobody corp",
        ),
    ]

    for query_string, predicate in filter_cases:
        filtered_df = _read_csv_download(client, f"/merged/{filename}?{query_string}")
        expected_df = merged_df.loc[predicate(merged_df)].copy()

        assert list(filtered_df.columns) == list(merged_df.columns)
        assert set(filtered_df["canonical_record_id"]) == set(
            expected_df["canonical_record_id"]
        )
        _assert_same_rows(filtered_df, expected_df)

    xlsx_filtered = _read_xlsx_download(
        client,
        f"/merged/{filename}?format=xlsx&source=GlobalData",
    )
    expected_xlsx = merged_df.loc[
        merged_df["source_datasets"].map(
            lambda value: _matches_source_filter_value(value, "GlobalData")
        )
    ].copy()
    _assert_same_rows(xlsx_filtered, expected_xlsx)


def test_summary_outputs_match_current_dataset_values(client: TestClient):
    payload = _post_validation_upload(client)
    merged_df = _read_csv_download(
        client,
        payload["unified_dataset"]["download_url"],
    )
    summary_outputs = payload["summary_outputs"]
    merge_summary = payload["standardization_reports"]["merge"]["summary"]
    conflict_summary = payload["conflict_reports"]["merge"]["summary"]

    executive_summary = _read_json_download(
        client,
        summary_outputs["executive"]["download_url"],
    )
    analyst_summary = _read_json_download(
        client,
        summary_outputs["analyst"]["download_url"],
    )

    assert executive_summary == summary_outputs["executive"]["summary"]
    assert analyst_summary == summary_outputs["analyst"]["summary"]
    assert executive_summary["merged_record_count"] == len(merged_df)
    assert executive_summary["conflict_count"] == conflict_summary["total_conflicts"]
    assert executive_summary["records_with_conflicts"] == 1
    assert analyst_summary["batch_summary"]["input_record_count"] == 4
    assert analyst_summary["batch_summary"]["merged_record_count"] == len(merged_df)
    assert (
        analyst_summary["batch_summary"]["records_collapsed_during_merge"]
        == merge_summary["records_collapsed_during_merge"]
    )
    assert analyst_summary["conflicts"]["total_conflicts"] == conflict_summary["total_conflicts"]

    expected_stage_counts = _count_scalar_values(merged_df, "highest_phase")
    expected_indication_counts = _count_list_values(merged_df, "indications")
    expected_company_counts = _count_scalar_values(merged_df, "developer")
    expected_source_counts = _count_list_values(merged_df, "source_datasets")
    expected_source_mix_counts = {
        "Adis+GlobalData": 1,
        "Adis": 1,
        "GlobalData": 1,
    }

    assert _record_counts(executive_summary["top_stages"], "highest_phase") == expected_stage_counts
    assert _record_counts(executive_summary["top_indications"], "indication") == expected_indication_counts
    assert _record_counts(executive_summary["top_companies"], "developer") == expected_company_counts
    assert _record_counts(executive_summary["source_mix"], "source") == expected_source_mix_counts
    assert _record_counts(analyst_summary["counts"]["by_stage"], "highest_phase") == expected_stage_counts
    assert _record_counts(analyst_summary["counts"]["by_indication"], "indication") == expected_indication_counts
    assert _record_counts(analyst_summary["counts"]["by_company"], "developer") == expected_company_counts
    assert _record_counts(analyst_summary["counts"]["by_source"], "source") == expected_source_mix_counts

    tables = summary_outputs["tables"]
    table_expectations = [
        ("by_stage", "highest_phase", expected_stage_counts),
        ("by_indication", "indication", expected_indication_counts),
        ("by_company", "developer", expected_company_counts),
        ("by_source", "source", expected_source_mix_counts),
        (
            "conflicts_by_field",
            "field_name",
            {
                "developer": 1,
                "highest_phase": 1,
                "indications": 1,
                "route_of_admin": 1,
            },
        ),
        (
            "conflicts_by_type",
            "conflict_type",
            {"value_mismatch": 3, "null_vs_populated": 1},
        ),
        (
            "conflicts_by_severity",
            "severity",
            {"medium": 3, "low": 1},
        ),
    ]

    for table_name, label, expected_counts in table_expectations:
        table_df = _read_csv_download(client, tables[table_name]["download_url"])
        assert _table_counts(table_df, label) == expected_counts

    assert expected_source_counts == {"Adis": 2, "GlobalData": 2}
