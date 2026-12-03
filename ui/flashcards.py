"""Persistent, document-grounded flashcard generation and review."""

from __future__ import annotations

import random

import streamlit as st

from modules.study_tools import create_flashcards
from modules.workspace_store import (
    WorkspaceStoreError,
    get_flashcard_deck,
    list_flashcard_decks,
    save_flashcard_deck,
    update_flashcard_review_status,
)
from ui.components import render_source_citations
from ui.study_tools_common import display_study_error, document_choices


def _render_deck(deck: dict, db_path=None) -> None:
    cards = deck["cards"]
    if not cards:
        st.info("This deck does not contain any cards.")
        return

    st.markdown(f"### {deck['title']}")
    st.caption(deck["source_name"])
    metric_cols = st.columns(3)
    metric_cols[0].metric("Total cards", deck["total_cards"])
    metric_cols[1].metric("Known", deck["known_cards"])
    metric_cols[2].metric("Need revision", deck["revision_cards"])

    state_key = "flashcards_order"
    if st.session_state.get("flashcards_order_deck_id") != deck["id"]:
        st.session_state[state_key] = list(range(len(cards)))
        st.session_state["flashcards_order_deck_id"] = deck["id"]
        st.session_state["flashcards_position"] = 0
    order = st.session_state[state_key]
    if len(order) != len(cards):
        order = list(range(len(cards)))
        st.session_state[state_key] = order
        st.session_state["flashcards_position"] = 0

    position = min(
        int(st.session_state.get("flashcards_position", 0)),
        len(cards) - 1,
    )
    card = cards[order[position]]
    st.progress((position + 1) / len(cards))
    st.caption(f"Card {position + 1} of {len(cards)} · {card['review_status'].title()}")

    with st.container(border=True):
        st.markdown(f"#### {card['question']}")
        if st.session_state.get(f"flashcard_revealed_{card['id']}", False):
            st.markdown(card["answer"])
            st.button(
                "Hide answer",
                key=f"flashcard_flip_{deck['id']}_{card['id']}",
                icon=":material/flip_to_front:",
                on_click=lambda card_id=card["id"]: st.session_state.__setitem__(
                    f"flashcard_revealed_{card_id}", False
                ),
            )
        else:
            st.button(
                "Show answer",
                key=f"flashcard_flip_{deck['id']}_{card['id']}",
                icon=":material/flip_to_back:",
                on_click=lambda card_id=card["id"]: st.session_state.__setitem__(
                    f"flashcard_revealed_{card_id}", True
                ),
            )
        render_source_citations([
            {"source": source["source"], "page": source["page"]}
            for source in card["source_pages"]
        ])

    previous_col, next_col = st.columns(2)
    with previous_col:
        if st.button(
            "Previous",
            key=f"flashcard_previous_{deck['id']}",
            icon=":material/arrow_back:",
            disabled=position == 0,
        ):
            st.session_state["flashcards_position"] = position - 1
            st.rerun()
    with next_col:
        if st.button(
            "Next",
            key=f"flashcard_next_{deck['id']}",
            icon=":material/arrow_forward:",
            disabled=position == len(cards) - 1,
        ):
            st.session_state["flashcards_position"] = position + 1
            st.rerun()

    action_cols = st.columns(3)
    with action_cols[0]:
        if st.button(
            "Shuffle",
            key=f"flashcard_shuffle_{deck['id']}",
            icon=":material/shuffle:",
        ):
            random.shuffle(order)
            st.session_state[state_key] = order
            st.session_state["flashcards_position"] = 0
            st.rerun()
    with action_cols[1]:
        if st.button(
            "Know",
            key=f"flashcard_known_{card['id']}",
            icon=":material/check_circle:",
            disabled=card["review_status"] == "known",
        ):
            try:
                update_flashcard_review_status(
                    deck["id"],
                    card["id"],
                    "known",
                    db_path=db_path,
                )
                st.toast("Marked as known.")
                st.rerun()
            except Exception as error:
                display_study_error(error, "Flashcard review")
    with action_cols[2]:
        if st.button(
            "Need Revision",
            key=f"flashcard_revision_{card['id']}",
            icon=":material/replay:",
            disabled=card["review_status"] == "revision",
        ):
            try:
                update_flashcard_review_status(
                    deck["id"],
                    card["id"],
                    "revision",
                    db_path=db_path,
                )
                st.toast("Added to cards needing revision.")
                st.rerun()
            except Exception as error:
                display_study_error(error, "Flashcard review")


def render_flashcards_page(
    documents: list[dict],
    db_path=None,
) -> None:
    """Render the flashcard creator, saved decks, and persistent review actions."""
    st.markdown("## AI Flashcards")
    st.caption(
        "Build citation-grounded cards from one document, then save your review "
        "progress for next time."
    )
    choices, by_label = document_choices(documents)
    if choices:
        selected_label = st.selectbox(
            "Study document",
            choices,
            key="flashcards_document",
        )
        selected_document = by_label[selected_label]
        card_count = st.selectbox(
            "Number of cards",
            options=[5, 10, 15],
            key="flashcards_card_count",
        )
        if st.button(
            "Generate flashcards",
            key="flashcards_generate",
            type="primary",
            icon=":material/auto_awesome:",
            disabled=not selected_document.get("doc_hash"),
        ):
            try:
                with st.spinner("Finding useful concepts and creating your cards..."):
                    cards = create_flashcards(
                        str(selected_document["doc_hash"]),
                        int(card_count),
                    )
                deck_id = save_flashcard_deck(
                    document_id=str(selected_document["doc_hash"]),
                    source_name=str(selected_document.get("source") or ""),
                    cards=cards,
                    db_path=db_path,
                )
                st.session_state["flashcards_pending_select_id"] = deck_id
                st.session_state["flashcards_order_deck_id"] = None
                st.toast("Flashcard deck saved.")
                st.rerun()
            except Exception as error:
                display_study_error(error, "Flashcard generation")
    else:
        st.info(
            "Upload and process a PDF in the sidebar before creating flashcards.",
            icon=":material/upload_file:",
        )

    try:
        decks = list_flashcard_decks(db_path=db_path)
    except WorkspaceStoreError as error:
        display_study_error(error, "Flashcard library")
        return

    if not decks:
        st.info("Generated decks will be saved here so you can reopen them later.")
        return

    deck_by_id = {deck["id"]: deck for deck in decks}
    pending_id = st.session_state.pop("flashcards_pending_select_id", None)
    if pending_id in deck_by_id:
        st.session_state["flashcards_deck_selector"] = pending_id
    options = [None, *deck_by_id]
    selected_id = st.selectbox(
        "Saved flashcard decks",
        options=options,
        format_func=lambda value: (
            "Choose a deck"
            if value is None
            else f"{deck_by_id[value]['title']} · "
            f"{deck_by_id[value]['total_cards']} cards"
        ),
        key="flashcards_deck_selector",
    )
    if selected_id:
        try:
            deck = get_flashcard_deck(selected_id, db_path=db_path)
            if deck:
                st.divider()
                _render_deck(deck, db_path=db_path)
        except WorkspaceStoreError as error:
            display_study_error(error, "Flashcard deck")
