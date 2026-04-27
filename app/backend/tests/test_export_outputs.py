from io import BytesIO
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.main import _validate_export, app

client = TestClient(app)

# Adis: Drug Alpha (Phase I, Org Alpha) + Drug Beta (Phase II, Org Beta)
# GlobalData: Drug Alpha (Phase I, matches) + Drug Gamma (Phase III, no match)
# After merge:
#   Drug Alpha  → merged (Adis+GlobalData), developer=Org Alpha, phase=Phase I
#   Drug Beta   → Adis-only,               developer=Org Beta,  phase=Phase II
#   Drug Gamma  → GlobalData-only,         developer=NaN,       phase=Phase III

_ADIS_CSV = (
    "Drug ID,Drug Name,Highest Development Phase,Indication,"
    "Organisation,Route Of Administration,Therapeutic Class (WHO),"
    "Synonyms/Brand Names,Last Significant Update,Targets,Mechanism Of Action\n"
    "ADI-1,Drug Alpha,Phase I,Cancer,Org Alpha,Oral,Oncology,Alpha Syn,03/15/2024,Target A,MOA A\n"
    "ADI-2,Drug Beta,Phase II,Cardiology,Org Beta,IV,Cardiology,Beta Syn,03/20/2024,Target B,MOA B\n"
)

_GLOBAL_CSV = (
    "Drug Id,Sub Drug Id,Drug Name,Indication,Development Stage,Generic Name,"
    "Alias Name,Route of Administration,Target,Mechanism of Action,"
    "Highest Development Stage,Drug Description\n"
    "GLB-1,SUB-1,Drug Alpha,Cancer,Phase I,Alpha Generic,Alpha Alias,Oral,Target A,MOA A,Phase I,Desc A\n"
    "GLB-3,SUB-3,Drug Gamma,Oncology,Phase III,Gamma Generic,Gamma Alias,Oral,Target C,MOA C,Phase III,Desc C\n"
)


def _upload_both() -> dict:
    response = client.post(
        "/upload",
        files=[
            ("files", ("adis.csv", BytesIO(_ADIS_CSV.encode("utf-8")), "text/csv")),
            ("files", ("global.csv", BytesIO(_GLOBAL_CSV.encode("utf-8")), "text/csv")),
        ],
    )
    assert response.status_code == 200
    return response.json()

# _validate_export unit tests

def test_validate_export_no_issues_for_valid_csv(tmp_path):
    df = pd.DataFrame({"a": [1, 2], "b": ["x", "y"]})
    path = tmp_path / "test.csv"
    df.to_csv(path, index=False)
    assert _validate_export(path, 2, ["a", "b"]) == []


def test_validate_export_missing_file(tmp_path):
    issues = _validate_export(tmp_path / "nonexistent.csv", 1, ["a"])
    assert any("not created" in i for i in issues)


def test_validate_export_empty_file(tmp_path):
    path = tmp_path / "empty.csv"
    path.write_text("")
    issues = _validate_export(path, 0, [])
    assert any("empty" in i.lower() for i in issues)


def test_validate_export_row_count_mismatch(tmp_path):
    df = pd.DataFrame({"a": [1]})
    path = tmp_path / "test.csv"
    df.to_csv(path, index=False)
    issues = _validate_export(path, 5, ["a"])
    assert any("Row count" in i for i in issues)


def test_validate_export_missing_columns(tmp_path):
    df = pd.DataFrame({"a": [1]})
    path = tmp_path / "test.csv"
    df.to_csv(path, index=False)
    issues = _validate_export(path, 1, ["a", "b", "c"])
    assert any("Missing columns" in i for i in issues)

# Merge export: timestamp, column ordering, XLSX, batch manifest

def test_merged_dataset_response_includes_export_timestamp():
    payload = _upload_both()
    unified = payload["unified_dataset"]
    assert unified is not None
    assert "export_timestamp" in unified
    assert unified["export_timestamp"]


def test_merged_csv_contains_export_timestamp_column():
    payload = _upload_both()
    df = pd.read_csv(payload["unified_dataset"]["path"])
    assert "export_timestamp" in df.columns
    assert df["export_timestamp"].notna().all()


def test_merged_csv_export_timestamp_is_last_column():
    payload = _upload_both()
    df = pd.read_csv(payload["unified_dataset"]["path"])
    assert df.columns[-1] == "export_timestamp"


def test_merged_csv_canonical_columns_precede_export_timestamp():
    from app.schema_mapping import get_canonical_columns, load_schema
    schema = load_schema()
    canonical = get_canonical_columns(schema)

    payload = _upload_both()
    df = pd.read_csv(payload["unified_dataset"]["path"])
    cols = list(df.columns)

    ts_index = cols.index("export_timestamp")
    for col in canonical:
        if col in cols:
            assert cols.index(col) < ts_index, f"{col} should come before export_timestamp"


def test_merged_dataset_xlsx_created_and_downloadable():
    payload = _upload_both()
    unified = payload["unified_dataset"]
    assert "xlsx_download_url" in unified
    assert "xlsx_filename" in unified

    response = client.get(unified["xlsx_download_url"])
    assert response.status_code == 200
    assert "spreadsheetml" in response.headers["content-type"]

    df = pd.read_excel(BytesIO(response.content))
    assert len(df) == unified["record_count"]


