import io
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.main import app


ADIS_CSV = (
    "Drug ID,Drug Name,Highest Development Phase,Indication,"
    "Mechanism Of Action,Organisation,Route Of Administration,"
    "Therapeutic Class (WHO),Synonyms/Brand Names,Last Significant Update Date,Targets\n"
    "ADI-1,Drug Alpha,Phase II,Oncology,MOA Alpha,Alpha Bio,Oral,"
    "Antineoplastic,Alpha Syn,03/15/2024,Target Alpha\n"
)


@pytest.fixture()
def client(tmp_path, monkeypatch):
    report_dir = tmp_path / "reports"
    standardization_dir = report_dir / "standardization"

    tmp_path.mkdir(parents=True, exist_ok=True)
    report_dir.mkdir(parents=True, exist_ok=True)
    standardization_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr("app.main.UPLOAD_DIR", tmp_path)
    monkeypatch.setattr("app.main.REPORT_DIR", report_dir)
    monkeypatch.setattr("app.main.STANDARDIZATION_REPORT_DIR", standardization_dir)

    return TestClient(app)


def test_health_check_returns_ok(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_upload_valid_csv_succeeds_and_saves_file(client):
    csv_bytes = ADIS_CSV.encode("utf-8")

    response = client.post(
        "/upload",
        files={"files": ("adis.csv", csv_bytes, "text/csv")},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["rejected_files"] == []
    assert len(body["uploaded_files"]) == 1

    uploaded = body["uploaded_files"][0]
    assert uploaded["filename"] == "adis.csv"
    assert uploaded["content_type"] == "text/csv"
    assert uploaded["size"] == len(csv_bytes)
    assert uploaded["source"] == "adisinsight"
    assert uploaded["validation_summary"]["valid_rows"] == 1
    assert Path(uploaded["path"]).name == "adis.csv"
    assert Path(uploaded["path"]).exists()


def test_upload_valid_xlsx_succeeds(client):
    df = pd.read_csv(io.BytesIO(ADIS_CSV.encode("utf-8")))
    buffer = io.BytesIO()
    df.to_excel(buffer, index=False)
    xlsx_bytes = buffer.getvalue()

    response = client.post(
        "/upload",
        files={
            "files": (
                "adis.xlsx",
                xlsx_bytes,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["rejected_files"] == []
    assert len(body["uploaded_files"]) == 1
    assert body["uploaded_files"][0]["filename"] == "adis.xlsx"
    assert body["uploaded_files"][0]["source"] == "adisinsight"


def test_upload_rejects_invalid_extension(client):
    response = client.post(
        "/upload",
        files={"files": ("notes.txt", b"hello", "text/plain")},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["uploaded_files"] == []
    assert len(body["rejected_files"]) == 1
    assert "Unsupported file extension" in body["rejected_files"][0]["errors"][0]


def test_upload_rejects_unreadable_csv_contents(client):
    # These bytes are intentionally invalid UTF-8 so pandas.read_csv should fail
    # when the backend attempts to parse the uploaded file as a CSV.
    bad_csv_bytes = b"\xff\xfe\xff\xfe"

    response = client.post(
        "/upload",
        files={"files": ("broken.csv", bad_csv_bytes, "text/csv")},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["uploaded_files"] == []
    assert len(body["rejected_files"]) == 1
    assert "File could not be parsed" in body["rejected_files"][0]["errors"][0]


def test_upload_rejects_wrong_mime_type_for_csv(client):
    csv_bytes = b"id,name\n1,Alice\n"

    response = client.post(
        "/upload",
        files={"files": ("wrongmime.csv", csv_bytes, "application/json")},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["uploaded_files"] == []
    assert len(body["rejected_files"]) == 1
    assert "Unsupported MIME type" in body["rejected_files"][0]["errors"][0]


def test_upload_mixed_batch_returns_uploaded_and_rejected_files(client):
    good_csv = ("adis.csv", ADIS_CSV.encode("utf-8"), "text/csv")
    bad_txt = ("bad.txt", b"not valid", "text/plain")

    response = client.post(
        "/upload",
        files=[("files", good_csv), ("files", bad_txt)],
    )

    assert response.status_code == 200
    body = response.json()
    assert len(body["uploaded_files"]) == 1
    assert len(body["rejected_files"]) == 1
    assert body["uploaded_files"][0]["filename"] == "adis.csv"
    assert body["rejected_files"][0]["filename"] == "bad.txt"


def test_upload_requires_files_field(client):
    response = client.post("/upload")

    assert response.status_code == 422
