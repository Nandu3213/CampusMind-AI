"""
Sidebar — CampusMind AI Navigation & Document Manager
=====================================================

Handles workspace navigation, PDF uploads, ingestion pipeline
orchestration, and document listing / deletion.
"""

import html
import logging
import streamlit as st

from modules.pdf_extractor import extract_text_from_pdf
from modules.text_chunker import chunk_documents
from modules.vector_store import add_documents, list_documents, delete_document
from modules.workspace_files import WorkspaceFileError, store_uploaded_pdf
from modules.workspace_store import (
    WorkspaceStoreError,
    save_document_record,
    update_document_status,
)
from ui.components import render_sidebar_brand

logger = logging.getLogger(__name__)

NAV_ITEMS = [
    ("Home", ":material/home:", "nav_home"),
    ("Ask Your Notes", ":material/auto_awesome:", "nav_ask"),
    ("Subject Library", ":material/library_books:", "nav_library"),
    ("My Workspace", ":material/folder_open:", "nav_workspace"),
    ("Quiz Generator", ":material/quiz:", "nav_quiz_generator"),
    ("Study Progress", ":material/trending_up:", "nav_study_progress"),
    ("AI Flashcards", ":material/style:", "nav_flashcards"),
]


def _initialize_sidebar_state() -> None:
    """Ensure sidebar-related session state keys exist."""
    if "processing" not in st.session_state:
        st.session_state.processing = False
    if "last_upload_status" not in st.session_state:
        st.session_state.last_upload_status = []
    if "last_upload_summary" not in st.session_state:
        st.session_state.last_upload_summary = None
    if "active_page" not in st.session_state:
        st.session_state.active_page = "Home"


def _safe_upload_name(file_name: str) -> str:
    """Return a display/source name without path components or control characters."""
    basename = str(file_name).replace("\\", "/").rsplit("/", 1)[-1]
    printable = "".join(character for character in basename if character.isprintable())
    return printable[:120] or "uploaded PDF"


def _upload_error_message(error: Exception) -> str:
    """Map extraction failures to safe, actionable messages."""
    error_type = type(error).__name__.casefold()
    if "notdecrypted" in error_type or "password" in error_type:
        return "This PDF is password-protected and could not be read."
    if isinstance(error, ValueError):
        return "No extractable text was found; the PDF may be empty or scanned."
    return "This PDF is invalid or corrupted and could not be read."


def render_sidebar() -> None:
    """Render the CampusMind AI sidebar with branding, nav, and document tools."""
    _initialize_sidebar_state()

    with st.sidebar:
        render_sidebar_brand()

        _render_navigation()

        st.divider()

        _render_upload_section()

        st.divider()

        _render_document_list()

        st.divider()

        _render_actions()


def _render_navigation() -> None:
    """Render primary workspace navigation buttons."""
    st.html('<div class="cm-nav-label">Workspace</div>')
    current_page = st.session_state.get("active_page", "Home")

    for label, icon, key in NAV_ITEMS:
        is_active = current_page == label
        if st.button(
            label,
            key=key,
            icon=icon,
            type="primary" if is_active else "secondary",
            width="stretch",
        ):
            st.session_state.active_page = label
            st.rerun()


def _render_upload_section() -> None:
    """PDF file uploader and processing trigger."""
    st.markdown("#### Upload study PDFs", help="Add lecture notes, syllabi, or campus handbooks.")

    uploaded_files = st.file_uploader(
        "Choose PDF files",
        type=["pdf"],
        accept_multiple_files=True,
        key="pdf_uploader",
        label_visibility="collapsed",
        help="Upload one or more college PDF documents.",
    )

    if uploaded_files and st.button(
        "Process documents",
        key="process_docs_btn",
        icon=":material/upload_file:",
        disabled=st.session_state.processing,
        width="stretch",
        type="primary",
    ):
        _process_uploads(uploaded_files)

    _render_upload_statuses()


