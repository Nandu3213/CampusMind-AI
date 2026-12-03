"""
Embedding Generation Module
============================

Provides a singleton-style accessor for the FastEmbed model used
throughout the application.

Design Decisions:
- **all-MiniLM-L6-v2**: 384-dimensional embeddings, ~80 MB model,
  runs on CPU in <1 s per batch.  Excellent quality-to-size ratio.
- **Singleton pattern**: The model is heavy to load, so we cache it
  at module level and reuse across the app lifetime.
- **FastEmbed ONNX runtime**: Avoids importing PyTorch while retaining
  the LangChain `embed_documents` / `embed_query` interface.
- No API key required — everything runs locally.
"""

import logging
from functools import lru_cache

from fastembed import TextEmbedding
from langchain_core.embeddings import Embeddings

from config import EMBEDDING_MODEL_NAME

logger = logging.getLogger(__name__)


class FastEmbedAdapter(Embeddings):
    """Adapt FastEmbed's generator API to LangChain's embedding interface."""

    def __init__(self, model_name: str) -> None:
        self._model = TextEmbedding(
            model_name=model_name,
            providers=["CPUExecutionProvider"],
        )

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [
            vector.tolist()
            for vector in self._model.embed(texts, batch_size=64)
        ]

    def embed_query(self, text: str) -> list[float]:
        return next(
            self._model.query_embed(text, batch_size=64)
        ).tolist()


@lru_cache(maxsize=1)
def get_embedding_model(
    model_name: str = EMBEDDING_MODEL_NAME,
) -> FastEmbedAdapter:
    """
    Return a cached FastEmbed model instance.

    The ONNX model is downloaded on first call (if not already cached)
    and reused on subsequent calls.

    Parameters
    ----------
    model_name : str
        HuggingFace model identifier.

    Returns
    -------
    FastEmbedAdapter
        LangChain-compatible embedding model.
    """
    logger.info("Loading embedding model: %s", model_name)

    embeddings = FastEmbedAdapter(model_name)

    logger.info("Embedding model loaded successfully.")
    return embeddings


def embed_texts(texts: list[str], model_name: str = EMBEDDING_MODEL_NAME) -> list[list[float]]:
    """
    Generate embeddings for a list of texts.

    This is a convenience wrapper around the model's ``embed_documents``
    method.  For single queries, use ``embed_query`` on the model directly.

    Parameters
    ----------
    texts : list[str]
        Texts to embed.
    model_name : str
        HuggingFace model identifier.

    Returns
    -------
    list[list[float]]
        List of embedding vectors (each is a list of floats).
    """
    if not texts:
        logger.warning("embed_texts called with empty list.")
        return []

    model = get_embedding_model(model_name)
    embeddings = model.embed_documents(texts)

    logger.info("Generated embeddings for %d texts (dim=%d).", len(texts), len(embeddings[0]))
    return embeddings
