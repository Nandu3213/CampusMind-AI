"""My Workspace page for browsing saved documents, study outputs, and chats."""

from __future__ import annotations

from datetime import datetime
import logging
from pathlib import Path
import re
import streamlit as st

from modules import workspace_store
from modules.workspace_files import (
    WorkspaceFileError,
    delete_stored_pdf,
    read_stored_pdf,
)
from ui.components import render_source_citations

logger = logging.getLogger(__name__)

_CATEGORY_LABELS = {
    "All items": None,
    **{label: key for key, label in workspace_store.WORKSPACE_CATEGORIES.items()},
}


def _format_date(value: str) -> str:
    try:
        timestamp = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return "Date unavailable"
    return timestamp.astimezone().strftime("%b %d, %Y · %I:%M %p")


def _safe_download_name(title: str) -> str:
    filename = re.sub(r"[^A-Za-z0-9._-]+", "-", title).strip("-._")
    return f"{filename or 'study-material'}.md"


def _restore_conversation(conversation_id: str, db_path: str | Path | None) -> None:
    conversation = workspace_store.get_conversation(
        conversation_id,
        db_path=db_path,
    )
    if not conversation:
        st.error("This saved conversation is no longer available.")
        return

    history = []
    for item in conversation["items"]:
        if item["item_type"] == "question":
            history.append({
                "role": "user",
                "content": item["content"] or item["input_text"],
                "sources": None,
            })
        elif item["item_type"] in {
            "answer",
            "explanation",
            "smart_notes",
            "important_questions",
            "revision_checklist",
            "revision_notes",
            "key_concepts",
            "key_topics",
            "topic_wise",
            "exam_overview",
            "abstention",
            "system_notice",
        }:
            history.append({
                "role": "assistant",
                "content": item["content"],
                "sources": item["page_references"] or None,
            })

    st.session_state["chat_history"] = history
    st.session_state["workspace_conversation_id"] = conversation_id
    st.session_state["active_page"] = "Ask Your Notes"
    st.rerun()


def _render_item_detail(
    item_id: str,
    db_path: str | Path | None,
) -> None:
    item = workspace_store.get_item(item_id, db_path=db_path)
    if not item:
        st.warning("This saved item is no longer available.")
        st.session_state.pop("workspace_open_item_id", None)
        return

    with st.container(border=True):
        st.subheader(item["title"])
        st.caption(
            f"{workspace_store.WORKSPACE_CATEGORIES[item['category']]} · "
            f"Created {_format_date(item['created_at'])}"
        )
        if item["input_text"] and item["item_type"] != "question":
            st.markdown(f"**Request:** {item['input_text']}")
        if item["category"] == "my_documents":
            metadata = item["metadata"]
            st.write("**Original file:** " + ", ".join(item["source_filenames"]))
            st.write(f"**Status:** {metadata.get('status', 'unknown').capitalize()}")
            st.write(f"**Pages:** {metadata.get('total_pages', 0)}")
            st.write(f"**Indexed chunks:** {metadata.get('chunk_count', 0)}")
            stored_file_id = metadata.get("stored_file_id")
            if stored_file_id:
                try:
                    pdf_bytes = read_stored_pdf(
                        stored_file_id,
                        document_id=item.get("document_id"),
                    )
                    if pdf_bytes:
                        source_name = (
                            item["source_filenames"][0]
                            if item["source_filenames"]
                            else "study-document.pdf"
                        )
                        st.download_button(
                            "Open or download original PDF",
                            data=pdf_bytes,
                            file_name=Path(source_name).name,
                            mime="application/pdf",
                            key=f"workspace_pdf_{item_id}",
                        )
                    else:
                        st.info("The original PDF file is no longer available.")
                except (WorkspaceFileError, ValueError):
                    st.error("The stored PDF could not be opened safely.")
            else:
                st.caption(
                    "This item was uploaded before Workspace file storage was enabled."
                )
        elif item["item_type"] == "question":
            st.markdown(f"**Question:** {item['content'] or item['input_text']}")
            if item["turn_id"]:
                related = [
                    saved for saved in workspace_store.get_turn_items(
                        item["turn_id"],
                        db_path=db_path,
                    )
                    if saved["id"] != item_id
                ]
                for saved in related:
                    st.markdown(f"**{saved['title']}**")
                    st.markdown(saved["content"])
                    if saved["page_references"]:
                        render_source_citations(saved["page_references"])
        else:
            st.markdown(item["content"])
            if item["page_references"]:
                render_source_citations(item["page_references"])

        if item["content"]:
            st.download_button(
                "Download as Markdown",
                data=item["content"],
                file_name=_safe_download_name(item["title"]),
                mime="text/markdown",
                key=f"workspace_download_{item_id}",
            )
        if item["conversation_id"] and st.button(
            "Open conversation",
            key=f"workspace_open_conversation_{item_id}",
            icon=":material/forum:",
        ):
            _restore_conversation(item["conversation_id"], db_path)

    if st.button(
        "Close saved item",
        key=f"workspace_close_item_{item_id}",
        icon=":material/close:",
    ):
        st.session_state.pop("workspace_open_item_id", None)
        st.rerun()


