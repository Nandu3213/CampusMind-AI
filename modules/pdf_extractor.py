"""
PDF Text Extraction Module
==========================

Extracts text from PDF documents using pypdf, preserving
page numbers and source file names as metadata.

Design Decisions:
- pypdf is a pure-Python PDF reader, avoiding a native extension.
- Returns LangChain Document objects so downstream modules (chunker,
  vector store) work with a consistent interface.
- Each page becomes one Document with metadata = {source, page, total_pages}.
  This granularity lets the chunker carry page numbers into individual chunks.
- Empty pages are skipped to avoid wasting embedding budget.
"""

import logging
import hashlib
from pathlib import Path
from typing import BinaryIO

from langchain_core.documents import Document
from pypdf import PdfReader

logger = logging.getLogger(__name__)


def extract_text_from_pdf(
    pdf_source: str | Path | BinaryIO,
    source_name: str | None = None,
) -> list[Document]:
    """
    Extract text from a PDF, returning one LangChain Document per page.

    Parameters
    ----------
    pdf_source : str | Path | BinaryIO
        A file path or a file-like object (e.g. Streamlit UploadedFile).
    source_name : str | None
        Display name for the source. If None, inferred from path/filename.

    Returns
    -------
    list[Document]
        Each Document has:
          - page_content: the page text
          - metadata: {"source": str, "page": int, "total_pages": int,
                       "doc_hash": str}

    Raises
    ------
    ValueError
        If the PDF contains no extractable text at all.
    """
    # ── Open the PDF ─────────────────────────────────────────────────
    if isinstance(pdf_source, (str, Path)):
        pdf_path = Path(pdf_source)
        source_name = source_name or pdf_path.name
        reader = PdfReader(str(pdf_path))
    else:
        source_name = source_name or getattr(pdf_source, "name", "uploaded.pdf")
        reader = PdfReader(pdf_source)

    try:
        page_texts = [page.extract_text() or "" for page in reader.pages]
    finally:
        reader.close()

    total_pages = len(page_texts)
    logger.info("Opened PDF (%d pages).", total_pages)

    # ── Compute a content hash for deduplication ─────────────────────
    hasher = hashlib.md5()
    for text in page_texts:
        hasher.update(text.encode("utf-8"))
    doc_hash = hasher.hexdigest()

    # ── Extract page-by-page ─────────────────────────────────────────
    documents: list[Document] = []
    for page_num, page_text in enumerate(page_texts):
        text = page_text.strip()

        if not text:
            logger.debug("Skipping empty page %d.", page_num + 1)
            continue

        documents.append(
            Document(
                page_content=text,
                metadata={
                    "source": source_name,
                    "page": page_num + 1,        # 1-indexed for humans
                    "total_pages": total_pages,
                    "doc_hash": doc_hash,
                },
            )
        )

    if not documents:
        raise ValueError(
            f"No extractable text found in '{source_name}'. "
            "The PDF may be scanned/image-only."
        )

    logger.info("Extracted %d non-empty pages.", len(documents))
    return documents


def extract_text_from_multiple_pdfs(
    pdf_sources: list[str | Path | BinaryIO],
    source_names: list[str] | None = None,
) -> list[Document]:
    """
    Extract text from multiple PDFs and return a combined list of Documents.

    Parameters
    ----------
    pdf_sources : list
        List of file paths or file-like objects.
    source_names : list[str] | None
        Optional display names, one per source.

    Returns
    -------
    list[Document]
        Combined documents from all PDFs.
    """
    all_documents: list[Document] = []
    names = source_names or [None] * len(pdf_sources)

    for source, name in zip(pdf_sources, names):
        try:
            docs = extract_text_from_pdf(source, source_name=name)
            all_documents.extend(docs)
        except ValueError as error:
            logger.warning(
                "Skipping PDF with no extractable text (error_type=%s).",
                type(error).__name__,
            )
        except Exception as error:
            logger.error(
                "Failed to process PDF (error_type=%s).",
                type(error).__name__,
            )

    logger.info(
        "Total documents extracted from %d PDFs: %d",
        len(pdf_sources),
        len(all_documents),
    )
    return all_documents
