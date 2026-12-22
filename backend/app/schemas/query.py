"""Pydantic schemas for query requests, retrieved chunks, and answer responses."""

from typing import Literal

from pydantic import BaseModel, Field


class RetrievalRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    mode: Literal["semantic", "keyword", "hybrid", "reranked"] = "hybrid"
    top_k: int = Field(default=5, ge=1, le=50)


class RetrievedChunk(BaseModel):
    chunk_id: str
    document_id: str
    source_filename: str
    page_number: int | None = None
    text: str
    score: float
    rank: int


class RetrievalResponse(BaseModel):
    question: str
    retrieval_mode: str
    retrieved_chunks: list[RetrievedChunk]
    latency_ms: float


class QueryRequest(RetrievalRequest):
    include_evidence: bool = True
    conversation_id: str | None = None


class Citation(BaseModel):
    source_filename: str
    page_number: int | None = None
    chunk_id: str


class ContradictionStatement(BaseModel):
    source_filename: str
    page_number: int | None = None
    section: str | None = None
    chunk_id: str
    excerpt: str


class ContradictionDetails(BaseModel):
    detected: bool = True
    summary: str
    statements: list[ContradictionStatement]


class QueryResponse(BaseModel):
    answer: str
    citations: list[Citation]
    retrieved_chunks: list[RetrievedChunk]
    retrieval_mode: str
    evidence_status: Literal["supported", "insufficient", "contradictory", "error"]
    confidence: Literal["measured", "not_measured"] = "not_measured"
    contradiction: ContradictionDetails | None = None
    latency_ms: dict[str, float]
    model: str
