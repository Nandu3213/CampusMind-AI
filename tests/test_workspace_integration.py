from unittest.mock import patch

from langchain_core.documents import Document
from streamlit.testing.v1 import AppTest

from modules import workspace_store


EXAM_CHAT_SCRIPT = """
import streamlit as st
from ui.chat_interface import render_chat_interface

st.session_state["study_mode_hint"] = "exam_prep"
st.session_state["pending_home_query"] = "give imp qutions based on pdf"
render_chat_interface()
"""

NORMAL_CHAT_SCRIPT = """
import streamlit as st
from modules.chat_manager import initialize_history
from ui.chat_interface import _handle_user_input

initialize_history(st.session_state)
_handle_user_input("What is Agile?")
"""


def _doc():
    return Document(
        page_content="Agile values support iterative development.",
        metadata={
            "source": "AGILE UNIT-I.pdf",
            "page": 7,
            "doc_hash": "agile-hash",
            "chunk_index": 0,
        },
    )


def test_exam_question_and_mocked_answer_are_persisted_with_citations():
    documents = [_doc()]
    answer = (
        "### Important exam questions\n"
        "1. What are Agile values? [Source: AGILE UNIT-I.pdf, Page 7]"
    )
    with (
        patch(
            "ui.chat_interface.list_documents",
            return_value=[{
                "source": "AGILE UNIT-I.pdf",
                "doc_hash": "agile-hash",
            }],
        ),
        patch("ui.chat_interface.search", return_value=documents) as search,
        patch("ui.chat_interface.generate_answer", return_value=answer) as generate,
    ):
        app = AppTest.from_string(EXAM_CHAT_SCRIPT).run(timeout=10)

    assert not app.exception
    search.assert_called_once_with(
        "give imp qutions based on pdf",
        exam_mode=True,
    )
    assert generate.call_args.kwargs["exam_mode"] is True
    questions = workspace_store.list_items(
        category="my_questions",
        db_path=workspace_store.WORKSPACE_DB_PATH,
    )
    outputs = workspace_store.list_items(
        category="exam_preparation",
        db_path=workspace_store.WORKSPACE_DB_PATH,
    )
    conversations = workspace_store.list_conversations(
        db_path=workspace_store.WORKSPACE_DB_PATH,
    )

    assert len(questions) == 1
    assert questions[0]["content"] == "give imp qutions based on pdf"
    assert questions[0]["document_ids"] == ["agile-hash"]
    assert len(outputs) == 1
    assert outputs[0]["title"] == "Agile Unit I - Important Exam Questions"
    assert outputs[0]["content"] == answer
    assert outputs[0]["page_references"][0]["page"] == 7
    assert outputs[0]["source_filenames"] == ["AGILE UNIT-I.pdf"]
    assert questions[0]["turn_id"] == outputs[0]["turn_id"]
    assert len(conversations) == 1


def test_failed_generation_saves_question_but_not_fake_answer():
    with (
        patch(
            "ui.chat_interface.list_documents",
            return_value=[{
                "source": "AGILE UNIT-I.pdf",
                "doc_hash": "agile-hash",
            }],
        ),
        patch("ui.chat_interface.search", return_value=[_doc()]),
        patch(
            "ui.chat_interface.generate_answer",
            side_effect=RuntimeError("provider sentinel"),
        ),
    ):
        app = AppTest.from_string(NORMAL_CHAT_SCRIPT).run(timeout=10)

    assert not app.exception
    questions = workspace_store.list_items(
        category="my_questions",
        db_path=workspace_store.WORKSPACE_DB_PATH,
    )
    assert len(questions) == 1
    assert questions[0]["content"] == "What is Agile?"
    assert workspace_store.list_items(
        category="ai_study_notes",
        db_path=workspace_store.WORKSPACE_DB_PATH,
    ) == []
    assert any("couldn't search the documents" in str(item.value) for item in app.error)
    assert "provider sentinel" not in "\n".join(str(item.value) for item in app.error)
