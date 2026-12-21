"""Pydantic schemas for document ingestion, metadata, and API responses."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class DocumentChunk(BaseModel):
    chunk_id: str
    document_id: str
    source_filename: str
    page_number: int | None = None
    chunk_index: int
    text: str
    ingestion_timestamp: datetime
    document_version: str


class DocumentRecord(BaseModel):
    document_id: str
    source_filename: str
    original_extension: str
    sha256: str
    chunk_count: int
    ingestion_status: Literal["indexed", "failed", "deleted"]
    ingestion_timestamp: datetime
    document_version: str
    error: str | None = None


class IngestionResponse(BaseModel):
    document: DocumentRecord
    chunk_count: int
    duplicate: bool = False


class IngestionSummary(BaseModel):
    successful: int
    failed: int
    chunks: int
