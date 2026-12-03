"""
CampusMind AI
=============

Main application shell and Home Page for the CampusMind AI RAG workspace.

Run with:
    streamlit run app.py
"""

import logging
import sys
from pathlib import Path

# ── Ensure project root is on sys.path ───────────────────────────────
PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import streamlit as st

from config import (
    LOG_FILE,
    LOG_DIR,
    STORAGE_BACKEND,
    StorageConfigurationError,
    validate_storage_configuration,
)
from modules.vector_store import list_documents, delete_document
from modules.workspace_store import WorkspaceStoreError, update_document_status
from modules.chat_manager import initialize_history, get_history, get_message_count
from ui.components import (
    apply_custom_css,
    compute_real_study_progress,
    render_continue_learning_section,
    render_hero_section,
    render_illustrated_feature_card,
    render_recent_documents_section,
    render_study_progress_section,
)
from ui.sidebar import render_sidebar
from ui.chat_interface import render_chat_interface
from ui.exam_prep import render_exam_prep_actions
from ui.workspace import render_workspace_page
from ui.quiz_generator import render_quiz_generator_page
from ui.study_progress import render_study_progress_page
from ui.flashcards import render_flashcards_page

# ── Logging Setup ────────────────────────────────────────────────────
if STORAGE_BACKEND == "local":
    LOG_DIR.mkdir(exist_ok=True)

log_handlers = [logging.StreamHandler(sys.stdout)]
if STORAGE_BACKEND == "local":
    log_handlers.insert(0, logging.FileHandler(LOG_FILE, encoding="utf-8"))
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    handlers=log_handlers,
)
logger = logging.getLogger(__name__)

