from unittest.mock import MagicMock, patch

import pytest
from langchain_core.documents import Document
from streamlit.testing.v1 import AppTest

from modules import vector_store
from modules.exam_prep import (
    EXAM_PREP_ACTIONS,
    build_exam_retrieval_queries,
    build_exam_task_instructions,
    get_exam_intents,
    has_explicit_exam_topic,
    is_document_wide_exam_request,
    normalize_exam_query,
)


EXAM_UI_SCRIPT = """
from ui.exam_prep import render_exam_prep_actions
from ui.chat_interface import render_chat_interface

render_exam_prep_actions()
render_chat_interface()
"""

INSUFFICIENT_CHAT_SCRIPT = """
import streamlit as st
from modules.chat_manager import initialize_history
from ui.chat_interface import _handle_user_input

initialize_history(st.session_state)
_handle_user_input("Generate exam questions about the weather.")
"""

ACTIVE_EXAM_TEXT_SCRIPT = """
import streamlit as st
from ui.chat_interface import render_chat_interface

st.session_state["study_mode_hint"] = "exam_prep"
st.session_state["pending_home_query"] = "give imp qutions based on pdf"
render_chat_interface()
"""


def _document(text: str, source: str, page: int) -> Document:
    return Document(
        page_content=text,
        metadata={"source": source, "page": page, "doc_hash": source},
    )


@pytest.mark.parametrize(
    ("action_key", "expected_intent"),
    [
        ("exam_questions", "important_questions"),
        ("exam_revision_checklist", "revision_checklist"),
        ("exam_key_concepts", "key_concepts"),
        ("exam_topic_wise", "topic_wise"),
    ],
)
def test_exam_actions_are_document_wide_and_have_matching_intents(
    action_key, expected_intent
):
    action = next(item for item in EXAM_PREP_ACTIONS if item["key"] == action_key)

    assert expected_intent in get_exam_intents(action["query"])
    assert is_document_wide_exam_request(action["query"])
    assert not has_explicit_exam_topic(action["query"])


def test_subject_specific_exam_queries_keep_the_subject_during_expansion():
    query = "Give imp qutions about Agile."

    assert has_explicit_exam_topic(query)
    assert not is_document_wide_exam_request(query)
    variants = build_exam_retrieval_queries(query)
    assert len(variants) > 1
    assert all("agile" in variant.casefold() for variant in variants)
    assert all("important questions" in variant.casefold() for variant in variants)


@pytest.mark.parametrize(
    ("query", "expected_intent"),
    [
        ("give important questions", "important_questions"),
        ("give imp questions", "important_questions"),
        ("give imp qutions", "important_questions"),
        ("important questions from PDF", "important_questions"),
        ("prepare questions for my exam", "important_questions"),
        ("give key topics", "key_topics"),
        ("make revision notes", "revision_notes"),
    ],
)
def test_natural_exam_phrase_variants_are_recognized(query, expected_intent):
    intents = get_exam_intents(query)

    assert expected_intent in intents
    assert is_document_wide_exam_request(query)


def test_exam_normalization_only_corrects_intent_terms_and_preserves_subject():
    original = "give imp qutions based on Agile PDF"

    normalized = normalize_exam_query(original)

    assert "important questions" in normalized.casefold()
    assert "Agile PDF" in normalized
    assert "qutions" not in normalized.casefold()


def test_exam_task_instructions_are_grounded_and_format_specific():
    questions = build_exam_task_instructions(
        "Generate important short-answer and long-answer exam questions topic-wise."
    )
    checklist = build_exam_task_instructions(
        "Create a numbered exam revision checklist from my uploaded documents."
    )
    concepts = build_exam_task_instructions(
        "List key concepts to study for an exam from my documents."
    )

    assert "short-answer questions" in questions
    assert "long-answer questions" in questions
    assert "grouped under" in questions
    assert "numbered revision checklist" in checklist
    assert "brief, simple explanation" in concepts
    for instructions in (questions, checklist, concepts):
        assert "Use only facts supported" in instructions
        assert "[Source: filename.pdf, Page X]" in instructions
        assert "do not fill the gap with outside knowledge" in instructions


