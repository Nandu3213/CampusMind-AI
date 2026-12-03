"""
Unit tests for the LLM chain module.

These tests verify prompt formatting and helper functions without
requiring a live API key.  The actual LLM call is tested separately
in integration tests.
"""

import logging
from types import SimpleNamespace
from unittest.mock import patch, MagicMock

import pytest
from langchain_core.documents import Document

from modules.llm_chain import (
    LLMProviderError,
    format_context,
    format_history,
    get_sources_from_docs,
    generate_answer,
)

SECRET_SENTINEL = "SYNTHETIC_GEMINI_SECRET_DO_NOT_LOG"


# ── Helpers ──────────────────────────────────────────────────────────

def _make_doc(text: str, source: str = "test.pdf", page: int = 1) -> Document:
    return Document(
        page_content=text,
        metadata={"source": source, "page": page},
    )


# ── Tests: format_context ───────────────────────────────────────────

class TestFormatContext:
    def test_empty_documents(self):
        result = format_context([])
        assert "No relevant documents" in result

    def test_single_document(self):
        docs = [_make_doc("Hello world", source="guide.pdf", page=3)]
        result = format_context(docs)
        assert "guide.pdf" in result
        assert "Page 3" in result
        assert "Hello world" in result

    def test_multiple_documents(self):
        docs = [
            _make_doc("First", source="a.pdf", page=1),
            _make_doc("Second", source="b.pdf", page=5),
        ]
        result = format_context(docs)
        assert "Chunk 1" in result
        assert "Chunk 2" in result
        assert "a.pdf" in result
        assert "b.pdf" in result


# ── Tests: format_history ───────────────────────────────────────────

class TestFormatHistory:
    def test_empty_history(self):
        result = format_history([])
        assert "No previous conversation" in result

    def test_basic_history(self):
        history = [
            {"role": "user", "content": "What is the fee?"},
            {"role": "assistant", "content": "The fee is $5000."},
        ]
        result = format_history(history)
        assert "User: What is the fee?" in result
        assert "Assistant: The fee is $5000." in result

    def test_max_turns_limit(self):
        history = [
            {"role": "user", "content": f"Q{i}"}
            for i in range(50)
        ]
        result = format_history(history, max_turns=3)
        # Should only have last 6 messages (3 turns × 2)
        lines = [l for l in result.split("\n") if l.strip()]
        assert len(lines) <= 6


# ── Tests: get_sources_from_docs ────────────────────────────────────

class TestGetSourcesFromDocs:
    def test_unique_sources(self):
        docs = [
            _make_doc("A", source="x.pdf", page=1),
            _make_doc("B", source="x.pdf", page=1),  # duplicate
            _make_doc("C", source="x.pdf", page=2),
        ]
        sources = get_sources_from_docs(docs)
        assert len(sources) == 2  # (x.pdf, 1) and (x.pdf, 2)

    def test_preview_truncation(self):
        long_text = "A" * 300
        docs = [_make_doc(long_text)]
        sources = get_sources_from_docs(docs)
        assert sources[0]["preview"].endswith("...")
        assert len(sources[0]["preview"]) < 300

    def test_empty_docs(self):
        assert get_sources_from_docs([]) == []


# ── Tests: generate_answer (mocked LLM) ─────────────────────────────

