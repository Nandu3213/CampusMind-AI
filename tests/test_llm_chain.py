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
    StudyContentError,
    format_context,
    format_history,
    get_sources_from_docs,
    generate_answer,
    generate_quiz_questions,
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
    def test_configures_finite_http_timeout_and_disables_sdk_retries(self):
        with (
            patch("modules.llm_chain.GOOGLE_API_KEY", "fake_key"),
            patch("modules.llm_chain.LLM_REQUEST_TIMEOUT_SECONDS", 17.5),
            patch("modules.llm_chain.ChatGoogleGenerativeAI") as model_factory,
        ):
            from modules.llm_chain import get_llm

            get_llm()

        assert model_factory.call_args.kwargs["max_retries"] == 0
        assert model_factory.call_args.kwargs["timeout"] == 17.5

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
        prompt = "SECRET_USER_PROMPT_DO_NOT_LOG"
        document_text = "SECRET_DOCUMENT_CONTENT_DO_NOT_LOG"

        with patch("modules.llm_chain.get_llm", return_value=mock_llm):
            with caplog.at_level(logging.INFO, logger="modules.llm_chain"):
                answer = generate_answer(prompt, [_make_doc(document_text)])

        assert answer == SECRET_SENTINEL
        assert SECRET_SENTINEL not in caplog.text
        assert prompt not in caplog.text
        assert document_text not in caplog.text

    @pytest.mark.parametrize("content", ["", " \t\n"])
    def test_empty_normal_response_raises_safe_error(self, content):
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content=content)

        with (
            patch("modules.llm_chain.get_llm", return_value=mock_llm),
            pytest.raises(LLMProviderError) as raised,
        ):
            generate_answer("What is Agile?", [_make_doc("Agile context")])

        assert raised.value.category == "empty_response"
        assert "empty response" in raised.value.user_message

    @pytest.mark.parametrize(
        ("content", "expected"),
        [
            ("Plain text answer", "Plain text answer"),
            (
                [
                    {"type": "text", "text": "First part"},
                    {"type": "image", "image_url": "ignored"},
                    "Second part",
                ],
                "First part\nSecond part",
            ),
        ],
    )
    def test_extracts_supported_normal_response_content(self, content, expected):
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content=content)

        with patch("modules.llm_chain.get_llm", return_value=mock_llm):
            assert generate_answer("Question", [_make_doc("Context")]) == expected

    def test_retries_transient_504_after_provider_retry_hint(self):
        gateway_timeout = RuntimeError("504 GATEWAY_TIMEOUT")
        gateway_timeout.code = 504
        gateway_timeout.response = SimpleNamespace(
            headers={"retry-after": "4"}
        )
        mock_llm = MagicMock()
        mock_llm.invoke.side_effect = [
            gateway_timeout,
            MagicMock(content="Recovered answer"),
        ]

        with (
            patch("modules.llm_chain.get_llm", return_value=mock_llm),
            patch("modules.llm_chain.time.sleep") as sleep,
        ):
            answer = generate_answer("Question", [_make_doc("Context")])

        assert answer == "Recovered answer"
        assert mock_llm.invoke.call_count == 2
        sleep.assert_called_once_with(4)

    def test_504_failure_stops_after_bounded_attempts(self):
        gateway_timeout = RuntimeError("504 GATEWAY_TIMEOUT")
        gateway_timeout.code = 504
        mock_llm = MagicMock()
        mock_llm.invoke.side_effect = gateway_timeout

        with (
            patch("modules.llm_chain.get_llm", return_value=mock_llm),
            patch("modules.llm_chain.time.sleep"),
            pytest.raises(LLMProviderError) as raised,
        ):
            generate_answer("Question", [_make_doc("Context")])

        assert raised.value.category == "timeout"
        assert mock_llm.invoke.call_count == 3

    @pytest.mark.parametrize("content", ["", " \t\n", "not valid JSON"])
    def test_empty_or_malformed_structured_response_raises_safe_error(self, content):
        response = MagicMock(content=content)

        with (
            patch("modules.llm_chain._invoke_llm_safely", return_value=response),
            pytest.raises(StudyContentError),
        ):
            generate_quiz_questions(
                [_make_doc("Agile uses iteration.", source="guide.pdf", page=1)],
                5,
            )

    def test_retries_transient_503_with_exponential_backoff(self, caplog):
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
            caplog.at_level(logging.INFO, logger="modules.llm_chain"),
        ):
            answer = generate_answer(
                "SECRET_USER_PROMPT_DO_NOT_LOG",
                [_make_doc("Agile context")],
            )

        assert answer == "Recovered answer"
        assert mock_llm.invoke.call_count == 3
        assert [call.args[0] for call in sleep.call_args_list] == [1, 2]
        assert "attempts=3" in caplog.text
        assert "retry_delay_seconds=1.00" in caplog.text
        assert "SECRET_USER_PROMPT_DO_NOT_LOG" not in caplog.text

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

    def test_long_retry_hint_skips_retry_and_shows_temporary_busy(self):
        rate_limited = RuntimeError("503 UNAVAILABLE")
        rate_limited.code = 503
        rate_limited.details = {"error": {"details": [{"retryDelay": "60s"}]}}
        mock_llm = MagicMock()
        mock_llm.invoke.side_effect = rate_limited

        with (
            patch("modules.llm_chain.get_llm", return_value=mock_llm),
            patch("modules.llm_chain.time.monotonic", return_value=0),
            patch("modules.llm_chain.time.sleep") as sleep,
            pytest.raises(LLMProviderError) as raised,
        ):
            generate_answer("What is Agile?", [_make_doc("Agile context")])

        assert raised.value.category == "overloaded"
        assert "temporarily busy" in raised.value.user_message
        mock_llm.invoke.assert_called_once()
        sleep.assert_not_called()

    def test_retry_delays_and_attempts_share_the_30_second_budget(self):
        clock = [0.0]
        first_error = RuntimeError("503 UNAVAILABLE")
        first_error.code = 503
        first_error.details = {"error": {"details": [{"retryDelay": "15s"}]}}
        second_error = RuntimeError("503 UNAVAILABLE")
        second_error.code = 503
        second_error.details = {"error": {"details": [{"retryDelay": "6s"}]}}
        errors = iter((first_error, second_error))
        mock_llm = MagicMock()

        def invoke(*args, **kwargs):
            clock[0] += 10 if mock_llm.invoke.call_count == 1 else 4
            raise next(errors)

        mock_llm.invoke.side_effect = invoke

        with (
            patch("modules.llm_chain.get_llm", return_value=mock_llm),
            patch("modules.llm_chain.time.monotonic", side_effect=lambda: clock[0]),
            patch(
                "modules.llm_chain.time.sleep",
                side_effect=lambda delay: clock.__setitem__(0, clock[0] + delay),
            ) as sleep,
            pytest.raises(LLMProviderError) as raised,
        ):
            generate_answer("What is Agile?", [_make_doc("Agile context")])

        assert raised.value.category == "overloaded"
        assert mock_llm.invoke.call_count == 2
        sleep.assert_called_once_with(15)
        assert mock_llm.invoke.call_args_list[0].kwargs["timeout"] == 30
        assert mock_llm.invoke.call_args_list[1].kwargs["timeout"] == 5
        assert clock[0] == 29
