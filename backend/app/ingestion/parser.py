"""Document parser for extracting text and metadata from PDF, DOCX, and TXT files."""

from dataclasses import dataclass
from pathlib import Path


SUPPORTED_EXTENSIONS = {".pdf", ".txt", ".docx"}


@dataclass
class ParsedPage:
    page_number: int | None
    text: str


def parse_document(path: Path) -> list[ParsedPage]:
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported file type: {suffix or 'unknown'}")

    if suffix == ".pdf":
        try:
            import fitz
        except ImportError as exc:
            raise RuntimeError("PyMuPDF is not installed") from exc
        with fitz.open(path) as document:
            return [ParsedPage(page_number=index, text=page.get_text("text")) for index, page in enumerate(document, start=1)]

    if suffix == ".docx":
        try:
            from docx import Document
        except ImportError as exc:
            raise RuntimeError("python-docx is not installed") from exc
        document = Document(str(path))
        text = "\n".join(paragraph.text for paragraph in document.paragraphs)
        return [ParsedPage(page_number=1, text=text)]

    return [ParsedPage(page_number=None, text=path.read_text(encoding="utf-8", errors="replace"))]
