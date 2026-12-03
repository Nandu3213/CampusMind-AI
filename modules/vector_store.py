"""
Vector Store Module
===================

Manages ChromaDB for storing and retrieving document chunk embeddings.

Design Decisions:
- **Persistent storage**: ChromaDB writes to ``data/chroma_db/`` so the
  index survives app restarts.  No external DB server needed.
- **Deduplication by doc_hash**: Before adding documents, we check if
  chunks with the same ``doc_hash`` already exist.  This prevents
  duplicate ingestion when users re-upload a file.
- **LangChain Chroma wrapper**: Gives us a ``as_retriever()`` interface
  that plugs directly into LangChain retrieval chains.
- **Metadata filtering**: ``list_documents()`` and ``delete_document()``
  operate on source file names, so the UI can show / manage uploads.
"""

import logging
import hashlib
import json
from typing import Any

import httpx
from langchain_core.documents import Document
from langchain_chroma import Chroma
from postgrest.exceptions import APIError

from config import (
    CHROMA_DB_DIR,
    CHROMA_COLLECTION_NAME,
    RETRIEVAL_MAX_DISTANCE,
    RETRIEVAL_TOP_K,
    STORAGE_BACKEND,
)
from modules.exam_prep import (
    build_exam_retrieval_queries,
    is_document_wide_exam_request,
    is_exam_prep_query,
)
from modules.embeddings import get_embedding_model
from modules.supabase_client import get_supabase_client

logger = logging.getLogger(__name__)

# Measured on the existing 43-chunk collection: the closest unrelated query
# was 1.296, while the most distant borderline/ambiguous query was 1.136.
# Keep broad document-wide prompts within a bounded LLM context.
EXAM_RETRIEVAL_MAX_CHUNKS = 50