def _process_uploads(uploaded_files: list) -> None:
    """
    Run the full ingestion pipeline on uploaded files.

    Steps: Extract → Chunk → Embed → Store
    """
    if not uploaded_files:
        return

    st.session_state.processing = True

    progress = st.progress(0, text="Starting ingestion...")
    statuses = []
    total_chunks_added = 0
    added_files = 0
    duplicate_files = 0
    error_files = 0

    for i, uploaded_file in enumerate(uploaded_files):
        display_name = _safe_upload_name(uploaded_file.name)
        file_progress = i / len(uploaded_files)
        stored_file_id = None
        file_storage_failed = False

        try:
            if not display_name.casefold().endswith(".pdf"):
                statuses.append({
                    "name": display_name,
                    "level": "error",
                    "message": "Only PDF files can be processed.",
                })
                error_files += 1
                logger.warning(
                    "Upload rejected (file_index=%d, reason=extension).",
                    i + 1,
                )
                continue

            # Step 1: Extract
            progress.progress(
                file_progress + 0.05,
                text=f"Extracting file {i + 1} of {len(uploaded_files)}",
            )
            pages = extract_text_from_pdf(uploaded_file, source_name=display_name)

            # Step 2: Chunk
            progress.progress(
                file_progress + 0.10,
                text=f"Chunking file {i + 1} of {len(uploaded_files)}",
            )
            chunks = chunk_documents(pages)
            document_id = (
                chunks[0].metadata.get("doc_hash")
                if chunks
                else pages[0].metadata.get("doc_hash")
                if pages
                else None
            )

            try:
                stored_file_id = store_uploaded_pdf(
                    uploaded_file,
                    document_id=document_id,
                )
            except WorkspaceFileError:
                file_storage_failed = True
                logger.error(
                    "Workspace PDF storage failed (file_index=%d).",
                    i + 1,
                )

            # Step 3: Embed & Store
            progress.progress(
                file_progress + 0.15,
                text=f"Embedding file {i + 1} of {len(uploaded_files)}",
            )
            added = add_documents(chunks)
            total_chunks_added += added
            total_pages = (
                pages[0].metadata.get("total_pages", len(pages))
                if pages
                else 0
            )

            if added == 0:
                duplicate_files += 1
                statuses.append({
                    "name": display_name,
                    "level": "warning",
                    "message": "This document is already in the knowledge base; skipped.",
                })
            else:
                added_files += 1
                statuses.append({
                    "name": display_name,
                    "level": "success",
                    "message": f"Added {added} chunk(s).",
                })

            if file_storage_failed:
                statuses[-1]["message"] += (
                    " The original PDF could not be saved to Workspace."
                )
            try:
                save_document_record(
                    source_name=display_name,
                    document_id=document_id,
                    status="duplicate" if added == 0 else "processed",
                    total_pages=total_pages,
                    chunk_count=len(chunks),
                    stored_file_id=stored_file_id,
                )
            except WorkspaceStoreError:
                statuses[-1]["message"] += (
                    " Workspace metadata could not be saved."
                )
                logger.error(
                    "Workspace upload record failed (file_index=%d).",
                    i + 1,
                )

        except Exception as error:
            statuses.append({
                "name": display_name,
                "level": "error",
                "message": _upload_error_message(error),
            })
            error_files += 1
            logger.error(
                "Upload processing failed (file_index=%d, error_type=%s).",
                i + 1,
                type(error).__name__,
            )
            try:
                save_document_record(
                    source_name=display_name,
                    document_id=None,
                    status="error",
                    stored_file_id=stored_file_id,
                )
            except WorkspaceStoreError:
                logger.error(
                    "Workspace upload error record failed (file_index=%d).",
                    i + 1,
                )

    progress.progress(1.0, text="Complete!")
    st.session_state.last_upload_status = statuses
    st.session_state.last_upload_summary = {
        "added_chunks": total_chunks_added,
        "added_files": added_files,
        "duplicate_files": duplicate_files,
        "error_files": error_files,
    }

    st.session_state.processing = False


def _render_upload_statuses() -> None:
    """Render the most recent batch's per-file results on every rerun."""
    for status in st.session_state.get("last_upload_status", []):
        st.text(status["name"])
        if status["level"] == "success":
            st.success(status["message"])
        elif status["level"] == "warning":
            st.warning(status["message"])
        else:
            st.error(status["message"])

    summary = st.session_state.get("last_upload_summary")
    if not summary:
        return
    if summary["added_files"]:
        st.success(
            f"Added {summary['added_chunks']} chunks from "
            f"{summary['added_files']} new file(s)."
        )
    if summary["duplicate_files"]:
        st.info(f"Skipped {summary['duplicate_files']} duplicate file(s).")
    if summary["error_files"]:
        st.error(f"{summary['error_files']} file(s) could not be processed.")


def _render_document_list() -> None:
    """Display all documents currently in the knowledge base."""
    st.markdown("#### Knowledge base")

    docs = list_documents()

    if not docs:
        st.caption("No documents uploaded yet.")
        return

    for doc_info in docs:
        source = str(doc_info.get("source", "Unknown"))
        safe_source = html.escape(source)
        total_pages = doc_info.get("total_pages", 0)
        chunk_count = doc_info.get("chunk_count", 0)
        doc_hash = doc_info["doc_hash"]

        col1, col2 = st.columns([4, 1], vertical_alignment="center")
        with col1:
            st.html(
                f"""
                <div class="doc-item">
                    <strong>📄 {safe_source}</strong><br>
                    <small>{total_pages} pages · {chunk_count} chunks</small>
                </div>
                """,
            )
        with col2:
            if st.button(
                "",
                icon=":material/delete:",
                key=f"del_{doc_hash}",
                help=f"Delete {source}",
            ):
                deleted = delete_document(doc_hash)
                try:
                    update_document_status(doc_hash, "removed")
                except WorkspaceStoreError:
                    logger.error(
                        "Workspace document status update failed (error_type=WorkspaceStoreError)."
                    )
                st.toast(f"Deleted {deleted} chunks from {source}.")
                st.rerun()


def _render_actions() -> None:
    """Global actions (clear chat, etc.)."""
    if st.button(
        "Clear chat history",
        key="clear_chat_btn",
        icon=":material/delete_sweep:",
        width="stretch",
    ):
        if "chat_history" in st.session_state:
            st.session_state.chat_history = []
            st.session_state.workspace_conversation_id = None
            st.toast("Chat history cleared.")
            st.rerun()
