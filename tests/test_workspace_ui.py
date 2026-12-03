from streamlit.testing.v1 import AppTest

from modules import workspace_store


def _page_script(database):
    return (
        "from ui.workspace import render_workspace_page\n"
        f"render_workspace_page(db_path={str(database)!r})"
    )


def test_workspace_item_open_rename_and_confirmed_delete(tmp_path):
    database = tmp_path / "workspace.sqlite3"
    item_id = workspace_store.save_workspace_item(
        category="ai_study_notes",
        item_type="explanation",
        title="Agile - Explanation",
        input_text="What is Agile?",
        content="Agile supports iterative work.",
        source_filenames=["agile.pdf"],
        page_references=[{
            "source": "agile.pdf",
            "page": 2,
            "preview": "Agile values",
        }],
        db_path=database,
    )
    app = AppTest.from_string(_page_script(database)).run(timeout=10)

    assert not app.exception
    app.button(key=f"workspace_open_{item_id}").click().run(timeout=10)
    assert not app.exception
    assert any("Agile - Explanation" in item.value for item in app.subheader)
    assert any("Agile supports iterative work." in str(item.value) for item in app.markdown)

    app.button(key=f"workspace_rename_{item_id}").click().run(timeout=10)
    app.text_input(key=f"workspace_title_{item_id}").set_value("Agile Study Notes").run()
    app.button(key=f"workspace_save_title_{item_id}").click().run(timeout=10)
    assert workspace_store.get_item(item_id, db_path=database)["title"] == "Agile Study Notes"

    app.button(key=f"workspace_delete_{item_id}").click().run(timeout=10)
    assert any("Remove this saved item" in str(item.value) for item in app.warning)
    app.button(key=f"workspace_confirm_delete_{item_id}").click().run(timeout=10)
    assert workspace_store.get_item(item_id, db_path=database) is None


def test_workspace_filters_categories_and_reopens_a_saved_conversation(tmp_path):
    database = tmp_path / "workspace.sqlite3"
    conversation_id = workspace_store.create_conversation(
        "Explain Agile",
        source_filenames=["agile.pdf"],
        db_path=database,
    )
    workspace_store.save_workspace_item(
        category="my_questions",
        item_type="question",
        title="Explain Agile",
        content="What is Agile?",
        input_text="What is Agile?",
        conversation_id=conversation_id,
        turn_id="turn",
        db_path=database,
    )
    workspace_store.save_workspace_item(
        category="ai_study_notes",
        item_type="explanation",
        title="Agile Explanation",
        content="Agile is iterative.",
        input_text="What is Agile?",
        conversation_id=conversation_id,
        turn_id="turn",
        page_references=[{"source": "agile.pdf", "page": 2}],
        db_path=database,
    )

    app = AppTest.from_string(_page_script(database)).run(timeout=10)
    assert not app.exception
    app.selectbox(key="workspace_category").select("Saved Conversations").run()
    assert any("Explain Agile" in item.value for item in app.subheader)
    app.button(key=f"workspace_reopen_{conversation_id}").click().run(timeout=10)

    assert not app.exception
    assert app.session_state["active_page"] == "Ask Your Notes"
    assert app.session_state["workspace_conversation_id"] == conversation_id
    assert [message["role"] for message in app.session_state["chat_history"]] == [
        "user",
        "assistant",
    ]
    assert app.session_state["chat_history"][1]["sources"][0]["page"] == 2
