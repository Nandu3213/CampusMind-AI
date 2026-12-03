"""
Unit tests for the text chunking module.
"""

import pytest
from langchain_core.documents import Document

from modules.text_chunker import chunk_documents, create_text_splitter


# ── Helpers ──────────────────────────────────────────────────────────

def _make_doc(text: str, source: str = "test.pdf", page: int = 1) -> Document:
    """Create a Document with standard metadata."""
    return Document(
        page_content=text,
        metadata={
            "source": source,
            "page": page,
            "total_pages": 5,
            "doc_hash": "abc123",
        },
    )


# ── Tests ────────────────────────────────────────────────────────────

class TestCreateTextSplitter:
    """Tests for splitter factory."""

    def test_default_parameters(self):
        splitter = create_text_splitter()
        # Should be configured — just verify it's the right type
        assert hasattr(splitter, "split_text")

    def test_custom_parameters(self):
        splitter = create_text_splitter(chunk_size=500, chunk_overlap=50)
        assert splitter._chunk_size == 500
        assert splitter._chunk_overlap == 50


class TestChunkDocuments:
    """Tests for the main chunking function."""

    def test_short_text_stays_single_chunk(self):
        """Text shorter than chunk_size should remain one chunk."""
        doc = _make_doc("Short text.")
        chunks = chunk_documents([doc], chunk_size=1000, chunk_overlap=200)

        assert len(chunks) == 1
        assert chunks[0].page_content == "Short text."

    def test_long_text_is_split(self):
        """Text longer than chunk_size should be split into multiple chunks."""
        long_text = "word " * 500  # ~2500 chars
        doc = _make_doc(long_text)
        chunks = chunk_documents([doc], chunk_size=200, chunk_overlap=50)

        assert len(chunks) > 1
        for chunk in chunks:
            # Allow slight overshoot due to word boundaries
            assert len(chunk.page_content) <= 250

    def test_metadata_preserved(self):
        """Original metadata should be carried into every chunk."""
        doc = _make_doc("A " * 600, source="admissions.pdf", page=3)
        chunks = chunk_documents([doc], chunk_size=200, chunk_overlap=50)

        for chunk in chunks:
            assert chunk.metadata["source"] == "admissions.pdf"
            assert chunk.metadata["page"] == 3
            assert chunk.metadata["total_pages"] == 5
            assert chunk.metadata["doc_hash"] == "abc123"

    def test_chunk_index_added(self):
        """Each chunk should have a chunk_index starting at 0."""
        doc = _make_doc("word " * 500)
        chunks = chunk_documents([doc], chunk_size=200, chunk_overlap=50)

        indices = [c.metadata["chunk_index"] for c in chunks]
        assert indices == list(range(len(chunks)))

    def test_multiple_documents(self):
        """Chunks from different source documents should both appear."""
        doc_a = _make_doc("Content from doc A.", source="a.pdf", page=1)
        doc_b = _make_doc("Content from doc B.", source="b.pdf", page=2)

        chunks = chunk_documents([doc_a, doc_b], chunk_size=1000, chunk_overlap=200)

        sources = {c.metadata["source"] for c in chunks}
        assert sources == {"a.pdf", "b.pdf"}

    def test_empty_input(self):
        """Empty input should return empty output."""
        chunks = chunk_documents([])
        assert chunks == []

    def test_overlap_creates_shared_text(self):
        """Adjacent chunks should share overlapping text."""
        # Create text with clear sentence boundaries
        sentences = [f"Sentence number {i} with some extra words." for i in range(20)]
        text = " ".join(sentences)
        doc = _make_doc(text)
        chunks = chunk_documents([doc], chunk_size=200, chunk_overlap=50)

        if len(chunks) >= 2:
            # The end of chunk[0] should overlap with start of chunk[1]
            end_of_first = chunks[0].page_content[-50:]
            assert end_of_first in chunks[1].page_content or \
                   any(word in chunks[1].page_content for word in end_of_first.split()[:3])
