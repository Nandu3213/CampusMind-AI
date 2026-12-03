"""
Chat Interface
==============

The main chat area: displays conversation history, handles
user input, orchestrates retrieval + LLM generation, and
renders source citations.
"""

import ast
import logging
from typing import Any
import uuid
import streamlit as st

from modules.vector_store import search, list_documents
from modules.llm_chain import (
    LLMProviderError,
    MissingAPIKeyError,
    generate_answer,
    get_sources_from_docs,
)
from modules.chat_manager import (
    initialize_history,
    add_user_message,
    add_assistant_message,
    get_history,
    get_history_for_llm,
    get_message_count,
)
from modules.exam_prep import insufficient_information_message
from modules.workspace_store import (
    WorkspaceStoreError,
    classify_output,
    create_conversation,
    generate_item_title,
    get_conversation,
    save_workspace_item,
)
from ui.components import render_source_citations

logger = logging.getLogger(__name__)


def _looks_like_content_block(obj: Any) -> bool:
    """Return True if parsed data looks like Gemini/LangChain content blocks."""
    block_keys = {"type", "text", "content", "parts", "thinking", "extras", "signature"}
    if isinstance(obj, dict):
        return bool(block_keys.intersection(obj.keys()))
    if isinstance(obj, list):
        return any(
            isinstance(item, dict) and bool(block_keys.intersection(item.keys()))
            for item in obj
        )
    return False


def _extract_answer_text(response: Any) -> str:
    """
    Extract clean displayable text from a Gemini / LangChain response.

    Handles plain strings, LangChain AIMessage objects, list-of-blocks
    content (e.g. ``[{'type': 'text', 'text': '...', 'extras': ...}]``),
    dicts, and stringified content-block payloads, filtering out thinking
    blocks and internal metadata/signatures.
    """
    if response is None:
        return ""

    if hasattr(response, "content"):
        return _extract_answer_text(response.content)

    if isinstance(response, list):
        parts = [_extract_answer_text(item) for item in response]
        return "\n\n".join(part.strip() for part in parts if part and part.strip())

    if isinstance(response, dict):
        block_type = response.get("type")
        if block_type is not None and block_type != "text":
            return ""
        for key in ("text", "content", "parts"):
            if key in response:
                return _extract_answer_text(response[key])
        return ""

    if isinstance(response, str):
        stripped = response.strip()
        if stripped.startswith(("{", "[")):
            try:
                parsed = ast.literal_eval(stripped)
            except (ValueError, SyntaxError):
                return stripped
            if _looks_like_content_block(parsed):
                return _extract_answer_text(parsed)
        return stripped

    return str(response).strip()


def render_chat_interface() -> None:
    """
    Render the full chat interface: message history + input box.

    This function is called on every Streamlit rerun.
    """
    initialize_history(st.session_state)
    exam_mode_active = st.session_state.get("study_mode_hint") == "exam_prep"

    # ── Display existing messages ────────────────────────────
    for msg in get_history(st.session_state):
        with st.chat_message(msg["role"], avatar="🧑‍🎓" if msg["role"] == "user" else "🎓"):
            content = (
                _extract_answer_text(msg["content"])
                if msg["role"] == "assistant"
                else msg["content"]
            )
            st.markdown(content)
            if msg["role"] == "assistant" and msg.get("sources"):
                render_source_citations(msg["sources"])

    # ── Process question handed off from the Home Page ───────
    pending_query = st.session_state.pop("pending_home_query", None)
    if pending_query:
        _handle_user_input(pending_query, exam_mode=exam_mode_active)

    # ── Chat input ───────────────────────────────────────────
    if prompt := st.chat_input("Ask a question about your college documents..."):
        _handle_user_input(prompt, exam_mode=exam_mode_active)


def _save_workspace_item_safely(**item: Any) -> bool:
    try:
        save_workspace_item(**item)
    except WorkspaceStoreError:
        logger.error(
            "Workspace save failed (category=%s, item_type=%s).",
            item.get("category", "unknown"),
            item.get("item_type", "unknown"),
        )
        return False
    return True