def _render_item_card(item: dict, db_path: str | Path | None) -> None:
    item_id = item["id"]
    metadata = item["metadata"]
    with st.container(border=True):
        st.subheader(item["title"])
        details = [
            workspace_store.WORKSPACE_CATEGORIES[item["category"]],
            item["item_type"].replace("_", " ").title(),
            _format_date(item["created_at"]),
        ]
        if item["source_filenames"]:
            details.append(", ".join(item["source_filenames"]))
        if metadata.get("status"):
            details.append(f"Status: {metadata['status']}")
        st.caption(" · ".join(details))
        preview = item["content"] or item["input_text"]
        if preview:
            st.write(preview[:220] + ("..." if len(preview) > 220 else ""))

        action_cols = st.columns(3)
        if action_cols[0].button(
            "Open",
            key=f"workspace_open_{item_id}",
            icon=":material/open_in_new:",
            width="stretch",
        ):
            st.session_state["workspace_open_item_id"] = item_id
            st.rerun()
        if action_cols[1].button(
            "Rename",
            key=f"workspace_rename_{item_id}",
            icon=":material/edit:",
            width="stretch",
        ):
            st.session_state["workspace_rename_item_id"] = item_id
            st.session_state[f"workspace_title_{item_id}"] = item["title"]
            st.rerun()
        if action_cols[2].button(
            "Delete",
            key=f"workspace_delete_{item_id}",
            icon=":material/delete:",
            width="stretch",
        ):
            st.session_state["workspace_delete_item_id"] = item_id
            st.rerun()

        if st.session_state.get("workspace_rename_item_id") == item_id:
            title_key = f"workspace_title_{item_id}"
            st.text_input("New title", key=title_key)
            save_col, cancel_col = st.columns(2)
            if save_col.button("Save title", key=f"workspace_save_title_{item_id}"):
                try:
                    workspace_store.rename_item(
                        item_id,
                        st.session_state[title_key],
                        db_path=db_path,
                    )
                    st.session_state.pop("workspace_rename_item_id", None)
                    st.success("Title updated.")
                    st.rerun()
                except ValueError as error:
                    st.error(str(error))
                except workspace_store.WorkspaceStoreError:
                    st.error("Workspace could not update this title.")
            if cancel_col.button("Cancel", key=f"workspace_cancel_rename_{item_id}"):
                st.session_state.pop("workspace_rename_item_id", None)
                st.rerun()

        if st.session_state.get("workspace_delete_item_id") == item_id:
            st.warning("Remove this saved item from Workspace? This does not delete the PDF or ChromaDB data.")
            confirm_col, cancel_col = st.columns(2)
            if confirm_col.button(
                "Confirm delete",
                key=f"workspace_confirm_delete_{item_id}",
                type="primary",
            ):
                try:
                    item_to_delete = workspace_store.get_item(
                        item_id,
                        db_path=db_path,
                    )
                    deleted = workspace_store.delete_item(item_id, db_path=db_path)
                    if (
                        deleted
                        and item_to_delete
                        and item_to_delete["category"] == "my_documents"
                        and item_to_delete["metadata"].get("stored_file_id")
                    ):
                        try:
                            delete_stored_pdf(
                                item_to_delete["metadata"]["stored_file_id"],
                                document_id=item_to_delete.get("document_id"),
                            )
                        except (WorkspaceFileError, ValueError):
                            st.session_state["workspace_notice"] = (
                                "Workspace metadata was deleted, but its stored PDF "
                                "could not be removed."
                            )
                    st.session_state.pop("workspace_delete_item_id", None)
                    if st.session_state.get("workspace_open_item_id") == item_id:
                        st.session_state.pop("workspace_open_item_id", None)
                    st.rerun()
                except workspace_store.WorkspaceStoreError:
                    st.error("Workspace could not delete this item.")
            if cancel_col.button(
                "Keep item",
                key=f"workspace_cancel_delete_{item_id}",
            ):
                st.session_state.pop("workspace_delete_item_id", None)
                st.rerun()