class SupabaseVectorStore:
    """Chroma-compatible operations backed by PostgreSQL and pgvector."""

    def __init__(self) -> None:
        self._client = get_supabase_client()
        self._embeddings = get_embedding_model()
        self._collection = self

    @staticmethod
    def _metadata(document: Document) -> dict[str, Any]:
        metadata = dict(document.metadata)
        metadata.setdefault("source", "Unknown")
        metadata.setdefault("page", 0)
        metadata.setdefault("total_pages", 0)
        metadata.setdefault("doc_hash", "")
        metadata.setdefault("chunk_index", 0)
        return metadata

    @staticmethod
    def _chunk_id(document: Document) -> str:
        metadata = SupabaseVectorStore._metadata(document)
        stable_key = "\0".join((
            str(metadata["doc_hash"]),
            str(metadata["page"]),
            str(metadata["chunk_index"]),
            document.page_content,
        ))
        return hashlib.sha256(stable_key.encode("utf-8")).hexdigest()

    def add_documents(self, documents: list[Document]) -> list[str]:
        if not documents:
            return []
        groups: dict[str, list[Document]] = {}
        for document in documents:
            metadata = self._metadata(document)
            document_id = str(metadata["doc_hash"])
            if not document_id:
                raise ValueError("Every stored chunk must have a document hash.")
            groups.setdefault(document_id, []).append(document)

        written = 0
        try:
            for document_id, chunks in groups.items():
                metadata = self._metadata(chunks[0])
                vectors = self._embeddings.embed_documents(
                    [chunk.page_content for chunk in chunks]
                )
                records = []
                for chunk, vector in zip(chunks, vectors):
                    chunk_metadata = self._metadata(chunk)
                    records.append({
                        "id": self._chunk_id(chunk),
                        "source_name": str(chunk_metadata["source"]),
                        "page": int(chunk_metadata["page"]),
                        "total_pages": int(chunk_metadata["total_pages"]),
                        "chunk_index": int(chunk_metadata["chunk_index"]),
                        "content": chunk.page_content,
                        "embedding": vector,
                        "metadata": chunk_metadata,
                    })
                response = self._client.rpc(
                    "upsert_document_chunks",
                    {
                        "document_record": {
                            "id": document_id,
                            "source_name": str(metadata["source"]),
                            "status": "processed",
                            "total_pages": int(metadata["total_pages"]),
                            "chunk_count": len(chunks),
                            "metadata": {"doc_hash": document_id},
                        },
                        "chunk_records": records,
                    },
                ).execute()
                written += int(response.data or 0)
        except (APIError, httpx.HTTPError) as error:
            raise RuntimeError("Supabase vector storage failed.") from error
        return [self._chunk_id(document) for document in documents[:written]]

    def get(
        self,
        include: list[str] | None = None,
        where: dict[str, Any] | None = None,
    ) -> dict[str, list[Any]]:
        requested = set(include or [])
        query = self._client.table("document_chunks").select(
            "id,document_id,source_name,page,total_pages,chunk_index,content,metadata"
        )
        if where and "doc_hash" in where:
            query = query.eq("document_id", where["doc_hash"])
        rows = []
        start = 0
        while True:
            try:
                response = query.range(start, start + 999).execute()
            except (APIError, httpx.HTTPError) as error:
                raise RuntimeError("Supabase vector read failed.") from error
            page_rows = response.data or []
            rows.extend(page_rows)
            if len(page_rows) < 1000:
                break
            start += 1000
        result: dict[str, list[Any]] = {"ids": [row["id"] for row in rows]}
        if "documents" in requested:
            result["documents"] = [row["content"] for row in rows]
        if "metadatas" in requested:
            result["metadatas"] = [self._row_metadata(row) for row in rows]
        if "embeddings" in requested:
            result["embeddings"] = []
            raise ValueError(
                "Embedding export is restricted to the explicit migration utility."
            )
        return result

    @staticmethod
    def _row_metadata(row: dict[str, Any]) -> dict[str, Any]:
        metadata = row.get("metadata") or {}
        if isinstance(metadata, str):
            metadata = json.loads(metadata)
        return {
            **metadata,
            "source": row["source_name"],
            "page": row["page"],
            "total_pages": row["total_pages"],
            "doc_hash": row["document_id"],
            "chunk_index": row["chunk_index"],
        }

    def similarity_search_with_score(
        self,
        query: str,
        k: int = 5,
        filter: dict[str, Any] | None = None,
    ) -> list[tuple[Document, float]]:
        embedding = self._embeddings.embed_query(query)
        filter_document_id = filter.get("doc_hash") if filter else None
        try:
            response = self._client.rpc(
                "search_document_chunks",
                {
                    "query_embedding": embedding,
                    "match_count": k,
                    "filter_document_id": filter_document_id,
                    "max_distance": RETRIEVAL_MAX_DISTANCE,
                },
            ).execute()
        except (APIError, httpx.HTTPError) as error:
            raise RuntimeError("Supabase vector search failed.") from error
        return [
            (
                Document(
                    page_content=row["content"],
                    metadata={
                        **(row.get("metadata") or {}),
                        "source": row["source_name"],
                        "page": row["page"],
                        "total_pages": (row.get("metadata") or {}).get("total_pages", 0),
                        "doc_hash": row["document_id"],
                        "chunk_index": row["chunk_index"],
                    },
                ),
                float(row["distance"]),
            )
            for row in (response.data or [])
        ]

    def delete(self, ids: list[str]) -> None:
        if not ids:
            return
        try:
            self._client.table("document_chunks").delete().in_("id", ids).execute()
        except (APIError, httpx.HTTPError) as error:
            raise RuntimeError("Supabase vector deletion failed.") from error

    def delete_collection(self, collection_name: str) -> None:
        try:
            self._client.table("document_chunks").delete().neq("id", "").execute()
            self._client.table("documents").delete().neq("id", "").execute()
        except (APIError, httpx.HTTPError) as error:
            raise RuntimeError("Supabase vector collection deletion failed.") from error


def get_vector_store(
    collection_name: str = CHROMA_COLLECTION_NAME,
) -> Chroma | SupabaseVectorStore:
    """
    Return the persistent ChromaDB vector store instance.

    Parameters
    ----------
    collection_name : str
        Name of the ChromaDB collection.

    Returns
    -------
    Chroma
        A LangChain Chroma wrapper backed by persistent storage.
    """
    if STORAGE_BACKEND == "supabase":
        return SupabaseVectorStore()
    embeddings = get_embedding_model()

    vector_store = Chroma(
        collection_name=collection_name,
        embedding_function=embeddings,
        persist_directory=str(CHROMA_DB_DIR),
    )

    logger.info(
        "Vector store ready (collection=%s, dir=%s).",
        collection_name,
        CHROMA_DB_DIR,
    )
    return vector_store