def test_merged_xlsx_contains_export_timestamp_column():
    payload = _upload_both()
    response = client.get(payload["unified_dataset"]["xlsx_download_url"])
    df = pd.read_excel(BytesIO(response.content))
    assert "export_timestamp" in df.columns


def test_batch_manifest_created_with_correct_fields():
    payload = _upload_both()
    unified = payload["unified_dataset"]
    assert "batch_manifest_url" in unified

    response = client.get(unified["batch_manifest_url"])
    assert response.status_code == 200

    manifest = response.json()
    assert manifest["import_batch_id"] == unified["import_batch_id"]
    assert "generated_at" in manifest
    assert "sources" in manifest
    assert manifest["record_count"] == unified["record_count"]
    assert "csv" in manifest["export_files"]
    assert "xlsx" in manifest["export_files"]

# Filtered export endpoint

def test_no_filters_serves_csv_directly():
    payload = _upload_both()
    filename = payload["unified_dataset"]["filename"]
    response = client.get(f"/merged/{filename}")
    assert response.status_code == 200
    assert "text/csv" in response.headers["content-type"]


def test_xlsx_format_no_filters_serves_xlsx_directly():
    payload = _upload_both()
    xlsx_filename = payload["unified_dataset"]["xlsx_filename"]
    response = client.get(f"/merged/{xlsx_filename}?format=xlsx")
    assert response.status_code == 200
    assert "spreadsheetml" in response.headers["content-type"]


def test_filter_by_source_adis_excludes_globaldata_only():
    payload = _upload_both()
    filename = payload["unified_dataset"]["filename"]
    response = client.get(f"/merged/{filename}?source=Adis")
    assert response.status_code == 200
    df = pd.read_csv(BytesIO(response.content))
    assert df["drug_name"].tolist() == ["Drug Beta"]
    assert all(df["source_datasets"].astype(str) == "['Adis']")


def test_filter_by_source_globaldata_excludes_adis_only():
    payload = _upload_both()
    filename = payload["unified_dataset"]["filename"]
    response = client.get(f"/merged/{filename}?source=GlobalData")
    assert response.status_code == 200
    df = pd.read_csv(BytesIO(response.content))
    assert df["drug_name"].tolist() == ["Drug Gamma"]
    assert all(df["source_datasets"].astype(str) == "['GlobalData']")


def test_preview_filter_by_source_adis_only():
    payload = _upload_both()
    filename = payload["unified_dataset"]["filename"]
    response = client.get(f"/merged/{filename}/preview?source=Adis")

    assert response.status_code == 200
    preview = response.json()
    assert preview["total_count"] == 1
    assert preview["rows"][0]["drug_name"] == "Drug Beta"
    assert preview["rows"][0]["source_datasets"] == "['Adis']"


def test_preview_filter_by_source_globaldata_only():
    payload = _upload_both()
    filename = payload["unified_dataset"]["filename"]
    response = client.get(f"/merged/{filename}/preview?source=GlobalData")

    assert response.status_code == 200
    preview = response.json()
    assert preview["total_count"] == 1
    assert preview["rows"][0]["drug_name"] == "Drug Gamma"
    assert preview["rows"][0]["source_datasets"] == "['GlobalData']"


def test_filter_by_developer():
    payload = _upload_both()
    filename = payload["unified_dataset"]["filename"]
    response = client.get(f"/merged/{filename}?developer=Org Beta")
    assert response.status_code == 200
    df = pd.read_csv(BytesIO(response.content))
    assert len(df) == 1
    assert df.iloc[0]["drug_name"] == "Drug Beta"


def test_filter_by_highest_phase():
    payload = _upload_both()
    filename = payload["unified_dataset"]["filename"]
    response = client.get(f"/merged/{filename}?highest_phase=Phase II")
    assert response.status_code == 200
    df = pd.read_csv(BytesIO(response.content))
    assert len(df) == 1
    assert df.iloc[0]["drug_name"] == "Drug Beta"


def test_filter_by_indication_matches_indications():
    payload = _upload_both()
    filename = payload["unified_dataset"]["filename"]
    response = client.get(f"/merged/{filename}?indication=Oncology")
    assert response.status_code == 200
    df = pd.read_csv(BytesIO(response.content))
    assert len(df) == 1
    assert df.iloc[0]["drug_name"] == "Drug Gamma"


def test_filter_by_indication_is_case_insensitive_and_reproducible():
    payload = _upload_both()
    filename = payload["unified_dataset"]["filename"]
    first_response = client.get(f"/merged/{filename}?indication=cAnCeR")
    second_response = client.get(f"/merged/{filename}?indication=cAnCeR")
    assert first_response.status_code == 200
    assert second_response.status_code == 200

    first_df = pd.read_csv(BytesIO(first_response.content))
    second_df = pd.read_csv(BytesIO(second_response.content))
    pd.testing.assert_frame_equal(first_df, second_df)
    assert len(first_df) == 1
    assert first_df.iloc[0]["drug_name"] == "Drug Alpha"


