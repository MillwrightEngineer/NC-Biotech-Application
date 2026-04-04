from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def generate_batch_id() -> str:
    """
    Create a simple unique batch ID based on the current UTC timestamp.
    Example: batch_20260404_153045
    """
    return datetime.now(timezone.utc).strftime("batch_%Y%m%d_%H%M%S")


def _utc_timestamp() -> str:
    """
    Return the current UTC time in ISO-style string format.
    """
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_file_reference(path: str | Path, file_type: str) -> dict[str, str]:
    """
    Build a standard file reference dictionary for an input or output file.
    """
    path = Path(path)
    return {
        "file_name": path.name,
        "file_path": str(path),
        "file_type": file_type,
    }


def create_batch_record(
    source: str,
    input_files: list[dict[str, str]],
) -> dict[str, Any]:
    """
    Create a new batch record at the start of a profiling run.
    """
    return {
        "batch_id": generate_batch_id(),
        "source": source,
        "created_at": _utc_timestamp(),
        "status": "started",
        "input_files": input_files,
        "output_files": [],
        "notes": None,
    }


def update_batch_status(
    batch_record: dict[str, Any],
    status: str,
    notes: str | None = None,
) -> dict[str, Any]:
    """
    Update the batch status and optionally attach a note.
    """
    batch_record["status"] = status

    if notes is not None:
        batch_record["notes"] = notes

    return batch_record


def add_output_file(
    batch_record: dict[str, Any],
    path: str | Path,
    file_type: str,
) -> dict[str, Any]:
    """
    Add one output file reference to the batch record.
    """
    file_ref = build_file_reference(path, file_type)
    batch_record["output_files"].append(file_ref)
    return batch_record


def mark_batch_completed(batch_record: dict[str, Any]) -> dict[str, Any]:
    """
    Mark the batch as completed successfully.
    """
    return update_batch_status(batch_record, "completed")


def mark_batch_failed(batch_record: dict[str, Any], error_message: str) -> dict[str, Any]:
    """
    Mark the batch as failed and store the error message in notes.
    """
    return update_batch_status(batch_record, "failed", notes=error_message)
