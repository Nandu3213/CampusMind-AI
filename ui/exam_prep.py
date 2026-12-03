import streamlit as st

from modules.exam_prep import EXAM_PREP_ACTIONS


def render_exam_prep_actions() -> None:
    """Render the exam-preparation actions and route each into the chat pipeline."""
    with st.container(horizontal=True, vertical_alignment="center"):
        for action in EXAM_PREP_ACTIONS:
            if st.button(
                action["label"],
                key=action["key"],
                icon=action["icon"],
            ):
                st.session_state.pending_home_query = action["query"]
                st.rerun()