def _render_conversation_card(
    conversation: dict,
    db_path: str | Path | None,
) -> None:
    conversation_id = conversation["id"]
    with st.container(border=True):
        st.subheader(conversation["title"])
        st.caption(
            f"{conversation['item_count']} saved messages · "
            f"Updated {_format_date(conversation['updated_at'])}"
        )
        if conversation["source_filenames"]:
            st.caption(", ".join(conversation["source_filenames"]))

        open_col, rename_col, delete_col = st.columns(3)
        if open_col.button(
            "Reopen",
            key=f"workspace_reopen_{conversation_id}",
            icon=":material/forum:",
            width="stretch",
        ):
            _restore_conversation(conversation_id, db_path)
        if rename_col.button(
            "Rename",
            key=f"workspace_rename_conversation_{conversation_id}",
            icon=":material/edit:",
            width="stretch",
        ):
            st.session_state["workspace_rename_conversation_id"] = conversation_id
            st.session_state[f"workspace_conversation_title_{conversation_id}"] = (
                conversation["title"]
            )
            st.rerun()
        if delete_col.button(
            "Delete",
            key=f"workspace_delete_conversation_{conversation_id}",
            icon=":material/delete:",
            width="stretch",
        ):
            st.session_state["workspace_delete_conversation_id"] = conversation_id
            st.rerun()

        if st.session_state.get("workspace_rename_conversation_id") == conversation_id:
            title_key = f"workspace_conversation_title_{conversation_id}"
            st.text_input("New conversation title", key=title_key)
            save_col, cancel_col = st.columns(2)
            if save_col.button(
                "Save conversation title",
                key=f"workspace_save_conversation_{conversation_id}",
            ):
                try:
                    workspace_store.rename_conversation(
                        conversation_id,
                        st.session_state[title_key],
                        db_path=db_path,
                    )
                    st.session_state.pop("workspace_rename_conversation_id", None)
                    st.rerun()
                except ValueError as error:
                    st.error(str(error))
                except workspace_store.WorkspaceStoreError:
                    st.error("Workspace could not update this conversation.")
            if cancel_col.button(
                "Cancel",
                key=f"workspace_cancel_conversation_rename_{conversation_id}",
            ):
                st.session_state.pop("workspace_rename_conversation_id", None)
                st.rerun()

        if st.session_state.get("workspace_delete_conversation_id") == conversation_id:
            st.warning("Delete this saved conversation and its linked messages?")
            confirm_col, cancel_col = st.columns(2)
            if confirm_col.button(
                "Confirm delete",
                key=f"workspace_confirm_conversation_{conversation_id}",
                type="primary",
            ):
                try:
                    workspace_store.delete_conversation(
                        conversation_id,
                        db_path=db_path,
                    )
                    st.session_state.pop("workspace_delete_conversation_id", None)
                    st.rerun()
                except workspace_store.WorkspaceStoreError:
                    st.error("Workspace could not delete this conversation.")
            if cancel_col.button(
                "Keep conversation",
                key=f"workspace_cancel_conversation_{conversation_id}",
            ):
                st.session_state.pop("workspace_delete_conversation_id", None)
                st.rerun()


def _render_workspace_page(db_path: str | Path | None = None) -> None:
    workspace_store.initialize_workspace(db_path=db_path)
    st.header("My Workspace")
    st.caption("Your saved documents, questions, study notes, exam prep, and conversations.")
    notice = st.session_state.pop("workspace_notice", None)
    if notice:
        st.warning(notice)

    counts = workspace_store.category_counts(db_path=db_path)
    count_columns = st.columns(3)
    category_pairs = list(workspace_store.WORKSPACE_CATEGORIES.items())
    for index, (category, label) in enumerate(category_pairs):
        column = count_columns[index % len(count_columns)]
        column.metric(label, counts[category])

    search_col, category_col, sort_col = st.columns([2, 1, 1])
    query = search_col.text_input(
        "Search Workspace",
        key="workspace_search",
        placeholder="Search titles, content, and documents",
    )
    selected_label = category_col.selectbox(
        "Category",
        list(_CATEGORY_LABELS),
        key="workspace_category",
    )
    sort_label = sort_col.selectbox(
        "Sort",
        ["Newest first", "Oldest first"],
        key="workspace_sort",
    )
    sort = "newest" if sort_label == "Newest first" else "oldest"
    selected_category = _CATEGORY_LABELS[selected_label]

    opened_item_id = st.session_state.get("workspace_open_item_id")
    if opened_item_id:
        _render_item_detail(opened_item_id, db_path)

    if selected_category == "saved_conversations":
        conversations = workspace_store.list_conversations(
            query=query,
            sort=sort,
            db_path=db_path,
        )
        if not conversations:
            st.info("No saved conversations match these filters yet.")
            return
        for conversation in conversations:
            _render_conversation_card(conversation, db_path)
        return

    items = workspace_store.list_items(
        category=selected_category,
        query=query,
        sort=sort,
        db_path=db_path,
    )
    if not items:
        st.info("Nothing saved here yet. Your uploads and study interactions will appear here.")
        return
    for item in items:
        _render_item_card(item, db_path)


def render_workspace_page(db_path: str | Path | None = None) -> None:
    """Render the persistent Workspace dashboard."""
    try:
        _render_workspace_page(db_path)
    except workspace_store.WorkspaceStoreError:
        logger.error("Workspace page failed (error_type=WorkspaceStoreError).")
        st.error("Workspace storage is unavailable or requires attention.")
