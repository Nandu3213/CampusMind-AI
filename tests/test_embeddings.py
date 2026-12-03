"""
Unit tests for the embedding generation module.

Note: These tests load the FastEmbed ONNX model, so the first run may
download the model. Subsequent runs use the local cache.
"""

import numpy as np
import pytest
from modules.embeddings import get_embedding_model, embed_texts


class TestGetEmbeddingModel:
    """Tests for model loading."""

    def test_returns_embedding_instance(self):
        """Should return an object with LangChain's embedding methods."""
        model = get_embedding_model()
        assert hasattr(model, "embed_documents")
        assert hasattr(model, "embed_query")

    def test_singleton_behaviour(self):
        """Calling twice should return the exact same object."""
        model_a = get_embedding_model()
        model_b = get_embedding_model()
        assert model_a is model_b


class TestEmbedTexts:
    """Tests for text embedding."""

    def test_single_text(self):
        """Should return a list with one vector."""
        result = embed_texts(["Hello world"])
        assert len(result) == 1
        assert isinstance(result[0], list)
        assert len(result[0]) == 384  # MiniLM-L6-v2 dimension
        assert np.isfinite(result[0]).all()
        assert np.linalg.norm(result[0]) == pytest.approx(1.0, abs=1e-6)

    def test_query_and_document_embeddings_match(self):
        """The model uses the same embedding path for queries and documents."""
        model = get_embedding_model()
        text = "The college application deadline is June 1."

        query = model.embed_query(text)
        document = model.embed_documents([text])[0]

        assert len(query) == len(document) == 384
        assert query == pytest.approx(document, abs=1e-7)

    def test_multiple_texts(self):
        """Should return one vector per input text."""
        texts = ["First", "Second", "Third"]
        result = embed_texts(texts)
        assert len(result) == 3

    def test_empty_input(self):
        """Empty input should return empty output."""
        result = embed_texts([])
        assert result == []

    def test_similar_texts_closer_than_dissimilar(self):
        """Semantically similar texts should have higher cosine similarity."""
        vecs = embed_texts([
            "What are the admission requirements?",
            "Tell me about admission criteria",
            "The weather is sunny today",
        ])

        # Cosine similarity (vectors are already normalized)
        sim_similar = np.dot(vecs[0], vecs[1])
        sim_different = np.dot(vecs[0], vecs[2])

        assert sim_similar > sim_different