def test_filter_by_drug_name_matches_drug_name():
    payload = _upload_both()
    filename = payload["unified_dataset"]["filename"]
    response = client.get(f"/merged/{filename}?drug_name=alpha")
    assert response.status_code == 200
    df = pd.read_csv(BytesIO(response.content))
    assert len(df) == 1
    assert df.iloc[0]["drug_name"] == "Drug Alpha"


def test_filter_by_indication_and_phase_combines_filters():
    payload = _upload_both()
    filename = payload["unified_dataset"]["filename"]
    response = client.get(f"/merged/{filename}?indication=Oncology&highest_phase=Phase III")
    assert response.status_code == 200
    df = pd.read_csv(BytesIO(response.content))
    assert len(df) == 1
    assert df.iloc[0]["drug_name"] == "Drug Gamma"


def test_filter_by_drug_name_and_indication_combines_filters():
    payload = _upload_both()
    filename = payload["unified_dataset"]["filename"]
    response = client.get(
        f"/merged/{filename}?drug_name=alpha&indication=Cancer"
    )
    assert response.status_code == 200
    df = pd.read_csv(BytesIO(response.content))
    assert len(df) == 1
    assert df.iloc[0]["drug_name"] == "Drug Alpha"


def test_combined_filter_source_and_phase():
    payload = _upload_both()
    filename = payload["unified_dataset"]["filename"]
    response = client.get(f"/merged/{filename}?source=Adis&highest_phase=Phase I")
    assert response.status_code == 200
    df = pd.read_csv(BytesIO(response.content))
    assert len(df) == 0


def test_filter_returns_xlsx_format_with_active_filter():
    payload = _upload_both()
    filename = payload["unified_dataset"]["filename"]
    response = client.get(f"/merged/{filename}?format=xlsx&source=Adis")
    assert response.status_code == 200
    assert "spreadsheetml" in response.headers["content-type"]
    df = pd.read_excel(BytesIO(response.content))
    assert df["drug_name"].tolist() == ["Drug Beta"]


def test_filter_no_matching_rows_returns_empty_csv():
    payload = _upload_both()
    filename = payload["unified_dataset"]["filename"]
    response = client.get(f"/merged/{filename}?developer=Nobody+Corp")
    assert response.status_code == 200
    df = pd.read_csv(BytesIO(response.content))
    assert len(df) == 0


def test_filter_by_indication_no_matches_returns_empty_csv_with_schema():
    payload = _upload_both()
    filename = payload["unified_dataset"]["filename"]
    response = client.get(f"/merged/{filename}?indication=Diabetes")
    assert response.status_code == 200
    df = pd.read_csv(BytesIO(response.content))
    original_df = pd.read_csv(payload["unified_dataset"]["path"])
    assert len(df) == 0
    assert list(df.columns) == list(original_df.columns)


def test_filter_nonexistent_file_returns_404():
    response = client.get("/merged/does_not_exist.csv")
    assert response.status_code == 404


def test_filter_invalid_format_returns_422():
    payload = _upload_both()
    filename = payload["unified_dataset"]["filename"]
    response = client.get(f"/merged/{filename}?format=pdf")
    assert response.status_code == 422


def test_visualization_summary_endpoint_returns_dashboard_payload():
    payload = _upload_both()
    filename = payload["unified_dataset"]["filename"]

    response = client.get(f"/merged/{filename}/visualization-summary")

    assert response.status_code == 200
    summary = response.json()
    assert summary["dataset"]["filename"] == filename
    assert summary["metrics"]["total_merged_records"] == payload["unified_dataset"]["record_count"]
    assert summary["field_stats"]["indication_phases"]["rows_present"] <= summary["metrics"]["total_merged_records"]
    assert summary["field_stats"]["indication_phases"]["value_count"] >= summary["field_stats"]["indication_phases"]["rows_present"]
    assert any(
        row["highest_phase"] == "Phase I" and row["count"] == 1
        for row in summary["charts"]["highest_phase"]
    )
    assert any(
        row["route_of_admin"] == "Oral" and row["count"] == 2
        for row in summary["charts"]["route_of_admin"]
    )


def test_visualization_summary_nonexistent_file_returns_404():
    response = client.get("/merged/does_not_exist.csv/visualization-summary")

    assert response.status_code == 404

def test_summary_txt_files_are_created_and_downloadable():
    payload = _upload_both()

    executive = payload["summary_outputs"]["executive"]
    analyst = payload["summary_outputs"]["analyst"]

    executive_response = client.get(executive["txt_download_url"])
    analyst_response = client.get(analyst["txt_download_url"])

    assert executive_response.status_code == 200
    assert analyst_response.status_code == 200

    executive_text = executive_response.text
    analyst_text = analyst_response.text

    assert "EXECUTIVE SUMMARY" in executive_text
    assert "Generated At:" in executive_text
    assert "Import Batch ID:" in executive_text

    assert "ANALYST SUMMARY" in analyst_text
    assert "Total Conflicts:" in analyst_text
