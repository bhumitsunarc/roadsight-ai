"""Document text extractors with optional PDF, DOCX, and Excel parsers."""

from __future__ import annotations

import csv
import importlib
import io
import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from app.core.exceptions import AppException, ErrorCode, UnsupportedMediaTypeError


class ExtractorDependencyError(AppException):
    """Raised when an optional document parser (pypdf, python-docx, openpyxl) is not installed."""

    def __init__(self, extension: str, package_name: str, install_hint: str) -> None:
        super().__init__(
            f"Cannot extract '{extension}' document because optional dependency "
            f"'{package_name}' is not installed. Install with: {install_hint}",
            code=ErrorCode.BAD_REQUEST,
            status_code=400,
            details={
                "extension": extension,
                "missing_package": package_name,
                "install_hint": install_hint,
            },
        )


class UnsupportedDocumentFormatError(UnsupportedMediaTypeError):
    """Raised when a document extension cannot be processed by DocumentExtractor."""


class ExtractedDocument(BaseModel):
    """Extracted plain text and metadata from a source knowledge document."""

    source_filename: str
    file_type: str
    text: str
    char_count: int
    metadata: dict[str, Any] = {}


class DocumentExtractor:
    """Extracts text from TXT, Markdown, CSV, JSON natively and PDF/DOCX/XLSX optionally."""

    NATIVE_TEXT_EXTENSIONS: frozenset[str] = frozenset({".txt", ".md", ".markdown"})
    SUPPORTED_EXTENSIONS: frozenset[str] = frozenset(
        {".txt", ".md", ".markdown", ".csv", ".json", ".pdf", ".docx", ".xlsx", ".xlsm"}
    )

    def extract(
        self,
        data: bytes,
        filename: str,
        *,
        metadata: dict[str, Any] | None = None,
    ) -> ExtractedDocument:
        """Extract normalized text from raw document bytes."""
        if not data:
            raise ValueError("Document payload must not be empty.")

        ext = Path(filename).suffix.lower()
        if ext not in self.SUPPORTED_EXTENSIONS:
            raise UnsupportedDocumentFormatError(
                f"Unsupported knowledge document format '{ext or '<none>'}'. "
                f"Supported formats: {', '.join(sorted(self.SUPPORTED_EXTENSIONS))}.",
                details={"filename": filename, "extension": ext},
            )

        extra_meta = dict(metadata or {})
        if ext in self.NATIVE_TEXT_EXTENSIONS:
            text = data.decode("utf-8", errors="replace").strip()
            file_type = "markdown" if ext in {".md", ".markdown"} else "text"
        elif ext == ".csv":
            text, row_count = self._extract_csv(data)
            file_type = "csv"
            extra_meta["row_count"] = row_count
        elif ext == ".json":
            text = self._extract_json(data)
            file_type = "json"
        elif ext == ".pdf":
            text, page_count = self._extract_pdf(data)
            file_type = "pdf"
            extra_meta["page_count"] = page_count
        elif ext == ".docx":
            text, paragraph_count = self._extract_docx(data)
            file_type = "docx"
            extra_meta["paragraph_count"] = paragraph_count
        else:  # .xlsx / .xlsm
            text, sheet_names = self._extract_excel(data)
            file_type = "excel"
            extra_meta["sheets"] = sheet_names

        return ExtractedDocument(
            source_filename=filename,
            file_type=file_type,
            text=text,
            char_count=len(text),
            metadata=extra_meta,
        )

    @staticmethod
    def _extract_csv(data: bytes) -> tuple[str, int]:
        decoded = data.decode("utf-8", errors="replace")
        reader = csv.reader(io.StringIO(decoded))
        lines: list[str] = []
        row_count = 0
        for row in reader:
            if any(cell.strip() for cell in row):
                lines.append(" | ".join(cell.strip() for cell in row))
                row_count += 1
        return "\n".join(lines), row_count

    @staticmethod
    def _extract_json(data: bytes) -> str:
        decoded = data.decode("utf-8", errors="replace")
        parsed = json.loads(decoded)
        return json.dumps(parsed, indent=2, ensure_ascii=False)

    @staticmethod
    def _extract_pdf(data: bytes) -> tuple[str, int]:
        try:
            pypdf = importlib.import_module("pypdf")
        except ImportError as exc:
            raise ExtractorDependencyError(
                ".pdf", "pypdf", "uv sync --extra rag (or pip install pypdf)"
            ) from exc

        reader = pypdf.PdfReader(io.BytesIO(data))
        pages: list[str] = []
        for idx, page in enumerate(reader.pages):
            page_text = (page.extract_text() or "").strip()
            if page_text:
                pages.append(f"[Page {idx + 1}]\n{page_text}")
        return "\n\n".join(pages), len(reader.pages)

    @staticmethod
    def _extract_docx(data: bytes) -> tuple[str, int]:
        try:
            docx_mod = importlib.import_module("docx")
        except ImportError as exc:
            raise ExtractorDependencyError(
                ".docx", "python-docx", "uv sync --extra rag (or pip install python-docx)"
            ) from exc

        doc = docx_mod.Document(io.BytesIO(data))
        paragraphs = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
        return "\n\n".join(paragraphs), len(paragraphs)

    @staticmethod
    def _extract_excel(data: bytes) -> tuple[str, list[str]]:
        try:
            openpyxl = importlib.import_module("openpyxl")
        except ImportError as exc:
            raise ExtractorDependencyError(
                ".xlsx", "openpyxl", "uv sync --extra rag (or pip install openpyxl)"
            ) from exc

        workbook = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        sections: list[str] = []
        sheet_names = list(workbook.sheetnames)
        try:
            for name in sheet_names:
                sheet = workbook[name]
                rows_text: list[str] = []
                for row in sheet.iter_rows(values_only=True):
                    cells = ["" if val is None else str(val).strip() for val in row]
                    if any(cells):
                        rows_text.append(" | ".join(cells))
                if rows_text:
                    sections.append(f"[Sheet: {name}]\n" + "\n".join(rows_text))
        finally:
            workbook.close()
        return "\n\n".join(sections), sheet_names
