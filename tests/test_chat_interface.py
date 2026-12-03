import logging
from unittest.mock import patch

from langchain_core.documents import Document
from streamlit.testing.v1 import AppTest

SECRET_SENTINEL = "SYNTHETIC_PROVIDER_SECRET_DO_NOT_DISPLAY"
CHAT_SCRIPT = """
import streamlit as st
from modules.chat_manager import initialize_history
from ui.chat_interface import _handle_user_input

initialize_history(st.session_state)
_handle_user_input("What is Agile?")
"""

EMPTY_QUESTION_SCRIPT = """
import streamlit as st
from modules.chat_manager import initialize_history
from ui.chat_interface import _handle_user_input

initialize_history(st.session_state)
_handle_user_input("   ")
"""

MULTI_QUESTION_SCRIPT = """
import streamlit as st
from modules.chat_manager import initialize_history
from ui.chat_interface import _handle_user_input

initialize_history(st.session_state)
_handle_user_input("What is Agile?")
_handle_user_input("Explain this in detail: " + ("long question " * 100))
"""


def _rendered_text(app):
    commands = ("error", "info", "warning", "caption", "markdown", "text")
    return "\n".join(
        str(element.value)
        for command in commands
        for element in app.get(command)
    )


def test_provider_exception_sentinel_is_hidden_from_ui_and_logs(caplog):
    documents = [Document(page_content="Agile context", metadata={"source": "agile.pdf", "page": 1})]
    with (
        patch("ui.chat_interface.list_documents", return_value=[{"source": "agile.pdf"}]),
        patch("ui.chat_interface.search", return_value=documents),
        patch(
            "ui.chat_interface.generate_answer",
            side_effect=RuntimeError(SECRET_SENTINEL),
        ),
        caplog.at_level(logging.ERROR, logger="ui.chat_interface"),
    ):
        app = AppTest.from_string(CHAT_SCRIPT).run()

    assert not app.exception
    assert SECRET_SENTINEL not in _rendered_text(app)
    assert SECRET_SENTINEL not in caplog.text
    assert any("couldn't search the documents" in str(item.value) for item in app.error)


def test_chat_abstains_without_calling_llm_for_irrelevant_query():
    with (
        patch("ui.chat_interface.list_documents", return_value=[{"source": "agile.pdf"}]),
        patch("ui.chat_interface.search", return_value=[]),
        patch("ui.chat_interface.generate_answer") as generate,
    ):
        app = AppTest.from_string(CHAT_SCRIPT).run()

    assert not app.exception
    assert any("don't have enough information" in str(item.value) for item in app.info)
    generate.assert_not_called()


def test_empty_question_is_ignored():
    with (
        patch("ui.chat_interface.list_documents") as list_docs,
        patch("ui.chat_interface.search") as search,
        patch("ui.chat_interface.generate_answer") as generate,
    ):
        app = AppTest.from_string(EMPTY_QUESTION_SCRIPT).run()

    assert not app.exception
    assert app.session_state["chat_history"] == []
    assert any("Please enter a question" in str(item.value) for item in app.info)
    list_docs.assert_not_called()
    search.assert_not_called()
    generate.assert_not_called()


def test_multiple_and_long_questions_preserve_chat_history():
    documents = [Document(page_content="Agile context", metadata={"source": "agile.pdf", "page": 2})]
    with (
        patch("ui.chat_interface.list_documents", return_value=[{"source": "agile.pdf"}]),
        patch("ui.chat_interface.search", return_value=documents),
        patch(
            "ui.chat_interface.generate_answer",
            side_effect=["First answer", "Second answer"],
        ) as generate,
    ):
        app = AppTest.from_string(MULTI_QUESTION_SCRIPT).run()

    assert not app.exception
    history = app.session_state["chat_history"]
    assert [message["role"] for message in history] == [
        "user",
        "assistant",
        "user",
        "assistant",
    ]
    assert history[1]["content"] == "First answer"
    assert history[3]["content"] == "Second answer"
    second_history = generate.call_args_list[1].kwargs["chat_history"]
    assert second_history[-2]["content"] == "First answer"
    assert len(second_history[-1]["content"]) > 1000
