import io
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr("app.main.UPLOAD_DIR", tmp_path)
    tmp_path.mkdir(parents=True, exist_ok=True)
    return TestClient(app)


def test_health_check_returns_ok(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_upload_valid_csv_succeeds_and_saves_file(client):
    csv_bytes = b"id,name\n1,Alice\n2,Bob\n"

    response = client.post(
        "/upload",
        files={"files": ("sample.csv", csv_bytes, "text/csv")},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["rejected_files"] == []
    assert len(body["uploaded_files"]) == 1

    uploaded = body["uploaded_files"][0]
    assert uploaded["filename"] == "sample.csv"
    assert uploaded["content_type"] == "text/csv"
    assert uploaded["size"] == len(csv_bytes)
    assert Path(uploaded["path"]).name == "sample.csv"
    assert Path(uploaded["path"]).exists()


def test_upload_valid_xlsx_succeeds(client):
    df = pd.DataFrame({"id": [1, 2], "value": ["x", "y"]})
    buffer = io.BytesIO()
    df.to_excel(buffer, index=False)
    xlsx_bytes = buffer.getvalue()

    response = client.post(
        "/upload",
        files={"files": ("sheet.xlsx", xlsx_bytes, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["rejected_files"] == []
    assert len(body["uploaded_files"]) == 1
    assert body["uploaded_files"][0]["filename"] == "sheet.xlsx"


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
    good_csv = ("good.csv", b"id,name\n1,Alice\n", "text/csv")
    bad_txt = ("bad.txt", b"not valid", "text/plain")

    response = client.post(
        "/upload",
        files=[("files", good_csv), ("files", bad_txt)],
    )

    assert response.status_code == 200
    body = response.json()
    assert len(body["uploaded_files"]) == 1
    assert len(body["rejected_files"]) == 1
    assert body["uploaded_files"][0]["filename"] == "good.csv"
    assert body["rejected_files"][0]["filename"] == "bad.txt"


def test_upload_requires_files_field(client):
    response = client.post("/upload")

    assert response.status_code == 422