# ── Streamlit Page Config ────────────────────────────────────────────
st.set_page_config(
    page_title="CampusMind AI — Your Campus. Your Knowledge. Your AI.",
    page_icon=":material/school:",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Core Feature Card Definitions ────────────────────────────────────
CORE_FEATURE_CARDS = [
    {
        "illustration": "ask_notes",
        "image": "ask_your_notes.png",
        "image_alt": "Glowing holographic brain surrounded by blue and violet neural signals",
        "title": "Ask Your Notes",
        "description": "Ask questions across your PDFs and get clear, page-cited answers in seconds.",
        "status": "Live",
        "coming_soon": False,
        "button_label": "Open chat",
        "button_icon": ":material/chat:",
        "key": "card_ask_notes",
        "target_page": "Ask Your Notes",
        "hint": None,
    },
    {
        "illustration": "exam_prep",
        "image": "exam_preparation.png",
        "image_alt": "Three-dimensional stack of books topped with a graduation cap",
        "title": "Exam Preparation",
        "description": "Turn dense chapters and syllabi into structured revision points for faster recall.",
        "status": "Live",
        "coming_soon": False,
        "button_label": "Prep mode",
        "button_icon": ":material/quiz:",
        "key": "card_exam_prep",
        "target_page": "Ask Your Notes",
        "hint": "exam_prep",
    },
    {
        "illustration": "smart_notes",
        "image": "smart_notes.png",
        "image_alt": "Glowing glass lightbulb with electric blue and purple filaments",
        "title": "Smart Notes",
        "description": "Break tough concepts into simple definitions, numbered takeaways, and examples.",
        "status": "Live",
        "coming_soon": False,
        "button_label": "Simplify topics",
        "button_icon": ":material/auto_stories:",
        "key": "card_smart_notes",
        "target_page": "Ask Your Notes",
        "hint": "smart_notes",
    },
    {
        "illustration": "subject_library",
        "image": "subject_library.png",
        "image_alt": "Futuristic bookshelf filled with illuminated digital books",
        "title": "Subject Library",
        "description": "Browse indexed college PDFs, inspect page and chunk counts, and manage files.",
        "status": "Live",
        "coming_soon": False,
        "button_label": "View library",
        "button_icon": ":material/library_books:",
        "key": "card_library",
        "target_page": "Subject Library",
        "hint": None,
    },
]

# ── Extended Study Suite Entry Cards ─────────────────────────────────
STUDY_SUITE_TOP_ROW = [
    {
        "illustration": "study_buddy",
        "title": "AI Study Buddy",
        "description": "Guided step-by-step explanations and concept checks grounded in your uploaded PDFs.",
        "status": "Live",
        "coming_soon": False,
        "button_label": "Start with Buddy",
        "button_icon": ":material/smart_toy:",
        "key": "suite_study_buddy",
        "target_page": "Ask Your Notes",
        "hint": "study_buddy",
    },
    {
        "illustration": "exam_arena",
        "title": "AI Quiz Generator",
        "description": "Create document-grounded multiple-choice quizzes and review your saved results.",
        "status": "Live",
        "coming_soon": False,
        "button_label": "Create a quiz",
        "button_icon": ":material/quiz:",
        "key": "suite_exam_arena",
        "target_page": "Quiz Generator",
        "hint": None,
    },
    {
        "illustration": "flashcard_studio",
        "title": "AI Flashcards",
        "description": "Generate source-cited study cards and save your review status for each deck.",
        "status": "Live",
        "coming_soon": False,
        "button_label": "Study flashcards",
        "button_icon": ":material/style:",
        "key": "suite_flashcards",
        "target_page": "AI Flashcards",
        "hint": None,
    },
]


def _initialize_app_state() -> None:
    """Initialize top-level navigation and query handoff state."""
    initialize_history(st.session_state)
    if "active_page" not in st.session_state:
        st.session_state.active_page = "Home"
    if "pending_home_query" not in st.session_state:
        st.session_state.pending_home_query = None
    if "study_mode_hint" not in st.session_state:
        st.session_state.study_mode_hint = None


def _launch_chat_with_query(query: str) -> None:
    """Route a Home Page question into the existing chat interface."""
    st.session_state.pending_home_query = query.strip()
    st.session_state.study_mode_hint = None
    st.session_state.active_page = "Ask Your Notes"
    st.rerun()


def _render_study_suite_section(
    total_docs: int,
    progress_data: dict | None,
) -> None:
    """Render entry cards for the expanded CampusMind AI study suite."""
    st.html(
        """
        <div class="cm-section-head">
            <h2 class="cm-section-title">Explore study suite</h2>
            <span class="cm-section-caption">AI tools built around your campus materials</span>
        </div>
        """,
    )

    top_cols = st.columns(3, gap="medium")
    for col, card in zip(top_cols, STUDY_SUITE_TOP_ROW):
        with col:
            render_illustrated_feature_card(
                illustration_key=card["illustration"],
                title=card["title"],
                description=card["description"],
                status_label=card["status"],
                is_coming_soon=card["coming_soon"],
            )
            if card["coming_soon"]:
                st.button(
                    card["button_label"],
                    key=card["key"],
                    icon=card["button_icon"],
                    disabled=True,
                    width="stretch",
                )
            else:
                if st.button(
                    card["button_label"],
                    key=card["key"],
                    icon=card["button_icon"],
                    width="stretch",
                ):
                    st.session_state.study_mode_hint = card["hint"]
                    st.session_state.active_page = card["target_page"]
                    st.rerun()

    bottom_cols = st.columns(2, gap="medium")
    with bottom_cols[0]:
        render_illustrated_feature_card(
            illustration_key="study_planner",
            title="Smart Study Planner",
            description="Automated daily revision blocks aligned with your syllabus topics and exam dates.",
            status_label="Coming soon",
            is_coming_soon=True,
        )
        st.button(
            "Coming soon",
            key="suite_study_planner",
            icon=":material/schedule:",
            disabled=True,
            width="stretch",
        )

    with bottom_cols[1]:
        if progress_data:
            prog_desc = (
                f"{progress_data['questions_asked']} question(s) asked in this session. "
                "Open the dashboard for persistent Workspace study statistics."
            )
            prog_status = "Live"
            btn_label = "Open dashboard"
        elif total_docs > 0:
            prog_desc = (
                f"You have {total_docs} indexed PDF(s). Track saved answers, study notes, "
                "quiz scores, and recent activity."
            )
            prog_status = "Live"
            btn_label = "View progress"
        else:
            prog_desc = (
                "Upload PDFs, save study answers, and complete quizzes to build persistent "
                "study progress."
            )
            prog_status = "Ready"
            btn_label = "Open dashboard"

        render_illustrated_feature_card(
            illustration_key="learning_progress",
            title="Study Progress",
            description=prog_desc,
            status_label=prog_status,
            is_coming_soon=False,
        )
        if st.button(
            btn_label,
            key="suite_learning_progress",
            icon=":material/trending_up:",
            width="stretch",
        ):
            st.session_state.study_mode_hint = None
            st.session_state.active_page = "Study Progress"
            st.rerun()


def _render_home_page(
    docs_info: list[dict],
    total_docs: int,
    total_chunks: int,
    total_messages: int,
    chat_history: list[dict],
) -> None:
    """Render the upgraded CampusMind AI Home Page."""
    progress_data = compute_real_study_progress(docs_info, chat_history)

    # 1. Animated hero section with personalized welcome & live stats
    render_hero_section(
        total_docs=total_docs,
        total_chunks=total_chunks,
        total_messages=total_messages,
    )

    # 2. Prominent AI search bar with suggested questions
    with st.container(key="home_search_card"):
        with st.form(key="home_search_form", border=False):
            input_col, btn_col = st.columns([5, 1.35], vertical_alignment="center")
            with input_col:
                home_query = st.text_input(
                    "Ask CampusMind AI",
                    key="home_search_input",
                    label_visibility="collapsed",
                    placeholder="Ask anything from your uploaded notes — e.g. 'Explain key rules' or 'Summarize chapter 2'...",
                )
            with btn_col:
                submitted = st.form_submit_button(
                    "Ask AI",
                    icon=":material/arrow_forward:",
                    type="primary",
                    width="stretch",
                )

        if submitted:
            if home_query and home_query.strip():
                _launch_chat_with_query(home_query)
            else:
                st.caption("Type a question above to search your uploaded documents.")

        if total_docs > 0:
            first_doc = str(docs_info[0].get("source", "my notes"))
            with st.container(horizontal=True, vertical_alignment="center"):
                st.caption("Suggested questions:")
                if st.button(
                    f"Summarize {first_doc}",
                    key="quick_doc_summary",
                    icon=":material/bolt:",
                ):
                    _launch_chat_with_query(
                        f"Give me a simple beginner-friendly summary of {first_doc}."
                    )
                if st.button(
                    "Exam key points",
                    key="quick_exam",
                    icon=":material/quiz:",
                ):
                    _launch_chat_with_query(
                        "List the key concepts I should study for an exam from my documents."
                    )
                if st.button(
                    "Important rules & dates",
                    key="quick_rules",
                    icon=":material/event_note:",
                ):
                    _launch_chat_with_query(
                        "What are the most important rules, deadlines, or policies in my documents?"
                    )
        else:
            st.caption("Upload one or more PDF files in the sidebar to unlock AI search and suggestions.")

    # 3. Core 4 illustrated feature cards
    st.html(
        """
        <div class="cm-section-head">
            <h2 class="cm-section-title">Core study tools</h2>
            <span class="cm-section-caption">Grounded in your uploaded college PDFs</span>
        </div>
        """,
    )

    cols = st.columns(4, gap="medium")
    for col, card in zip(cols, CORE_FEATURE_CARDS):
        with col:
            render_illustrated_feature_card(
                illustration_key=card["illustration"],
                title=card["title"],
                description=card["description"],
                status_label=card["status"],
                is_coming_soon=card["coming_soon"],
                image_path=PROJECT_ROOT / "assets" / "illustrations" / card["image"],
                image_alt=card["image_alt"],
            )
            if st.button(
                card["button_label"],
                key=card["key"],
                icon=card["button_icon"],
                width="stretch",
            ):
                st.session_state.study_mode_hint = card["hint"]
                st.session_state.active_page = card["target_page"]
                st.rerun()

    # 4. Continue Learning + Conditional Study Progress (real data only)
    if progress_data:
        cl_col, prog_col = st.columns([1.25, 1], gap="medium")
        with cl_col:
            action, payload = render_continue_learning_section(docs_info, chat_history)
        with prog_col:
            render_study_progress_section(progress_data)
    else:
        action, payload = render_continue_learning_section(docs_info, chat_history)

    if action == "resume_chat":
        st.session_state.active_page = "Ask Your Notes"
        st.rerun()
    elif action == "ask_query" and payload:
        _launch_chat_with_query(payload)

    # 5. Recently accessed documents (real ChromaDB data)
    recent_sources = progress_data["recent_sources"] if progress_data else None
    selected_doc_prompt = render_recent_documents_section(docs_info, recent_sources=recent_sources)
    if selected_doc_prompt:
        _launch_chat_with_query(selected_doc_prompt)

    # 6. New study suite entry cards
    _render_study_suite_section(total_docs, progress_data)


def _render_chat_view(total_docs: int) -> None:
    """Render the existing chat interface inside the CampusMind AI shell."""
    top_left, new_chat_col, top_right = st.columns(
        [3, 1, 1],
        vertical_alignment="center",
    )
    with top_left:
        st.markdown("### Ask Your Notes")
        st.caption("Grounded answers with exact PDF and page citations.")
    with new_chat_col:
        if st.button(
            "New chat",
            key="new_chat_btn",
            icon=":material/add_comment:",
            width="stretch",
        ):
            st.session_state.chat_history = []
            st.session_state.workspace_conversation_id = None
            st.session_state.pop("pending_home_query", None)
            st.rerun()
    with top_right:
        if st.button("Back to Home", key="chat_back_home", icon=":material/arrow_back:", width="stretch"):
            st.session_state.active_page = "Home"
            st.rerun()

    hint = st.session_state.get("study_mode_hint")
    if total_docs > 0 and hint == "exam_prep":
        with st.container(horizontal=True, vertical_alignment="center"):
            st.badge("Exam Prep Mode", icon=":material/quiz:", color="violet")
        render_exam_prep_actions()
    elif total_docs > 0 and hint == "smart_notes":
        with st.container(horizontal=True, vertical_alignment="center"):
            st.badge("Smart Notes Mode", icon=":material/auto_stories:", color="blue")
            if st.button("Create simple study notes", key="hint_notes_btn"):
                st.session_state.pending_home_query = (
                    "Summarize the core definitions and examples from my uploaded documents."
                )
                st.session_state.study_mode_hint = None
                st.rerun()
    elif total_docs > 0 and hint == "study_buddy":
        with st.container(horizontal=True, vertical_alignment="center"):
            st.badge("AI Study Buddy", icon=":material/smart_toy:", color="blue")
            if st.button("Walk me through key concepts", key="hint_buddy_btn"):
                st.session_state.pending_home_query = (
                    "Explain the key concepts in my uploaded documents step by step like a friendly study buddy."
                )
                st.session_state.study_mode_hint = None
                st.rerun()

    if total_docs == 0 and not st.session_state.get("pending_home_query"):
        st.info(
            "Upload college PDF documents in the sidebar to start chatting with your notes.",
            icon=":material/upload_file:",
        )
    else:
        render_chat_interface()


def _render_library_view(docs_info: list[dict]) -> None:
    """Render the Subject Library view backed by existing ChromaDB document state."""
    top_left, top_right = st.columns([4, 1], vertical_alignment="center")
    with top_left:
        st.markdown("### Subject Library")
        st.caption("Manage all PDFs indexed in your ChromaDB knowledge base.")
    with top_right:
        if st.button("Back to Home", key="lib_back_home", icon=":material/arrow_back:", width="stretch"):
            st.session_state.active_page = "Home"
            st.rerun()

    if not docs_info:
        st.info(
            "No documents indexed yet. Use the sidebar uploader to add your study PDFs.",
            icon=":material/library_books:",
        )
        return

    for doc_info in docs_info:
        source = str(doc_info.get("source", "Unknown.pdf"))
        total_pages = int(doc_info.get("total_pages", 0))
        chunk_count = int(doc_info.get("chunk_count", 0))
        doc_hash = str(doc_info.get("doc_hash", ""))

        with st.container(border=True):
            c1, c2, c3 = st.columns([4, 1.4, 1], vertical_alignment="center")
            with c1:
                st.markdown(f"**{source}**")
                st.caption(f"{total_pages} pages · {chunk_count} chunks indexed")
            with c2:
                if st.button(
                    "Ask AI",
                    key=f"lib_ask_{doc_hash}",
                    icon=":material/chat:",
                    width="stretch",
                ):
                    _launch_chat_with_query(f"Summarize the key points in {source}.")
            with c3:
                if st.button(
                    "Remove",
                    key=f"lib_del_{doc_hash}",
                    icon=":material/delete:",
                    width="stretch",
                ):
                    deleted = delete_document(doc_hash)
                    try:
                        update_document_status(doc_hash, "removed")
                    except WorkspaceStoreError:
                        logger.error(
                            "Workspace document status update failed (error_type=WorkspaceStoreError)."
                        )
                    st.toast(f"Removed {deleted} chunks from {source}.")
                    st.rerun()


def main() -> None:
    """Application entry point."""
    try:
        validate_storage_configuration()
    except StorageConfigurationError as error:
        st.error(str(error))
        st.stop()
    apply_custom_css()
    _initialize_app_state()
    render_sidebar()

    docs_info = list_documents()
    total_docs = len(docs_info)
    total_chunks = sum(d.get("chunk_count", 0) for d in docs_info)
    chat_history = get_history(st.session_state)
    total_messages = get_message_count(st.session_state)

    active_page = st.session_state.get("active_page", "Home")

    if active_page == "Home":
        _render_home_page(
            docs_info=docs_info,
            total_docs=total_docs,
            total_chunks=total_chunks,
            total_messages=total_messages,
            chat_history=chat_history,
        )
    elif active_page == "Ask Your Notes":
        _render_chat_view(total_docs)
    elif active_page == "Subject Library":
        _render_library_view(docs_info)
    elif active_page == "My Workspace":
        render_workspace_page()
    elif active_page == "Quiz Generator":
        render_quiz_generator_page(docs_info)
    elif active_page == "Study Progress":
        render_study_progress_page()
    elif active_page == "AI Flashcards":
        render_flashcards_page(docs_info)
    else:
        _render_home_page(
            docs_info=docs_info,
            total_docs=total_docs,
            total_chunks=total_chunks,
            total_messages=total_messages,
            chat_history=chat_history,
        )


if __name__ == "__main__":
    main()
