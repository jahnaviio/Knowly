"""Document parser for extracting text and metadata from PDF, DOCX, and TXT files."""

from dataclasses import dataclass
from pathlib import Path


SUPPORTED_EXTENSIONS = {".pdf", ".txt", ".docx"}


@dataclass
class ParsedPage:
    page_number: int | None
    text: str


def _iter_docx_blocks(document) -> list[str]:
    """Extract paragraphs and tables from a DOCX document in reading order."""
    from docx.oxml.text.paragraph import CT_P
    from docx.oxml.table import CT_Tbl
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    blocks: list[str] = []
    for child in document.element.body.iterchildren():
        if isinstance(child, CT_P):
            text = Paragraph(child, document).text.strip()
            if text:
                blocks.append(text)
        elif isinstance(child, CT_Tbl):
            table = Table(child, document)
            rows = []
            for row in table.rows:
                cells = [cell.text.replace("\n", " ").strip() for cell in row.cells]
                if any(cells):
                    rows.append(" | ".join(cells))
            if rows:
                blocks.append("\n".join(rows))
    return blocks


def parse_document(path: Path) -> list[ParsedPage]:
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported file type: {suffix or 'unknown'}")

    if suffix == ".pdf":
        try:
            import pymupdf as fitz
        except ImportError:
            try:
                import fitz
            except ImportError as exc:
                raise RuntimeError("PyMuPDF is not installed") from exc
        try:
            with fitz.open(path) as document:
                if getattr(document, "is_encrypted", False):
                    raise ValueError("Password-protected or encrypted PDFs cannot be processed.")
                return [
                    ParsedPage(page_number=index, text=page.get_text("text"))
                    for index, page in enumerate(document, start=1)
                ]
        except ValueError:
            raise
        except Exception as exc:
            message = str(exc).lower()
            if "encrypt" in message or "closed" in message or "password" in message:
                raise ValueError("Password-protected or encrypted PDFs cannot be processed.") from exc
            raise ValueError("The PDF file appears corrupted or unreadable.") from exc

    if suffix == ".docx":
        try:
            from docx import Document
        except ImportError as exc:
            raise RuntimeError("python-docx is not installed") from exc
        try:
            document = Document(str(path))
            blocks = _iter_docx_blocks(document)
            return [ParsedPage(page_number=1, text="\n\n".join(blocks))]
        except Exception as exc:
            raise ValueError("The DOCX file appears corrupted or unreadable.") from exc

    return [ParsedPage(page_number=None, text=path.read_text(encoding="utf-8", errors="replace"))]
