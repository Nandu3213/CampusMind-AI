import hashlib
import types

import httpx
import pytest
from storage3.exceptions import StorageApiError

from modules import supabase_workspace_store, workspace_files
from modules.workspace_files import WorkspaceFileError
from modules.workspace_store import WorkspaceStoreError


def test_cloud_pdf_integrity_failure_removes_unverified_object(monkeypatch):
    class FakeBucket:
        def __init__(self):
            self.removed = []

        def upload(self, path, content, options):
            self.path = path

        def download(self, path):
            return b"corrupt response"

        def remove(self, paths):
            self.removed.extend(paths)

    class FakeStorage:
        def __init__(self, bucket):
            self.bucket = bucket

        def from_(self, name):
            assert name == workspace_files.SUPABASE_BUCKET
            return self.bucket

    bucket = FakeBucket()
    client = types.SimpleNamespace(storage=FakeStorage(bucket))
    monkeypatch.setattr(workspace_files, "STORAGE_BACKEND", "supabase")
    monkeypatch.setattr(workspace_files, "get_supabase_client", lambda: client)

    with pytest.raises(WorkspaceFileError, match="integrity check failed"):
        workspace_files.store_uploaded_pdf(
            types.SimpleNamespace(getvalue=lambda: b"%PDF-1.4 test"),
            document_id="document-1",
        )

    assert bucket.removed == [bucket.path]


def test_missing_cloud_pdf_is_reported_as_not_found(monkeypatch):
    class FakeBucket:
        def download(self, path):
            raise StorageApiError("Object not found", "NotFound", 404)

    class FakeStorage:
        def from_(self, name):
            return FakeBucket()

    client = types.SimpleNamespace(storage=FakeStorage())
    monkeypatch.setattr(workspace_files, "STORAGE_BACKEND", "supabase")
    monkeypatch.setattr(workspace_files, "get_supabase_client", lambda: client)

    file_id = hashlib.sha256(b"%PDF-1.4 missing").hexdigest()
    assert workspace_files.read_stored_pdf(
        file_id,
        document_id="document-1",
    ) is None


def test_flashcard_rpc_failure_is_reported_as_workspace_error(monkeypatch):
    class FakeClient:
        def rpc(self, name, payload):
            assert name == "save_flashcard_deck"
            assert payload["card_records"]
            return self

        def execute(self):
            raise httpx.ConnectError("synthetic connection failure")

    monkeypatch.setattr(
        supabase_workspace_store,
        "get_supabase_client",
        lambda: FakeClient(),
    )

    with pytest.raises(WorkspaceStoreError, match="could not save"):
        supabase_workspace_store.save_flashcard_deck(
            document_id="doc-1",
            source_name="notes.pdf",
            cards=[{"question": "Q?", "answer": "A."}],
        )