class TestGenerateAnswer:
    def test_disables_sdk_retries_for_single_controlled_retry_loop(self):
        with (
            patch("modules.llm_chain.GOOGLE_API_KEY", "fake_key"),
            patch("modules.llm_chain.ChatGoogleGenerativeAI") as model_factory,
        ):
            from modules.llm_chain import get_llm

            get_llm()

        assert model_factory.call_args.kwargs["max_retries"] == 1

    @patch("modules.llm_chain.get_llm")
    @patch("modules.llm_chain.GOOGLE_API_KEY", "fake_key")
    def test_calls_llm_and_returns_content(self, mock_get_llm):
        """Should invoke the LLM and return the response content."""
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(
            content="The admission fee is $5000. [Source: fees.pdf, Page 2]"
        )
        mock_get_llm.return_value = mock_llm

        docs = [_make_doc("Fee is $5000", source="fees.pdf", page=2)]
        answer = generate_answer("What is the fee?", docs)

        assert "5000" in answer
        mock_llm.invoke.assert_called_once()

    @patch("modules.llm_chain.GOOGLE_API_KEY", "")
    def test_raises_without_api_key(self):
        """Should raise ValueError if API key is not set."""
        with pytest.raises(ValueError, match="GOOGLE_API_KEY"):
            generate_answer("test", [])

    @pytest.mark.parametrize(
        ("error_type", "message", "category"),
        [
            ("Unauthenticated", SECRET_SENTINEL, "authentication"),
            ("BadRequest", f"API key not valid: {SECRET_SENTINEL}", "authentication"),
            ("ResourceExhausted", SECRET_SENTINEL, "quota"),
            ("TimeoutError", SECRET_SENTINEL, "timeout"),
            ("ConnectionError", SECRET_SENTINEL, "network"),
            ("RuntimeError", SECRET_SENTINEL, "unexpected"),
        ],
    )
    def test_provider_errors_are_redacted(self, error_type, message, category, caplog):
        error_class = type(error_type, (Exception,), {})
        provider_error = error_class(message)
        mock_llm = MagicMock()
        mock_llm.invoke.side_effect = provider_error

        with patch("modules.llm_chain.get_llm", return_value=mock_llm):
            with caplog.at_level(logging.ERROR, logger="modules.llm_chain"):
                with pytest.raises(LLMProviderError) as raised:
                    generate_answer("What is Agile?", [_make_doc("Agile context")])

        assert raised.value.category == category
        assert SECRET_SENTINEL not in str(raised.value)
        assert SECRET_SENTINEL not in caplog.text
        assert "error_type=" in caplog.text

    def test_provider_response_is_not_written_to_logs(self, caplog):
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content=SECRET_SENTINEL)

        with patch("modules.llm_chain.get_llm", return_value=mock_llm):
            with caplog.at_level(logging.INFO, logger="modules.llm_chain"):
                answer = generate_answer("What is Agile?", [_make_doc("Agile context")])

        assert answer == SECRET_SENTINEL
        assert SECRET_SENTINEL not in caplog.text

    def test_retries_transient_503_with_exponential_backoff(self):
        unavailable = RuntimeError("503 UNAVAILABLE")
        unavailable.code = 503
        mock_llm = MagicMock()
        mock_llm.invoke.side_effect = [
            unavailable,
            unavailable,
            MagicMock(content="Recovered answer"),
        ]

        with (
            patch("modules.llm_chain.get_llm", return_value=mock_llm),
            patch("modules.llm_chain.time.sleep") as sleep,
        ):
            answer = generate_answer("What is Agile?", [_make_doc("Agile context")])

        assert answer == "Recovered answer"
        assert mock_llm.invoke.call_count == 3
        assert [call.args[0] for call in sleep.call_args_list] == [1, 2]

    def test_retries_429_after_provider_retry_delay(self):
        rate_limited = RuntimeError("429 RESOURCE_EXHAUSTED")
        rate_limited.code = 429
        rate_limited.response = SimpleNamespace(headers={"retry-after": "9"})
        wrapped_error = RuntimeError("LangChain provider error")
        wrapped_error.__cause__ = rate_limited
        mock_llm = MagicMock()
        mock_llm.invoke.side_effect = [
            wrapped_error,
            MagicMock(content="Recovered answer"),
        ]

        with (
            patch("modules.llm_chain.get_llm", return_value=mock_llm),
            patch("modules.llm_chain.time.sleep") as sleep,
        ):
            answer = generate_answer("What is Agile?", [_make_doc("Agile context")])

        assert answer == "Recovered answer"
        assert mock_llm.invoke.call_count == 2
        sleep.assert_called_once_with(9)

    def test_quota_exhaustion_stops_after_bounded_attempts(self):
        rate_limited = RuntimeError("429 RESOURCE_EXHAUSTED")
        rate_limited.code = 429
        mock_llm = MagicMock()
        mock_llm.invoke.side_effect = rate_limited

        with (
            patch("modules.llm_chain.get_llm", return_value=mock_llm),
            patch("modules.llm_chain.time.sleep"),
            pytest.raises(LLMProviderError) as raised,
        ):
            generate_answer("What is Agile?", [_make_doc("Agile context")])

        assert raised.value.category == "quota"
        assert "quota" in raised.value.user_message
        assert mock_llm.invoke.call_count == 3

    def test_non_transient_provider_error_is_not_retried(self):
        bad_request = RuntimeError("400 INVALID_ARGUMENT")
        bad_request.code = 400
        mock_llm = MagicMock()
        mock_llm.invoke.side_effect = bad_request

        with (
            patch("modules.llm_chain.get_llm", return_value=mock_llm),
            patch("modules.llm_chain.time.sleep") as sleep,
            pytest.raises(LLMProviderError),
        ):
            generate_answer("What is Agile?", [_make_doc("Agile context")])

        mock_llm.invoke.assert_called_once()
        sleep.assert_not_called()

    def test_retry_delay_from_google_retry_info(self):
        error = RuntimeError("429 RESOURCE_EXHAUSTED")
        error.code = 429
        error.details = {
            "error": {
                "details": [
                    {
                        "@type": "type.googleapis.com/google.rpc.RetryInfo",
                        "retryDelay": "5.5s",
                    }
                ]
            }
        }

        from modules.llm_chain import _retry_delay

        assert _retry_delay(error, 1) == 5.5
