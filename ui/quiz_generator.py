"""Interactive, persistent AI quiz generation and review."""

from __future__ import annotations

import uuid

import streamlit as st

from modules.study_tools import create_quiz
from modules.workspace_store import (
    WorkspaceStoreError,
    get_quiz_attempt,
    list_quiz_attempts,
    save_quiz_attempt,
)
from ui.components import render_source_citations
from ui.study_tools_common import display_study_error, document_choices

_ACTIVE_QUIZ_KEY = "active_quiz_session"


def _render_attempt_review(attempt: dict) -> None:
    correct = int(attempt["correct_count"])
    total = int(attempt["total_questions"])
    st.markdown(f"#### {attempt['title']}")
    score_cols = st.columns(4)
    score_cols[0].metric("Final score", f"{correct}/{total}")
    score_cols[1].metric("Correct answers", correct)
    score_cols[2].metric("Incorrect answers", total - correct)
    score_cols[3].metric("Percentage", f"{attempt['percentage']:.1f}%")

    for index, question in enumerate(attempt["questions"], start=1):
        selected_index = question["selected_index"]
        correct_index = question["correct_index"]
        outcome = "Correct" if question["is_correct"] else "Needs review"
        with st.expander(f"Question {index} · {outcome}"):
            st.markdown(question["question"])
            st.caption(f"Your answer: {question['options'][selected_index]}")
            if not question["is_correct"]:
                st.markdown(
                    f"**Correct answer:** {question['options'][correct_index]}"
                )
            st.markdown(f"**Explanation:** {question['explanation']}")
            render_source_citations([
                {"source": source["source"], "page": source["page"]}
                for source in question["source_pages"]
            ])


def _render_active_quiz(active: dict, db_path=None) -> None:
    questions = active["questions"]
    question_index = active["question_index"]
    question = questions[question_index]
    question_count = len(questions)
    is_submitted = active["submitted"][question_index]

    st.progress((question_index + 1) / question_count)
    st.caption(f"Question {question_index + 1} of {question_count}")
    st.markdown(f"### {question['question']}")
    selected_index = st.radio(
        "Select your answer",
        options=list(range(4)),
        format_func=lambda index: question["options"][index],
        index=None,
        key=f"quiz_answer_{active['id']}_{question_index}",
        disabled=is_submitted,
    )

    if not is_submitted:
        if st.button(
            "Submit answer",
            key=f"quiz_submit_{active['id']}_{question_index}",
            type="primary",
            icon=":material/check:",
        ):
            if selected_index is None:
                st.warning("Choose an answer before submitting.")
            else:
                active["answers"][question_index] = int(selected_index)
                active["submitted"][question_index] = True
                st.session_state[_ACTIVE_QUIZ_KEY] = active
                st.rerun()
    else:
        correct = active["answers"][question_index] == question["correct_index"]
        if correct:
            st.success("Correct.")
        else:
            st.error(
                f"Not quite. The correct answer is "
                f"{question['options'][question['correct_index']]}"
            )
        st.markdown(f"**Explanation:** {question['explanation']}")
        render_source_citations([
            {"source": source["source"], "page": source["page"]}
            for source in question["source_pages"]
        ])

    previous_col, next_col = st.columns(2)
    with previous_col:
        if question_index > 0 and st.button(
            "Previous",
            key=f"quiz_previous_{active['id']}_{question_index}",
            icon=":material/arrow_back:",
        ):
            active["question_index"] -= 1
            st.session_state[_ACTIVE_QUIZ_KEY] = active
            st.rerun()
    with next_col:
        if question_index + 1 < question_count and st.button(
            "Next",
            key=f"quiz_next_{active['id']}_{question_index}",
            icon=":material/arrow_forward:",
        ):
            active["question_index"] += 1
            st.session_state[_ACTIVE_QUIZ_KEY] = active
            st.rerun()

    if all(active["submitted"]):
        if st.button(
            "Complete quiz",
            key=f"quiz_complete_{active['id']}",
            type="primary",
            icon=":material/flag:",
        ):
            try:
                attempt_id = save_quiz_attempt(
                    document_id=active["document_id"],
                    source_name=active["source_name"],
                    questions=questions,
                    answers=active["answers"],
                    db_path=db_path,
                )
                st.session_state["quiz_last_completed_id"] = attempt_id
                st.session_state.pop(_ACTIVE_QUIZ_KEY, None)
                st.rerun()
            except Exception as error:
                display_study_error(error, "Quiz saving")

    if st.button(
        "Exit quiz",
        key=f"quiz_exit_{active['id']}",
        icon=":material/close:",
    ):
        st.session_state.pop(_ACTIVE_QUIZ_KEY, None)
        st.rerun()


def render_quiz_generator_page(
    documents: list[dict],
    db_path=None,
) -> None:
    """Render the quiz generator, in-progress attempt, and saved history."""
    st.markdown("## AI Quiz Generator")
    st.caption(
        "Create a multiple-choice quiz from one selected document. "
        "Answers are revealed only after you submit each question."
    )
    choices, by_label = document_choices(documents)

    if choices:
        selected_label = st.selectbox(
            "Study document",
            choices,
            key="quiz_document",
        )
        selected_document = by_label[selected_label]
        question_count = st.selectbox(
            "Number of questions",
            options=[5, 10, 15],
            key="quiz_question_count",
        )
        if st.button(
            "Generate quiz",
            key="quiz_generate",
            icon=":material/auto_awesome:",
            type="primary",
            disabled=not selected_document.get("doc_hash"),
        ):
            try:
                with st.spinner("Finding relevant material and building your quiz..."):
                    questions = create_quiz(
                        str(selected_document["doc_hash"]),
                        int(question_count),
                    )
                st.session_state[_ACTIVE_QUIZ_KEY] = {
                    "id": str(uuid.uuid4()),
                    "document_id": str(selected_document["doc_hash"]),
                    "source_name": str(selected_document.get("source") or ""),
                    "questions": questions,
                    "answers": [None] * len(questions),
                    "submitted": [False] * len(questions),
                    "question_index": 0,
                }
                st.rerun()
            except Exception as error:
                display_study_error(error, "Quiz generation")
    else:
        st.info(
            "Upload and process a PDF in the sidebar before generating a quiz.",
            icon=":material/upload_file:",
        )

    active = st.session_state.get(_ACTIVE_QUIZ_KEY)
    if active:
        st.divider()
        _render_active_quiz(active, db_path=db_path)

    try:
        attempts = list_quiz_attempts(db_path=db_path)
    except WorkspaceStoreError as error:
        display_study_error(error, "Quiz history")
        return

    if not attempts:
        st.info("Completed quizzes will appear here for later review.")
        return

    st.divider()
    st.markdown("### Quiz history")
    attempt_ids = [attempt["id"] for attempt in attempts]
    default_id = st.session_state.get("quiz_last_completed_id")
    options = [None, *attempt_ids]
    selected_attempt_id = st.selectbox(
        "Choose a completed quiz to review",
        options=options,
        index=options.index(default_id) if default_id in options else 0,
        format_func=lambda value: (
            "Select a quiz"
            if value is None
            else next(
                f"{attempt['title']} · {attempt['correct_count']}/"
                f"{attempt['total_questions']} · {attempt['percentage']:.0f}%"
                for attempt in attempts
                if attempt["id"] == value
            )
        ),
        key="quiz_review_selection",
    )
    if selected_attempt_id:
        try:
            attempt = get_quiz_attempt(selected_attempt_id, db_path=db_path)
            if attempt:
                _render_attempt_review(attempt)
        except WorkspaceStoreError as error:
            display_study_error(error, "Quiz review")
