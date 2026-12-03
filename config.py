"""
Central configuration for the College Knowledge Assistant.

All tuneable parameters and environment variables are defined here,
keeping the rest of the codebase free of magic constants.
"""

import math
import os
from pathlib import Path
from dotenv import load_dotenv
import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

# ── Load .env file ───────────────────────────────────────────────────
load_dotenv()


def _setting(name: str, default: str = "") -> str:
    """Read an environment setting, then a root-level Streamlit secret."""
    value = os.getenv(name)
    if value is not None:
        return value
    try:
        value = st.secrets.get(name, default)
    except StreamlitSecretNotFoundError:
        value = default
    return str(value)


STORAGE_BACKEND = _setting("STORAGE_BACKEND", "local").strip().casefold()
if STORAGE_BACKEND not in {"local", "supabase"}:
    raise ValueError("STORAGE_BACKEND must be 'local' or 'supabase'.")

# ── Paths ────────────────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).resolve().parent
DATA_DIR = PROJECT_ROOT / "data"
CHROMA_DB_DIR = DATA_DIR / "chroma_db"
LOG_DIR = PROJECT_ROOT / "logs"
LOG_FILE = LOG_DIR / "app.log"

# Local directories are created only in local mode. Cloud mode must never
# silently initialize an empty local store as a fallback.
if STORAGE_BACKEND == "local":
    DATA_DIR.mkdir(exist_ok=True)
    CHROMA_DB_DIR.mkdir(exist_ok=True)
    LOG_DIR.mkdir(exist_ok=True)

# ── API Keys ─────────────────────────────────────────────────────────
GOOGLE_API_KEY = _setting("GOOGLE_API_KEY")
SUPABASE_URL = _setting("SUPABASE_URL").rstrip("/")
SUPABASE_SERVICE_ROLE_KEY = _setting("SUPABASE_SERVICE_ROLE_KEY")


class StorageConfigurationError(RuntimeError):
    """Raised when the selected storage backend is not configured."""


def validate_storage_configuration() -> None:
    """Validate the selected backend without contacting external services."""
    if STORAGE_BACKEND == "supabase":
        missing = [
            name
            for name, value in (
                ("SUPABASE_URL", SUPABASE_URL),
                ("SUPABASE_SERVICE_ROLE_KEY", SUPABASE_SERVICE_ROLE_KEY),
            )
            if not value
        ]
        if missing:
            raise StorageConfigurationError(
                "Supabase storage is selected but configuration is missing: "
                + ", ".join(missing)
            )

# ── Chunking Parameters ─────────────────────────────────────────────
CHUNK_SIZE = int(_setting("CHUNK_SIZE", "1000"))
CHUNK_OVERLAP = int(_setting("CHUNK_OVERLAP", "200"))

# ── Embedding Model ─────────────────────────────────────────────────
EMBEDDING_MODEL_NAME = _setting(
    "EMBEDDING_MODEL_NAME",
    "sentence-transformers/all-MiniLM-L6-v2",
)

# ── LLM ──────────────────────────────────────────────────────────────

# ── LLM ──────────────────────────────────────────────────────────────
LLM_MODEL_NAME = _setting("LLM_MODEL_NAME", "gemini-3.5-flash-lite")
LLM_TEMPERATURE = float(_setting("LLM_TEMPERATURE", "0.3"))
LLM_REQUEST_TIMEOUT_SECONDS = float(
    _setting("LLM_REQUEST_TIMEOUT_SECONDS", "30")
)
if (
    not math.isfinite(LLM_REQUEST_TIMEOUT_SECONDS)
    or LLM_REQUEST_TIMEOUT_SECONDS < 0.001
):
    raise ValueError(
        "LLM_REQUEST_TIMEOUT_SECONDS must be finite and at least 0.001."
    )


# ── Retrieval ────────────────────────────────────────────────────────
RETRIEVAL_TOP_K = int(_setting("RETRIEVAL_TOP_K", "5"))
RETRIEVAL_MAX_DISTANCE = float(_setting("RETRIEVAL_MAX_DISTANCE", "1.2"))

# ── Chat History ─────────────────────────────────────────────────────
MAX_HISTORY_TURNS = int(_setting("MAX_HISTORY_TURNS", "10"))

# ── ChromaDB ─────────────────────────────────────────────────────────
CHROMA_COLLECTION_NAME = _setting("CHROMA_COLLECTION_NAME", "college_docs")
