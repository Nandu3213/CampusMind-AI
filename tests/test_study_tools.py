import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from langchain_core.documents import Document

from modules import llm_chain, study_tools
from modules.exam_prep import is_document_wide_exam_request


SOURCE_DOC = Document(
    page_content="Agile work is iterative and uses feedback to improve a product.",
    metadata={"source": "AGILE UNIT-I.pdf", "page": 2, "doc_hash": "agile-hash"},
)


def _quiz_payload(count=5, citation_source="AGILE UNIT-I.pdf"):
    return {
        "questions": [
            {
                "question": f"Which statement describes Agile? ({index})",
                "options": [
                    "Iterative work",
                    "Fixed one-pass delivery",
                    "No feedback",
                    "No planning",
                ],
                "correct_index": 0,
                "explanation": "The excerpt describes iterative work and feedback.",
                "evidence": "Agile work is iterative and uses feedback to improve a product.",
                "sources": [{"source": citation_source, "page": 2}],
            }
            for index in range(count)
        ]
    }


def _flashcard_payload(count=5):
    return {
        "flashcards": [
            {
                "question": f"What does Agile use? ({index})",
                "answer": "Iteration and feedback.",
                "evidence": "Agile work is iterative and uses feedback to improve a product.",
                "sources": [{"source": "AGILE UNIT-I.pdf", "page": 2}],
            }
            for index in range(count)
        ]
    }


def _mock_generation(monkeypatch, payload):
    llm = MagicMock()
    llm.invoke.return_value = SimpleNamespace(content=json.dumps(payload))
    monkeypatch.setattr(llm_chain, "get_llm", lambda: llm)
    return llm


def test_quiz_generation_uses_scoped_exam_retrieval_and_validates_citations(
    monkeypatch,
):
    llm = _mock_generation(monkeypatch, _quiz_payload())
    search_calls = []

    def fake_search(query, **kwargs):
        search_calls.append((query, kwargs))
        return [SOURCE_DOC]

    monkeypatch.setattr(study_tools, "search", fake_search)

    questions = study_tools.create_quiz("agile-hash", 5)

    assert len(questions) == 5
    assert len(questions[0]["options"]) == 4
    assert questions[0]["correct_index"] == 0
    assert questions[0]["source_pages"] == [
        {"source": "AGILE UNIT-I.pdf", "page": "2"}
    ]
    assert search_calls[0][1]["exam_mode"] is True
    assert search_calls[0][1]["doc_hash"] == "agile-hash"
    assert is_document_wide_exam_request(search_calls[0][0], exam_mode=True)
    llm.invoke.assert_called_once()


def test_flashcards_are_generated_from_selected_document_context(monkeypatch):
    _mock_generation(monkeypatch, _flashcard_payload())
    calls = []
    monkeypatch.setattr(
        study_tools,
        "search",
        lambda query, **kwargs: calls.append((query, kwargs)) or [SOURCE_DOC],
    )

    cards = study_tools.create_flashcards("agile-hash", 5)

    assert len(cards) == 5
    assert cards[0]["answer"] == "Iteration and feedback."
    assert cards[0]["source_pages"][0]["source"] == "AGILE UNIT-I.pdf"
    assert calls[0][1]["doc_hash"] == "agile-hash"
    assert calls[0][1]["exam_mode"] is True
    assert is_document_wide_exam_request(calls[0][0], exam_mode=True)


def test_insufficient_document_context_abstains_without_calling_gemini(monkeypatch):
    llm = _mock_generation(monkeypatch, _quiz_payload())
    monkeypatch.setattr(study_tools, "search", lambda *_args, **_kwargs: [])

    with pytest.raises(llm_chain.StudyContentError, match="No relevant text"):
        study_tools.create_quiz("agile-hash", 5)

    llm.invoke.assert_not_called()


def test_structured_generation_rejects_unverified_source_citations(monkeypatch):
    _mock_generation(monkeypatch, _quiz_payload(citation_source="invented.pdf"))

    with pytest.raises(llm_chain.StudyContentError, match="validated against"):
        llm_chain.generate_quiz_questions([SOURCE_DOC], 5)


def test_structured_generation_rejects_evidence_not_in_the_cited_excerpt(monkeypatch):
    payload = _quiz_payload()
    payload["questions"][0]["evidence"] = "A quote that is not in this PDF."
    _mock_generation(monkeypatch, payload)

    with pytest.raises(llm_chain.StudyContentError, match="verified against"):
        llm_chain.generate_quiz_questions([SOURCE_DOC], 5)


def test_structured_generation_rejects_duplicate_or_missing_options(monkeypatch):
    payload = _quiz_payload()
    payload["questions"][0]["options"][3] = payload["questions"][0]["options"][0]
    _mock_generation(monkeypatch, payload)

    with pytest.raises(llm_chain.StudyContentError, match="could not be validated"):
        llm_chain.generate_quiz_questions([SOURCE_DOC], 5)


def test_quiz_generation_rejects_unsupported_size():
    with pytest.raises(ValueError, match="5, 10, or 15"):
        llm_chain.generate_quiz_questions([SOURCE_DOC], 6)
