"""Safe storage for PDFs uploaded after Workspace is enabled."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
import re
import tempfile
from typing import Any

from config import DATA_DIR

WORKSPACE_FILES_DIR = DATA_DIR / "workspace_documents"
_FILE_ID_PATTERN = re.compile(r"^[0-9a-f]{64}$")


class WorkspaceFileError(RuntimeError):
    """Raised when a Workspace PDF cannot be safely stored or retrieved."""


def store_uploaded_pdf(
    uploaded_file: Any,
    storage_dir: str | Path | None = None,
) -> str:
    """Store an uploaded PDF under a content-addressed name and return its ID."""
    try:
        content = uploaded_file.getvalue()
    except AttributeError:
        raise WorkspaceFileError("Uploaded PDF content is unavailable.") from None
    if not isinstance(content, bytes) or not content:
        raise WorkspaceFileError("Uploaded PDF content is empty.")

    file_id = hashlib.sha256(content).hexdigest()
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
) -> bytes | None:
    """Read a stored PDF only when its content-addressed identifier is valid."""
    if not _FILE_ID_PATTERN.fullmatch(file_id or ""):
        raise ValueError("Invalid Workspace file identifier.")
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
) -> bool:
    """Delete one explicitly selected Workspace-owned PDF by its safe ID."""
    if not _FILE_ID_PATTERN.fullmatch(file_id or ""):
        raise ValueError("Invalid Workspace file identifier.")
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
