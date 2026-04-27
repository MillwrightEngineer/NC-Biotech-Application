from io import BytesIO

import pandas as pd
import pytest
from fastapi.testclient import TestClient

import app.main as main_module


FULL_PIPELINE_ADIS_CSV = """Drug ID,Drug Name,Highest Development Phase,Indication,Mechanism Of Action,Organisation,Route Of Administration,Therapeutic Class (WHO),Synonyms/Brand Names,Last Significant Update,Targets
ADI-1,Drug Alpha,Phase II,Oncology,MOA Alpha,Adis Bio,Oral,Class A,Alpha Syn,03/15/2024,Target Alpha
"""

FULL_PIPELINE_GLOBAL_CSV = """Drug Id,Sub Drug Id,Drug Name,Indication,Development Stage,Generic Name,Alias Name,Route of Administration,Target,Mechanism of Action,Highest Development Stage,Drug Description
GLB-1,SUB-1,Drug Alpha,Cardiology,Phase I,Alpha Generic,Alpha Alias,IV,Target Alpha,MOA Alpha,Phase I,Desc Alpha
GLB-2,SUB-2,Drug Beta,Oncology,BLA Filed,Beta Generic,Beta Alias,Oral,Target Beta,MOA Beta,BLA Filed,Desc Beta
"""

PARTIAL_FAILURE_ADIS_CSV = """Drug ID,Drug Name,Highest Development Phase,Indication,Mechanism Of Action,Organisation,Route Of Administration,Therapeutic Class (WHO),Synonyms/Brand Names,Last Significant Update,Targets
ADI-1,Drug Alpha,Phase II,Oncology,MOA Alpha,Adis Bio,Oral,Class A,Alpha Syn,03/15/2024,Target Alpha
ADI-2,,Phase I,Oncology,MOA Missing,Adis Bio,Oral,Class A,Missing Syn,03/16/2024,Target Missing
"""

