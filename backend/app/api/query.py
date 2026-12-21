"""Query and retrieval API endpoints."""

import re

from fastapi import APIRouter, HTTPException, Request

from ..schemas.query import QueryRequest, RetrievalRequest


router = APIRouter()

_FOLLOWUP_PRONOUN_RE = re.compile(
    r"\b(it|its|this|that|they|them|their|those|these|same|above|previous|everything|earlier|summarize|simplify)\b",
    re.IGNORECASE,
)


def _build_retrieval_query(question: str, recent_messages: list[dict]) -> str:
    """Only augment retrieval query with the last user turn for clear referential follow-ups.

    Prevents topic-switch poisoning where unrelated prior chat dominates BM25/semantic search.
    """
    if not recent_messages:
        return question
    words = question.split()
    if len(words) <= 14 and _FOLLOWUP_PRONOUN_RE.search(question):
        last_user = next(
            (msg["content"] for msg in reversed(recent_messages) if msg.get("role") == "user" and msg.get("content")),
            "",
        )
        if last_user:
            return f"{last_user} {question}"
    return question


@router.post("/query/retrieve")
async def retrieve(request: Request, payload: RetrievalRequest):
    try:
        chunks, details = request.app.state.services.retrieve(payload.question, payload.mode, payload.top_k)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "question": payload.question,
        "retrieval_mode": payload.mode,
        "retrieved_chunks": chunks,
        "latency_ms": details["timings"].get("total_retrieval_ms", 0.0),
        "rerank_status": details["rerank_status"],
    }


@router.post("/query")
async def query(request: Request, payload: QueryRequest):
    conversation_context = ""
    recent: list[dict] = []
    if payload.conversation_id:
        conversation = request.app.state.persistence.get_conversation(payload.conversation_id)
        if not conversation:
            raise HTTPException(status_code=404, detail="Conversation not found")
        recent = conversation["messages"][-6:] if isinstance(conversation.get("messages"), list) else []
        if recent:
            conversation_context = "\n".join(
                f"{message['role'].capitalize()}: {message['content']}"
                for message in recent
            )

    retrieval_query = _build_retrieval_query(payload.question, recent)
    try:
        chunks, retrieval_details = request.app.state.services.retrieve(retrieval_query, payload.mode, payload.top_k)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    answer_result = request.app.state.services.answer.generate(
        payload.question,
        chunks,
        conversation_context=conversation_context,
    )
    response = {
        "answer": answer_result["answer"],
        "citations": answer_result["citations"],
        "retrieved_chunks": chunks,
        "retrieval_mode": payload.mode,
        "evidence_status": answer_result["evidence_status"],
        "confidence": "not_measured",
        "latency_ms": {
            **retrieval_details["timings"],
            **answer_result["latency_ms"],
        },
        "rerank_status": retrieval_details["rerank_status"],
        "model": request.app.state.settings.llm_model,
    }

    if payload.conversation_id:
        persistence = request.app.state.persistence
        try:
            persistence.add_message(
                payload.conversation_id,
                "user",
                payload.question,
                retrieval_mode=payload.mode,
                model=request.app.state.settings.llm_model,
            )
            persistence.add_message(
                payload.conversation_id,
                "assistant",
                response["answer"],
                citations=response["citations"],
                retrieved_chunks=chunks,
                evidence_status=response["evidence_status"],
                retrieval_mode=payload.mode,
                model=response["model"],
                latency_ms=response["latency_ms"],
            )
        except KeyError:
            raise HTTPException(status_code=404, detail="Conversation not found")
    return response
