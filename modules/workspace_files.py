"""Safe storage for PDFs uploaded after Workspace is enabled."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
import re
import tempfile
from typing import Any

import httpx
from storage3.exceptions import StorageException

from config import DATA_DIR, STORAGE_BACKEND
from modules.supabase_client import get_supabase_client

WORKSPACE_FILES_DIR = DATA_DIR / "workspace_documents"
SUPABASE_BUCKET = "campusmind-documents"
_FILE_ID_PATTERN = re.compile(r"^[0-9a-f]{64}$")
_DOCUMENT_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,128}$")


class WorkspaceFileError(RuntimeError):
    """Raised when a Workspace PDF cannot be safely stored or retrieved."""


def _remove_cloud_pdf(bucket: Any, object_path: str) -> None:
    try:
        bucket.remove([object_path])
    except (StorageException, httpx.HTTPError) as error:
        raise WorkspaceFileError(
            "Workspace could not clean up an unverified PDF."
        ) from error


def store_uploaded_pdf(
    uploaded_file: Any,
    storage_dir: str | Path | None = None,
    document_id: str | None = None,
) -> str:
    """Store an uploaded PDF under a content-addressed name and return its ID."""
    try:
        content = uploaded_file.getvalue()
    except AttributeError:
        raise WorkspaceFileError("Uploaded PDF content is unavailable.") from None
    if not isinstance(content, bytes) or not content:
        raise WorkspaceFileError("Uploaded PDF content is empty.")

    file_id = hashlib.sha256(content).hexdigest()
    if STORAGE_BACKEND == "supabase":
        if not document_id or not _DOCUMENT_ID_PATTERN.fullmatch(document_id):
            raise ValueError("A valid document identifier is required for cloud storage.")
        object_path = f"documents/{document_id}/{file_id}.pdf"
        bucket = get_supabase_client().storage.from_(SUPABASE_BUCKET)
        try:
            bucket.upload(
                object_path,
                content,
                {"content-type": "application/pdf", "upsert": "true"},
            )
            stored = bucket.download(object_path)
        except (StorageException, httpx.HTTPError) as error:
            _remove_cloud_pdf(bucket, object_path)
            raise WorkspaceFileError("Workspace could not store this PDF.") from error
        if hashlib.sha256(stored).hexdigest() != file_id:
            _remove_cloud_pdf(bucket, object_path)
            raise WorkspaceFileError("Stored PDF integrity check failed.")
        return file_id

    root = Path(storage_dir) if storage_dir is not None else WORKSPACE_FILES_DIR
    try:
        root.mkdir(parents=True, exist_ok=True)
        resolved_root = root.resolve()
        destination = (resolved_root / f"{file_id}.pdf").resolve()
        if destination.parent != resolved_root:
            raise WorkspaceFileError("Workspace PDF path is invalid.")

        if destination.exists():
            if hashlib.sha256(destination.read_bytes()).hexdigest() != file_id:
                raise WorkspaceFileError("Stored PDF integrity check failed.")
            return file_id

        temporary_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb",
                dir=resolved_root,
                prefix=f".{file_id}.",
                suffix=".tmp",
                delete=False,
            ) as temporary:
                temporary_path = Path(temporary.name)
                temporary.write(content)
                temporary.flush()
                os.fsync(temporary.fileno())
            os.replace(temporary_path, destination)
        finally:
            if temporary_path and temporary_path.exists():
                temporary_path.unlink()
    except WorkspaceFileError:
        raise
    except OSError:
        raise WorkspaceFileError("Workspace could not store this PDF.") from None
    return file_id


def read_stored_pdf(
    file_id: str,
    storage_dir: str | Path | None = None,
    document_id: str | None = None,
) -> bytes | None:
    """Read a stored PDF only when its content-addressed identifier is valid."""
    if not _FILE_ID_PATTERN.fullmatch(file_id or ""):
        raise ValueError("Invalid Workspace file identifier.")
    if STORAGE_BACKEND == "supabase":
        if not document_id or not _DOCUMENT_ID_PATTERN.fullmatch(document_id):
            raise ValueError("A valid document identifier is required for cloud storage.")
        object_path = f"documents/{document_id}/{file_id}.pdf"
        try:
            content = get_supabase_client().storage.from_(SUPABASE_BUCKET).download(
                object_path
            )
        except StorageException as error:
            if str(getattr(error, "status", "")) == "404":
                return None
            raise WorkspaceFileError("Workspace could not read this PDF.") from error
        except httpx.HTTPError as error:
            raise WorkspaceFileError("Workspace could not read this PDF.") from error
        if hashlib.sha256(content).hexdigest() != file_id:
            raise WorkspaceFileError("Stored PDF integrity check failed.")
        return content

    root = Path(storage_dir) if storage_dir is not None else WORKSPACE_FILES_DIR
    resolved_root = root.resolve()
    path = (resolved_root / f"{file_id}.pdf").resolve()
    if path.parent != resolved_root:
        raise ValueError("Invalid Workspace file path.")
    try:
        content = path.read_bytes()
    except FileNotFoundError:
        return None
    except OSError:
        raise WorkspaceFileError("Workspace could not read this PDF.") from None
    if hashlib.sha256(content).hexdigest() != file_id:
        raise WorkspaceFileError("Stored PDF integrity check failed.")
    return content


def delete_stored_pdf(
    file_id: str,
    storage_dir: str | Path | None = None,
    document_id: str | None = None,
) -> bool:
    """Delete one explicitly selected Workspace-owned PDF by its safe ID."""
    if not _FILE_ID_PATTERN.fullmatch(file_id or ""):
        raise ValueError("Invalid Workspace file identifier.")
    if STORAGE_BACKEND == "supabase":
        if not document_id or not _DOCUMENT_ID_PATTERN.fullmatch(document_id):
            raise ValueError("A valid document identifier is required for cloud storage.")
        object_path = f"documents/{document_id}/{file_id}.pdf"
        try:
            removed = get_supabase_client().storage.from_(SUPABASE_BUCKET).remove(
                [object_path]
            )
        except (StorageException, httpx.HTTPError) as error:
            raise WorkspaceFileError("Workspace could not remove this PDF.") from error
        return bool(removed)

    root = Path(storage_dir) if storage_dir is not None else WORKSPACE_FILES_DIR
    resolved_root = root.resolve()
    path = (resolved_root / f"{file_id}.pdf").resolve()
    if path.parent != resolved_root:
        raise ValueError("Invalid Workspace file path.")
    try:
        path.unlink()
    except FileNotFoundError:
        return False
    except OSError:
        raise WorkspaceFileError("Workspace could not remove this PDF.") from None
    return True
