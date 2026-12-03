"""SQLite persistence for saved documents, study outputs, and conversations."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sqlite3
import uuid
from typing import Any, Iterator

from config import DATA_DIR, STORAGE_BACKEND
from modules.exam_prep import get_exam_intents, normalize_exam_query

WORKSPACE_DB_PATH = DATA_DIR / "workspace.sqlite3"
SCHEMA_VERSION = 2

WORKSPACE_CATEGORIES = {
    "my_documents": "My Documents",
    "my_questions": "My Questions",
    "ai_study_notes": "AI Study Notes",
    "exam_preparation": "Exam Preparation",
    "saved_conversations": "Saved Conversations",
}

_ITEM_CATEGORIES = set(WORKSPACE_CATEGORIES) - {"saved_conversations"}
_SUBJECT_STOP_WORDS = {
    "a", "about", "all", "an", "and", "answer", "answers", "based", "brief",
    "checklist", "concept", "concepts", "create", "document", "documents",
    "each", "exam", "explain", "for", "from", "generate", "give", "important",
    "include", "key", "list", "long", "make", "me", "my", "notes", "of", "on",
    "pdf", "pdfs", "points", "prepare", "preparation", "prep", "question",
    "questions", "revision", "revise", "short", "should", "study", "the",
    "this", "topic", "topics", "uploaded", "what", "with",
}
_OUTPUT_TITLES = {
    "important_questions": "Important Exam Questions",
    "revision_checklist": "Revision Checklist",
    "revision_notes": "Exam Revision Notes",
    "key_concepts": "Key Concepts",
    "key_topics": "Key Topics",
    "topic_wise": "Topic-wise Preparation",
    "exam_overview": "Exam Preparation",
    "abstention": "Insufficient Document Context",
    "system_notice": "Chat Notice",
    "study_notes": "Study Notes",
    "smart_notes": "Smart Notes",
    "explanation": "Explanation",
    "answer": "Answer",
}


class WorkspaceStoreError(RuntimeError):
    """A safe, user-presentable error from Workspace persistence."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def _json_dump(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)


def _json_load(value: str | None, fallback: Any) -> Any:
    return fallback if not value else json.loads(value)


def _connection_path(db_path: str | Path | None) -> Path:
    return Path(db_path) if db_path is not None else WORKSPACE_DB_PATH


def _cloud_store(db_path: str | Path | None = None):
    if db_path is not None or STORAGE_BACKEND != "supabase":
        return None
    from modules import supabase_workspace_store

    return supabase_workspace_store


@contextmanager
def _connection(db_path: str | Path | None = None) -> Iterator[sqlite3.Connection]:
    path = _connection_path(db_path)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(str(path), timeout=10)
    except (OSError, sqlite3.Error):
        raise WorkspaceStoreError("Workspace storage is unavailable.") from None

    connection.row_factory = sqlite3.Row
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        _ensure_schema(connection)
        yield connection
        connection.commit()
    except sqlite3.Error:
        connection.rollback()
        raise WorkspaceStoreError("Workspace storage operation failed.") from None
    finally:
        connection.close()


def _ensure_schema(connection: sqlite3.Connection) -> None:
    version = int(connection.execute("PRAGMA user_version").fetchone()[0])
    if version > SCHEMA_VERSION:
        raise WorkspaceStoreError(
            "Workspace data was created by a newer application version."
        )
    if version == SCHEMA_VERSION:
        return
    if version == 1:
        _migrate_v1_to_v2(connection)
        return

    existing_tables = connection.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' "
        "AND name NOT LIKE 'sqlite_%'"
    ).fetchall()
    if existing_tables:
        raise WorkspaceStoreError(
            "Workspace database has an unrecognized schema; no data was changed."
        )

    connection.executescript(
        """
        BEGIN IMMEDIATE;
        CREATE TABLE workspace_conversations (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            source_filenames_json TEXT NOT NULL DEFAULT '[]',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE workspace_items (
            id TEXT PRIMARY KEY,
            conversation_id TEXT REFERENCES workspace_conversations(id)
                ON DELETE CASCADE,
            turn_id TEXT,
            title TEXT NOT NULL,
            category TEXT NOT NULL CHECK (
                category IN (
                    'my_documents',
                    'my_questions',
                    'ai_study_notes',
                    'exam_preparation'
                )
            ),
            item_type TEXT NOT NULL,
            input_text TEXT NOT NULL DEFAULT '',
            content TEXT NOT NULL DEFAULT '',
            document_id TEXT,
            document_ids_json TEXT NOT NULL DEFAULT '[]',
            source_filenames_json TEXT NOT NULL DEFAULT '[]',
            page_references_json TEXT NOT NULL DEFAULT '[]',
            metadata_json TEXT NOT NULL DEFAULT '{}',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE INDEX idx_workspace_items_category_created
            ON workspace_items(category, created_at DESC);
        CREATE INDEX idx_workspace_items_conversation
            ON workspace_items(conversation_id, created_at);
        CREATE INDEX idx_workspace_items_turn
            ON workspace_items(turn_id);
        CREATE UNIQUE INDEX idx_workspace_documents_document_id
            ON workspace_items(document_id)
            WHERE category = 'my_documents' AND document_id IS NOT NULL;
        CREATE INDEX idx_workspace_conversations_updated
            ON workspace_conversations(updated_at DESC);
        PRAGMA user_version = 1;
        COMMIT;
        """
    )
    _migrate_v1_to_v2(connection)


