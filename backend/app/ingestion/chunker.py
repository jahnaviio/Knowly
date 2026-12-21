"""Text cleaning and configurable overlapping document chunking."""

import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from .parser import ParsedPage


@dataclass
class Chunk:
    chunk_id: str
    document_id: str
    source_filename: str
    page_number: int | None
    chunk_index: int
    text: str
    ingestion_timestamp: str
    document_version: str


def clean_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def chunk_pages(pages: list[ParsedPage], *, document_id: str, source_filename: str, chunk_size: int, chunk_overlap: int, document_version: str) -> list[Chunk]:
    if chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be smaller than chunk_size")

    chunks: list[Chunk] = []
    timestamp = datetime.now(timezone.utc).isoformat()
    for page in pages:
        text = clean_text(page.text)
        start = 0
        while text and start < len(text):
            end = min(start + chunk_size, len(text))
            piece = clean_text(text[start:end])
            if piece:
                chunk_index = len(chunks)
                chunk_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{document_id}:{chunk_index}:{piece}"))
                chunks.append(Chunk(chunk_id, document_id, source_filename, page.page_number, chunk_index, piece, timestamp, document_version))
            if end == len(text):
                break
            start = end - chunk_overlap
    return chunks
