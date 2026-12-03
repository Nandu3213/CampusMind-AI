"""
Unit tests for the PDF text extraction module.

Creates minimal PDFs in memory so tests do not depend on a native
PDF library or fixture files on disk.
"""

import io
import pytest
from pypdf import PdfWriter
from pypdf.errors import FileNotDecryptedError, PdfReadError

from modules.pdf_extractor import extract_text_from_pdf, extract_text_from_multiple_pdfs


# ── Helpers ──────────────────────────────────────────────────────────

def _make_pdf(pages: list[str]) -> bytes:
    """Create a minimal text PDF with the given page contents."""
    page_ids = [3 + page_num * 2 for page_num in range(len(pages))]
    font_id = 3 + len(pages) * 2
    page_refs = " ".join(f"{page_id} 0 R" for page_id in page_ids)
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{page_refs}] /Count {len(pages)} >>".encode(
            "ascii"
        ),
    ]

    for text in pages:
        page_id = len(objects) + 1
        content_id = page_id + 1
        objects.append(
            (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                f"/Resources << /Font << /F1 {font_id} 0 R >> >> "
                f"/Contents {content_id} 0 R >>"
            ).encode("ascii")
        )
        escaped_text = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        content = (
            f"BT /F1 12 Tf 72 720 Td ({escaped_text}) Tj ET".encode("ascii")
            if text
            else b""
        )
        objects.append(
            b"<< /Length "
            + str(len(content)).encode("ascii")
            + b" >>\nstream\n"
            + content
            + b"\nendstream"
        )

    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for object_id, obj in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf.extend(f"{object_id} 0 obj\n".encode("ascii"))
        pdf.extend(obj)
        pdf.extend(b"\nendobj\n")

    xref_offset = len(pdf)
    pdf.extend(f"xref\n0 {len(offsets)}\n".encode("ascii"))
    pdf.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    pdf.extend(
        (
            f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\n"
            f"startxref\n{xref_offset}\n%%EOF\n"
        ).encode("ascii")
    )
    return bytes(pdf)


def _make_pdf_file_like(pages: list[str]) -> io.BytesIO:
    """Return a file-like BytesIO with a name attribute (mimics Streamlit UploadedFile)."""
    buf = io.BytesIO(_make_pdf(pages))
    buf.name = "test_upload.pdf"
    return buf


# ── Tests ────────────────────────────────────────────────────────────

