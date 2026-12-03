import sqlite3

import pytest

from modules.workspace_store import (
    WorkspaceStoreError,
    category_counts,
    classify_output,
    create_conversation,
    delete_conversation,
    delete_item,
    generate_item_title,
    get_conversation,
    get_item,
    get_turn_items,
    initialize_workspace,
    list_conversations,
    list_items,
    rename_conversation,
    rename_item,
    save_document_record,
    save_flashcard_deck,
    save_quiz_attempt,
    save_workspace_item,
    get_flashcard_deck,
    get_quiz_attempt,
    get_study_progress,
    list_flashcard_decks,
    list_quiz_attempts,
    update_document_status,
    update_flashcard_review_status,
)


def test_workspace_initializes_idempotently_and_versioned(tmp_path):
    database = tmp_path / "workspace.sqlite3"

    initialize_workspace(database)
    initialize_workspace(database)

    with sqlite3.connect(database) as connection:
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }

    assert version == 2
    assert {"workspace_items", "workspace_conversations"} <= tables
    assert {
        "workspace_quiz_attempts",
        "workspace_flashcard_decks",
        "workspace_flashcards",
    } <= tables


def test_v1_workspace_migrates_without_changing_existing_rows(tmp_path):
    database = tmp_path / "workspace-v1.sqlite3"
    with sqlite3.connect(database) as connection:
        connection.execute("CREATE TABLE workspace_items (id TEXT, content TEXT)")
        connection.execute(
            "INSERT INTO workspace_items VALUES ('existing-item', 'preserve this')"
        )
        connection.execute("PRAGMA user_version = 1")

    initialize_workspace(database)

    with sqlite3.connect(database) as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 2
        assert connection.execute(
            "SELECT content FROM workspace_items WHERE id = 'existing-item'"
        ).fetchone()[0] == "preserve this"


def test_unknown_existing_schema_is_preserved(tmp_path):
    database = tmp_path / "legacy.sqlite3"
    with sqlite3.connect(database) as connection:
        connection.execute("CREATE TABLE user_data (value TEXT)")
        connection.execute("INSERT INTO user_data VALUES ('preserve me')")

    with pytest.raises(WorkspaceStoreError, match="unrecognized schema"):
        initialize_workspace(database)

    with sqlite3.connect(database) as connection:
        assert connection.execute("SELECT value FROM user_data").fetchone()[0] == "preserve me"
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 0


def test_document_upload_metadata_deduplicates_without_storing_pdf_bytes(tmp_path):
    database = tmp_path / "workspace.sqlite3"

    first_id = save_document_record(
        source_name="AGILE UNIT-I.pdf",
        document_id="content-hash",
        status="processed",
        total_pages=8,
        chunk_count=12,
        db_path=database,
    )
    second_id = save_document_record(
        source_name="agile-copy.pdf",
        document_id="content-hash",
        status="duplicate",
        total_pages=8,
        chunk_count=0,
        db_path=database,
    )
    items = list_items(category="my_documents", db_path=database)

    assert first_id == second_id
    assert len(items) == 1
    assert items[0]["metadata"]["status"] == "duplicate"
    assert items[0]["metadata"]["total_pages"] == 8
    assert items[0]["source_filenames"] == ["AGILE UNIT-I.pdf", "agile-copy.pdf"]
    assert items[0]["content"] == ""