def add_documents(
    documents: list[Document],
    collection_name: str = CHROMA_COLLECTION_NAME,
) -> int:
    """
    Add document chunks to the vector store with deduplication.

    If chunks with the same ``doc_hash`` already exist in the
    collection, they are skipped to prevent duplicates.

    Parameters
    ----------
    documents : list[Document]
        Chunked documents to store (output of ``text_chunker.chunk_documents``).
    collection_name : str
        ChromaDB collection name.

    Returns
    -------
    int
        Number of new chunks actually added.
    """
    if not documents:
        logger.warning("add_documents called with empty list.")
        return 0

    store = get_vector_store(collection_name)

    # ── Deduplicate ──────────────────────────────────────────────────
    existing_hashes = set()
    try:
        existing = store.get(include=["metadatas"])
        if existing and existing.get("metadatas"):
            existing_hashes = {
                m.get("doc_hash") for m in existing["metadatas"] if m
            }
    except Exception:
        if STORAGE_BACKEND == "supabase":
            raise
        logger.debug("Could not check existing hashes (new collection?).")

    new_docs = [
        doc for doc in documents
        if doc.metadata.get("doc_hash") not in existing_hashes
    ]

    if not new_docs:
        logger.info("All documents already exist in the store. Skipping.")
        return 0

    # ── Add to store ─────────────────────────────────────────────────
    store.add_documents(new_docs)

    logger.info(
        "Added %d new chunks to collection '%s' (skipped %d duplicates).",
        len(new_docs),
        collection_name,
        len(documents) - len(new_docs),
    )
    return len(new_docs)


def search(
    query: str,
    top_k: int = RETRIEVAL_TOP_K,
    collection_name: str = CHROMA_COLLECTION_NAME,
    exam_mode: bool = False,
    doc_hash: str | None = None,
) -> list[Document]:
    """
    Perform similarity search over the vector store.

    Parameters
    ----------
    query : str
        The user's question.
    top_k : int
        Number of most-similar chunks to return.
    collection_name : str
        ChromaDB collection name.
    exam_mode : bool
        Treat an otherwise unclassified chat message as exam preparation.
    doc_hash : str | None
        Restrict retrieval to chunks from one uploaded document.

    Returns
    -------
    list[Document]
        Relevant chunks. Document-wide exam requests include up to the configured
        context limit; other searches retain the existing scored top-k behavior.
    """
    if doc_hash is not None and not doc_hash.strip():
        raise ValueError("doc_hash must be non-empty when provided.")

    store = get_vector_store(collection_name)
    search_filter = {"doc_hash": doc_hash} if doc_hash is not None else None
    filter_kwargs = {"filter": search_filter} if search_filter else {}
    get_filter_kwargs = {"where": search_filter} if search_filter else {}

    if is_exam_prep_query(query, exam_mode=exam_mode):
        if is_document_wide_exam_request(query, exam_mode=exam_mode):
            stored = store.get(
                include=["documents", "metadatas"],
                **get_filter_kwargs,
            )
            texts = stored.get("documents") or []
            metadatas = stored.get("metadatas") or []
            documents = [
                Document(page_content=text, metadata=metadata or {})
                for text, metadata in zip(texts, metadatas)
                if text
            ]

            if len(documents) <= EXAM_RETRIEVAL_MAX_CHUNKS:
                documents.sort(key=_document_order_key)
                logger.info(
                    "Exam search loaded %d chunks across the uploaded documents.",
                    len(documents),
                )
                return documents

            candidates_by_key = {}
            candidate_k = min(
                len(documents),
                max(EXAM_RETRIEVAL_MAX_CHUNKS, top_k * 4),
            )
            for expanded_query in build_exam_retrieval_queries(
                query,
                exam_mode=exam_mode,
            ):
                for document, distance in store.similarity_search_with_score(
                    expanded_query,
                    k=candidate_k,
                    **filter_kwargs,
                ):
                    key = _document_key(document)
                    previous = candidates_by_key.get(key)
                    if previous is None or distance < previous[0]:
                        candidates_by_key[key] = (distance, document)

            selected = sorted(
                candidates_by_key.values(),
                key=lambda item: (item[0], _document_order_key(item[1])),
            )[:EXAM_RETRIEVAL_MAX_CHUNKS]
            logger.info(
                "Broad exam search selected %d chunks from %d candidates.",
                len(selected),
                len(candidates_by_key),
            )
            return [document for _, document in selected]

        candidates_by_key = {}
        candidate_k = max(top_k, top_k * 2)
        for expanded_query in build_exam_retrieval_queries(
            query,
            exam_mode=exam_mode,
        ):
            for document, distance in store.similarity_search_with_score(
                expanded_query,
                k=candidate_k,
                **filter_kwargs,
            ):
                if distance > RETRIEVAL_MAX_DISTANCE:
                    continue
                key = _document_key(document)
                previous = candidates_by_key.get(key)
                if previous is None or distance < previous[0]:
                    candidates_by_key[key] = (distance, document)

        result_limit = max(top_k, top_k * 3)
        selected = sorted(
            candidates_by_key.values(),
            key=lambda item: (item[0], _document_order_key(item[1])),
        )[:result_limit]
        logger.info(
            "Topic-specific exam search retained %d chunks within the relevance cutoff.",
            len(selected),
        )
        return [document for _, document in selected]

    candidates = store.similarity_search_with_score(
        query,
        k=top_k,
        **filter_kwargs,
    )
    results = [
        document
        for document, distance in candidates
        if distance <= RETRIEVAL_MAX_DISTANCE
    ]

    logger.info(
        "Search retained %d of %d candidates within the relevance cutoff.",
        len(results),
        len(candidates),
    )
    return results