def test_broad_exam_search_uses_all_chunks_from_multiple_documents(monkeypatch):
    first = _document("Agile values and principles", "agile.pdf", 3)
    second = _document("Admission requirements and deadlines", "admissions.pdf", 1)
    store = MagicMock()
    store.get.return_value = {
        "documents": [second.page_content, first.page_content],
        "metadatas": [second.metadata, first.metadata],
    }
    monkeypatch.setattr(vector_store, "get_vector_store", lambda *_args: store)

    results = vector_store.search(
        "Create a numbered exam revision checklist from my uploaded documents."
    )

    assert {doc.metadata["source"] for doc in results} == {
        "agile.pdf",
        "admissions.pdf",
    }
    assert {doc.metadata["page"] for doc in results} == {1, 3}
    assert results == sorted(
        results,
        key=lambda doc: (doc.metadata["source"].casefold(), doc.metadata["page"]),
    )
    store.similarity_search_with_score.assert_not_called()


def test_requested_typo_uses_exam_retrieval_and_returns_available_pdf_chunks(monkeypatch):
    agile = _document("Agile values and principles", "agile.pdf", 3)
    store = MagicMock()
    store.get.return_value = {
        "documents": [agile.page_content],
        "metadatas": [agile.metadata],
    }
    monkeypatch.setattr(vector_store, "get_vector_store", lambda *_args: store)

    results = vector_store.search("give imp qutions based on pdf")

    assert results == [agile]
    store.get.assert_called_once_with(include=["documents", "metadatas"])
    store.similarity_search_with_score.assert_not_called()


def test_active_exam_mode_routes_uncategorized_free_text_to_exam_retrieval(monkeypatch):
    agile = _document("Agile values and principles", "agile.pdf", 3)
    store = MagicMock()
    store.get.return_value = {
        "documents": [agile.page_content],
        "metadatas": [agile.metadata],
    }
    monkeypatch.setattr(vector_store, "get_vector_store", lambda *_args: store)

    results = vector_store.search("What should I study?", exam_mode=True)

    assert results == [agile]
    store.get.assert_called_once_with(include=["documents", "metadatas"])
    store.similarity_search_with_score.assert_not_called()


def test_subject_exam_search_expands_deduplicates_and_keeps_cutoff(monkeypatch):
    relevant = _document("Agile principles", "agile.pdf", 2)
    borderline = _document("Agile team practices", "agile.pdf", 4)
    rejected = _document("Weather forecast", "weather.pdf", 1)
    store = MagicMock()
    store.similarity_search_with_score.side_effect = [
        [(relevant, 0.8), (rejected, 1.21)],
        [(relevant, 0.7)],
        [(borderline, 1.19)],
        [(rejected, 1.5)],
    ]
    monkeypatch.setattr(vector_store, "get_vector_store", lambda *_args: store)

    results = vector_store.search("Generate important exam questions about Agile.")

    assert results == [relevant, borderline]
    assert store.similarity_search_with_score.call_count == 4
    for call in store.similarity_search_with_score.call_args_list:
        assert "agile" in call.args[0].casefold()
        assert call.kwargs["k"] == 10


def test_unrelated_subject_exam_query_abstains(monkeypatch):
    unrelated = _document("Agile values and practices", "agile.pdf", 2)
    store = MagicMock()
    store.similarity_search_with_score.side_effect = [
        [(unrelated, 1.55)],
        [(unrelated, 1.4)],
        [(unrelated, 1.6)],
        [(unrelated, 1.3)],
    ]
    monkeypatch.setattr(vector_store, "get_vector_store", lambda *_args: store)

    results = vector_store.search("Generate exam questions about the weather.")

    assert results == []


