"""
Unit tests for the vector store module.

Uses a temporary directory for ChromaDB so tests don't pollute
the production database.
"""

import pytest
from unittest.mock import MagicMock, patch
from langchain_core.documents import Document

from modules import vector_store


# ── Fixtures ─────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def use_temp_chroma(tmp_path, monkeypatch):
    """Redirect ChromaDB to a temp directory and use a unique collection."""
    chroma_dir = (tmp_path / "chroma").resolve()
    assert chroma_dir.is_relative_to(tmp_path.resolve())
    monkeypatch.setattr(vector_store, "CHROMA_DB_DIR", chroma_dir)
    chroma_dir.mkdir()
    # Use a unique collection name per test to avoid cross-contamination
    yield


def _make_chunks(source: str = "test.pdf", doc_hash: str = "hash123", n: int = 3):
    """Create sample chunked documents."""
    return [
        Document(
            page_content=f"Chunk {i} from {source}",
            metadata={
                "source": source,
                "page": i + 1,
                "total_pages": n,
                "doc_hash": doc_hash,
                "chunk_index": i,
            },
        )
        for i in range(n)
    ]


# ── Tests ────────────────────────────────────────────────────────────

class TestAddAndSearch:
    """Tests for adding documents and searching."""

    def test_add_and_search_round_trip(self):
        """Added documents should be retrievable by similarity search."""
        chunks = _make_chunks(source="admissions.pdf")
        collection = "test_round_trip"

        added = vector_store.add_documents(chunks, collection_name=collection)
        assert added == 3

        results = vector_store.search(
            "Chunk 0", top_k=1, collection_name=collection
        )
        assert len(results) >= 1
        assert "admissions.pdf" in results[0].metadata["source"]

    def test_deduplication(self):
        """Adding the same documents twice should not create duplicates."""
        chunks = _make_chunks(doc_hash="same_hash")
        collection = "test_dedup"

        added_first = vector_store.add_documents(chunks, collection_name=collection)
        added_second = vector_store.add_documents(chunks, collection_name=collection)

        assert added_first == 3
        assert added_second == 0  # all skipped

    def test_different_hashes_both_added(self):
        """Documents with different hashes should both be stored."""
        chunks_a = _make_chunks(source="a.pdf", doc_hash="hash_a")
        chunks_b = _make_chunks(source="b.pdf", doc_hash="hash_b")
        collection = "test_multi"

        vector_store.add_documents(chunks_a, collection_name=collection)
        vector_store.add_documents(chunks_b, collection_name=collection)

        docs = vector_store.list_documents(collection_name=collection)
        assert len(docs) == 2

    def test_empty_input(self):
        """Adding empty list should return 0."""
        result = vector_store.add_documents([], collection_name="test_empty")
        assert result == 0

    def test_search_filters_candidates_outside_measured_relevance_band(self, monkeypatch):
        """Keep measured borderline matches and abstain on the nearest unrelated score."""
        relevant = Document(page_content="Agile values", metadata={"source": "agile.pdf"})
        unrelated = Document(page_content="Admission deadlines", metadata={"source": "admissions.pdf"})
        store = MagicMock()
        store.similarity_search_with_score.return_value = [
            (relevant, 1.136),
            (unrelated, 1.296),
        ]
        monkeypatch.setattr(vector_store, "get_vector_store", lambda *_args: store)

        results = vector_store.search("What is the principle?")

        assert results == [relevant]

    def test_search_scopes_candidates_to_selected_document(self, monkeypatch):
        relevant = Document(
            page_content="Agile values",
            metadata={"source": "agile.pdf", "doc_hash": "agile-hash"},
        )
        store = MagicMock()
        store.similarity_search_with_score.return_value = [(relevant, 0.4)]
        monkeypatch.setattr(vector_store, "get_vector_store", lambda *_args: store)

        results = vector_store.search(
            "What is Agile?",
            doc_hash="agile-hash",
        )

        assert results == [relevant]
        assert store.similarity_search_with_score.call_args.kwargs["filter"] == {
            "doc_hash": "agile-hash"
        }

    def test_scoped_search_rejects_an_empty_document_hash(self):
        with pytest.raises(ValueError, match="doc_hash must be non-empty"):
            vector_store.search("What is Agile?", doc_hash=" ")

    def test_scoped_search_returns_only_selected_document_chunks(self):
        collection = "test_document_scoped_search"
        selected = [
            Document(
                page_content=f"Agile principle {index}: iterative delivery and feedback.",
                metadata={
                    "source": "agile.pdf",
                    "page": index + 1,
                    "doc_hash": "agile-hash",
                    "chunk_index": index,
                },
            )
            for index in range(2)
        ]
        other = [
            Document(
                page_content=f"Admissions deadline {index}: application dates and fees.",
                metadata={
                    "source": "admissions.pdf",
                    "page": index + 1,
                    "doc_hash": "admissions-hash",
                    "chunk_index": index,
                },
            )
            for index in range(2)
        ]
        vector_store.add_documents(selected + other, collection_name=collection)

        results = vector_store.search(
            "Generate important exam questions from my uploaded PDFs.",
            top_k=10,
            collection_name=collection,
            exam_mode=True,
            doc_hash="agile-hash",
        )

        assert results
        assert {document.metadata["doc_hash"] for document in results} == {"agile-hash"}


class TestListDocuments:
    """Tests for listing stored documents."""

    def test_list_after_add(self):
        """Should list documents with correct metadata."""
        chunks = _make_chunks(source="handbook.pdf", doc_hash="hb_hash", n=5)
        collection = "test_list"

        vector_store.add_documents(chunks, collection_name=collection)
        docs = vector_store.list_documents(collection_name=collection)

        assert len(docs) == 1
        assert docs[0]["source"] == "handbook.pdf"
        assert docs[0]["chunk_count"] == 5

    def test_list_empty_store(self):
        """Empty store should return empty list."""
        docs = vector_store.list_documents(collection_name="test_empty_list")
        assert docs == []


class TestDeleteDocument:
    """Tests for document deletion."""

    def test_delete_removes_all_chunks(self):
        """Deleting a doc should remove all its chunks."""
        chunks = _make_chunks(source="old.pdf", doc_hash="old_hash", n=4)
        collection = "test_delete"

        vector_store.add_documents(chunks, collection_name=collection)
        deleted = vector_store.delete_document("old_hash", collection_name=collection)

        assert deleted == 4
        docs = vector_store.list_documents(collection_name=collection)
        assert len(docs) == 0

    def test_delete_only_target(self):
        """Deleting one doc should not affect others."""
        chunks_a = _make_chunks(source="keep.pdf", doc_hash="keep")
        chunks_b = _make_chunks(source="remove.pdf", doc_hash="remove")
        collection = "test_selective_delete"

        vector_store.add_documents(chunks_a, collection_name=collection)
        vector_store.add_documents(chunks_b, collection_name=collection)

        vector_store.delete_document("remove", collection_name=collection)

        docs = vector_store.list_documents(collection_name=collection)
        assert len(docs) == 1
        assert docs[0]["source"] == "keep.pdf"