def _document_key(document: Document) -> tuple:
    metadata = document.metadata
    return (
        metadata.get("source"),
        metadata.get("doc_hash"),
        metadata.get("page"),
        metadata.get("chunk_index"),
        document.page_content,
    )


def _document_order_key(document: Document) -> tuple:
    metadata = document.metadata
    try:
        page = int(metadata.get("page", 0))
    except (TypeError, ValueError):
        page = 0
    try:
        chunk_index = int(metadata.get("chunk_index", 0))
    except (TypeError, ValueError):
        chunk_index = 0
    return (str(metadata.get("source", "")).casefold(), page, chunk_index)


def list_documents(
    collection_name: str = CHROMA_COLLECTION_NAME,
) -> list[dict]:
    """
    List all unique source documents in the vector store.

    Returns
    -------
    list[dict]
        Each dict has: source, doc_hash, chunk_count, total_pages.
    """
    store = get_vector_store(collection_name)

    try:
        existing = store.get(include=["metadatas"])
    except Exception:
        if STORAGE_BACKEND == "supabase":
            raise
        return []

    if not existing or not existing.get("metadatas"):
        return []

    # Group by doc_hash
    docs_map: dict[str, dict] = {}
    for meta in existing["metadatas"]:
        if not meta:
            continue
        doc_hash = meta.get("doc_hash", "unknown")
        if doc_hash not in docs_map:
            docs_map[doc_hash] = {
                "source": meta.get("source", "Unknown"),
                "doc_hash": doc_hash,
                "total_pages": meta.get("total_pages", 0),
                "chunk_count": 0,
            }
        docs_map[doc_hash]["chunk_count"] += 1

    result = list(docs_map.values())
    logger.info("Listed %d unique documents in the store.", len(result))
    return result


def delete_document(
    doc_hash: str,
    collection_name: str = CHROMA_COLLECTION_NAME,
) -> int:
    """
    Delete all chunks belonging to a specific document.

    Parameters
    ----------
    doc_hash : str
        The hash identifying the document to remove.
    collection_name : str
        ChromaDB collection name.

    Returns
    -------
    int
        Number of chunks deleted.
    """
    store = get_vector_store(collection_name)

    try:
        existing = store.get(include=["metadatas"])
    except Exception:
        if STORAGE_BACKEND == "supabase":
            raise
        return 0

    if not existing or not existing.get("ids"):
        return 0

    ids_to_delete = []
    for id_, meta in zip(existing["ids"], existing["metadatas"]):
        if meta and meta.get("doc_hash") == doc_hash:
            ids_to_delete.append(id_)

    if ids_to_delete:
        store._collection.delete(ids=ids_to_delete)
        logger.info(
            "Deleted %d chunks for doc_hash=%s.", len(ids_to_delete), doc_hash[:8]
        )

    return len(ids_to_delete)


def clear_all(collection_name: str = CHROMA_COLLECTION_NAME) -> None:
    """Delete the entire collection."""
    store = get_vector_store(collection_name)
    if STORAGE_BACKEND == "supabase":
        store.delete_collection(collection_name)
        return
    try:
        store._client.delete_collection(collection_name)
        logger.info("Cleared collection '%s'.", collection_name)
    except Exception as error:
        logger.warning(
            "Could not clear collection (error_type=%s).",
            type(error).__name__,
        )
