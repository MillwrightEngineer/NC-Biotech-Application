from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_upload_returns_conflict_report_for_merge_conflicts():
    adis_csv = """Drug ID,Drug Name,Highest Development Phase,Indication,Organisation,Route Of Administration
ADI-1,Drug Alpha,Phase II,Cancer,Adis Org,Oral
"""
    global_csv = """Drug Id,Sub Drug Id,Drug Name,Indication,Highest Development Stage,Route of Administration,Drug Description
GLB-1,SUB-1,Drug Alpha,Cardiology,Phase I,IV,Desc A
GLB-2,SUB-2,Drug Alpha,Cardiology,Phase I,IV,Desc B
"""

    response = client.post(
        "/upload",
        files=[
            ("files", ("adis_conflict.csv", BytesIO(adis_csv.encode("utf-8")), "text/csv")),
            ("files", ("global_conflict.csv", BytesIO(global_csv.encode("utf-8")), "text/csv")),
        ],
    )

    assert response.status_code == 200
    payload = response.json()
    conflict_report = payload["conflict_reports"]["merge"]

    assert conflict_report is not None
    assert "merged_conflict_report" in conflict_report["filename"]
    assert conflict_report["csv_filename"].endswith(".csv")
    assert Path(conflict_report["path"]).exists()
    assert Path(conflict_report["csv_path"]).exists()

    csv_download = client.get(conflict_report["csv_download_url"])
    assert csv_download.status_code == 200
    assert "conflict_type" in csv_download.text

    summary = conflict_report["summary"]
    assert summary["total_conflicts"] == 5
    assert summary["by_type"]["duplicate_match"] == 1
    assert summary["by_type"]["value_mismatch"] == 3
    assert summary["by_type"]["null_vs_populated"] == 1
    assert summary["by_severity"]["high"] == 1
    assert summary["by_severity"]["medium"] == 3
    assert summary["by_severity"]["low"] == 1

    conflicts = conflict_report["conflicts"]
    assert any(conflict["field_name"] == "match_key" and conflict["severity"] == "high" for conflict in conflicts)
    assert any(conflict["field_name"] == "highest_phase" and conflict["conflict_type"] == "value_mismatch" for conflict in conflicts)
    assert any(conflict["field_name"] == "route_of_admin" and conflict["conflict_type"] == "value_mismatch" for conflict in conflicts)
    assert any(conflict["field_name"] == "developer" and conflict["conflict_type"] == "null_vs_populated" for conflict in conflicts)


def test_upload_returns_only_expected_null_conflict_for_otherwise_clean_merge_case():
    adis_csv = """Drug ID,Drug Name,Highest Development Phase,Indication,Organisation,Route Of Administration
ADI-1,Drug Alpha,Phase I,Cancer,Shared Org,Oral
"""
    global_csv = """Drug Id,Sub Drug Id,Drug Name,Indication,Highest Development Stage,Route of Administration,Drug Description
GLB-1,SUB-1,Drug Alpha,Cancer,Phase I,Oral,Desc A
"""

    response = client.post(
        "/upload",
        files=[
            ("files", ("adis_clean.csv", BytesIO(adis_csv.encode("utf-8")), "text/csv")),
            ("files", ("global_clean.csv", BytesIO(global_csv.encode("utf-8")), "text/csv")),
        ],
    )

    assert response.status_code == 200
    payload = response.json()
    conflict_report = payload["conflict_reports"]["merge"]

    assert conflict_report is not None
    assert conflict_report["summary"]["total_conflicts"] == 1
    assert conflict_report["summary"]["by_type"] == {"null_vs_populated": 1}
    assert conflict_report["summary"]["by_severity"] == {"low": 1}
    assert len(conflict_report["conflicts"]) == 1
    assert conflict_report["conflicts"][0]["field_name"] == "developer"
    assert conflict_report["conflicts"][0]["conflict_type"] == "null_vs_populated"
    assert payload["unified_dataset"] is not None
