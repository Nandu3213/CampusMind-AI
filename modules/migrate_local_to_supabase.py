"""Explicit, read-only-source migration from disposable local copies."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
from typing import Any

import httpx
from postgrest.exceptions import APIError
from storage3.exceptions import StorageException

_PROJECT_ROOT = Path(__file__).resolve().parents[1]
_ORIGINAL_DATA_ROOT = _PROJECT_ROOT / "data"
_SQLITE_TABLES = (
    "workspace_conversations",
    "workspace_items",
    "workspace_quiz_attempts",
    "workspace_flashcard_decks",
    "workspace_flashcards",
)
_JSON_COLUMNS = {
    "workspace_conversations": ("source_filenames_json",),
    "workspace_items": (
        "document_ids_json",
        "source_filenames_json",
        "page_references_json",
        "metadata_json",
    ),
    "workspace_quiz_attempts": ("questions_json",),
    "workspace_flashcard_decks": (),
    "workspace_flashcards": ("source_pages_json",),
}
_CLOUD_TABLES = (
    *_SQLITE_TABLES,
    "documents",
    "document_chunks",
)
_BATCH_SIZE = 100
_BUCKET_NAME = "campusmind-documents"


class MigrationInputError(RuntimeError):
    """A disposable migration source is missing or inconsistent."""


def _validate_source_root(source_root: Path) -> Path:
    root = source_root.expanduser().resolve(strict=True)
    original = _ORIGINAL_DATA_ROOT.resolve(strict=False)
    if root == original or original in root.parents or root in original.parents:
        raise MigrationInputError(
            "The source root overlaps the project data directory; use a separate copy."
        )
    required = (
        root / "workspace.sqlite3",
        root / "chroma_db",
        root / "workspace_documents",
    )
    if not required[0].is_file() or not required[1].is_dir() or not required[2].is_dir():
        raise MigrationInputError(
            "The source copy must contain workspace.sqlite3, chroma_db/, "
            "and workspace_documents/."
        )
    for path in required:
        resolved = path.resolve(strict=True)
        if resolved != root and root not in resolved.parents:
            raise MigrationInputError(
                "A source path resolves outside the supplied source copy."
            )
        if resolved == original or original in resolved.parents:
            raise MigrationInputError(
                "A source path resolves inside the project data directory."
            )
    return root


def _read_sqlite_copy(path: Path) -> tuple[int, dict[str, list[dict[str, Any]]]]:
    uri = path.as_uri() + "?mode=ro&immutable=1"
    try:
        connection = sqlite3.connect(uri, uri=True)
        connection.row_factory = sqlite3.Row
        try:
            version = int(
                connection.execute("PRAGMA user_version").fetchone()[0]
            )
            table_names = {
                row[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
            rows_by_table: dict[str, list[dict[str, Any]]] = {}
            for table in _SQLITE_TABLES:
                if table not in table_names:
                    rows_by_table[table] = []
                    continue
                rows = []
                for source_row in connection.execute(f"SELECT * FROM {table}"):
                    row = dict(source_row)
                    for column in _JSON_COLUMNS[table]:
                        value = row.get(column)
                        if isinstance(value, str):
                            row[column] = json.loads(value)
                    rows.append(row)
                rows_by_table[table] = rows
            return version, rows_by_table
        finally:
            connection.close()
    except (sqlite3.Error, json.JSONDecodeError) as error:
        raise MigrationInputError(
            "The disposable SQLite copy could not be read consistently."
        ) from error


def _read_chroma_copy(path: Path, collection_name: str) -> list[dict[str, Any]]:
    from chromadb import PersistentClient
    from chromadb.errors import NotFoundError

    client = PersistentClient(path=str(path))
    try:
        collection = client.get_collection(collection_name)
    except (NotFoundError, ValueError) as error:
        raise MigrationInputError(
            "The requested collection is missing from the disposable Chroma copy."
        ) from error
    metric = (collection.metadata or {}).get("hnsw:space", "l2")
    if metric != "l2":
        raise MigrationInputError(
            "The destination schema supports Chroma collections using L2 distance."
        )
    records = collection.get(
        include=["documents", "metadatas", "embeddings"],
    )
    ids = records.get("ids") or []
    texts = records.get("documents") or []
    metadata_rows = records.get("metadatas") or []
    vectors = records.get("embeddings")
    if vectors is None or not (
        len(ids) == len(texts) == len(metadata_rows) == len(vectors)
    ):
        raise MigrationInputError(
            "The disposable Chroma copy has incomplete chunk data."
        )

    chunks = []
    for chunk_id, text, metadata, vector in zip(
        ids, texts, metadata_rows, vectors
    ):
        if not isinstance(metadata, dict) or not metadata.get("doc_hash"):
            raise MigrationInputError(
                "A Chroma chunk is missing its document hash metadata."
            )
        values = vector.tolist() if hasattr(vector, "tolist") else list(vector)
        if len(values) != 384:
            raise MigrationInputError(
                "A Chroma embedding does not match vector(384)."
            )
        chunks.append({
            "id": str(chunk_id),
            "document_id": str(metadata["doc_hash"]),
            "source_name": str(metadata.get("source", "Unknown")),
            "page": int(metadata.get("page", 1)),
            "total_pages": int(metadata.get("total_pages", 0)),
            "chunk_index": int(metadata.get("chunk_index", 0)),
            "content": str(text or ""),
            "embedding": [float(value) for value in values],
            "metadata": metadata,
        })
    return chunks


def _pdf_inventory(
    source_root: Path,
    rows_by_table: dict[str, list[dict[str, Any]]],
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    references: dict[str, set[str]] = {}
    for row in rows_by_table["workspace_items"]:
        if row.get("category") != "my_documents":
            continue
        metadata = row.get("metadata_json") or {}
        file_id = metadata.get("stored_file_id") if isinstance(metadata, dict) else None
        document_id = row.get("document_id")
        if file_id and document_id:
            references.setdefault(str(file_id), set()).add(str(document_id))

    pdf_dir = source_root / "workspace_documents"
    pdfs_by_hash = {path.stem: path for path in pdf_dir.glob("*.pdf")}
    uploads = []
    failed = 0
    for file_id, document_ids in references.items():
        path = pdfs_by_hash.get(file_id)
        if path is None:
            failed += 1
            continue
        resolved_path = path.resolve(strict=True)
        if source_root.resolve() not in resolved_path.parents:
            raise MigrationInputError(
                "A PDF path resolves outside the supplied source copy."
            )
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != file_id:
            failed += 1
            continue
        for document_id in sorted(document_ids):
            uploads.append({
                "document_id": document_id,
                "file_id": file_id,
                "path": path,
            })
    return uploads, {
        "referenced_files": len(references),
        "verified_checksums": len(references) - failed,
        "failed_checksums_or_missing_files": failed,
        "unreferenced_files": len(set(pdfs_by_hash) - set(references)),
    }


def _source_snapshot(
    source_root: Path,
    collection_name: str,
) -> dict[str, Any]:
    root = _validate_source_root(source_root)
    schema_version, workspace_rows = _read_sqlite_copy(root / "workspace.sqlite3")
    chunks = _read_chroma_copy(root / "chroma_db", collection_name)
    uploads, checksum_summary = _pdf_inventory(root, workspace_rows)
    if checksum_summary["failed_checksums_or_missing_files"]:
        raise MigrationInputError(
            "One or more Workspace PDF references failed checksum or file checks."
        )

    document_rows: dict[str, dict[str, Any]] = {}
    chunks_by_document: dict[str, list[dict[str, Any]]] = {}
    for chunk in chunks:
        chunks_by_document.setdefault(chunk["document_id"], []).append(chunk)
    workspace_documents = {}
    for row in workspace_rows["workspace_items"]:
        if row.get("category") == "my_documents" and row.get("document_id"):
            workspace_documents[str(row["document_id"])] = row

    pdf_by_document = {}
    for upload in uploads:
        pdf_by_document.setdefault(upload["document_id"], upload["file_id"])
    for document_id, document_chunks in chunks_by_document.items():
        first = document_chunks[0]
        workspace_item = workspace_documents.get(document_id, {})
        workspace_metadata = workspace_item.get("metadata_json") or {}
        document_rows[document_id] = {
            "id": document_id,
            "source_name": first["source_name"],
            "status": workspace_metadata.get("status", "processed"),
            "total_pages": max(chunk["total_pages"] for chunk in document_chunks),
            "chunk_count": len(document_chunks),
            "pdf_sha256": pdf_by_document.get(document_id),
            "metadata": {"doc_hash": document_id},
        }
    for document_id, row in workspace_documents.items():
        if document_id not in document_rows:
            source_names = row.get("source_filenames_json") or []
            metadata = row.get("metadata_json") or {}
            document_rows[document_id] = {
                "id": document_id,
                "source_name": source_names[0] if source_names else "Unknown",
                "status": metadata.get("status", "processed"),
                "total_pages": int(metadata.get("total_pages", 0)),
                "chunk_count": int(metadata.get("chunk_count", 0)),
                "pdf_sha256": pdf_by_document.get(document_id),
                "metadata": {"doc_hash": document_id},
            }

    source_counts = {
        "sqlite_schema_version": schema_version,
        **{table: len(rows) for table, rows in workspace_rows.items()},
        "documents": len(document_rows),
        "document_chunks": len(chunks),
        "pdf_objects": len(uploads),
    }
    return {
        "root": root,
        "workspace_rows": workspace_rows,
        "documents": list(document_rows.values()),
        "chunks": chunks,
        "pdf_uploads": uploads,
        "source_counts": source_counts,
        "checksum_summary": checksum_summary,
    }


def _destination_counts(client: Any) -> dict[str, int]:
    counts = {}
    for table in _CLOUD_TABLES:
        response = (
            client.table(table)
            .select("id", count="exact")
            .limit(1)
            .execute()
        )
        counts[table] = int(response.count or 0)
    return counts


def _parse_legacy_json_rows(
    table: str,
    rows: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    # SQLite JSON text is decoded during the read-only snapshot step. The target
    # columns retain their existing names and PostgreSQL JSONB values.
    return rows


def _upsert_rows(client: Any, table: str, rows: list[dict[str, Any]]) -> None:
    for start in range(0, len(rows), _BATCH_SIZE):
        batch = rows[start:start + _BATCH_SIZE]
        if batch:
            client.table(table).upsert(batch, on_conflict="id").execute()


def _import_snapshot(snapshot: dict[str, Any]) -> dict[str, Any]:
    from modules.supabase_client import get_supabase_client

    client = get_supabase_client()
    bucket = client.storage.from_(_BUCKET_NAME)
    checksum_verified = 0
    for upload in snapshot["pdf_uploads"]:
        object_path = (
            f"documents/{upload['document_id']}/{upload['file_id']}.pdf"
        )
        content = upload["path"].read_bytes()
        bucket.upload(
            object_path,
            content,
            {"content-type": "application/pdf", "upsert": "true"},
        )
        downloaded = bucket.download(object_path)
        if hashlib.sha256(downloaded).hexdigest() != upload["file_id"]:
            raise MigrationInputError(
                "A destination PDF checksum did not match its source copy."
            )
        checksum_verified += 1

    for table in (
        "workspace_conversations",
        "documents",
        "workspace_items",
        "workspace_quiz_attempts",
        "workspace_flashcard_decks",
        "workspace_flashcards",
    ):
        rows = (
            snapshot["documents"]
            if table == "documents"
            else snapshot["workspace_rows"].get(table, [])
        )
        _upsert_rows(client, table, _parse_legacy_json_rows(table, rows))

    chunks_by_document: dict[str, list[dict[str, Any]]] = {}
    for chunk in snapshot["chunks"]:
        chunks_by_document.setdefault(chunk["document_id"], []).append(chunk)
    for document_id, chunks in chunks_by_document.items():
        document = next(
            row for row in snapshot["documents"] if row["id"] == document_id
        )
        client.rpc(
            "upsert_document_chunks",
            {
                "document_record": document,
                "chunk_records": chunks,
            },
        ).execute()

    return {
        "destination_counts": _destination_counts(client),
        "destination_pdf_checksums_verified": checksum_verified,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Migrate only an explicitly supplied disposable local-data copy. "
            "Dry-run is the default."
        )
    )
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--collection", default="college_docs")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument(
        "--confirm-import",
        action="store_true",
        help="Explicitly allow importing this disposable copy.",
    )
    args = parser.parse_args(argv)
    summary = {
        "mode": "dry-run" if not args.confirm_import else "import",
        "source_counts": {},
        "destination_counts": {},
        "checksum_summary": {},
        "destination_pdf_checksums_verified": 0,
        "failures": [],
    }
    try:
        snapshot = _source_snapshot(args.source_root, args.collection)
        summary["source_counts"] = snapshot["source_counts"]
        summary["checksum_summary"] = snapshot["checksum_summary"]
        if args.confirm_import:
            if not os.getenv("SUPABASE_URL") or not os.getenv(
                "SUPABASE_SERVICE_ROLE_KEY"
            ):
                raise MigrationInputError(
                    "Set Supabase configuration in the process environment before importing."
                )
            summary.update(_import_snapshot(snapshot))
    except (
        MigrationInputError,
        sqlite3.Error,
        OSError,
        ValueError,
        APIError,
        StorageException,
        httpx.HTTPError,
    ) as error:
        summary["failures"].append(type(error).__name__)
        print(json.dumps(summary, indent=2, sort_keys=True))
        return 1
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