def _migrate_v1_to_v2(connection: sqlite3.Connection) -> None:
    """Add persistent quiz and flashcard storage without altering Workspace rows."""
    connection.executescript(
        """
        BEGIN IMMEDIATE;
        CREATE TABLE IF NOT EXISTS workspace_quiz_attempts (
            id TEXT PRIMARY KEY,
            document_id TEXT NOT NULL,
            source_name TEXT NOT NULL,
            subject TEXT NOT NULL,
            title TEXT NOT NULL,
            total_questions INTEGER NOT NULL CHECK (total_questions > 0),
            correct_count INTEGER NOT NULL CHECK (
                correct_count >= 0 AND correct_count <= total_questions
            ),
            percentage REAL NOT NULL CHECK (percentage >= 0 AND percentage <= 100),
            questions_json TEXT NOT NULL,
            completed_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_workspace_quiz_completed
            ON workspace_quiz_attempts(completed_at DESC);
        CREATE INDEX IF NOT EXISTS idx_workspace_quiz_subject
            ON workspace_quiz_attempts(subject, completed_at DESC);
        CREATE TABLE IF NOT EXISTS workspace_flashcard_decks (
            id TEXT PRIMARY KEY,
            document_id TEXT NOT NULL,
            source_name TEXT NOT NULL,
            subject TEXT NOT NULL,
            title TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_workspace_flashcard_decks_updated
            ON workspace_flashcard_decks(updated_at DESC);
        CREATE TABLE IF NOT EXISTS workspace_flashcards (
            id TEXT PRIMARY KEY,
            deck_id TEXT NOT NULL REFERENCES workspace_flashcard_decks(id)
                ON DELETE CASCADE,
            position INTEGER NOT NULL CHECK (position >= 0),
            question TEXT NOT NULL,
            answer TEXT NOT NULL,
            source_pages_json TEXT NOT NULL DEFAULT '[]',
            review_status TEXT NOT NULL DEFAULT 'new' CHECK (
                review_status IN ('new', 'known', 'revision')
            ),
            reviewed_at TEXT,
            UNIQUE (deck_id, position)
        );
        CREATE INDEX IF NOT EXISTS idx_workspace_flashcards_deck_position
            ON workspace_flashcards(deck_id, position);
        CREATE INDEX IF NOT EXISTS idx_workspace_flashcards_review_status
            ON workspace_flashcards(review_status);
        PRAGMA user_version = 2;
        COMMIT;
        """
    )


def initialize_workspace(db_path: str | Path | None = None) -> None:
    """Create the versioned schema if the target is new; preserve unknown schemas."""
    cloud = _cloud_store(db_path)
    if cloud:
        return cloud.initialize_workspace()
    with _connection(db_path):
        pass


