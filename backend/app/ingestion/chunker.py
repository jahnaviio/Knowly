"""Text cleaning and boundary-aware overlapping document chunking."""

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


def _split_atomic(text: str, chunk_size: int) -> list[str]:
    """Split text into pieces <= chunk_size preferring paragraphs, lines, sentences, and words."""
    separators = ["\n\n", "\n", ". ", "! ", "? ", "; ", " "]

    def _recursive_split(segment: str, sep_index: int) -> list[str]:
        segment = segment.strip()
        if not segment:
            return []
        if len(segment) <= chunk_size:
            return [segment]
        if sep_index >= len(separators):
            return [segment[i:i + chunk_size].strip() for i in range(0, len(segment), chunk_size) if segment[i:i + chunk_size].strip()]

        sep = separators[sep_index]
        parts = segment.split(sep)
        if len(parts) == 1:
            return _recursive_split(segment, sep_index + 1)

        units: list[str] = []
        keep_suffix = sep in {". ", "! ", "? ", "; "}
        for idx, part in enumerate(parts):
            piece = part + (sep.rstrip() if keep_suffix and idx < len(parts) - 1 else "")
            piece = piece.strip()
            if not piece:
                continue
            if len(piece) <= chunk_size:
                units.append(piece)
            else:
                units.extend(_recursive_split(piece, sep_index + 1))

        merged: list[str] = []
        joiner = sep if not keep_suffix else " "
        current = ""
        for unit in units:
            candidate = unit if not current else f"{current}{joiner}{unit}"
            if len(candidate) <= chunk_size:
                current = candidate
            else:
                if current:
                    merged.append(current.strip())
                current = unit
        if current:
            merged.append(current.strip())
        return merged

    return _recursive_split(text, 0)


def _trim_overlap_prefix(text: str, overlap: int) -> str:
    """Take up to `overlap` trailing characters starting on a clean word boundary."""
    if overlap <= 0 or len(text) <= overlap:
        return text if overlap > 0 else ""
    tail = text[-overlap:]
    # Avoid starting overlap mid-word by advancing to the first whitespace boundary.
    match = re.search(r"\s+(\S.*)", tail, flags=re.DOTALL)
    if match:
        tail = match.group(1)
    # Strip stray leading punctuation if a sentence ended right inside the overlap window.
    tail = re.sub(r"^[\.,;:\!\?\)\]\s]+", "", tail).strip()
    return tail


def chunk_pages(
    pages: list[ParsedPage],
    *,
    document_id: str,
    source_filename: str,
    chunk_size: int,
    chunk_overlap: int,
    document_version: str,
) -> list[Chunk]:
    if chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be smaller than chunk_size")

    chunks: list[Chunk] = []
    timestamp = datetime.now(timezone.utc).isoformat()
    for page in pages:
        text = clean_text(page.text)
        if not text:
            continue
        base_pieces = _split_atomic(text, chunk_size)
        previous_piece = ""
        for piece in base_pieces:
            piece = clean_text(piece)
            if not piece:
                continue
            combined = piece
            if previous_piece and chunk_overlap > 0:
                overlap_text = _trim_overlap_prefix(previous_piece, chunk_overlap)
                if overlap_text and not piece.startswith(overlap_text):
                    candidate = clean_text(f"{overlap_text}\n{piece}")
                    if len(candidate) <= chunk_size:
                        combined = candidate
                    else:
                        # Shrink overlap gracefully so chunk_size stays bounded.
                        remaining = chunk_size - len(piece) - 1
                        if remaining > 15:
                            shorter = _trim_overlap_prefix(previous_piece, remaining)
                            if shorter and not piece.startswith(shorter):
                                combined = clean_text(f"{shorter}\n{piece}")
            chunk_index = len(chunks)
            chunk_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{document_id}:{chunk_index}:{combined}"))
            chunks.append(
                Chunk(chunk_id, document_id, source_filename, page.page_number, chunk_index, combined, timestamp, document_version)
            )
            previous_piece = piece
    return chunks
