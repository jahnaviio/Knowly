"""Query and retrieval API endpoints."""

import re

from fastapi import APIRouter, HTTPException, Request

from ..schemas.query import QueryRequest, RetrievalRequest


router = APIRouter()

_FOLLOWUP_PRONOUN_RE = re.compile(
    r"\b(it|its|this|that|they|them|their|those|these|same|above|previous|everything|earlier|summarize|simplify)\b",
    re.IGNORECASE,
)
_CLAUSE_SPLIT_RE = re.compile(r"(?:\?\s+|,\s+(?:and|also|plus)\s+|\s*;\s*)", re.IGNORECASE)
_HOW_MANY_PAIR_RE = re.compile(
    r"^(how many|what are the)\s+([a-z0-9\- ]{2,25}?)\s+and\s+([a-z0-9\- ]{2,25}?)\s+((?:are|is|do|can)\b.+)$",
    re.IGNORECASE,
)


def _is_referential_followup(question: str, recent_messages: list[dict]) -> bool:
    if not recent_messages:
        return False
    return len(question.split()) <= 14 and bool(_FOLLOWUP_PRONOUN_RE.search(question))


def _build_retrieval_query(question: str, recent_messages: list[dict]) -> str:
    """Only augment retrieval query with the last user turn for clear referential follow-ups.

    Prevents topic-switch poisoning where unrelated prior chat dominates BM25/semantic search.
    """
    if _is_referential_followup(question, recent_messages):
        last_user = next(
            (msg["content"] for msg in reversed(recent_messages) if msg.get("role") == "user" and msg.get("content")),
            "",
        )
        if last_user:
            return f"{last_user} {question}"
    return question


def split_multipart_question(question: str, max_parts: int = 4) -> list[str]:
    """Decompose obvious multi-part questions into focused sub-queries without LLM calls."""
    cleaned = question.strip()
    if not cleaned:
        return []
    raw_clauses = [part.strip().rstrip("?.") for part in _CLAUSE_SPLIT_RE.split(cleaned) if part.strip().rstrip("?.")]
    expanded: list[str] = []
    for clause in raw_clauses:
        match = _HOW_MANY_PAIR_RE.match(clause)
        if match:
            lead, part_a, part_b, tail = match.groups()
            expanded.append(f"{lead} {part_a.strip()} {tail.strip()}?")
            expanded.append(f"{lead} {part_b.strip()} {tail.strip()}?")
        elif len(clause.split()) >= 3:
            expanded.append(f"{clause}?")
    if len(expanded) <= 1:
        return [cleaned]
    return expanded[:max_parts]


def _retrieve_with_multipart(services, question: str, mode: str, top_k: int) -> tuple[list[dict], dict]:
    """Retrieve using balanced round-robin coverage across sub-queries for multipart questions."""
    subqueries = split_multipart_question(question)
    if len(subqueries) <= 1:
        return services.retrieve(question, mode, top_k)

    per_sub_results: list[list[dict]] = []
    total_retrieval_ms = 0.0
    rerank_status = "disabled"
    for sub in subqueries:
        chunks, details = services.retrieve(sub, mode, max(top_k, 3))
        per_sub_results.append(chunks)
        total_retrieval_ms += details["timings"].get("total_retrieval_ms", 0.0)
        rerank_status = details["rerank_status"]

    # Round-robin pick the top unique hit from each sub-query first, then fill to top_k.
    selected: list[dict] = []
    seen_ids: set[str] = set()
    max_depth = max((len(items) for items in per_sub_results), default=0)
    for depth in range(max_depth):
        for items in per_sub_results:
            if depth >= len(items):
                continue
            chunk = items[depth]
            if chunk["chunk_id"] in seen_ids:
                continue
            selected.append(dict(chunk))
            seen_ids.add(chunk["chunk_id"])
            if len(selected) >= top_k:
                break
        if len(selected) >= top_k:
            break

    for rank, chunk in enumerate(selected, start=1):
        chunk["rank"] = rank
    return selected, {
        "timings": {"retrieval_ms": total_retrieval_ms, "rerank_ms": 0.0, "total_retrieval_ms": total_retrieval_ms},
        "rerank_status": rerank_status,
        "subqueries": subqueries,
    }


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
        # Only pass conversation history to generation when the current message is a follow-up.
        # Prevents unrelated prior topics (e.g. leave policy) from confusing a standalone topic switch (e.g. password policy).
        if recent and _is_referential_followup(payload.question, recent):
            conversation_context = "\n".join(
                f"{message['role'].capitalize()}: {message['content']}"
                for message in recent
            )

    retrieval_query = _build_retrieval_query(payload.question, recent)
    try:
        chunks, retrieval_details = _retrieve_with_multipart(
            request.app.state.services,
            retrieval_query,
            payload.mode,
            payload.top_k,
        )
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
        "contradiction": answer_result.get("contradiction"),
        "latency_ms": {
            **retrieval_details["timings"],
            **answer_result["latency_ms"],
        },
        "rerank_status": retrieval_details["rerank_status"],
        "model": request.app.state.settings.active_llm_model,
    }

    if payload.conversation_id:
        persistence = request.app.state.persistence
        try:
            persistence.add_message(
                payload.conversation_id,
                "user",
                payload.question,
                retrieval_mode=payload.mode,
                model=request.app.state.settings.active_llm_model,
            )
            persistence.add_message(
                payload.conversation_id,
                "assistant",
                response["answer"],
                citations=response["citations"],
                retrieved_chunks=chunks,
                contradiction=response["contradiction"],
                evidence_status=response["evidence_status"],
                retrieval_mode=payload.mode,
                model=response["model"],
                latency_ms=response["latency_ms"],
            )
        except KeyError:
            raise HTTPException(status_code=404, detail="Conversation not found")
    return response
