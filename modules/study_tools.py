"""Document-scoped retrieval and grounded content generation for study tools."""

from __future__ import annotations

from modules.llm_chain import generate_flashcards, generate_quiz_questions
from modules.vector_store import search


def _retrieve_document_context(doc_hash: str, purpose: str):
    if not isinstance(doc_hash, str) or not doc_hash.strip():
        raise ValueError("A document must be selected.")
    return search(
        purpose,
        top_k=12,
        exam_mode=True,
        doc_hash=doc_hash,
    )


def create_quiz(doc_hash: str, question_count: int) -> list[dict]:
    """Retrieve exam-specific chunks from one selected document and build a quiz."""
    documents = _retrieve_document_context(
        doc_hash,
        "Generate important exam questions from my uploaded PDFs.",
    )
    return generate_quiz_questions(documents, question_count)


def create_flashcards(doc_hash: str, card_count: int = 10) -> list[dict]:
    """Retrieve study chunks from one selected document and build flashcards."""
    documents = _retrieve_document_context(
        doc_hash,
        "Generate important exam questions from my uploaded PDFs.",
    )
    return generate_flashcards(documents, card_count)
