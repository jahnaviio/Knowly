"""Pydantic schemas for evaluation runs, items, and aggregate metrics."""

from typing import Any, Literal

from pydantic import BaseModel, Field


class EvaluationRecord(BaseModel):
    question_id: str
    question: str
    reference_answer: str
    relevant_document_ids: list[str]
    relevant_chunk_ids: list[str]
    question_category: str
    answerability: Literal["answerable", "unanswerable"]


class EvaluationRequest(BaseModel):
    dataset_path: str | None = None
    retrieval_mode: Literal["semantic", "keyword", "hybrid", "reranked"] = "hybrid"
    top_k: int = Field(default=5, ge=1, le=50)


class EvaluationRunSummary(BaseModel):
    run_id: str
    date: str
    status: str
    dataset_version: str
    retrieval_strategy: str
    metrics: dict[str, Any]

