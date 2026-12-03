import io

import pytest

from modules.workspace_files import (
    delete_stored_pdf,
    read_stored_pdf,
    store_uploaded_pdf,
)


def test_pdf_storage_is_content_addressed_and_deduplicated(tmp_path):
    content = b"%PDF-1.4\nexample test content"
    first_id = store_uploaded_pdf(io.BytesIO(content), storage_dir=tmp_path)
    second_id = store_uploaded_pdf(io.BytesIO(content), storage_dir=tmp_path)

    files = list(tmp_path.glob("*.pdf"))
    assert first_id == second_id
    assert len(files) == 1
    assert read_stored_pdf(first_id, storage_dir=tmp_path) == content


def test_pdf_ids_do_not_allow_path_traversal(tmp_path):
    with pytest.raises(ValueError, match="Invalid Workspace file identifier"):
        read_stored_pdf("..\\private\\secret.pdf", storage_dir=tmp_path)
    with pytest.raises(ValueError, match="Invalid Workspace file identifier"):
        delete_stored_pdf("..\\private\\secret.pdf", storage_dir=tmp_path)


def test_deleting_stored_pdf_removes_only_the_selected_workspace_file(tmp_path):
    first_id = store_uploaded_pdf(io.BytesIO(b"%PDF-1.4\nfirst"), storage_dir=tmp_path)
    second_id = store_uploaded_pdf(io.BytesIO(b"%PDF-1.4\nsecond"), storage_dir=tmp_path)

    assert delete_stored_pdf(first_id, storage_dir=tmp_path)
    assert read_stored_pdf(first_id, storage_dir=tmp_path) is None
    assert read_stored_pdf(second_id, storage_dir=tmp_path) == b"%PDF-1.4\nsecond"
