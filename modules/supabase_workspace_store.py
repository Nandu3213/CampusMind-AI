"""Supabase implementation of the Workspace storage contract."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import re
import uuid
from typing import Any

import httpx
from postgrest.exceptions import APIError

from modules.supabase_client import get_supabase_client
from modules.workspace_store import (
    WORKSPACE_CATEGORIES,
    WorkspaceStoreError,
    _format_subject,
    _json_dump,
    _json_load,
    _now,
)

_ITEM_CATEGORIES = set(WORKSPACE_CATEGORIES) - {"saved_conversations"}


def _execute(query: Any) -> list[dict[str, Any]]:
    try:
        response = query.execute()
    except (APIError, httpx.HTTPError) as error:
        raise WorkspaceStoreError("Supabase Workspace operation failed.") from error
    return response.data or []


def _fetch_all(query: Any, page_size: int = 1000) -> list[dict[str, Any]]:
    rows = []
    start = 0
    while True:
        page = _execute(query.range(start, start + page_size - 1))
        rows.extend(page)
        if len(page) < page_size:
            return rows
        start += page_size


def _one(query: Any) -> dict[str, Any] | None:
    rows = _execute(query.limit(1))
    return rows[0] if rows else None


def _item_from_row(row: dict[str, Any]) -> dict[str, Any]:
    item = dict(row)
    for json_column, public_name, fallback in (
        ("document_ids_json", "document_ids", []),
        ("source_filenames_json", "source_filenames", []),
        ("page_references_json", "page_references", []),
        ("metadata_json", "metadata", {}),
    ):
        value = item.pop(json_column, fallback)
        item[public_name] = _json_load(value, fallback) if isinstance(value, str) else (
            value if value is not None else fallback
        )
    return item


def _conversation_from_row(row: dict[str, Any]) -> dict[str, Any]:
    item = dict(row)
    value = item.pop("source_filenames_json", [])
    item["source_filenames"] = (
        _json_load(value, []) if isinstance(value, str) else value or []
    )
    return item


def _unique_cloud_title(
    table: str,
    title: str,
    category: str | None = None,
    exclude_id: str | None = None,
) -> str:
    query = get_supabase_client().table(table).select("id,title")
    if category is not None:
        query = query.eq("category", category)
    existing = _fetch_all(query)
    occupied = {
        row["title"].casefold()
        for row in existing
        if row.get("id") != exclude_id
    }
    base = re.sub(r"\s+", " ", (title or "").strip())[:160]
    base = base or ("Study Conversation" if table == "workspace_conversations" else "Saved study item")
    candidate = base
    suffix = 2
    while candidate.casefold() in occupied:
        ending = f" ({suffix})"
        candidate = f"{base[:160 - len(ending)]}{ending}"
        suffix += 1
    return candidate


def initialize_workspace(db_path: str | Path | None = None) -> None:
    if db_path is not None:
        from modules.workspace_store import initialize_workspace as initialize_local

        initialize_local(db_path)
        return
    get_supabase_client()


def create_conversation(
    title: str,
    source_filenames: list[str] | None = None,
    db_path: str | Path | None = None,
) -> str:
    if db_path is not None:
        from modules.workspace_store import create_conversation as create_local

        return create_local(title, source_filenames, db_path)
    conversation_id = str(uuid.uuid4())
    now = _now()
    row = {
        "id": conversation_id,
        "title": _unique_cloud_title("workspace_conversations", title),
        "source_filenames_json": source_filenames or [],
        "created_at": now,
        "updated_at": now,
    }
    _execute(get_supabase_client().table("workspace_conversations").insert(row))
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
    if db_path is not None:
        from modules.workspace_store import save_workspace_item as save_local

        return save_local(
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
            db_path=db_path,
        )
    if category not in _ITEM_CATEGORIES:
        raise ValueError(f"Unsupported Workspace category: {category}")

    client = get_supabase_client()
    sources = list(dict.fromkeys(source_filenames or []))
    refs = page_references or []
    document_ids = list(dict.fromkeys(document_ids or []))
    item_metadata = metadata or {}
    now = _now()

    if conversation_id and not _one(
        client.table("workspace_conversations")
        .select("id")
        .eq("id", conversation_id)
    ):
        raise WorkspaceStoreError("The saved conversation no longer exists.")

    if category == "my_documents" and document_id:
        existing = _one(
            client.table("workspace_items")
            .select("id,source_filenames_json,metadata_json")
            .eq("category", "my_documents")
            .eq("document_id", document_id)
        )
        if existing:
            old_sources = existing.get("source_filenames_json") or []
            if isinstance(old_sources, str):
                old_sources = _json_load(old_sources, [])
            old_metadata = existing.get("metadata_json") or {}
            if isinstance(old_metadata, str):
                old_metadata = _json_load(old_metadata, {})
            update = {
                "source_filenames_json": list(dict.fromkeys(old_sources + sources)),
                "metadata_json": {**old_metadata, **item_metadata},
                "updated_at": now,
            }
            _execute(
                client.table("workspace_items")
                .update(update)
                .eq("id", existing["id"])
            )
            return str(existing["id"])

    item_id = str(uuid.uuid4())
    row = {
        "id": item_id,
        "conversation_id": conversation_id,
        "turn_id": turn_id,
        "title": _unique_cloud_title("workspace_items", title, category),
        "category": category,
        "item_type": item_type,
        "input_text": input_text,
        "content": content,
        "document_id": document_id,
        "document_ids_json": document_ids,
        "source_filenames_json": sources,
        "page_references_json": refs,
        "metadata_json": item_metadata,
        "created_at": now,
        "updated_at": now,
    }
    _execute(client.table("workspace_items").insert(row))
    if conversation_id:
        _execute(
            client.table("workspace_conversations")
            .update({"updated_at": now})
            .eq("id", conversation_id)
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
    if db_path is not None:
        from modules.workspace_store import save_document_record as save_local

        return save_local(
            source_name=source_name,
            document_id=document_id,
            status=status,
            total_pages=total_pages,
            chunk_count=chunk_count,
            stored_file_id=stored_file_id,
            db_path=db_path,
        )
    title = _format_subject(Path(source_name).stem) or "Uploaded PDF"
    record_id = save_workspace_item(
        category="my_documents",
        item_type="document",
        title=title,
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
    )
    if document_id:
        _execute(
            get_supabase_client().table("documents").upsert(
            {
                "id": document_id,
                "source_name": source_name,
                "status": status,
                "total_pages": int(total_pages),
                "chunk_count": int(chunk_count),
                "pdf_sha256": stored_file_id,
                "metadata": {"subject": title},
                "updated_at": _now(),
            },
            on_conflict="id",
            )
        )
    return record_id


def update_document_status(
    document_id: str,
    status: str,
    db_path: str | Path | None = None,
) -> bool:
    if db_path is not None:
        from modules.workspace_store import update_document_status as update_local

        return update_local(document_id, status, db_path)
    client = get_supabase_client()
    row = _one(
        client.table("workspace_items")
        .select("id,metadata_json")
        .eq("category", "my_documents")
        .eq("document_id", document_id)
    )
    if not row:
        return False
    metadata = row.get("metadata_json") or {}
    if isinstance(metadata, str):
        metadata = _json_load(metadata, {})
    _execute(
        client.table("workspace_items")
        .update({"metadata_json": {**metadata, "status": status}, "updated_at": _now()})
        .eq("id", row["id"])
    )
    _execute(
        client.table("documents")
        .update({"status": status, "updated_at": _now()})
        .eq("id", document_id)
    )
    return True


def list_items(
    category: str | None = None,
    query: str = "",
    sort: str = "newest",
    limit: int = 500,
    db_path: str | Path | None = None,
) -> list[dict[str, Any]]:
    if db_path is not None:
        from modules.workspace_store import list_items as list_local

        return list_local(category, query, sort, limit, db_path)
    if category is not None and category not in _ITEM_CATEGORIES:
        raise ValueError(f"Unsupported Workspace category: {category}")
    if sort not in {"newest", "oldest"}:
        raise ValueError("sort must be 'newest' or 'oldest'")
    if limit < 1:
        raise ValueError("limit must be positive")
    client = get_supabase_client()
    request = client.table("workspace_items").select("*")
    if category:
        request = request.eq("category", category)
    rows = _fetch_all(request)
    if query.strip():
        term = query.strip().casefold()
        rows = [
            row for row in rows
            if term in " ".join(
                str(row.get(field, ""))
                for field in (
                    "title",
                    "content",
                    "input_text",
                    "source_filenames_json",
                )
            ).casefold()
        ]
    rows.sort(
        key=lambda row: (row.get("created_at", ""), row.get("id", "")),
        reverse=sort == "newest",
    )
    return [_item_from_row(row) for row in rows[:limit]]


def get_item(item_id: str, db_path: str | Path | None = None) -> dict[str, Any] | None:
    if db_path is not None:
        from modules.workspace_store import get_item as get_local

        return get_local(item_id, db_path)
    row = _one(
        get_supabase_client().table("workspace_items")
        .select("*")
        .eq("id", item_id)
    )
    return _item_from_row(row) if row else None


def get_turn_items(
    turn_id: str,
    db_path: str | Path | None = None,
) -> list[dict[str, Any]]:
    if db_path is not None:
        from modules.workspace_store import get_turn_items as get_local

        return get_local(turn_id, db_path)
    rows = _fetch_all(
        get_supabase_client().table("workspace_items")
        .select("*")
        .eq("turn_id", turn_id)
        .order("created_at")
    )
    return [_item_from_row(row) for row in rows]


def rename_item(
    item_id: str,
    title: str,
    db_path: str | Path | None = None,
) -> bool:
    if db_path is not None:
        from modules.workspace_store import rename_item as rename_local

        return rename_local(item_id, title, db_path)
    normalized = re.sub(r"\s+", " ", (title or "").strip())
    if not normalized:
        raise ValueError("A title is required.")
    client = get_supabase_client()
    row = _one(
        client.table("workspace_items")
        .select("category")
        .eq("id", item_id)
    )
    if not row:
        return False
    unique = _unique_cloud_title(
        "workspace_items",
        normalized,
        row["category"],
        exclude_id=item_id,
    )
    _execute(
        client.table("workspace_items")
        .update({"title": unique, "updated_at": _now()})
        .eq("id", item_id)
    )
    return True


def delete_item(item_id: str, db_path: str | Path | None = None) -> bool:
    if db_path is not None:
        from modules.workspace_store import delete_item as delete_local

        return delete_local(item_id, db_path)
    rows = _execute(
        get_supabase_client().table("workspace_items")
        .delete()
        .eq("id", item_id)
        .select("id")
    )
    return bool(rows)


def list_conversations(
    query: str = "",
    sort: str = "newest",
    limit: int = 500,
    db_path: str | Path | None = None,
) -> list[dict[str, Any]]:
    if db_path is not None:
        from modules.workspace_store import list_conversations as list_local

        return list_local(query, sort, limit, db_path)
    if sort not in {"newest", "oldest"}:
        raise ValueError("sort must be 'newest' or 'oldest'")
    if limit < 1:
        raise ValueError("limit must be positive")
    client = get_supabase_client()
    conversations = _fetch_all(
        client.table("workspace_conversations").select("*")
    )
    items = _fetch_all(
        client.table("workspace_items")
        .select("conversation_id,title,content,input_text")
    )
    items_by_conversation: dict[str, list[dict[str, Any]]] = {}
    for item in items:
        if item.get("conversation_id"):
            items_by_conversation.setdefault(item["conversation_id"], []).append(item)

    term = query.strip().casefold()
    results = []
    for row in conversations:
        related = items_by_conversation.get(row["id"], [])
        if term and term not in row.get("title", "").casefold() and not any(
            term in " ".join(
                str(item.get(field, ""))
                for field in ("title", "content", "input_text")
            ).casefold()
            for item in related
        ):
            continue
        result = _conversation_from_row(row)
        result["item_count"] = len(related)
        results.append(result)
    results.sort(
        key=lambda row: (row.get("updated_at", ""), row.get("id", "")),
        reverse=sort == "newest",
    )
    return results[:limit]


def get_conversation(
    conversation_id: str,
    db_path: str | Path | None = None,
) -> dict[str, Any] | None:
    if db_path is not None:
        from modules.workspace_store import get_conversation as get_local

        return get_local(conversation_id, db_path)
    client = get_supabase_client()
    row = _one(
        client.table("workspace_conversations")
        .select("*")
        .eq("id", conversation_id)
    )
    if not row:
        return None
    result = _conversation_from_row(row)
    items = _fetch_all(
        client.table("workspace_items")
        .select("*")
        .eq("conversation_id", conversation_id)
        .order("created_at")
    )
    result["items"] = [_item_from_row(item) for item in items]
    return result


def rename_conversation(
    conversation_id: str,
    title: str,
    db_path: str | Path | None = None,
) -> bool:
    if db_path is not None:
        from modules.workspace_store import rename_conversation as rename_local

        return rename_local(conversation_id, title, db_path)
    normalized = re.sub(r"\s+", " ", (title or "").strip())
    if not normalized:
        raise ValueError("A title is required.")
    client = get_supabase_client()
    if not _one(
        client.table("workspace_conversations")
        .select("id")
        .eq("id", conversation_id)
    ):
        return False
    unique = _unique_cloud_title(
        "workspace_conversations",
        normalized,
        exclude_id=conversation_id,
    )
    _execute(
        client.table("workspace_conversations")
        .update({"title": unique, "updated_at": _now()})
        .eq("id", conversation_id)
    )
    return True


def delete_conversation(
    conversation_id: str,
    db_path: str | Path | None = None,
) -> bool:
    if db_path is not None:
        from modules.workspace_store import delete_conversation as delete_local

        return delete_local(conversation_id, db_path)
    rows = _execute(
        get_supabase_client().table("workspace_conversations")
        .delete()
        .eq("id", conversation_id)
        .select("id")
    )
    return bool(rows)


def save_quiz_attempt(
    *,
    document_id: str,
    source_name: str,
    questions: list[dict[str, Any]],
    answers: list[int],
    db_path: str | Path | None = None,
) -> str:
    if db_path is not None:
        from modules.workspace_store import save_quiz_attempt as save_local

        return save_local(
            document_id=document_id,
            source_name=source_name,
            questions=questions,
            answers=answers,
            db_path=db_path,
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
        text = question.get("question")
        explanation = question.get("explanation")
        if (
            not isinstance(text, str)
            or not text.strip()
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
            "question": text.strip(),
            "options": [str(option) for option in options],
            "correct_index": correct_index,
            "selected_index": selected_index,
            "is_correct": is_correct,
            "explanation": explanation.strip(),
            "evidence": str(question.get("evidence", "")),
            "source_pages": question.get("source_pages", []),
        })
    attempt_id = str(uuid.uuid4())
    subject = _format_subject(Path(source_name).stem) or "Unknown Subject"
    _execute(
        get_supabase_client().table("workspace_quiz_attempts").insert({
            "id": attempt_id,
            "document_id": document_id,
            "source_name": source_name,
            "subject": subject,
            "title": f"{subject} Quiz",
            "total_questions": len(questions),
            "correct_count": correct_count,
            "percentage": round(correct_count * 100 / len(questions), 2),
            "questions_json": completed_questions,
            "completed_at": _now(),
        })
    )
    return attempt_id


def _quiz_attempt_from_row(row: dict[str, Any]) -> dict[str, Any]:
    result = dict(row)
    value = result.pop("questions_json", [])
    result["questions"] = _json_load(value, []) if isinstance(value, str) else value or []
    return result


def get_quiz_attempt(
    attempt_id: str,
    db_path: str | Path | None = None,
) -> dict[str, Any] | None:
    if db_path is not None:
        from modules.workspace_store import get_quiz_attempt as get_local

        return get_local(attempt_id, db_path)
    row = _one(
        get_supabase_client().table("workspace_quiz_attempts")
        .select("*")
        .eq("id", attempt_id)
    )
    return _quiz_attempt_from_row(row) if row else None


def list_quiz_attempts(
    limit: int = 100,
    db_path: str | Path | None = None,
) -> list[dict[str, Any]]:
    if db_path is not None:
        from modules.workspace_store import list_quiz_attempts as list_local

        return list_local(limit, db_path)
    if limit < 1:
        raise ValueError("limit must be positive")
    rows = _fetch_all(
        get_supabase_client().table("workspace_quiz_attempts")
        .select("*")
        .order("completed_at", desc=True)
    )
    return [_quiz_attempt_from_row(row) for row in rows[:limit]]


def save_flashcard_deck(
    *,
    document_id: str,
    source_name: str,
    cards: list[dict[str, Any]],
    db_path: str | Path | None = None,
) -> str:
    if db_path is not None:
        from modules.workspace_store import save_flashcard_deck as save_local

        return save_local(
            document_id=document_id,
            source_name=source_name,
            cards=cards,
            db_path=db_path,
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
    deck = {
        "id": deck_id,
        "document_id": document_id,
        "source_name": source_name,
        "subject": subject,
        "title": f"{subject} Flashcards",
        "created_at": now,
        "updated_at": now,
    }
    card_rows = [
        {
            "id": str(uuid.uuid4()),
            "deck_id": deck_id,
            "position": position,
            "question": str(card["question"]).strip(),
            "answer": str(card["answer"]).strip(),
            "source_pages_json": card.get("source_pages", []),
            "review_status": "new",
            "reviewed_at": None,
        }
        for position, card in enumerate(cards)
    ]
    try:
        response = get_supabase_client().rpc(
            "save_flashcard_deck",
            {"deck_record": deck, "card_records": card_rows},
        ).execute()
    except (APIError, httpx.HTTPError) as error:
        raise WorkspaceStoreError(
            "Supabase could not save the flashcard deck."
        ) from error
    if response.data != deck_id:
        raise WorkspaceStoreError("Supabase could not save the flashcard deck.")
    return deck_id


def _flashcard_deck_from_rows(
    deck_row: dict[str, Any],
    card_rows: list[dict[str, Any]],
) -> dict[str, Any]:
    deck = dict(deck_row)
    deck["cards"] = []
    for row in sorted(card_rows, key=lambda card: card["position"]):
        card = dict(row)
        value = card.pop("source_pages_json", [])
        card["source_pages"] = _json_load(value, []) if isinstance(value, str) else value or []
        deck["cards"].append(card)
    deck["total_cards"] = len(deck["cards"])
    deck["known_cards"] = sum(card["review_status"] == "known" for card in deck["cards"])
    deck["revision_cards"] = sum(card["review_status"] == "revision" for card in deck["cards"])
    return deck


def get_flashcard_deck(
    deck_id: str,
    db_path: str | Path | None = None,
) -> dict[str, Any] | None:
    if db_path is not None:
        from modules.workspace_store import get_flashcard_deck as get_local

        return get_local(deck_id, db_path)
    client = get_supabase_client()
    deck = _one(
        client.table("workspace_flashcard_decks")
        .select("*")
        .eq("id", deck_id)
    )
    if not deck:
        return None
    cards = _fetch_all(
        client.table("workspace_flashcards")
        .select("*")
        .eq("deck_id", deck_id)
        .order("position")
    )
    return _flashcard_deck_from_rows(deck, cards)


def list_flashcard_decks(
    limit: int = 100,
    db_path: str | Path | None = None,
) -> list[dict[str, Any]]:
    if db_path is not None:
        from modules.workspace_store import list_flashcard_decks as list_local

        return list_local(limit, db_path)
    if limit < 1:
        raise ValueError("limit must be positive")
    client = get_supabase_client()
    decks = _fetch_all(
        client.table("workspace_flashcard_decks")
        .select("*")
        .order("updated_at", desc=True)
    )[:limit]
    cards = _fetch_all(client.table("workspace_flashcards").select("*"))
    cards_by_deck: dict[str, list[dict[str, Any]]] = {}
    for card in cards:
        cards_by_deck.setdefault(card["deck_id"], []).append(card)
    return [
        _flashcard_deck_from_rows(deck, cards_by_deck.get(deck["id"], []))
        for deck in decks
    ]


def update_flashcard_review_status(
    deck_id: str,
    card_id: str,
    status: str,
    db_path: str | Path | None = None,
) -> bool:
    if db_path is not None:
        from modules.workspace_store import update_flashcard_review_status as update_local

        return update_local(deck_id, card_id, status, db_path)
    if status not in {"known", "revision"}:
        raise ValueError("status must be 'known' or 'revision'")
    now = _now()
    rows = _execute(
        get_supabase_client().table("workspace_flashcards")
        .update({"review_status": status, "reviewed_at": now})
        .eq("id", card_id)
        .eq("deck_id", deck_id)
        .select("id")
    )
    if rows:
        _execute(
            get_supabase_client().table("workspace_flashcard_decks")
            .update({"updated_at": now})
            .eq("id", deck_id)
        )
    return bool(rows)


def get_study_progress(
    db_path: str | Path | None = None,
) -> dict[str, Any]:
    if db_path is not None:
        from modules.workspace_store import get_study_progress as get_local

        return get_local(db_path)
    client = get_supabase_client()
    documents = _fetch_all(
        client.table("workspace_items")
        .select("metadata_json")
        .eq("category", "my_documents")
    )
    items = _fetch_all(
        client.table("workspace_items")
        .select("title,category,item_type,created_at,source_filenames_json")
        .neq("category", "my_documents")
    )
    attempts = _fetch_all(
        client.table("workspace_quiz_attempts")
        .select("title,subject,completed_at,source_name,percentage")
    )
    decks = _fetch_all(
        client.table("workspace_flashcard_decks")
        .select("title,subject,updated_at,source_name")
    )
    total_documents = 0
    for row in documents:
        value = row.get("metadata_json") or {}
        metadata = _json_load(value, {}) if isinstance(value, str) else value
        total_documents += metadata.get("status") != "removed"
    saved_question_answers = sum(
        (
            row["category"] == "my_questions"
            and row["item_type"] == "question"
        )
        or (
            row["category"] in {"ai_study_notes", "exam_preparation"}
            and row["item_type"] not in {"system_notice", "abstention"}
        )
        for row in items
    )
    saved_notes = sum(
        row["category"] == "ai_study_notes"
        and row["item_type"] not in {"system_notice", "abstention"}
        for row in items
    )
    recent = []
    for row in items:
        source_values = row.get("source_filenames_json") or []
        if isinstance(source_values, str):
            source_values = _json_load(source_values, [])
        recent.append({
            "title": row["title"],
            "category": row["category"],
            "activity_type": row["item_type"],
            "timestamp": row["created_at"],
            "source_name": source_values[0] if source_values else None,
        })
    for row in attempts:
        recent.append({
            "title": row["title"],
            "category": "quiz",
            "activity_type": "completed_quiz",
            "timestamp": row["completed_at"],
            "source_name": row["source_name"],
        })
    for row in decks:
        recent.append({
            "title": row["title"],
            "category": "flashcards",
            "activity_type": "reviewed_flashcards",
            "timestamp": row["updated_at"],
            "source_name": row["source_name"],
        })
    recent.sort(key=lambda row: row["timestamp"], reverse=True)

    percentages = [float(row["percentage"]) for row in attempts]
    by_subject: dict[str, list[float]] = {}
    for row in attempts:
        by_subject.setdefault(row["subject"], []).append(float(row["percentage"]))
    return {
        "total_documents": int(total_documents),
        "saved_questions_answers": int(saved_question_answers),
        "saved_notes": int(saved_notes),
        "completed_quiz_attempts": len(attempts),
        "average_quiz_score": (
            round(sum(percentages) / len(percentages), 2) if percentages else None
        ),
        "recent_activity": recent[:10],
        "subjects": [
            {
                "subject": subject,
                "quiz_attempts": len(scores),
                "average_score": round(sum(scores) / len(scores), 2),
            }
            for subject, scores in sorted(
                by_subject.items(),
                key=lambda entry: (-len(entry[1]), entry[0].casefold()),
            )
        ],
    }


def category_counts(db_path: str | Path | None = None) -> dict[str, int]:
    if db_path is not None:
        from modules.workspace_store import category_counts as counts_local

        return counts_local(db_path)
    items = _fetch_all(
        get_supabase_client().table("workspace_items")
        .select("category")
    )
    conversations = _fetch_all(
        get_supabase_client().table("workspace_conversations").select("id")
    )
    counts = {category: 0 for category in WORKSPACE_CATEGORIES}
    for item in items:
        counts[item["category"]] += 1
    counts["saved_conversations"] = len(conversations)
    return counts