@pytest.mark.parametrize("action", EXAM_PREP_ACTIONS, ids=lambda item: item["key"])
def test_exam_prep_buttons_route_into_the_existing_chat_rag(action):
    documents = [_document("Supported study content", "notes.pdf", 5)]
    with (
        patch(
            "ui.chat_interface.list_documents",
            return_value=[{"source": "notes.pdf"}],
        ),
        patch("ui.chat_interface.search", return_value=documents) as search,
        patch(
            "ui.chat_interface.generate_answer",
            return_value="Grounded answer [Source: notes.pdf, Page 5]",
        ) as generate,
    ):
        app = AppTest.from_string(EXAM_UI_SCRIPT).run(timeout=10)
        assert not app.exception

        app.button(key=action["key"]).click().run(timeout=10)

    assert not app.exception
    assert search.call_args.args[0] == action["query"]
    assert generate.call_args.kwargs["query"] == action["query"]
    assert any("Grounded answer" in str(item.value) for item in app.markdown)
    assert any(
        "notes.pdf" in str(item.value) and "Page 5" in str(item.value)
        for item in app.html
    )


def test_unrelated_exam_request_explains_missing_material_without_generating():
    with (
        patch(
            "ui.chat_interface.list_documents",
            return_value=[{"source": "agile.pdf"}],
        ),
        patch("ui.chat_interface.search", return_value=[]),
        patch("ui.chat_interface.generate_answer") as generate,
    ):
        app = AppTest.from_string(INSUFFICIENT_CHAT_SCRIPT).run(timeout=10)

    assert not app.exception
    assert any(
        "requested topic or supporting details were not found" in str(item.value)
        for item in app.info
    )
    assert any("Try a topic covered by your PDFs" in str(item.value) for item in app.info)
    generate.assert_not_called()


def test_exam_query_instructions_are_included_in_the_llm_system_prompt():
    mock_llm = MagicMock()
    mock_llm.invoke.return_value = MagicMock(
        content="1. Supported concept [Source: agile.pdf, Page 2]"
    )
    docs = [_document("Agile principles", "agile.pdf", 2)]

    with patch("modules.llm_chain.get_llm", return_value=mock_llm):
        from modules.llm_chain import generate_answer

        generate_answer(
            "Create a numbered exam revision checklist from my documents.",
            docs,
        )

    system_message = mock_llm.invoke.call_args.args[0][0]
    assert "numbered revision checklist" in system_message.content
    assert "[Source: agile.pdf, Page 2]" in system_message.content


def test_active_exam_mode_free_text_reaches_retrieval_and_mocked_gemini():
    source = "AGILE UNIT-I.pdf"
    documents = [_document("Agile values and principles", source, 7)]
    response_text = (
        "### Important exam questions\n"
        "1. What are the Agile values? [Source: AGILE UNIT-I.pdf, Page 7]"
    )
    mock_llm = MagicMock()
    mock_llm.invoke.return_value = MagicMock(content=response_text)

    with (
        patch(
            "ui.chat_interface.list_documents",
            return_value=[{"source": source}],
        ),
        patch("ui.chat_interface.search", return_value=documents) as search,
        patch("modules.llm_chain.get_llm", return_value=mock_llm),
    ):
        app = AppTest.from_string(ACTIVE_EXAM_TEXT_SCRIPT).run(timeout=10)

    assert not app.exception
    search.assert_called_once_with(
        "give imp qutions based on pdf",
        exam_mode=True,
    )
    mock_llm.invoke.assert_called_once()
    messages = mock_llm.invoke.call_args.args[0]
    assert messages[0].content.find("important questions grouped") >= 0
    assert f"[Source: {source}, Page 7]" in messages[0].content
    assert messages[1].content == "give important questions based on pdf"
    assert any(response_text in str(item.value) for item in app.markdown)
    assert any(
        source in str(item.value) and "Page 7" in str(item.value)
        for item in app.html
    )

