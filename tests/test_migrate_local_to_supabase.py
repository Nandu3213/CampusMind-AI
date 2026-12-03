import hashlib
import sqlite3
import sys
import types

import pytest

from modules import migrate_local_to_supabase as migration


def _create_workspace_copy(path):
    connection = sqlite3.connect(path)
    connection.executescript(
        """
        CREATE TABLE workspace_conversations (
            id TEXT PRIMARY KEY, title TEXT, source_filenames_json TEXT,
            created_at TEXT, updated_at TEXT
        );
        CREATE TABLE workspace_items (
            id TEXT PRIMARY KEY, category TEXT, document_id TEXT,
            metadata_json TEXT, source_filenames_json TEXT,
            document_ids_json TEXT, page_references_json TEXT
        );
        CREATE TABLE workspace_quiz_attempts (
            id TEXT PRIMARY KEY, questions_json TEXT
        );
        CREATE TABLE workspace_flashcard_decks (id TEXT PRIMARY KEY);
        CREATE TABLE workspace_flashcards (
            id TEXT PRIMARY KEY, source_pages_json TEXT
        );
        INSERT INTO workspace_conversations
            VALUES ('conversation-1', 'Study', '[\"notes.pdf\"]', 'created', 'updated');
        PRAGMA user_version = 2;
        """
    )
    connection.commit()
    connection.close()


def test_read_sqlite_copy_is_read_only_and_decodes_json(tmp_path):
    database = tmp_path / "workspace.sqlite3"
    _create_workspace_copy(database)
    before = database.read_bytes()

    version, rows = migration._read_sqlite_copy(database)

    assert version == 2
    assert rows["workspace_conversations"][0]["source_filenames_json"] == [
        "notes.pdf"
    ]
    assert rows["workspace_items"] == []
    assert database.read_bytes() == before


def test_source_root_refuses_overlap_with_protected_data_location(
    tmp_path,
    monkeypatch,
):
    protected_root = tmp_path / "protected-data"
    protected_root.mkdir()
    monkeypatch.setattr(migration, "_ORIGINAL_DATA_ROOT", protected_root)

    with pytest.raises(migration.MigrationInputError, match="overlaps"):
        migration._validate_source_root(protected_root)


def test_pdf_inventory_verifies_copy_checksum_and_tracks_missing_reference(tmp_path):
    documents = tmp_path / "workspace_documents"
    documents.mkdir()
    content = b"%PDF-1.4 synthetic migration test"
    file_id = hashlib.sha256(content).hexdigest()
    (documents / f"{file_id}.pdf").write_bytes(content)
    rows = {
        "workspace_items": [
            {
                "category": "my_documents",
                "document_id": "doc-1",
                "metadata_json": {"stored_file_id": file_id},
            },
            {
                "category": "my_documents",
                "document_id": "doc-2",
                "metadata_json": {"stored_file_id": "f" * 64},
            },
        ]
    }

    uploads, summary = migration._pdf_inventory(tmp_path, rows)

    assert [(upload["document_id"], upload["file_id"]) for upload in uploads] == [
        ("doc-1", file_id)
    ]
    assert summary == {
        "referenced_files": 2,
        "verified_checksums": 1,
        "failed_checksums_or_missing_files": 1,
        "unreferenced_files": 0,
    }


def test_missing_chroma_collection_becomes_safe_migration_error(monkeypatch, tmp_path):
    class NotFoundError(Exception):
        pass

    class FakeClient:
        def __init__(self, path):
            self.path = path

        def get_collection(self, collection_name):
            raise NotFoundError(collection_name)

    chromadb = types.ModuleType("chromadb")
    chromadb.__path__ = []
    chromadb.PersistentClient = FakeClient
    errors = types.ModuleType("chromadb.errors")
    errors.NotFoundError = NotFoundError
    monkeypatch.setitem(sys.modules, "chromadb", chromadb)
    monkeypatch.setitem(sys.modules, "chromadb.errors", errors)

    with pytest.raises(migration.MigrationInputError, match="collection is missing"):
        migration._read_chroma_copy(tmp_path, "college_docs")


def test_non_l2_chroma_collection_is_rejected(monkeypatch, tmp_path):
    class FakeCollection:
        metadata = {"hnsw:space": "cosine"}

    class FakeClient:
        def __init__(self, path):
            self.path = path

        def get_collection(self, collection_name):
            return FakeCollection()

    chromadb = types.ModuleType("chromadb")
    chromadb.__path__ = []
    chromadb.PersistentClient = FakeClient
    errors = types.ModuleType("chromadb.errors")
    errors.NotFoundError = type("NotFoundError", (Exception,), {})
    monkeypatch.setitem(sys.modules, "chromadb", chromadb)
    monkeypatch.setitem(sys.modules, "chromadb.errors", errors)

    with pytest.raises(migration.MigrationInputError, match="L2 distance"):
        migration._read_chroma_copy(tmp_path, "college_docs")


def test_import_sends_complete_document_chunk_set_in_one_rpc(monkeypatch):
    from modules import supabase_client

    rpc_calls = []

    class FakeResponse:
        data = []
        count = 0

    class FakeQuery:
        def upsert(self, rows, on_conflict):
            return self

        def select(self, columns, count=None):
            return self

        def limit(self, value):
            return self

        def execute(self):
            return FakeResponse()

    class FakeBucket:
        pass

    class FakeStorage:
        def from_(self, name):
            return FakeBucket()

    class FakeClient:
        storage = FakeStorage()

        def table(self, name):
            return FakeQuery()

        def rpc(self, name, payload):
            rpc_calls.append((name, payload))
            return FakeQuery()

    monkeypatch.setattr(
        supabase_client,
        "get_supabase_client",
        lambda: FakeClient(),
    )
    chunks = [
        {"id": f"chunk-{index}", "document_id": "doc-1"}
        for index in range(250)
    ]
    snapshot = {
        "pdf_uploads": [],
        "workspace_rows": {
            table: [] for table in migration._SQLITE_TABLES
        },
        "documents": [{"id": "doc-1"}],
        "chunks": chunks,
    }

    migration._import_snapshot(snapshot)

    assert len(rpc_calls) == 1
    assert rpc_calls[0][0] == "upsert_document_chunks"
    assert rpc_calls[0][1]["chunk_records"] == chunks