def test_questions_outputs_and_conversation_history_persist(tmp_path):
    database = tmp_path / "workspace.sqlite3"
    conversation_id = create_conversation("Explain Agile", db_path=database)
    turn_id = "turn-1"
    question_id = save_workspace_item(
        category="my_questions",
        item_type="question",
        title=generate_item_title("What is Agile?", "question"),
        input_text="What is Agile?",
        content="What is Agile?",
        conversation_id=conversation_id,
        turn_id=turn_id,
        db_path=database,
    )
    answer_id = save_workspace_item(
        category="ai_study_notes",
        item_type="explanation",
        title=generate_item_title(
            "What is Agile?",
            "explanation",
            ["AGILE UNIT-I.pdf"],
        ),
        input_text="What is Agile?",
        content="Agile is an iterative approach.",
        conversation_id=conversation_id,
        turn_id=turn_id,
        source_filenames=["AGILE UNIT-I.pdf"],
        page_references=[{"source": "AGILE UNIT-I.pdf", "page": 2}],
        db_path=database,
    )

    restored = get_conversation(conversation_id, db_path=database)

    assert get_item(question_id, db_path=database)["title"] == "Explain Agile"
    assert get_item(answer_id, db_path=database)["page_references"] == [
        {"source": "AGILE UNIT-I.pdf", "page": 2}
    ]
    assert [item["item_type"] for item in restored["items"]] == [
        "question",
        "explanation",
    ]
    assert len(get_turn_items(turn_id, db_path=database)) == 2
    assert list_conversations(query="iterative", db_path=database)[0]["id"] == conversation_id
    assert category_counts(db_path=database)["saved_conversations"] == 1


def test_generated_titles_are_meaningful_and_duplicate_titles_are_distinct(tmp_path):
    database = tmp_path / "workspace.sqlite3"
    assert generate_item_title(
        "give imp qutions based on pdf",
        "important_questions",
        ["AGILE UNIT-I.pdf"],
    ) == "Agile Unit I - Important Exam Questions"
    assert classify_output("Create a revision checklist from my PDFs.") == (
        "exam_preparation",
        "revision_checklist",
    )

    first_id = save_workspace_item(
        category="my_questions",
        item_type="question",
        title="Explain Agile",
        content="What is Agile?",
        db_path=database,
    )
    second_id = save_workspace_item(
        category="my_questions",
        item_type="question",
        title="Explain Agile",
        content="Explain Agile?",
        db_path=database,
    )

    assert get_item(first_id, db_path=database)["title"] == "Explain Agile"
    assert get_item(second_id, db_path=database)["title"] == "Explain Agile (2)"


def test_search_sort_rename_and_delete_items(tmp_path):
    database = tmp_path / "workspace.sqlite3"
    older_id = save_workspace_item(
        category="ai_study_notes",
        item_type="smart_notes",
        title="Biology Notes",
        content="Cell structure and function",
        db_path=database,
    )
    newer_id = save_workspace_item(
        category="exam_preparation",
        item_type="key_concepts",
        title="Agile Key Concepts",
        content="Values and principles",
        db_path=database,
    )

    assert list_items(query="principles", db_path=database)[0]["id"] == newer_id
    assert list_items(sort="oldest", db_path=database)[0]["id"] == older_id
    assert rename_item(newer_id, "Agile Revision Concepts", db_path=database)
    assert get_item(newer_id, db_path=database)["title"] == "Agile Revision Concepts"
    assert delete_item(older_id, db_path=database)
    assert get_item(older_id, db_path=database) is None


def test_conversation_rename_and_delete_cascades_items(tmp_path):
    database = tmp_path / "workspace.sqlite3"
    conversation_id = create_conversation("Initial title", db_path=database)
    item_id = save_workspace_item(
        category="my_questions",
        item_type="question",
        title="Study Question",
        content="Question",
        conversation_id=conversation_id,
        db_path=database,
    )

    assert rename_conversation(conversation_id, "Renamed", db_path=database)
    assert get_conversation(conversation_id, db_path=database)["title"] == "Renamed"
    assert delete_conversation(conversation_id, db_path=database)
    assert get_item(item_id, db_path=database) is None


def test_invalid_values_are_rejected(tmp_path):
    database = tmp_path / "workspace.sqlite3"

    with pytest.raises(ValueError, match="Unsupported Workspace category"):
        save_workspace_item(
            category="unknown",
            item_type="notes",
            title="Bad",
            db_path=database,
        )
    with pytest.raises(ValueError, match="title is required"):
        rename_item("missing", "  ", db_path=database)


