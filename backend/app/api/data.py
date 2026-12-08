"""Synthetic data management API routes."""

from __future__ import annotations

import os

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.models import Alert, Customer, FraudCase, Transaction
from app.schemas.api_schemas import DataLoadResponse, DataUploadResponse, FileUploadResult
from app.services.data_loader import load_synthetic_data
from app.services.upload_history import record_upload
from app.services.data_upload import (
    MAX_CSV_BYTES,
    apply_csv_upload,
    parse_csv_upload,
    persist_uploaded_csv,
    safe_csv_filename,
)
from app.utils.helpers import get_logger

router = APIRouter(prefix="/data", tags=["Data"])
logger = get_logger(__name__)


def _inventory(db: Session) -> dict[str, int]:
    return {
        "cases": db.query(FraudCase).count(),
        "customers": db.query(Customer).count(),
        "transactions": db.query(Transaction).count(),
        "alerts": db.query(Alert).count(),
    }


def _remove_saved_files(paths: list[str]) -> None:
    for path in paths:
        try:
            os.remove(path)
        except OSError:
            pass


@router.post("/load", response_model=DataLoadResponse)
def load_data(db: Session = Depends(get_db)):
    load_synthetic_data()
    return DataLoadResponse(
        status="OK",
        message="Synthetic data is loaded and available.",
        **_inventory(db),
    )


@router.get("/stats", response_model=DataLoadResponse)
def data_stats(db: Session = Depends(get_db)):
    return DataLoadResponse(
        status="OK",
        message="Current synthetic data inventory.",
        **_inventory(db),
    )


@router.post("/upload", response_model=DataUploadResponse)
async def upload_data(
    files: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
):
    """Validate CSV uploads, upsert records, and return the refreshed inventory."""
    if not files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Select at least one CSV file to upload.",
        )

    prepared: list[dict] = []
    saved_paths: list[str] = []
    try:
        for upload in files:
            filename = safe_csv_filename(upload.filename)
            raw = await upload.read()
            if len(raw) > MAX_CSV_BYTES:
                raise ValueError(f"'{filename}' is larger than the 10 MB limit.")
            try:
                content = raw.decode("ascii")
            except UnicodeDecodeError as exc:
                raise ValueError(f"'{filename}' must contain ASCII-only text.") from exc

            dataset, rows = parse_csv_upload(content, filename)
            prepared.append({
                "filename": filename,
                "dataset": dataset,
                "rows": rows,
                "content": content,
            })

        inserted = updated = skipped = 0
        results: list[FileUploadResult] = []
        for item in prepared:
            counts = apply_csv_upload(db, item["dataset"], item["rows"])
            inserted += counts["inserted"]
            updated += counts["updated"]
            skipped += counts["skipped"]
            results.append(FileUploadResult(
                filename=item["filename"],
                dataset=item["dataset"],
                rows=len(item["rows"]),
            ))
        for item in prepared:
            saved_paths.append(persist_uploaded_csv(item["content"], item["filename"]))

        for item, path in zip(prepared, saved_paths):
            record_upload(
                db,
                category="CASES",
                filename=item["filename"],
                stored_path=path,
                size_bytes=len(item["content"].encode("ascii")),
                rows_count=len(item["rows"]),
            )
        db.commit()
    except ValueError as exc:
        db.rollback()
        _remove_saved_files(saved_paths)
        # Validation errors are written by our own upload helpers and are safe
        # to show verbatim; the shared sanitizer treats them as technical text.
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc)[:240],
        ) from exc
    except Exception as exc:
        db.rollback()
        _remove_saved_files(saved_paths)
        logger.error("CSV upload failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The CSV upload could not be saved. Check the files and retry.",
        ) from exc
    finally:
        for upload in files:
            await upload.close()

    message = (
        f"Uploaded {len(results)} CSV file(s): {inserted} inserted, "
        f"{updated} updated, {skipped} skipped."
    )
    return DataUploadResponse(
        status="OK",
        message=message,
        files=results,
        inserted=inserted,
        updated=updated,
        skipped=skipped,
        **_inventory(db),
    )