def _save_question(
    query: str,
    documents: list[dict],
    exam_mode: bool,
) -> tuple[str | None, str | None, bool]:
    source_filenames = list(dict.fromkeys(
        str(document.get("source"))
        for document in documents
        if document.get("source")
    ))
    document_ids = list(dict.fromkeys(
        str(document.get("doc_hash"))
        for document in documents
        if document.get("doc_hash")
    ))
    conversation_id = st.session_state.get("workspace_conversation_id")
    try:
        if conversation_id and not get_conversation(conversation_id):
            conversation_id = None
        if not conversation_id:
            conversation_id = create_conversation(
                generate_item_title(query, "question", source_filenames),
                source_filenames=source_filenames,
            )
        turn_id = str(uuid.uuid4())
        save_workspace_item(
            category="my_questions",
            item_type="question",
            title=generate_item_title(query, "question", source_filenames),
            input_text=query,
            content=query,
            conversation_id=conversation_id,
            turn_id=turn_id,
            source_filenames=source_filenames,
            document_ids=document_ids,
            metadata={"exam_mode": exam_mode},
        )
        st.session_state["workspace_conversation_id"] = conversation_id
        return conversation_id, turn_id, True
    except WorkspaceStoreError:
        logger.error("Workspace question save failed (error_type=WorkspaceStoreError).")
        st.session_state["workspace_conversation_id"] = None
        return None, None, False


def _save_workspace_response(
    *,
    query: str,
    answer: str,
    item_type: str,
    category: str,
    conversation_id: str | None,
    turn_id: str | None,
    sources: list[dict],
    documents: list[Any],
) -> bool:
    if not conversation_id:
        return False
    source_filenames = list(dict.fromkeys(
        str(document.metadata.get("source"))
        for document in documents
        if document.metadata.get("source")
    ))
    document_ids = list(dict.fromkeys(
        str(document.metadata.get("doc_hash"))
        for document in documents
        if document.metadata.get("doc_hash")
    ))
    return _save_workspace_item_safely(
        category=category,
        item_type=item_type,
        title=generate_item_title(
            query,
            item_type,
            source_filenames,
        ),
        input_text=query,
        content=answer,
        conversation_id=conversation_id,
        turn_id=turn_id,
        source_filenames=source_filenames,
        document_ids=document_ids,
        page_references=sources,
        metadata={"source_count": len(sources)},
    )