PARTIAL_FAILURE_GLOBAL_CSV = """Drug Id,Sub Drug Id,Drug Name,Indication,Development Stage,Generic Name,Alias Name,Route of Administration,Target,Mechanism of Action,Highest Development Stage,Drug Description
GLB-1,SUB-1,Drug Alpha,Oncology,Phase II,Alpha Generic,Alpha Alias,Oral,Target Alpha,MOA Alpha,Phase II,Desc Alpha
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


def _post_upload(client: TestClient, adis_csv: str, global_csv: str):
    return client.post(
        "/upload",
        files=[
            ("files", ("adis.csv", BytesIO(adis_csv.encode("utf-8")), "text/csv")),
            ("files", ("global.csv", BytesIO(global_csv.encode("utf-8")), "text/csv")),
        ],
    )


def _read_csv_download(client: TestClient, download_url: str) -> pd.DataFrame:
    response = client.get(download_url)
    assert response.status_code == 200
    return pd.read_csv(BytesIO(response.content))


def _summary_counts(df: pd.DataFrame, label_column: str) -> dict[str, int]:
    return {
        str(row[label_column]): int(row["count"])
        for _, row in df.iterrows()
    }


def _without_metadata(payload: dict, *metadata_keys: str) -> dict:
    return {
        key: value
        for key, value in payload.items()
        if key not in metadata_keys
    }


def test_full_pipeline_upload_generates_expected_outputs(client: TestClient):
    response = _post_upload(client, FULL_PIPELINE_ADIS_CSV, FULL_PIPELINE_GLOBAL_CSV)

    assert response.status_code == 200
    payload = response.json()

    assert payload["rejected_files"] == []
    assert len(payload["uploaded_files"]) == 2
    assert payload["merge_error"] is None
    assert payload["unified_dataset"]["record_count"] == 2
    assert payload["standardization_reports"]["merge"] is not None
    assert payload["conflict_reports"]["merge"] is not None
    assert payload["summary_outputs"] is not None

    merge_summary = payload["standardization_reports"]["merge"]["summary"]
    assert merge_summary["input_record_count"] == 3
    assert merge_summary["merged_record_count"] == 2
    assert merge_summary["records_collapsed_during_merge"] == 1

    conflict_summary = payload["conflict_reports"]["merge"]["summary"]
    assert conflict_summary["total_conflicts"] == 4
    assert conflict_summary["by_type"] == {"value_mismatch": 3, "null_vs_populated": 1}
    assert conflict_summary["by_severity"] == {"medium": 3, "low": 1}

    executive_summary = payload["summary_outputs"]["executive"]["summary"]
    analyst_summary = payload["summary_outputs"]["analyst"]["summary"]
    assert executive_summary["conflict_count"] == conflict_summary["total_conflicts"]
    assert analyst_summary["batch_summary"]["merged_record_count"] == payload["unified_dataset"]["record_count"]
    assert analyst_summary["conflicts"]["total_conflicts"] == conflict_summary["total_conflicts"]

    merged_df = _read_csv_download(client, payload["unified_dataset"]["download_url"])
    assert set(merged_df["drug_name"]) == {"Drug Alpha", "Drug Beta"}
    assert merged_df["canonical_record_id"].notna().all()
    alpha_row = merged_df.loc[merged_df["drug_name"] == "Drug Alpha"].iloc[0]
    assert "Adis" in alpha_row["source_datasets"]
    assert "GlobalData" in alpha_row["source_datasets"]

    by_source_df = _read_csv_download(
        client,
        payload["summary_outputs"]["tables"]["by_source"]["download_url"],
    )
    by_source_counts = _summary_counts(by_source_df, "source")
    assert by_source_counts == {"Adis+GlobalData": 1, "GlobalData": 1}

    conflict_type_df = _read_csv_download(
        client,
        payload["summary_outputs"]["tables"]["conflicts_by_type"]["download_url"],
    )
    assert _summary_counts(conflict_type_df, "conflict_type") == {
        "value_mismatch": 3,
        "null_vs_populated": 1,
    }

    conflict_csv = client.get(payload["conflict_reports"]["merge"]["csv_download_url"])
    assert conflict_csv.status_code == 200
    assert "highest_phase" in conflict_csv.text
    assert "route_of_admin" in conflict_csv.text
    assert "developer" in conflict_csv.text


def test_pipeline_surfaces_validation_failures_without_blocking_valid_downstream_outputs(
    client: TestClient,
):
    response = _post_upload(client, PARTIAL_FAILURE_ADIS_CSV, PARTIAL_FAILURE_GLOBAL_CSV)

    assert response.status_code == 200
    payload = response.json()

    assert payload["rejected_files"] == []
    assert payload["merge_error"] is None
    assert payload["unified_dataset"]["record_count"] == 1

    adis_upload = next(
        uploaded for uploaded in payload["uploaded_files"] if uploaded["source"] == "adisinsight"
    )
    assert adis_upload["validation_summary"]["total_rows"] == 2
    assert adis_upload["validation_summary"]["valid_rows"] == 1
    assert adis_upload["validation_summary"]["invalid_rows"] == 1
    assert adis_upload["invalid_row_numbers"] == [2]
    assert adis_upload["failed_rows_sample"][0]["errors"][0]["field"] == "Drug Name"
    assert adis_upload["failed_rows_sample"][0]["errors"][0]["error_code"] == "missing_required_value"
    assert adis_upload["report_files"] is not None

    merge_summary = payload["standardization_reports"]["merge"]["summary"]
    assert merge_summary["input_record_count"] == 2
    assert merge_summary["merged_record_count"] == 1
    assert merge_summary["records_collapsed_during_merge"] == 1

    conflict_summary = payload["conflict_reports"]["merge"]["summary"]
    assert conflict_summary["total_conflicts"] == 1
    assert conflict_summary["by_type"] == {"null_vs_populated": 1}

    merged_df = _read_csv_download(client, payload["unified_dataset"]["download_url"])
    assert merged_df["drug_name"].tolist() == ["Drug Alpha"]

    failure_report_csv = pd.read_csv(adis_upload["report_files"]["csv"])
    assert len(failure_report_csv) == 1
    failure_row = failure_report_csv.iloc[0]
    assert int(failure_row["row_number"]) == 2
    assert failure_row["field"] == "Drug Name"
    assert failure_row["error_code"] == "missing_required_value"
    assert failure_row["message"] == "Required value is missing or empty."
    assert pd.isna(failure_row["value"])


def test_full_pipeline_metrics_are_stable_across_repeat_runs(client: TestClient):
    first_response = _post_upload(client, FULL_PIPELINE_ADIS_CSV, FULL_PIPELINE_GLOBAL_CSV)
    second_response = _post_upload(client, FULL_PIPELINE_ADIS_CSV, FULL_PIPELINE_GLOBAL_CSV)

    assert first_response.status_code == 200
    assert second_response.status_code == 200

    first_payload = first_response.json()
    second_payload = second_response.json()

    assert first_payload["unified_dataset"]["record_count"] == second_payload["unified_dataset"]["record_count"]
    assert _without_metadata(
        first_payload["standardization_reports"]["merge"]["summary"],
        "generated_at",
    ) == _without_metadata(
        second_payload["standardization_reports"]["merge"]["summary"],
        "generated_at",
    )
    assert (
        first_payload["conflict_reports"]["merge"]["summary"]
        == second_payload["conflict_reports"]["merge"]["summary"]
    )
    assert (
        first_payload["summary_outputs"]["analyst"]["summary"]["batch_summary"]
        == second_payload["summary_outputs"]["analyst"]["summary"]["batch_summary"]
    )
    assert _without_metadata(
        first_payload["summary_outputs"]["executive"]["summary"],
        "generated_at",
        "import_batch_id",
    ) == _without_metadata(
        second_payload["summary_outputs"]["executive"]["summary"],
        "generated_at",
        "import_batch_id",
    )
    assert _without_metadata(
        first_payload["summary_outputs"]["analyst"]["summary"],
        "generated_at",
        "import_batch_id",
    ) == _without_metadata(
        second_payload["summary_outputs"]["analyst"]["summary"],
        "generated_at",
        "import_batch_id",
    )

    first_merged_df = _read_csv_download(client, first_payload["unified_dataset"]["download_url"])
    second_merged_df = _read_csv_download(client, second_payload["unified_dataset"]["download_url"])

    first_merged_df = first_merged_df.drop(columns=["import_batch_id", "export_timestamp"])
    second_merged_df = second_merged_df.drop(columns=["import_batch_id", "export_timestamp"])
    first_merged_df = first_merged_df.sort_values("drug_name").reset_index(drop=True)
    second_merged_df = second_merged_df.sort_values("drug_name").reset_index(drop=True)
    pd.testing.assert_frame_equal(first_merged_df, second_merged_df)


def test_single_source_upload_returns_merge_error_not_silent_null(client: TestClient):
    response = _post_upload(client, FULL_PIPELINE_ADIS_CSV, "")
    # Only Adis — no GlobalData file at all
    response = client.post(
        "/upload",
        files=[
            ("files", ("adis.csv", BytesIO(FULL_PIPELINE_ADIS_CSV.encode("utf-8")), "text/csv")),
        ],
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["unified_dataset"] is None
    assert payload["merge_error"] is not None
    assert "GlobalData" in payload["merge_error"]


def test_two_adis_files_returns_merge_error_for_missing_globaldata(client: TestClient):
    response = client.post(
        "/upload",
        files=[
            ("files", ("adis1.csv", BytesIO(FULL_PIPELINE_ADIS_CSV.encode("utf-8")), "text/csv")),
            ("files", ("adis2.csv", BytesIO(FULL_PIPELINE_ADIS_CSV.encode("utf-8")), "text/csv")),
        ],
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["unified_dataset"] is None
    assert payload["merge_error"] is not None
    assert "GlobalData" in payload["merge_error"]
