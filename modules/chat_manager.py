"""
Chat History Manager
====================

Manages conversation state for the Streamlit app using
``st.session_state`` as the backing store.

Design Decisions:
- **Session-state backed**: Streamlit re-runs the entire script on
  every interaction.  ``st.session_state`` is the only reliable way
  to persist data across reruns within one browser session.
- **Pure-data approach**: This module works with plain dicts
  ({"role": str, "content": str, "sources": list}) so it's easy
  to test without Streamlit running.  The UI layer injects
  ``st.session_state`` at runtime.
- **Source tracking**: Each assistant message stores its source
  citations alongside the text, so the UI can render expandable
  reference panels per message.
- **Max history**: Only the last N turns are sent to the LLM to
  stay within token limits, but the full history is kept for display.
"""

import logging
from typing import Any

from config import MAX_HISTORY_TURNS

logger = logging.getLogger(__name__)

# ── Type alias ───────────────────────────────────────────────────────
Message = dict[str, Any]
# {"role": "user"|"assistant", "content": str, "sources": list[dict] | None}


def initialize_history(session_state: dict) -> None:
    """
    Ensure the session state has a chat_history key.

    Call this once at app startup.

    Parameters
    ----------
    session_state : dict
        Streamlit's ``st.session_state`` (or a plain dict for testing).
    """
    if "chat_history" not in session_state:
        session_state["chat_history"] = []
        logger.info("Chat history initialized.")


def add_user_message(session_state: dict, content: str) -> None:
    """
    Append a user message to the conversation history.

    Parameters
    ----------
    session_state : dict
        Session state containing ``chat_history``.
    content : str
        The user's message text.
    """
    initialize_history(session_state)
    session_state["chat_history"].append({
        "role": "user",
        "content": content,
        "sources": None,
    })
    logger.debug("User message added (%d chars).", len(content))


def add_assistant_message(
    session_state: dict,
    content: str,
    sources: list[dict] | None = None,
) -> None:
    """
    Append an assistant message to the conversation history.

    Parameters
    ----------
    session_state : dict
        Session state containing ``chat_history``.
    content : str
        The assistant's response text.
    sources : list[dict] | None
        Source citations for this response.
    """
    initialize_history(session_state)
    session_state["chat_history"].append({
        "role": "assistant",
        "content": content,
        "sources": sources,
    })
    logger.debug(
        "Assistant message added (%d chars, %d sources).",
        len(content),
        len(sources) if sources else 0,
    )


def get_history(session_state: dict) -> list[Message]:
    """
    Return the full chat history.

    Parameters
    ----------
    session_state : dict
        Session state containing ``chat_history``.

    Returns
    -------
    list[Message]
        The complete conversation history.
    """
    initialize_history(session_state)
    return session_state["chat_history"]


def get_history_for_llm(
    session_state: dict,
    max_turns: int = MAX_HISTORY_TURNS,
) -> list[dict]:
    """
    Return recent history formatted for the LLM prompt.

    Only includes role and content (strips sources), and limits
    to the most recent ``max_turns`` exchanges.

    Parameters
    ----------
    session_state : dict
        Session state containing ``chat_history``.
    max_turns : int
        Maximum number of recent conversation turns.

    Returns
    -------
    list[dict]
        List of {"role": str, "content": str}.
    """
    history = get_history(session_state)
    # Take last N*2 messages (each turn = user + assistant)
    recent = history[-(max_turns * 2):]
    return [
        {"role": msg["role"], "content": msg["content"]}
        for msg in recent
    ]


def clear_history(session_state: dict) -> None:
    """
    Clear the entire conversation history.

    Parameters
    ----------
    session_state : dict
        Session state containing ``chat_history``.
    """
    session_state["chat_history"] = []
    logger.info("Chat history cleared.")


def get_message_count(session_state: dict) -> int:
    """Return the total number of messages in the history."""
    initialize_history(session_state)
    return len(session_state["chat_history"])