def test_quiz_and_flashcard_records_persist_and_drive_progress(tmp_path):
    database = tmp_path / "workspace.sqlite3"
    document_id = "agile-document-hash"
    save_document_record(
        source_name="AGILE UNIT-I.pdf",
        document_id=document_id,
        status="processed",
        total_pages=4,
        chunk_count=7,
        db_path=database,
    )
    question_id = save_workspace_item(
        category="my_questions",
        item_type="question",
        title="What is Agile?",
        input_text="What is Agile?",
        content="What is Agile?",
        db_path=database,
    )
    answer_id = save_workspace_item(
        category="ai_study_notes",
        item_type="answer",
        title="Agile answer",
        input_text="What is Agile?",
        content="Agile is iterative.",
        source_filenames=["AGILE UNIT-I.pdf"],
        page_references=[{"source": "AGILE UNIT-I.pdf", "page": 2}],
        db_path=database,
    )
    questions = [
        {
            "question": f"Question {index}",
            "options": ["A", "B", "C", "D"],
            "correct_index": index % 4,
            "explanation": "Supported by the uploaded material.",
            "source_pages": [{"source": "AGILE UNIT-I.pdf", "page": "2"}],
        }
        for index in range(5)
    ]
    answers = [question["correct_index"] for question in questions]
    attempt_id = save_quiz_attempt(
        document_id=document_id,
        source_name="AGILE UNIT-I.pdf",
        questions=questions,
        answers=answers,
        db_path=database,
    )
    deck_id = save_flashcard_deck(
        document_id=document_id,
        source_name="AGILE UNIT-I.pdf",
        cards=[
            {
                "question": f"Card {index}",
                "answer": "A document-grounded answer.",
                "source_pages": [{"source": "AGILE UNIT-I.pdf", "page": "2"}],
            }
            for index in range(2)
        ],
        db_path=database,
    )
    deck = get_flashcard_deck(deck_id, db_path=database)
    card_id = deck["cards"][0]["id"]
    assert update_flashcard_review_status(
        deck_id,
        card_id,
        "known",
        db_path=database,
    )

    restored_attempt = get_quiz_attempt(attempt_id, db_path=database)
    restored_deck = get_flashcard_deck(deck_id, db_path=database)
    progress = get_study_progress(db_path=database)

    assert restored_attempt["correct_count"] == 5
    assert restored_attempt["percentage"] == 100
    assert restored_attempt["questions"][0]["selected_index"] == 0
    assert restored_deck["known_cards"] == 1
    assert restored_deck["cards"][0]["source_pages"][0]["page"] == "2"
    assert list_quiz_attempts(db_path=database)[0]["id"] == attempt_id
    assert list_flashcard_decks(db_path=database)[0]["id"] == deck_id
    assert progress["total_documents"] == 1
    assert progress["saved_questions_answers"] == 2
    assert progress["saved_notes"] == 1
    assert progress["completed_quiz_attempts"] == 1
    assert progress["average_quiz_score"] == 100
    assert progress["subjects"][0]["subject"] == "Agile Unit I"

    update_document_status(document_id, "removed", db_path=database)
    delete_item(question_id, db_path=database)
    delete_item(answer_id, db_path=database)
    updated_progress = get_study_progress(db_path=database)
    assert updated_progress["total_documents"] == 0
    assert updated_progress["saved_questions_answers"] == 0
    assert updated_progress["saved_notes"] == 0
    assert updated_progress["completed_quiz_attempts"] == 1


def test_incomplete_or_invalid_study_records_are_rejected(tmp_path):
    database = tmp_path / "workspace.sqlite3"
    with pytest.raises(ValueError, match="submitted answer"):
        save_quiz_attempt(
            document_id="doc",
            source_name="notes.pdf",
            questions=[{"question": "Q"}],
            answers=[],
            db_path=database,
        )
    with pytest.raises(ValueError, match="cannot be empty"):
        save_flashcard_deck(
            document_id="doc",
            source_name="notes.pdf",
            cards=[],
            db_path=database,
        )
