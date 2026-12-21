"""Query and retrieval API endpoints."""

from fastapi import APIRouter, HTTPException, Request

from ..schemas.query import QueryRequest, RetrievalRequest


router = APIRouter()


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
    effective_question = payload.question
    if payload.conversation_id:
        conversation = request.app.state.persistence.get_conversation(payload.conversation_id)
        if not conversation:
            raise HTTPException(status_code=404, detail="Conversation not found")
        recent = conversation["messages"][-6:] if isinstance(conversation.get("messages"), list) else []
        if recent:
            context = "\n".join(
                f"{message['role'].capitalize()}: {message['content']}"
                for message in recent
            )
            effective_question = (
                "Use the recent conversation to understand the current question.\n"
                f"{context}\n"
                f"Current question: {payload.question}"
            )

    try:
        chunks, retrieval_details = request.app.state.services.retrieve(effective_question, payload.mode, payload.top_k)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    answer_result = request.app.state.services.answer.generate(effective_question, chunks)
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
                evidence_status=response["evidence_status"],
                retrieval_mode=payload.mode,
                model=response["model"],
                latency_ms=response["latency_ms"],
            )
        except KeyError:
            raise HTTPException(status_code=404, detail="Conversation not found")
    return response