def _handle_user_input(query: str, exam_mode: bool | None = None) -> None:
    """
    Process a user question: retrieve → generate → display.

    Parameters
    ----------
    query : str
        The user's question.
    """
    if not query.strip():
        st.info("Please enter a question about your uploaded documents.")
        return

    if exam_mode is None:
        exam_mode = st.session_state.get("study_mode_hint") == "exam_prep"

    # Show user message immediately
    with st.chat_message("user", avatar="🧑‍🎓"):
        st.markdown(query)
    add_user_message(st.session_state, query)

    try:
        docs_in_store = list_documents()
        document_lookup_failed = False
    except Exception as error:
        docs_in_store = []
        document_lookup_failed = True
        logger.error(
            "Document listing failed (error_type=%s).",
            type(error).__name__,
        )

    workspace_conversation_id, workspace_turn_id, question_saved = _save_question(
        query,
        docs_in_store,
        exam_mode,
    )

    # Generate response
    with st.chat_message("assistant", avatar="🎓"):
        with st.spinner("🔍 Searching documents and generating answer..."):
            if not question_saved:
                st.warning(
                    "This question could not be saved to My Workspace; "
                    "chat can continue without an archive."
                )
            if document_lookup_failed:
                error_msg = (
                    "The document library is temporarily unavailable. "
                    "Please try again."
                )
                st.error(error_msg)
                add_assistant_message(st.session_state, error_msg)
                return
            try:
                if not docs_in_store:
                    no_docs_msg = (
                        "📭 No documents have been uploaded yet. "
                        "Please upload PDF files using the sidebar to get started."
                    )
                    st.markdown(no_docs_msg)
                    add_assistant_message(st.session_state, no_docs_msg)
                    if workspace_conversation_id:
                        saved = _save_workspace_response(
                            query=query,
                            answer=no_docs_msg,
                            item_type="system_notice",
                            category="my_questions",
                            conversation_id=workspace_conversation_id,
                            turn_id=workspace_turn_id,
                            sources=[],
                            documents=[],
                        )
                        if not saved:
                            st.warning("The chat notice could not be saved to My Workspace.")
                    return

                # Step 1: Retrieve relevant chunks
                retrieved_docs = (
                    search(query, exam_mode=True)
                    if exam_mode
                    else search(query)
                )
                if not retrieved_docs:
                    answer = insufficient_information_message(
                        query,
                        exam_mode=exam_mode,
                    )
                    st.info(answer)
                    add_assistant_message(st.session_state, answer)
                    category, _ = classify_output(query, exam_mode=exam_mode)
                    saved = _save_workspace_response(
                        query=query,
                        answer=answer,
                        item_type="abstention",
                        category=category,
                        conversation_id=workspace_conversation_id,
                        turn_id=workspace_turn_id,
                        sources=[],
                        documents=[],
                    )
                    if workspace_conversation_id and not saved:
                        st.warning("The abstention could not be saved to My Workspace.")
                    return

                # Step 2: Get chat history for context
                chat_history = get_history_for_llm(st.session_state)

                # Step 3: Generate answer with citations
                raw_answer = generate_answer(
                    query=query,
                    retrieved_docs=retrieved_docs,
                    chat_history=chat_history,
                    exam_mode=exam_mode,
                )
                answer = _extract_answer_text(raw_answer)
                if not answer:
                    answer = insufficient_information_message(
                        query,
                        exam_mode=exam_mode,
                    )

                # Step 4: Extract source citations
                sources = get_sources_from_docs(retrieved_docs)

                # Display answer and sources
                st.markdown(answer)
                render_source_citations(sources)

                if answer == insufficient_information_message(
                    query,
                    exam_mode=exam_mode,
                ):
                    output_category, _ = classify_output(
                        query,
                        exam_mode=exam_mode,
                    )
                    output_type = "abstention"
                else:
                    output_category, output_type = classify_output(
                        query,
                        exam_mode=exam_mode,
                    )
                saved = _save_workspace_response(
                    query=query,
                    answer=answer,
                    item_type=output_type,
                    category=output_category,
                    conversation_id=workspace_conversation_id,
                    turn_id=workspace_turn_id,
                    sources=sources,
                    documents=retrieved_docs,
                )
                if workspace_conversation_id and not saved:
                    st.warning("The response could not be saved to My Workspace.")

                # Save to history
                add_assistant_message(
                    st.session_state,
                    answer,
                    sources=sources,
                )

            except MissingAPIKeyError:
                error_msg = (
                    "Gemini is not configured. Set GOOGLE_API_KEY in the "
                    "environment or Streamlit secrets."
                )
                st.error(error_msg)
                add_assistant_message(st.session_state, error_msg)
                logger.error("Chat request unavailable: API key is not configured.")

            except LLMProviderError as error:
                st.error(error.user_message)
                add_assistant_message(st.session_state, error.user_message)
                logger.error(
                    "Chat provider request failed (category=%s).",
                    error.category,
                )

            except Exception as error:
                error_msg = (
                    "Sorry, I couldn't search the documents or generate an answer. "
                    "Please try again."
                )
                st.error(error_msg)
                add_assistant_message(st.session_state, error_msg)
                logger.error(
                    "Chat pipeline failed (error_type=%s).",
                    type(error).__name__,
                )
