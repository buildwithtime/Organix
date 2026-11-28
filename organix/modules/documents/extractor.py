"""
Document Content Extractor for Organix.
Extracts normalized textual content and metadata from PDF, DOCX, and TXT files.
100% offline, memory-bounded, and failure-tolerant.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional


MAX_EXTRACT_CHARS = 5_000_000  # Cap at 5 million characters to prevent OOM on massive files


@dataclass
class DocumentContent:
    """Extracted textual content and metadata from a document."""
    path: Path
    format: str  # 'pdf', 'docx', 'txt', etc.
    text: str = ""
    line_count: int = 0
    word_count: int = 0
    char_count: int = 0
    is_encrypted: bool = False
    is_empty: bool = False
    extraction_warning: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def is_valid(self) -> bool:
        return not self.is_encrypted and not self.is_empty and bool(self.text.strip())


class DocumentExtractor:
    """
    Extracts plain text and metadata from supported document formats:
    - PDF (.pdf) via pypdf
    - DOCX (.docx) via python-docx
    - TXT (.txt, .md, .csv, .log, .json, .py, etc.) via multi-encoding fallback
    """

    SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md", ".csv", ".log", ".json", ".py", ".rtf"}

    @classmethod
    def is_supported(cls, path: Path | str) -> bool:
        ext = Path(path).suffix.lower()
        return ext in cls.SUPPORTED_EXTENSIONS

    @classmethod
    def extract(cls, path: Path | str, max_chars: int = MAX_EXTRACT_CHARS) -> DocumentContent:
        file_path = Path(path).resolve()
        if not file_path.is_file():
            return DocumentContent(
                path=file_path,
                format=file_path.suffix.lstrip(".").lower() or "unknown",
                is_empty=True,
                extraction_warning=f"File not found or not accessible: {file_path}",
            )

        try:
            file_size = file_path.stat().st_size
        except OSError as e:
            return DocumentContent(
                path=file_path,
                format=file_path.suffix.lstrip(".").lower() or "unknown",
                is_empty=True,
                extraction_warning=f"Cannot stat file: {e}",
            )

        if file_size == 0:
            return DocumentContent(
                path=file_path,
                format=file_path.suffix.lstrip(".").lower() or "txt",
                is_empty=True,
                extraction_warning="File is 0 bytes (empty)",
            )

        ext = file_path.suffix.lower()
        if ext == ".pdf":
            return cls._extract_pdf(file_path, max_chars)
        elif ext == ".docx":
            return cls._extract_docx(file_path, max_chars)
        else:
            return cls._extract_text(file_path, max_chars)

    @classmethod
    def _extract_pdf(cls, path: Path, max_chars: int) -> DocumentContent:
        doc = DocumentContent(path=path, format="pdf")
        try:
            import pypdf
        except ImportError:
            doc.extraction_warning = "pypdf library not installed"
            return doc

        try:
            reader = pypdf.PdfReader(str(path))
            if reader.is_encrypted:
                doc.is_encrypted = True
                doc.extraction_warning = "Document is password-protected or encrypted"
                return doc

            num_pages = len(reader.pages)
            doc.metadata["page_count"] = num_pages
            if reader.metadata:
                try:
                    for k, v in reader.metadata.items():
                        if isinstance(v, (str, int, float)):
                            doc.metadata[str(k).lstrip("/")] = str(v)
                except Exception:
                    pass

            extracted_chunks: list[str] = []
            curr_chars = 0
            for page_idx, page in enumerate(reader.pages):
                if curr_chars >= max_chars:
                    doc.extraction_warning = f"Extraction truncated at {max_chars} characters"
                    break
                try:
                    page_text = page.extract_text() or ""
                    if page_text:
                        extracted_chunks.append(page_text)
                        curr_chars += len(page_text)
                except Exception as pe:
                    doc.metadata[f"page_{page_idx}_error"] = str(pe)

            full_text = "\n".join(extracted_chunks).strip()
            if not full_text:
                doc.is_empty = True
                doc.extraction_warning = (
                    "No extractable text found (document may contain scanned images or rasterized pages)"
                )
            else:
                doc.text = full_text
                doc.char_count = len(full_text)
                doc.word_count = len(full_text.split())
                doc.line_count = len(full_text.splitlines())

        except Exception as e:
            doc.is_empty = True
            doc.extraction_warning = f"Corrupted or invalid PDF structure: {e}"

        return doc

    @classmethod
    def _extract_docx(cls, path: Path, max_chars: int) -> DocumentContent:
        doc = DocumentContent(path=path, format="docx")
        try:
            import docx
        except ImportError:
            doc.extraction_warning = "python-docx library not installed"
            return doc

        try:
            document = docx.Document(str(path))
            extracted_lines: list[str] = []
            curr_chars = 0

            # 1. Paragraphs
            for p in document.paragraphs:
                if curr_chars >= max_chars:
                    doc.extraction_warning = f"Extraction truncated at {max_chars} characters"
                    break
                t = p.text.strip()
                if t:
                    extracted_lines.append(t)
                    curr_chars += len(t) + 1

            # 2. Tables
            for table in document.tables:
                if curr_chars >= max_chars:
                    break
                for row in table.rows:
                    row_text = " | ".join(c.text.strip() for c in row.cells if c.text.strip())
                    if row_text:
                        extracted_lines.append(row_text)
                        curr_chars += len(row_text) + 1

            # Core properties metadata
            try:
                cp = document.core_properties
                if cp.title:
                    doc.metadata["title"] = cp.title
                if cp.author:
                    doc.metadata["author"] = cp.author
                if cp.created:
                    doc.metadata["created"] = str(cp.created)
            except Exception:
                pass

            full_text = "\n".join(extracted_lines).strip()
            if not full_text:
                doc.is_empty = True
                doc.extraction_warning = "Document contains no text paragraphs or tables"
            else:
                doc.text = full_text
                doc.char_count = len(full_text)
                doc.word_count = len(full_text.split())
                doc.line_count = len(full_text.splitlines())

        except Exception as e:
            doc.is_empty = True
            doc.extraction_warning = f"Corrupted or invalid DOCX document: {e}"

        return doc

    @classmethod
    def _extract_text(cls, path: Path, max_chars: int) -> DocumentContent:
        doc = DocumentContent(path=path, format=path.suffix.lstrip(".").lower() or "txt")
        encodings = ["utf-8", "utf-8-sig", "cp1252", "latin-1"]
        raw_bytes = b""
        try:
            with open(path, "rb") as f:
                raw_bytes = f.read(max_chars + 1024)
        except OSError as e:
            doc.is_empty = True
            doc.extraction_warning = f"Read error: {e}"
            return doc

        if not raw_bytes:
            doc.is_empty = True
            return doc

        decoded_text = ""
        for enc in encodings:
            try:
                decoded_text = raw_bytes.decode(enc)
                doc.metadata["encoding"] = enc
                break
            except UnicodeDecodeError:
                continue

        if not decoded_text:
            decoded_text = raw_bytes.decode("utf-8", errors="replace")
            doc.metadata["encoding"] = "utf-8-replaced"

        if len(decoded_text) > max_chars:
            decoded_text = decoded_text[:max_chars]
            doc.extraction_warning = f"Extraction truncated at {max_chars} characters"

        full_text = decoded_text.strip()
        if not full_text:
            doc.is_empty = True
        else:
            doc.text = full_text
            doc.char_count = len(full_text)
            doc.word_count = len(full_text.split())
            doc.line_count = len(full_text.splitlines())

        return doc
