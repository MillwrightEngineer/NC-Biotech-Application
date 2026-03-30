from pathlib import Path
from io import BytesIO
from typing import Annotated

import pandas as pd
from fastapi import FastAPI, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:3000", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR = Path(__file__).resolve().parent.parent / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

SUPPORTED_FILE_TYPES = {
    ".csv": {
        "mime_types": {
            "text/csv",
            "text/plain",
            "application/csv",
            "application/vnd.ms-excel",
        },
    },
    ".xlsx": {
        "mime_types": {
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "application/octet-stream",
        },
    },
}

# README - This is the file where our API endpoints will live. We can put the logic in other files, but this is where all our endpoints will live.

@app.get("/health")
def health_check():
    return {"status": "ok"}


def validate_file(file: UploadFile, contents: bytes):
    errors = []
    extension = Path(file.filename or "").suffix.lower()

    if extension not in SUPPORTED_FILE_TYPES:
        errors.append("Unsupported file extension. Only .csv and .xlsx are allowed.")
        return errors

    allowed_mime_types = SUPPORTED_FILE_TYPES[extension]["mime_types"]
    if file.content_type not in allowed_mime_types:
        errors.append(
            f"Unsupported MIME type '{file.content_type}'. Expected one of: "
            + ", ".join(sorted(allowed_mime_types))
            + "."
        )

    try:
        if extension == ".csv":
            pd.read_csv(BytesIO(contents), nrows=1)
        elif extension == ".xlsx":
            pd.read_excel(BytesIO(contents), nrows=1)
    except Exception:
        errors.append("File could not be parsed. The file may be corrupted or unreadable.")

    return errors


@app.post("/upload")
async def upload_files(files: Annotated[list[UploadFile], File(...)]):
    uploaded_files = []
    rejected_files = []

    for file in files:
        contents = await file.read()
        errors = validate_file(file, contents)

        if errors:
            rejected_files.append(
                {
                    "filename": file.filename,
                    "content_type": file.content_type,
                    "errors": errors,
                }
            )
            await file.close()
            continue

        destination = UPLOAD_DIR / file.filename
        destination.write_bytes(contents)

        uploaded_files.append(
            {
                "filename": file.filename,
                "content_type": file.content_type,
                "size": len(contents),
                "path": str(destination),
            }
        )

        await file.close()

    return {
        "uploaded_files": uploaded_files,
        "rejected_files": rejected_files,
    }
