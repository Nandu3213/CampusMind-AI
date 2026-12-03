import pytest

from modules import workspace_store


@pytest.fixture(autouse=True)
def isolate_workspace_storage(tmp_path, monkeypatch):
    """Keep all test-driven Workspace writes inside pytest's disposable folder."""
    monkeypatch.setattr(
        workspace_store,
        "WORKSPACE_DB_PATH",
        tmp_path / "workspace.sqlite3",
    )
