from io import BytesIO
from pathlib import Path

import pandas as pd
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_upload_returns_standardization_report_for_csv():
    csv_content = """Drug ID,Drug Name,Highest Development Phase,Indication,Mechanism Of Action,Organisation,Route Of Administration,Therapeutic Class (WHO),Synonyms/Brand Names,Last Significant Update,Targets,Extra Column
ADI-1,Drug Alpha,Phase I,Cancer,MOA A,Org A,Oral,Class A,Alpha Syn,03/15/2024,Target A,drop-me
ADI-2,,Phase II,Cancer,MOA B,Org B,IV,Class B,Beta Syn,03/20/2024,Target B,drop-me
"""

    response = client.post(
        "/upload",
        files={"files": ("adisinsight_sample.csv", BytesIO(csv_content.encode("utf-8")), "text/csv")},
    )

    assert response.status_code == 200
    payload = response.json()
    assert len(payload["uploaded_files"]) == 1

    uploaded = payload["uploaded_files"][0]
    report_info = uploaded["standardization_report"]
    report_payload = payload["standardization_reports"]["per_source"][0]

    assert "_standardization_report" in report_info["filename"]
    assert report_info["csv_filename"].endswith(".csv")
    assert Path(report_info["path"]).exists()
    assert Path(report_info["csv_path"]).exists()
    csv_download = client.get(report_info["csv_download_url"])
    assert csv_download.status_code == 200
    assert "field" in csv_download.text
    assert report_payload["source"] == "adisinsight"
    assert report_payload["row_counts"]["input_rows"] == 2
    assert report_payload["row_counts"]["invalid_rows"] == 1
    assert report_payload["row_counts"]["validated_rows"] == 1
    assert "Extra Column" in report_payload["field_mappings"]["unmapped_source_fields"]
    renamed = report_payload["field_mappings"]["renamed_fields"]
    assert any(item["source_field"] == "Drug Name" for item in renamed)
    assert "Highest Development Phase" in report_payload["normalization"]["enum_mappings"]


def test_upload_returns_merge_standardization_report_when_sources_merge():
    adis_csv = """Drug ID,Drug Name,Highest Development Phase,Indication,Mechanism Of Action,Organisation,Route Of Administration,Therapeutic Class (WHO),Synonyms/Brand Names,Last Significant Update,Targets
ADI-1,Drug Alpha,Phase I,Cancer,MOA A,Org A,Oral,Class A,Alpha Syn,03/15/2024,Target A
"""
    global_csv = """Drug Id,Sub Drug Id,Drug Name,Indication,Development Stage,Generic Name,Alias Name,Route of Administration,Target,Mechanism of Action,Highest Development Stage,Drug Description
GLB-1,SUB-1,Drug Alpha,Cancer,Phase I,Alpha Generic,Alpha Alias,Oral,Target A,MOA A,Phase I,Desc A
GLB-2,SUB-2,Drug Beta,Cancer,Phase II,Beta Generic,Beta Alias,IV,Target B,MOA B,Phase II,Desc B
"""

    response = client.post(
        "/upload",
        files=[
            ("files", ("adis.csv", BytesIO(adis_csv.encode("utf-8")), "text/csv")),
            ("files", ("global.csv", BytesIO(global_csv.encode("utf-8")), "text/csv")),
        ],
    )

    assert response.status_code == 200
    payload = response.json()
    merge_report = payload["standardization_reports"]["merge"]

    assert merge_report is not None
    assert "merged_standardization_report" in merge_report["filename"]
    assert merge_report["csv_filename"].endswith(".csv")
    assert Path(merge_report["path"]).exists()
    assert Path(merge_report["csv_path"]).exists()
    merge_csv_download = client.get(merge_report["csv_download_url"])
    assert merge_csv_download.status_code == 200
    assert "field" in merge_csv_download.text
    assert merge_report["summary"]["input_record_count"] == 3
    assert merge_report["summary"]["merged_record_count"] == 2
    assert merge_report["summary"]["records_collapsed_during_merge"] == 1
