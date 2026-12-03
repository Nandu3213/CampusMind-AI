"""Persistent study progress dashboard backed by Workspace SQLite records."""

from __future__ import annotations

import streamlit as st

from modules.workspace_store import WorkspaceStoreError, get_study_progress
from ui.study_tools_common import display_study_error


def _render_empty_state(progress: dict) -> None:
    if progress["total_documents"] == 0:
        st.info(
            "Upload and process a PDF in the sidebar to start tracking your study "
            "progress.",
            icon=":material/upload_file:",
        )
    if progress["saved_questions_answers"] == 0 and progress["saved_notes"] == 0:
        st.info(
            "Ask a question in Ask Your Notes to save grounded answers and study notes."
        )
    if progress["completed_quiz_attempts"] == 0:
        if st.button(
            "Take your first quiz",
            key="progress_first_quiz",
            icon=":material/quiz:",
        ):
            st.session_state["active_page"] = "Quiz Generator"
            st.rerun()


def render_study_progress_page(db_path=None) -> None:
    """Render persistent document, saved-work, quiz, and activity statistics."""
    st.markdown("## Study Progress")
    st.caption("A view of real documents and study activity saved in My Workspace.")
    try:
        progress = get_study_progress(db_path=db_path)
    except WorkspaceStoreError as error:
        display_study_error(error, "Study progress")
        return

    metrics = [
        ("Uploaded documents", progress["total_documents"]),
        ("Saved questions & answers", progress["saved_questions_answers"]),
        ("Saved notes", progress["saved_notes"]),
        ("Completed quizzes", progress["completed_quiz_attempts"]),
        (
            "Average quiz score",
            (
                f"{progress['average_quiz_score']:.1f}%"
                if progress["average_quiz_score"] is not None
                else "—"
            ),
        ),
    ]
    first_row = st.columns(3)
    second_row = st.columns(2)
    for column, (label, value) in zip(first_row, metrics[:3]):
        column.metric(label, value, border=True)
    for column, (label, value) in zip(second_row, metrics[3:]):
        column.metric(label, value, border=True)

    if progress["subjects"]:
        st.markdown("### Subject-wise quiz progress")
        for item in progress["subjects"]:
            st.progress(
                min(max(float(item["average_score"]) / 100, 0), 1),
                text=(
                    f"{item['subject']} · {item['average_score']:.1f}% average "
                    f"across {item['quiz_attempts']} quiz attempt(s)"
                ),
            )
    else:
        st.caption("Subject charts will appear after you complete a quiz.")

    st.markdown("### Recent study activity")
    if progress["recent_activity"]:
        for item in progress["recent_activity"]:
            with st.container(border=True):
                title_col, type_col, date_col = st.columns([3, 2, 1])
                title_col.markdown(f"**{item['title']}**")
                type_col.caption(item["activity_type"].replace("_", " ").title())
                date_col.caption(item["timestamp"][:10])
                if item["source_name"]:
                    st.caption(item["source_name"])
    else:
        st.caption("Your saved study activity will appear here.")

    _render_empty_state(progress)
