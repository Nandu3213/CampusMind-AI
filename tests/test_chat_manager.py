"""
Unit tests for the chat history manager.

Uses plain dicts instead of st.session_state so tests
run without a Streamlit server.
"""

import pytest
from modules.chat_manager import (
    initialize_history,
    add_user_message,
    add_assistant_message,
    get_history,
    get_history_for_llm,
    clear_history,
    get_message_count,
)


@pytest.fixture
def session():
    """Fresh session state dict."""
    return {}


class TestInitializeHistory:
    def test_creates_empty_list(self, session):
        initialize_history(session)
        assert session["chat_history"] == []

    def test_idempotent(self, session):
        session["chat_history"] = [{"role": "user", "content": "hi", "sources": None}]
        initialize_history(session)
        assert len(session["chat_history"]) == 1  # not reset


class TestAddMessages:
    def test_add_user_message(self, session):
        add_user_message(session, "Hello")
        history = get_history(session)
        assert len(history) == 1
        assert history[0]["role"] == "user"
        assert history[0]["content"] == "Hello"

    def test_add_assistant_message(self, session):
        sources = [{"source": "test.pdf", "page": 1, "preview": "..."}]
        add_assistant_message(session, "Answer", sources=sources)
        history = get_history(session)
        assert len(history) == 1
        assert history[0]["role"] == "assistant"
        assert history[0]["sources"] == sources

    def test_conversation_order(self, session):
        add_user_message(session, "Q1")
        add_assistant_message(session, "A1")
        add_user_message(session, "Q2")
        add_assistant_message(session, "A2")

        history = get_history(session)
        roles = [m["role"] for m in history]
        assert roles == ["user", "assistant", "user", "assistant"]


class TestGetHistoryForLLM:
    def test_strips_sources(self, session):
        add_user_message(session, "Q")
        add_assistant_message(session, "A", sources=[{"source": "x.pdf"}])

        llm_history = get_history_for_llm(session)
        for msg in llm_history:
            assert "sources" not in msg

    def test_limits_turns(self, session):
        for i in range(20):
            add_user_message(session, f"Q{i}")
            add_assistant_message(session, f"A{i}")

        llm_history = get_history_for_llm(session, max_turns=3)
        assert len(llm_history) == 6  # 3 turns × 2 messages


class TestClearHistory:
    def test_clears_all(self, session):
        add_user_message(session, "Q")
        add_assistant_message(session, "A")
        clear_history(session)
        assert get_history(session) == []


class TestMessageCount:
    def test_count(self, session):
        assert get_message_count(session) == 0
        add_user_message(session, "Q")
        assert get_message_count(session) == 1
        add_assistant_message(session, "A")
        assert get_message_count(session) == 2
