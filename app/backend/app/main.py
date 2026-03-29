from pathlib import Path
from typing import Annotated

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

# README - This is the file where our API endpoints will live. We can put the logic in other files, but this is where all our endpoints will live.

@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.post("/upload")
async def upload_files(files: Annotated[list[UploadFile], File(...)]):
    uploaded_files = []

    for file in files:
        destination = UPLOAD_DIR / file.filename
        contents = await file.read()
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

    return {"uploaded_files": uploaded_files}
