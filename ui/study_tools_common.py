"""Shared presentation helpers for the persistent study-tool pages."""

from __future__ import annotations

import logging
import streamlit as st

from modules.llm_chain import LLMProviderError, MissingAPIKeyError, StudyContentError
from modules.workspace_store import WorkspaceStoreError

logger = logging.getLogger(__name__)


def document_choices(documents: list[dict]) -> tuple[list[str], dict[str, dict]]:
    choices = []
    by_label = {}
    for index, document in enumerate(documents):
        source = str(document.get("source") or "Uploaded document")
        document_id = str(document.get("doc_hash") or "")
        label = f"{source} · {document_id[:8]}" if document_id else source
        if label in by_label:
            label = f"{label} ({index + 1})"
        choices.append(label)
        by_label[label] = document
    return choices, by_label


def display_study_error(error: Exception, feature: str) -> None:
    if isinstance(error, StudyContentError):
        st.warning(error.user_message)
    elif isinstance(error, LLMProviderError):
        st.error(error.user_message)
    elif isinstance(error, MissingAPIKeyError):
        st.error("Gemini is not configured. Ask the workspace owner to set it up.")
    elif isinstance(error, WorkspaceStoreError):
        st.error("Workspace storage is unavailable. Please try again.")
    else:
        logger.error(
            "%s failed (error_type=%s).",
            feature,
            type(error).__name__,
        )
        st.error(f"{feature} could not be completed. Please try again.")
