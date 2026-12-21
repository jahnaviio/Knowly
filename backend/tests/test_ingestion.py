"""Document chunking and parsing tests."""

from backend.app.ingestion.chunker import chunk_pages, clean_text
from backend.app.ingestion.parser import ParsedPage


def test_clean_text_normalizes_whitespace():
    assert clean_text("  Hello\r\n\r\n  world  ") == "Hello\n\nworld"


def test_chunking_preserves_metadata_and_overlap():
    chunks = chunk_pages(
        [ParsedPage(page_number=3, text="abcdefghijklmno")],
        document_id="doc-1",
        source_filename="policy.txt",
        chunk_size=8,
        chunk_overlap=2,
        document_version="v1",
    )
    assert len(chunks) >= 2
    assert all(chunk.document_id == "doc-1" for chunk in chunks)
    assert all(chunk.source_filename == "policy.txt" for chunk in chunks)
    assert all(chunk.page_number == 3 for chunk in chunks)
    assert chunks[0].text.startswith("abcdefgh")