class TestExtractTextFromPdf:
    """Tests for single-PDF extraction."""

    def test_basic_extraction(self, tmp_path):
        """Should extract text from each page and preserve metadata."""
        pdf_path = tmp_path / "sample.pdf"
        pdf_path.write_bytes(_make_pdf(["Page one content", "Page two content"]))

        docs = extract_text_from_pdf(pdf_path)

        assert len(docs) == 2
        assert "Page one content" in docs[0].page_content
        assert "Page two content" in docs[1].page_content

    def test_page_numbers_are_one_indexed(self, tmp_path):
        """Page numbers in metadata should be 1-indexed."""
        pdf_path = tmp_path / "sample.pdf"
        pdf_path.write_bytes(_make_pdf(["A", "B", "C"]))

        docs = extract_text_from_pdf(pdf_path)

        assert docs[0].metadata["page"] == 1
        assert docs[1].metadata["page"] == 2
        assert docs[2].metadata["page"] == 3

    def test_source_name_in_metadata(self, tmp_path):
        """Source filename should appear in metadata."""
        pdf_path = tmp_path / "admissions.pdf"
        pdf_path.write_bytes(_make_pdf(["Hello"]))

        docs = extract_text_from_pdf(pdf_path)

        assert docs[0].metadata["source"] == "admissions.pdf"

    def test_total_pages_in_metadata(self, tmp_path):
        """Total page count should be in metadata."""
        pdf_path = tmp_path / "sample.pdf"
        pdf_path.write_bytes(_make_pdf(["A", "B", "C", "D"]))

        docs = extract_text_from_pdf(pdf_path)

        for doc in docs:
            assert doc.metadata["total_pages"] == 4

    def test_doc_hash_is_consistent(self, tmp_path):
        """Same content should produce the same hash."""
        content = ["Same content"]
        pdf_path = tmp_path / "a.pdf"
        pdf_path.write_bytes(_make_pdf(content))

        docs1 = extract_text_from_pdf(pdf_path)
        docs2 = extract_text_from_pdf(pdf_path)

        assert docs1[0].metadata["doc_hash"] == docs2[0].metadata["doc_hash"]

    def test_empty_pdf_raises_value_error(self, tmp_path):
        """A PDF with no text at all should raise ValueError."""
        pdf_path = tmp_path / "empty.pdf"
        pdf_path.write_bytes(_make_pdf([""]))

        with pytest.raises(ValueError, match="No extractable text"):
            extract_text_from_pdf(pdf_path)

    def test_corrupted_pdf_raises_reader_error(self):
        with pytest.raises(PdfReadError):
            extract_text_from_pdf(io.BytesIO(b"not a valid PDF"))

    def test_password_protected_pdf_requires_a_password(self):
        writer = PdfWriter()
        writer.add_blank_page(width=72, height=72)
        writer.encrypt("test-password")
        pdf_buffer = io.BytesIO()
        writer.write(pdf_buffer)
        pdf_buffer.seek(0)

        with pytest.raises(FileNotDecryptedError):
            extract_text_from_pdf(pdf_buffer)

    def test_large_pdf_extracts_page_text(self):
        text = "Large document content " * 12000
        docs = extract_text_from_pdf(io.BytesIO(_make_pdf([text])))

        assert len(docs) == 1
        assert len(docs[0].page_content) > 100_000

    def test_skips_empty_pages(self, tmp_path):
        """Pages with no text should be omitted from results."""
        pdf_path = tmp_path / "mixed.pdf"
        pdf_path.write_bytes(_make_pdf(["Real content", "", "More content"]))

        docs = extract_text_from_pdf(pdf_path)

        assert len(docs) == 2
        assert docs[0].metadata["page"] == 1
        assert docs[1].metadata["page"] == 3  # skipped page 2

    def test_file_like_object(self):
        """Should work with BytesIO (Streamlit upload simulation)."""
        buf = _make_pdf_file_like(["Uploaded content"])

        docs = extract_text_from_pdf(buf)

        assert len(docs) == 1
        assert "Uploaded content" in docs[0].page_content
        assert docs[0].metadata["source"] == "test_upload.pdf"

    def test_custom_source_name(self, tmp_path):
        """Custom source_name should override filename."""
        pdf_path = tmp_path / "file.pdf"
        pdf_path.write_bytes(_make_pdf(["Hi"]))

        docs = extract_text_from_pdf(pdf_path, source_name="Custom Name.pdf")

        assert docs[0].metadata["source"] == "Custom Name.pdf"


class TestExtractTextFromMultiplePdfs:
    """Tests for multi-PDF extraction."""

    def test_combines_documents(self, tmp_path):
        """Documents from multiple PDFs should be combined."""
        path_a = tmp_path / "a.pdf"
        path_b = tmp_path / "b.pdf"
        path_a.write_bytes(_make_pdf(["Doc A Page 1"]))
        path_b.write_bytes(_make_pdf(["Doc B Page 1", "Doc B Page 2"]))

        docs = extract_text_from_multiple_pdfs([path_a, path_b])

        assert len(docs) == 3
        sources = {d.metadata["source"] for d in docs}
        assert sources == {"a.pdf", "b.pdf"}

    def test_skips_unreadable_pdfs(self, tmp_path):
        """Should skip PDFs that fail to open without crashing."""
        good_path = tmp_path / "good.pdf"
        good_path.write_bytes(_make_pdf(["Valid"]))
        bad_path = tmp_path / "bad.pdf"
        bad_path.write_bytes(b"not a real pdf")

        docs = extract_text_from_multiple_pdfs([good_path, bad_path])

        assert len(docs) == 1
        assert "Valid" in docs[0].page_content