def _format_subject(value: str) -> str:
    words = re.findall(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*", value)
    acronyms = {"ai", "dbms", "pdf", "sql", "os", "api"}
    formatted = []
    for word in words[:6]:
        if word.casefold() in acronyms:
            formatted.append(word.upper())
        elif re.fullmatch(r"unit[- ]?[ivx0-9]+", word, re.IGNORECASE):
            unit = re.sub(r"^unit[- ]?", "", word, flags=re.IGNORECASE)
            formatted.append(f"Unit {unit.upper()}")
        else:
            formatted.append(word.capitalize())
    return " ".join(formatted)


def _subject_from_text(
    text: str,
    source_filenames: list[str] | None = None,
) -> str:
    cleaned = re.sub(r"\[[^\]]+\]", " ", text or "")
    cleaned = re.sub(
        r"\b(?:from|in|using|based on)\s+(?:my\s+)?(?:uploaded\s+)?"
        r"(?:documents?|pdfs?)\b.*$",
        " ",
        cleaned,
        flags=re.IGNORECASE,
    )
    words = re.findall(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*", cleaned)
    subject_words = [
        word for word in words
        if word.casefold() not in _SUBJECT_STOP_WORDS
        and not word.isdigit()
    ]
    subject = _format_subject(" ".join(subject_words[:5]))
    if subject:
        return subject

    if source_filenames:
        stem = Path(source_filenames[0]).stem
        return _format_subject(stem)
    return ""


def generate_item_title(
    text: str,
    item_type: str,
    source_filenames: list[str] | None = None,
) -> str:
    """Generate a concise local title without an extra model/API request."""
    item_type = item_type.casefold().strip()
    source_filenames = source_filenames or []
    subject = _subject_from_text(
        normalize_exam_query(text),
        source_filenames,
    )

    if item_type == "question":
        original = re.sub(r"\s+", " ", (text or "").strip()).rstrip("?.! ")
        match = re.match(
            r"^(?:what\s+is|explain|define|describe)\s+(.+)$",
            original,
            flags=re.IGNORECASE,
        )
        if match:
            subject = _subject_from_text(
                normalize_exam_query(match.group(1)),
                source_filenames,
            ) or subject
            return f"Explain {subject}" if subject else "Study Question"
        if original and not subject:
            return original[:72]
        return f"Study Question: {subject}" if subject else "Study Question"

    label = _OUTPUT_TITLES.get(item_type, "Study Material")
    if subject:
        return f"{subject} - {label}"
    return label


def classify_output(query: str, exam_mode: bool = False) -> tuple[str, str]:
    """Map an interaction to a Workspace output category and type."""
    intents = get_exam_intents(query, exam_mode=exam_mode)
    if intents:
        priority = (
            "important_questions",
            "revision_checklist",
            "revision_notes",
            "key_concepts",
            "key_topics",
            "topic_wise",
            "exam_overview",
        )
        for item_type in priority:
            if item_type in intents:
                return "exam_preparation", item_type

    lowered = query.casefold()
    if any(term in lowered for term in ("summarize", "summary", "study note", "smart note")):
        return "ai_study_notes", "smart_notes"
    if any(term in lowered for term in ("explain", "what is", "how does", "define")):
        return "ai_study_notes", "explanation"
    return "my_questions", "answer"


def _unique_title(
    connection: sqlite3.Connection,
    title: str,
    category: str,
    exclude_id: str | None = None,
) -> str:
    base = re.sub(r"\s+", " ", (title or "").strip())[:160] or "Saved study item"
    candidate = base
    suffix = 2
    while True:
        query = (
            "SELECT 1 FROM workspace_items "
            "WHERE category = ? AND title = ? COLLATE NOCASE"
        )
        params: list[Any] = [category, candidate]
        if exclude_id:
            query += " AND id != ?"
            params.append(exclude_id)
        if not connection.execute(query, params).fetchone():
            return candidate
        ending = f" ({suffix})"
        candidate = f"{base[:160 - len(ending)]}{ending}"
        suffix += 1


def _unique_conversation_title(
    connection: sqlite3.Connection,
    title: str,
    exclude_id: str | None = None,
) -> str:
    base = re.sub(r"\s+", " ", (title or "").strip())[:160] or "Study Conversation"
    candidate = base
    suffix = 2
    while True:
        query = (
            "SELECT 1 FROM workspace_conversations "
            "WHERE title = ? COLLATE NOCASE"
        )
        params: list[Any] = [candidate]
        if exclude_id:
            query += " AND id != ?"
            params.append(exclude_id)
        if not connection.execute(query, params).fetchone():
            return candidate
        ending = f" ({suffix})"
        candidate = f"{base[:160 - len(ending)]}{ending}"
        suffix += 1


def create_conversation(
    title: str,
    source_filenames: list[str] | None = None,
    db_path: str | Path | None = None,
) -> str:
    """Create a durable conversation and return its ID."""
    cloud = _cloud_store(db_path)
    if cloud:
        return cloud.create_conversation(title, source_filenames)
    conversation_id = str(uuid.uuid4())
    now = _now()
    with _connection(db_path) as connection:
        unique_title = _unique_conversation_title(connection, title)
        connection.execute(
            "INSERT INTO workspace_conversations "
            "(id, title, source_filenames_json, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                conversation_id,
                unique_title,
                _json_dump(source_filenames or []),
                now,
                now,
            ),
        )
    return conversation_id


def save_workspace_item(
    *,
    category: str,
    item_type: str,
    title: str,
    content: str = "",
    input_text: str = "",
    conversation_id: str | None = None,
    turn_id: str | None = None,
    document_id: str | None = None,
    source_filenames: list[str] | None = None,
    page_references: list[dict[str, Any]] | None = None,
    document_ids: list[str] | None = None,
    metadata: dict[str, Any] | None = None,
    db_path: str | Path | None = None,
) -> str:
    """Save a question, generated output, or document record."""
    cloud = _cloud_store(db_path)
    if cloud:
        return cloud.save_workspace_item(
            category=category,
            item_type=item_type,
            title=title,
            content=content,
            input_text=input_text,
            conversation_id=conversation_id,
            turn_id=turn_id,
            document_id=document_id,
            source_filenames=source_filenames,
            page_references=page_references,
            document_ids=document_ids,
            metadata=metadata,
        )
    if category not in _ITEM_CATEGORIES:
        raise ValueError(f"Unsupported Workspace category: {category}")

    source_filenames = list(dict.fromkeys(source_filenames or []))
    page_references = page_references or []
    document_ids = list(dict.fromkeys(document_ids or []))
    metadata = metadata or {}
    item_id = str(uuid.uuid4())
    now = _now()

    with _connection(db_path) as connection:
        if conversation_id and not connection.execute(
            "SELECT 1 FROM workspace_conversations WHERE id = ?",
            (conversation_id,),
        ).fetchone():
            raise WorkspaceStoreError("The saved conversation no longer exists.")

        if category == "my_documents" and document_id:
            existing = connection.execute(
                "SELECT id, source_filenames_json, metadata_json "
                "FROM workspace_items WHERE category = 'my_documents' "
                "AND document_id = ?",
                (document_id,),
            ).fetchone()
            if existing:
                existing_sources = _json_load(existing["source_filenames_json"], [])
                combined_sources = list(dict.fromkeys(existing_sources + source_filenames))
                existing_metadata = _json_load(existing["metadata_json"], {})
                existing_metadata.update(metadata)
                connection.execute(
                    "UPDATE workspace_items SET source_filenames_json = ?, "
                    "metadata_json = ?, updated_at = ? WHERE id = ?",
                    (
                        _json_dump(combined_sources),
                        _json_dump(existing_metadata),
                        now,
                        existing["id"],
                    ),
                )
                return str(existing["id"])

        unique_title = _unique_title(connection, title, category)
        connection.execute(
            """
            INSERT INTO workspace_items (
                id, conversation_id, turn_id, title, category, item_type,
                input_text, content, document_id, document_ids_json, source_filenames_json,
                page_references_json, metadata_json, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                item_id,
                conversation_id,
                turn_id,
                unique_title,
                category,
                item_type,
                input_text,
                content,
                document_id,
                _json_dump(document_ids),
                _json_dump(source_filenames),
                _json_dump(page_references),
                _json_dump(metadata),
                now,
                now,
            ),
        )
        if conversation_id:
            connection.execute(
                "UPDATE workspace_conversations SET updated_at = ? WHERE id = ?",
                (now, conversation_id),
            )
    return item_id


def save_document_record(
    *,
    source_name: str,
    document_id: str | None,
    status: str,
    total_pages: int = 0,
    chunk_count: int = 0,
    stored_file_id: str | None = None,
    db_path: str | Path | None = None,
) -> str:
    """Save upload metadata only; PDF bytes remain in their existing location."""
    cloud = _cloud_store(db_path)
    if cloud:
        return cloud.save_document_record(
            source_name=source_name,
            document_id=document_id,
            status=status,
            total_pages=total_pages,
            chunk_count=chunk_count,
            stored_file_id=stored_file_id,
        )
    title = _format_subject(Path(source_name).stem) or "Uploaded PDF"
    return save_workspace_item(
        category="my_documents",
        item_type="document",
        title=title,
        content="",
        document_id=document_id,
        document_ids=[document_id] if document_id else [],
        source_filenames=[source_name],
        metadata={
            "status": status,
            "total_pages": int(total_pages),
            "chunk_count": int(chunk_count),
            "subject": title,
            "stored_file_id": stored_file_id,
        },
        db_path=db_path,
    )


def update_document_status(
    document_id: str,
    status: str,
    db_path: str | Path | None = None,
) -> bool:
    """Update Workspace metadata after a document is removed from ChromaDB."""
    cloud = _cloud_store(db_path)
    if cloud:
        return cloud.update_document_status(document_id, status)
    with _connection(db_path) as connection:
        row = connection.execute(
            "SELECT id, metadata_json FROM workspace_items "
            "WHERE category = 'my_documents' AND document_id = ?",
            (document_id,),
        ).fetchone()
        if not row:
            return False
        metadata = _json_load(row["metadata_json"], {})
        metadata["status"] = status
        connection.execute(
            "UPDATE workspace_items SET metadata_json = ?, updated_at = ? WHERE id = ?",
            (_json_dump(metadata), _now(), row["id"]),
        )
    return True


def list_items(
    category: str | None = None,
    query: str = "",
    sort: str = "newest",
    limit: int = 500,
    db_path: str | Path | None = None,
) -> list[dict[str, Any]]:
    """List saved items with optional category, text, and order filters."""
    cloud = _cloud_store(db_path)
    if cloud:
        return cloud.list_items(category, query, sort, limit)
    if category is not None and category not in _ITEM_CATEGORIES:
        raise ValueError(f"Unsupported Workspace category: {category}")
    if sort not in {"newest", "oldest"}:
        raise ValueError("sort must be 'newest' or 'oldest'")
    if limit < 1:
        raise ValueError("limit must be positive")

    clauses = []
    params: list[Any] = []
    if category:
        clauses.append("category = ?")
        params.append(category)
    if query.strip():
        clauses.append(
            "(title LIKE ? OR content LIKE ? OR input_text LIKE ? "
            "OR source_filenames_json LIKE ?)"
        )
        pattern = f"%{query.strip()}%"
        params.extend([pattern] * 4)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    direction = "DESC" if sort == "newest" else "ASC"
    sql = (
        "SELECT * FROM workspace_items "
        f"{where} ORDER BY created_at {direction}, rowid {direction} LIMIT ?"
    )
    params.append(limit)

    with _connection(db_path) as connection:
        rows = connection.execute(sql, params).fetchall()
    return [_item_from_row(row) for row in rows]


def _item_from_row(row: sqlite3.Row) -> dict[str, Any]:
    item = dict(row)
    item["document_ids"] = _json_load(item.pop("document_ids_json"), [])
    item["source_filenames"] = _json_load(item.pop("source_filenames_json"), [])
    item["page_references"] = _json_load(item.pop("page_references_json"), [])
    item["metadata"] = _json_load(item.pop("metadata_json"), {})
    return item


def get_item(item_id: str, db_path: str | Path | None = None) -> dict[str, Any] | None:
    cloud = _cloud_store(db_path)
    if cloud:
        return cloud.get_item(item_id)
    with _connection(db_path) as connection:
        row = connection.execute(
            "SELECT * FROM workspace_items WHERE id = ?",
            (item_id,),
        ).fetchone()
    return _item_from_row(row) if row else None


def get_turn_items(
    turn_id: str,
    db_path: str | Path | None = None,
) -> list[dict[str, Any]]:
    cloud = _cloud_store(db_path)
    if cloud:
        return cloud.get_turn_items(turn_id)
    with _connection(db_path) as connection:
        rows = connection.execute(
            "SELECT * FROM workspace_items WHERE turn_id = ? "
            "ORDER BY created_at, rowid",
            (turn_id,),
        ).fetchall()
    return [_item_from_row(row) for row in rows]


def rename_item(
    item_id: str,
    title: str,
    db_path: str | Path | None = None,
) -> bool:
    cloud = _cloud_store(db_path)
    if cloud:
        return cloud.rename_item(item_id, title)
    normalized_title = re.sub(r"\s+", " ", (title or "").strip())
    if not normalized_title:
        raise ValueError("A title is required.")

    with _connection(db_path) as connection:
        row = connection.execute(
            "SELECT category FROM workspace_items WHERE id = ?",
            (item_id,),
        ).fetchone()
        if not row:
            return False
        unique_title = _unique_title(
            connection,
            normalized_title,
            row["category"],
            exclude_id=item_id,
        )
        connection.execute(
            "UPDATE workspace_items SET title = ?, updated_at = ? WHERE id = ?",
            (unique_title, _now(), item_id),
        )
    return True


def delete_item(item_id: str, db_path: str | Path | None = None) -> bool:
    cloud = _cloud_store(db_path)
    if cloud:
        return cloud.delete_item(item_id)
    with _connection(db_path) as connection:
        cursor = connection.execute(
            "DELETE FROM workspace_items WHERE id = ?",
            (item_id,),
        )
    return cursor.rowcount > 0


def list_conversations(
    query: str = "",
    sort: str = "newest",
    limit: int = 500,
    db_path: str | Path | None = None,
) -> list[dict[str, Any]]:
    cloud = _cloud_store(db_path)
    if cloud:
        return cloud.list_conversations(query, sort, limit)
    if sort not in {"newest", "oldest"}:
        raise ValueError("sort must be 'newest' or 'oldest'")
    if limit < 1:
        raise ValueError("limit must be positive")
    clauses = []
    params: list[Any] = []
    if query.strip():
        clauses.append(
            "(c.title LIKE ? OR EXISTS (SELECT 1 FROM workspace_items i "
            "WHERE i.conversation_id = c.id AND "
            "(i.title LIKE ? OR i.content LIKE ? OR i.input_text LIKE ?)))"
        )
        pattern = f"%{query.strip()}%"
        params.extend([pattern] * 4)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    direction = "DESC" if sort == "newest" else "ASC"
    params.append(limit)
    with _connection(db_path) as connection:
        rows = connection.execute(
            f"""
            SELECT c.id, c.title, c.source_filenames_json, c.created_at,
                   c.updated_at, COUNT(i.id) AS item_count
            FROM workspace_conversations c
            LEFT JOIN workspace_items i ON i.conversation_id = c.id
            {where}
            GROUP BY c.id
            ORDER BY c.updated_at {direction}, c.rowid {direction}
            LIMIT ?
            """,
            params,
        ).fetchall()
    conversations = []
    for row in rows:
        item = dict(row)
        item["source_filenames"] = _json_load(
            item.pop("source_filenames_json"),
            [],
        )
        conversations.append(item)
    return conversations


def get_conversation(
    conversation_id: str,
    db_path: str | Path | None = None,
) -> dict[str, Any] | None:
    cloud = _cloud_store(db_path)
    if cloud:
        return cloud.get_conversation(conversation_id)
    with _connection(db_path) as connection:
        conversation = connection.execute(
            "SELECT * FROM workspace_conversations WHERE id = ?",
            (conversation_id,),
        ).fetchone()
        if not conversation:
            return None
        items = connection.execute(
            "SELECT * FROM workspace_items WHERE conversation_id = ? "
            "ORDER BY created_at, rowid",
            (conversation_id,),
        ).fetchall()
    result = dict(conversation)
    result["source_filenames"] = _json_load(
        result.pop("source_filenames_json"),
        [],
    )
    result["items"] = [_item_from_row(row) for row in items]
    return result


def rename_conversation(
    conversation_id: str,
    title: str,
    db_path: str | Path | None = None,
) -> bool:
    cloud = _cloud_store(db_path)
    if cloud:
        return cloud.rename_conversation(conversation_id, title)
    normalized_title = re.sub(r"\s+", " ", (title or "").strip())
    if not normalized_title:
        raise ValueError("A title is required.")
    with _connection(db_path) as connection:
        exists = connection.execute(
            "SELECT 1 FROM workspace_conversations WHERE id = ?",
            (conversation_id,),
        ).fetchone()
        if not exists:
            return False
        unique_title = _unique_conversation_title(
            connection,
            normalized_title,
            exclude_id=conversation_id,
        )
        connection.execute(
            "UPDATE workspace_conversations SET title = ?, updated_at = ? "
            "WHERE id = ?",
            (unique_title, _now(), conversation_id),
        )
    return True


def delete_conversation(
    conversation_id: str,
    db_path: str | Path | None = None,
) -> bool:
    cloud = _cloud_store(db_path)
    if cloud:
        return cloud.delete_conversation(conversation_id)
    with _connection(db_path) as connection:
        cursor = connection.execute(
            "DELETE FROM workspace_conversations WHERE id = ?",
            (conversation_id,),
        )
    return cursor.rowcount > 0


def save_quiz_attempt(
    *,
    document_id: str,
    source_name: str,
    questions: list[dict[str, Any]],
    answers: list[int],
    db_path: str | Path | None = None,
) -> str:
    """Persist a completed quiz and its submitted answers."""
    cloud = _cloud_store(db_path)
    if cloud:
        return cloud.save_quiz_attempt(
            document_id=document_id,
            source_name=source_name,
            questions=questions,
            answers=answers,
        )
    if not document_id.strip() or not source_name.strip():
        raise ValueError("A source document is required.")
    if not questions or len(questions) != len(answers):
        raise ValueError("Every quiz question must have a submitted answer.")

    completed_questions = []
    correct_count = 0
    for question, selected_index in zip(questions, answers):
        options = question.get("options")
        correct_index = question.get("correct_index")
        question_text = question.get("question")
        explanation = question.get("explanation")
        if (
            not isinstance(question_text, str)
            or not question_text.strip()
            or not isinstance(explanation, str)
            or not explanation.strip()
            or not isinstance(options, list)
            or len(options) != 4
            or not isinstance(correct_index, int)
            or isinstance(correct_index, bool)
            or correct_index not in range(4)
            or not isinstance(selected_index, int)
            or isinstance(selected_index, bool)
            or selected_index not in range(4)
        ):
            raise ValueError("Quiz question or answer is invalid.")

        is_correct = selected_index == correct_index
        correct_count += int(is_correct)
        completed_questions.append({
            "question": question_text.strip(),
            "options": [str(option) for option in options],
            "correct_index": correct_index,
            "selected_index": selected_index,
            "is_correct": is_correct,
            "explanation": explanation.strip(),
            "evidence": str(question.get("evidence", "")),
            "source_pages": question.get("source_pages", []),
        })

    attempt_id = str(uuid.uuid4())
    completed_at = _now()
    subject = _format_subject(Path(source_name).stem) or "Unknown Subject"
    percentage = round(correct_count * 100 / len(questions), 2)
    with _connection(db_path) as connection:
        connection.execute(
            """
            INSERT INTO workspace_quiz_attempts (
                id, document_id, source_name, subject, title, total_questions,
                correct_count, percentage, questions_json, completed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                attempt_id,
                document_id,
                source_name,
                subject,
                f"{subject} Quiz",
                len(questions),
                correct_count,
                percentage,
                _json_dump(completed_questions),
                completed_at,
            ),
        )
    return attempt_id


def _quiz_attempt_from_row(row: sqlite3.Row) -> dict[str, Any]:
    attempt = dict(row)
    attempt["questions"] = _json_load(attempt.pop("questions_json"), [])
    return attempt


def get_quiz_attempt(
    attempt_id: str,
    db_path: str | Path | None = None,
) -> dict[str, Any] | None:
    cloud = _cloud_store(db_path)
    if cloud:
        return cloud.get_quiz_attempt(attempt_id)
    with _connection(db_path) as connection:
        row = connection.execute(
            "SELECT * FROM workspace_quiz_attempts WHERE id = ?",
            (attempt_id,),
        ).fetchone()
    return _quiz_attempt_from_row(row) if row else None


def list_quiz_attempts(
    limit: int = 100,
    db_path: str | Path | None = None,
) -> list[dict[str, Any]]:
    cloud = _cloud_store(db_path)
    if cloud:
        return cloud.list_quiz_attempts(limit)
    if limit < 1:
        raise ValueError("limit must be positive")
    with _connection(db_path) as connection:
        rows = connection.execute(
            "SELECT * FROM workspace_quiz_attempts "
            "ORDER BY completed_at DESC, rowid DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [_quiz_attempt_from_row(row) for row in rows]


def save_flashcard_deck(
    *,
    document_id: str,
    source_name: str,
    cards: list[dict[str, Any]],
    db_path: str | Path | None = None,
) -> str:
    """Persist a generated flashcard deck and its initial review states."""
    cloud = _cloud_store(db_path)
    if cloud:
        return cloud.save_flashcard_deck(
            document_id=document_id,
            source_name=source_name,
            cards=cards,
        )
    if not document_id.strip() or not source_name.strip():
        raise ValueError("A source document is required.")
    if not cards:
        raise ValueError("A flashcard deck cannot be empty.")
    for card in cards:
        if not str(card.get("question", "")).strip() or not str(
            card.get("answer", "")
        ).strip():
            raise ValueError("Every flashcard needs a question and answer.")

    deck_id = str(uuid.uuid4())
    now = _now()
    subject = _format_subject(Path(source_name).stem) or "Unknown Subject"
    with _connection(db_path) as connection:
        connection.execute(
            """
            INSERT INTO workspace_flashcard_decks (
                id, document_id, source_name, subject, title, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                deck_id,
                document_id,
                source_name,
                subject,
                f"{subject} Flashcards",
                now,
                now,
            ),
        )
        connection.executemany(
            """
            INSERT INTO workspace_flashcards (
                id, deck_id, position, question, answer, source_pages_json
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    str(uuid.uuid4()),
                    deck_id,
                    position,
                    str(card["question"]).strip(),
                    str(card["answer"]).strip(),
                    _json_dump(card.get("source_pages", [])),
                )
                for position, card in enumerate(cards)
            ],
        )
    return deck_id


def _flashcard_deck_from_rows(
    deck_row: sqlite3.Row,
    card_rows: list[sqlite3.Row],
) -> dict[str, Any]:
    deck = dict(deck_row)
    deck["cards"] = []
    for row in card_rows:
        card = dict(row)
        card["source_pages"] = _json_load(card.pop("source_pages_json"), [])
        deck["cards"].append(card)
    deck["total_cards"] = len(deck["cards"])
    deck["known_cards"] = sum(
        card["review_status"] == "known" for card in deck["cards"]
    )
    deck["revision_cards"] = sum(
        card["review_status"] == "revision" for card in deck["cards"]
    )
    return deck


def get_flashcard_deck(
    deck_id: str,
    db_path: str | Path | None = None,
) -> dict[str, Any] | None:
    cloud = _cloud_store(db_path)
    if cloud:
        return cloud.get_flashcard_deck(deck_id)
    with _connection(db_path) as connection:
        deck_row = connection.execute(
            "SELECT * FROM workspace_flashcard_decks WHERE id = ?",
            (deck_id,),
        ).fetchone()
        if not deck_row:
            return None
        card_rows = connection.execute(
            "SELECT * FROM workspace_flashcards WHERE deck_id = ? "
            "ORDER BY position",
            (deck_id,),
        ).fetchall()
    return _flashcard_deck_from_rows(deck_row, card_rows)


def list_flashcard_decks(
    limit: int = 100,
    db_path: str | Path | None = None,
) -> list[dict[str, Any]]:
    cloud = _cloud_store(db_path)
    if cloud:
        return cloud.list_flashcard_decks(limit)
    if limit < 1:
        raise ValueError("limit must be positive")
    with _connection(db_path) as connection:
        deck_rows = connection.execute(
            "SELECT * FROM workspace_flashcard_decks "
            "ORDER BY updated_at DESC, rowid DESC LIMIT ?",
            (limit,),
        ).fetchall()
        decks = []
        for deck_row in deck_rows:
            card_rows = connection.execute(
                "SELECT * FROM workspace_flashcards WHERE deck_id = ? "
                "ORDER BY position",
                (deck_row["id"],),
            ).fetchall()
            decks.append(_flashcard_deck_from_rows(deck_row, card_rows))
    return decks


def update_flashcard_review_status(
    deck_id: str,
    card_id: str,
    status: str,
    db_path: str | Path | None = None,
) -> bool:
    """Persist whether a card is known or needs revision."""
    cloud = _cloud_store(db_path)
    if cloud:
        return cloud.update_flashcard_review_status(deck_id, card_id, status)
    if status not in {"known", "revision"}:
        raise ValueError("status must be 'known' or 'revision'")
    now = _now()
    with _connection(db_path) as connection:
        cursor = connection.execute(
            "UPDATE workspace_flashcards SET review_status = ?, reviewed_at = ? "
            "WHERE id = ? AND deck_id = ?",
            (status, now, card_id, deck_id),
        )
        if cursor.rowcount:
            connection.execute(
                "UPDATE workspace_flashcard_decks SET updated_at = ? WHERE id = ?",
                (now, deck_id),
            )
    return cursor.rowcount > 0


def get_study_progress(
    db_path: str | Path | None = None,
) -> dict[str, Any]:
    """Calculate dashboard statistics exclusively from persistent Workspace records."""
    cloud = _cloud_store(db_path)
    if cloud:
        return cloud.get_study_progress()
    with _connection(db_path) as connection:
        document_rows = connection.execute(
            "SELECT metadata_json FROM workspace_items WHERE category = 'my_documents'"
        ).fetchall()
        saved_question_answer_count = connection.execute(
            """
            SELECT COUNT(*) FROM workspace_items
            WHERE (category = 'my_questions' AND item_type = 'question')
               OR (category IN ('ai_study_notes', 'exam_preparation')
                   AND item_type NOT IN ('system_notice', 'abstention'))
            """
        ).fetchone()[0]
        saved_note_count = connection.execute(
            "SELECT COUNT(*) FROM workspace_items "
            "WHERE category = 'ai_study_notes' "
            "AND item_type NOT IN ('system_notice', 'abstention')"
        ).fetchone()[0]
        quiz_row = connection.execute(
            "SELECT COUNT(*) AS attempts, AVG(percentage) AS average_score "
            "FROM workspace_quiz_attempts"
        ).fetchone()
        subject_rows = connection.execute(
            """
            SELECT subject, COUNT(*) AS attempts, AVG(percentage) AS average_score
            FROM workspace_quiz_attempts
            GROUP BY subject
            ORDER BY attempts DESC, subject COLLATE NOCASE
            """
        ).fetchall()
        item_rows = connection.execute(
            "SELECT title, category, item_type, created_at, source_filenames_json "
            "FROM workspace_items WHERE category != 'my_documents'"
        ).fetchall()
        quiz_rows = connection.execute(
            "SELECT title, subject, completed_at, source_name "
            "FROM workspace_quiz_attempts"
        ).fetchall()
        deck_rows = connection.execute(
            "SELECT title, subject, updated_at, source_name "
            "FROM workspace_flashcard_decks"
        ).fetchall()

    total_documents = 0
    for row in document_rows:
        metadata = _json_load(row["metadata_json"], {})
        if metadata.get("status") != "removed":
            total_documents += 1

    recent_activity = []
    for row in item_rows:
        source_names = _json_load(row["source_filenames_json"], [])
        recent_activity.append({
            "title": row["title"],
            "category": row["category"],
            "activity_type": row["item_type"],
            "timestamp": row["created_at"],
            "source_name": source_names[0] if source_names else None,
        })
    for row in quiz_rows:
        recent_activity.append({
            "title": row["title"],
            "category": "quiz",
            "activity_type": "completed_quiz",
            "timestamp": row["completed_at"],
            "source_name": row["source_name"],
        })
    for row in deck_rows:
        recent_activity.append({
            "title": row["title"],
            "category": "flashcards",
            "activity_type": "reviewed_flashcards",
            "timestamp": row["updated_at"],
            "source_name": row["source_name"],
        })
    recent_activity.sort(key=lambda activity: activity["timestamp"], reverse=True)

    average_score = quiz_row["average_score"]
    return {
        "total_documents": total_documents,
        "saved_questions_answers": int(saved_question_answer_count),
        "saved_notes": int(saved_note_count),
        "completed_quiz_attempts": int(quiz_row["attempts"]),
        "average_quiz_score": (
            round(float(average_score), 2) if average_score is not None else None
        ),
        "recent_activity": recent_activity[:10],
        "subjects": [
            {
                "subject": row["subject"],
                "quiz_attempts": int(row["attempts"]),
                "average_score": round(float(row["average_score"]), 2),
            }
            for row in subject_rows
        ],
    }


def category_counts(db_path: str | Path | None = None) -> dict[str, int]:
    cloud = _cloud_store(db_path)
    if cloud:
        return cloud.category_counts()
    with _connection(db_path) as connection:
        rows = connection.execute(
            "SELECT category, COUNT(*) AS count FROM workspace_items GROUP BY category"
        ).fetchall()
        conversation_count = connection.execute(
            "SELECT COUNT(*) FROM workspace_conversations"
        ).fetchone()[0]
    counts = {category: 0 for category in WORKSPACE_CATEGORIES}
    counts.update({row["category"]: row["count"] for row in rows})
    counts["saved_conversations"] = conversation_count
    return counts
