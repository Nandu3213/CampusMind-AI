"""
Text Chunking Module
====================

Splits extracted page-level Documents into smaller, semantically
meaningful chunks suitable for embedding and retrieval.

Design Decisions:
- RecursiveCharacterTextSplitter: Tries to split at paragraph breaks
  (\\n\\n), then sentences (\\n), then word boundaries (" ").  This
  keeps semantic units together better than fixed-size slicing.
- Chunk size 1000 / overlap 200: A good balance for college documents —
  large enough to capture a full paragraph, small enough for precise
  retrieval.  Both values are configurable via config.py / .env.
- Metadata propagation: Every chunk inherits source, page, total_pages,
  and doc_hash from its parent Document.  An additional "chunk_index"
  field is added so we can reconstruct ordering if needed.
"""

import logging
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from config import CHUNK_SIZE, CHUNK_OVERLAP

logger = logging.getLogger(__name__)


def create_text_splitter(
    chunk_size: int = CHUNK_SIZE,
    chunk_overlap: int = CHUNK_OVERLAP,
) -> RecursiveCharacterTextSplitter:
    """
    Create a configured text splitter instance.

    Parameters
    ----------
    chunk_size : int
        Maximum characters per chunk.
    chunk_overlap : int
        Overlap characters between consecutive chunks.

    Returns
    -------
    RecursiveCharacterTextSplitter
    """
    return RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
        length_function=len,
        is_separator_regex=False,
    )


def chunk_documents(
    documents: list[Document],
    chunk_size: int = CHUNK_SIZE,
    chunk_overlap: int = CHUNK_OVERLAP,
) -> list[Document]:
    """
    Split a list of Documents into smaller chunks, preserving metadata.

    Each output chunk inherits the metadata from its parent document
    and gains an additional ``chunk_index`` field (0-based within that
    parent).

    Parameters
    ----------
    documents : list[Document]
        Typically the output of ``pdf_extractor.extract_text_from_pdf``.
    chunk_size : int
        Maximum characters per chunk.
    chunk_overlap : int
        Overlap characters between consecutive chunks.

    Returns
    -------
    list[Document]
        The chunked documents, ready for embedding.
    """
    if not documents:
        logger.warning("chunk_documents called with empty document list.")
        return []

    splitter = create_text_splitter(chunk_size, chunk_overlap)

    all_chunks: list[Document] = []

    for doc in documents:
        splits = splitter.split_text(doc.page_content)

        for idx, chunk_text in enumerate(splits):
            chunk_doc = Document(
                page_content=chunk_text,
                metadata={
                    **doc.metadata,
                    "chunk_index": idx,
                },
            )
            all_chunks.append(chunk_doc)

    logger.info(
        "Chunked %d documents into %d chunks (size=%d, overlap=%d)",
        len(documents),
        len(all_chunks),
        chunk_size,
        chunk_overlap,
    )
    return all_chunks
