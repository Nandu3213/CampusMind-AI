from unittest.mock import patch
import logging

from langchain_core.documents import Document
from streamlit.testing.v1 import AppTest

UPLOAD_SCRIPT = """
import streamlit as st
from types import SimpleNamespace
from ui.sidebar import _initialize_sidebar_state, _process_uploads, _render_upload_statuses

_initialize_sidebar_state()
if not st.session_state.get("batch_processed"):
    _process_uploads([
        SimpleNamespace(name=r"..\\\\private\\\\admissions.pdf"),
        SimpleNamespace(name="exams.pdf"),
        SimpleNamespace(name="admissions-copy.pdf"),
    ])
    st.session_state.batch_processed = True
_render_upload_statuses()
"""

INVALID_UPLOAD_SCRIPT = """
import streamlit as st
from types import SimpleNamespace
from ui.sidebar import _initialize_sidebar_state, _process_uploads, _render_upload_statuses

_initialize_sidebar_state()
_process_uploads([SimpleNamespace(name="notes.txt")])
_render_upload_statuses()
"""

SINGLE_UPLOAD_SCRIPT = """
import streamlit as st
from types import SimpleNamespace
from ui.sidebar import _initialize_sidebar_state, _process_uploads, _render_upload_statuses

_initialize_sidebar_state()
_process_uploads([SimpleNamespace(name="single.pdf")])
_render_upload_statuses()
"""

ERROR_UPLOAD_SCRIPT = """
import streamlit as st
from types import SimpleNamespace
from ui.sidebar import _initialize_sidebar_state, _process_uploads, _render_upload_statuses

_initialize_sidebar_state()
_process_uploads([SimpleNamespace(name="empty.pdf")])
_render_upload_statuses()
"""

SECRET_SENTINEL = "SYNTHETIC_UPLOAD_SECRET_DO_NOT_LOG"


def _page(source, doc_hash):
    return Document(
        page_content=f"Content for {source}",
        metadata={
            "source": source,
            "page": 1,
            "total_pages": 1,
            "doc_hash": doc_hash,
        },
    )


def test_batch_upload_retains_duplicate_warning_and_counts_unique_files():
    existing_hashes = set()

    def extract(uploaded_file, source_name):
        doc_hash = "admissions" if "admissions" in source_name else "exams"
        return [_page(source_name, doc_hash)]

    def add_documents(chunks):
        doc_hash = chunks[0].metadata["doc_hash"]
        if doc_hash in existing_hashes:
            return 0
        existing_hashes.add(doc_hash)
        return len(chunks)

    with (
        patch("ui.sidebar.extract_text_from_pdf", side_effect=extract) as extract_pdf,
        patch("ui.sidebar.add_documents", side_effect=add_documents),
        patch("ui.sidebar.store_uploaded_pdf", return_value="a" * 64),
    ):
        app = AppTest.from_string(UPLOAD_SCRIPT).run()
        app.run()

    assert not app.exception
    statuses = app.session_state["last_upload_status"]
    assert [status["level"] for status in statuses] == [
        "success",
        "success",
        "warning",
    ]
    assert statuses[0]["name"] == "admissions.pdf"
    assert app.session_state["last_upload_summary"]["added_files"] == 2
    assert app.session_state["last_upload_summary"]["duplicate_files"] == 1
    assert len(existing_hashes) == 2
    assert any("already in the knowledge base" in str(item.value) for item in app.warning)
    assert extract_pdf.call_args_list[0].kwargs["source_name"] == "admissions.pdf"


def test_upload_rejects_non_pdf_extension_before_processing():
    with patch("ui.sidebar.extract_text_from_pdf") as extract_pdf:
        app = AppTest.from_string(INVALID_UPLOAD_SCRIPT).run()

    assert not app.exception
    assert extract_pdf.call_count == 0
    assert app.session_state["last_upload_status"][0]["level"] == "error"
    assert any("Only PDF files" in str(item.value) for item in app.error)


def test_single_pdf_upload_gets_a_persistent_success_status():
    with (
        patch("ui.sidebar.extract_text_from_pdf", return_value=[_page("single.pdf", "single")]),
        patch("ui.sidebar.add_documents", return_value=2),
        patch("ui.sidebar.store_uploaded_pdf", return_value="b" * 64),
    ):
        app = AppTest.from_string(SINGLE_UPLOAD_SCRIPT).run()
        app.run()

    assert not app.exception
    assert app.session_state["last_upload_status"] == [{
        "name": "single.pdf",
        "level": "success",
        "message": "Added 2 chunk(s).",
    }]
    assert app.session_state["last_upload_summary"]["added_files"] == 1


def test_upload_exception_details_are_hidden_from_ui_and_logs(caplog):
    protected_error = type("FileNotDecryptedError", (Exception,), {})(SECRET_SENTINEL)
    with (
        patch("ui.sidebar.extract_text_from_pdf", side_effect=protected_error),
        patch("ui.sidebar.add_documents") as add_documents,
        caplog.at_level(logging.ERROR, logger="ui.sidebar"),
    ):
        app = AppTest.from_string(ERROR_UPLOAD_SCRIPT).run()

    assert not app.exception
    assert SECRET_SENTINEL not in "\n".join(
        str(element.value)
        for command in ("error", "warning", "success", "text")
        for element in app.get(command)
    )
    assert SECRET_SENTINEL not in caplog.text
    assert "password-protected" in app.error[0].value
    add_documents.assert_not_called()
