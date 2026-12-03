from streamlit.testing.v1 import AppTest

from modules import workspace_store


def _quiz_questions(count=5):
    return [
        {
            "question": f"Question {index}?",
            "options": ["Correct", "Incorrect A", "Incorrect B", "Incorrect C"],
            "correct_index": 0,
            "explanation": "The source describes this concept.",
            "evidence": "Agile work is iterative and uses feedback to improve a product.",
            "source_pages": [{"source": "AGILE UNIT-I.pdf", "page": "2"}],
        }
        for index in range(count)
    ]


def _flashcards(count=5):
    return [
        {
            "question": f"Flashcard question {index}?",
            "answer": f"Grounded answer {index}.",
            "evidence": "Agile work is iterative and uses feedback to improve a product.",
            "source_pages": [{"source": "AGILE UNIT-I.pdf", "page": "2"}],
        }
        for index in range(count)
    ]


def _quiz_script(database):
    return (
        "from ui.quiz_generator import render_quiz_generator_page\n"
        "render_quiz_generator_page([{'source':'AGILE UNIT-I.pdf', "
        "'doc_hash':'agile-hash'}], db_path="
        f"{str(database)!r})"
    )


def _flashcard_script(database):
    return (
        "from ui.flashcards import render_flashcards_page\n"
        "render_flashcards_page([{'source':'AGILE UNIT-I.pdf', "
        "'doc_hash':'agile-hash'}], db_path="
        f"{str(database)!r})"
    )


def test_quiz_hides_answers_until_submission_and_persists_completed_attempt(
    tmp_path,
    monkeypatch,
):
    database = tmp_path / "workspace.sqlite3"
    monkeypatch.setattr(
        "ui.quiz_generator.create_quiz",
        lambda _document_id, _count: _quiz_questions(),
    )
    app = AppTest.from_string(_quiz_script(database)).run(timeout=10)
    assert not app.exception

    app.button(key="quiz_generate").click().run(timeout=10)
    assert not app.exception
    active = app.session_state["active_quiz_session"]
    assert len(active["questions"]) == 5
    assert not any("Correct answer" in str(item.value) for item in app.markdown)

    for index in range(5):
        question_key = f"quiz_answer_{active['id']}_{index}"
        answer = 1 if index == 0 else 0
        app.radio(key=question_key).set_value(answer).run(timeout=10)
        app.button(key=f"quiz_submit_{active['id']}_{index}").click().run(timeout=10)
        assert not app.exception
        if index == 0:
            assert any(
                "The correct answer is Correct" in str(item.value)
                for item in app.error
            )
        else:
            assert any("Correct." in str(item.value) for item in app.success)
        if index < 4:
            app.button(key=f"quiz_next_{active['id']}_{index}").click().run(timeout=10)

    app.button(key=f"quiz_complete_{active['id']}").click().run(timeout=10)
    assert not app.exception
    attempts = workspace_store.list_quiz_attempts(db_path=database)
    assert len(attempts) == 1
    assert attempts[0]["correct_count"] == 4
    assert attempts[0]["percentage"] == 80
    assert attempts[0]["questions"][0]["source_pages"][0]["page"] == "2"


def test_flashcards_flip_review_and_reopen_from_persistent_workspace(
    tmp_path,
    monkeypatch,
):
    database = tmp_path / "workspace.sqlite3"
    monkeypatch.setattr(
        "ui.flashcards.create_flashcards",
        lambda _document_id, _count: _flashcards(),
    )
    app = AppTest.from_string(_flashcard_script(database)).run(timeout=10)
    app.button(key="flashcards_generate").click().run(timeout=10)
    assert not app.exception

    deck_id = app.selectbox(key="flashcards_deck_selector").value
    deck = workspace_store.get_flashcard_deck(deck_id, db_path=database)
    card = deck["cards"][0]
    assert card["answer"] not in [str(item.value) for item in app.markdown]

    app.button(key=f"flashcard_flip_{deck_id}_{card['id']}").click().run(timeout=10)
    assert not app.exception
    assert card["answer"] in [str(item.value) for item in app.markdown]

    app.button(key=f"flashcard_known_{card['id']}").click().run(timeout=10)
    assert not app.exception
    restored = workspace_store.get_flashcard_deck(deck_id, db_path=database)
    assert restored["known_cards"] == 1

    reopened = AppTest.from_string(_flashcard_script(database)).run(timeout=10)
    reopened.selectbox(key="flashcards_deck_selector").select(deck_id).run(timeout=10)
    assert not reopened.exception
    assert any("Known" in str(item.label) for item in reopened.metric)
    assert workspace_store.get_flashcard_deck(deck_id, db_path=database)["cards"][0][
        "review_status"
    ] == "known"


def test_progress_dashboard_displays_actual_workspace_data(tmp_path):
    database = tmp_path / "workspace.sqlite3"
    document_id = "agile-hash"
    workspace_store.save_document_record(
        source_name="AGILE UNIT-I.pdf",
        document_id=document_id,
        status="processed",
        total_pages=4,
        chunk_count=7,
        db_path=database,
    )
    workspace_store.save_workspace_item(
        category="my_questions",
        item_type="question",
        title="Agile question",
        content="What is Agile?",
        db_path=database,
    )
    workspace_store.save_workspace_item(
        category="ai_study_notes",
        item_type="answer",
        title="Agile answer",
        content="Agile is iterative.",
        db_path=database,
    )
    workspace_store.save_quiz_attempt(
        document_id=document_id,
        source_name="AGILE UNIT-I.pdf",
        questions=_quiz_questions(),
        answers=[0, 0, 0, 0, 0],
        db_path=database,
    )
    script = (
        "from ui.study_progress import render_study_progress_page\n"
        f"render_study_progress_page(db_path={str(database)!r})"
    )
    app = AppTest.from_string(script).run(timeout=10)

    assert not app.exception
    assert {str(metric.label) for metric in app.metric} >= {
        "Uploaded documents",
        "Saved questions & answers",
        "Saved notes",
        "Completed quizzes",
        "Average quiz score",
    }
    assert any("Subject-wise quiz progress" in str(item.value) for item in app.markdown)
    assert any("Recent study activity" in str(item.value) for item in app.markdown)


def test_progress_dashboard_empty_state_has_no_sample_metrics(tmp_path):
    database = tmp_path / "workspace.sqlite3"
    script = (
        "from ui.study_progress import render_study_progress_page\n"
        f"render_study_progress_page(db_path={str(database)!r})"
    )
    app = AppTest.from_string(script).run(timeout=10)

    assert not app.exception
    values = {str(metric.value) for metric in app.metric}
    assert values == {"0", "—"}
    assert any("Upload and process a PDF" in str(item.value) for item in app.info)
