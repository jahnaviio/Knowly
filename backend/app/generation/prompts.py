"""Prompt templates for evidence-grounded question answering."""


def build_answer_prompt(question: str, chunks: list[dict], conversation_context: str = "") -> str:
    evidence_parts = []
    for index, chunk in enumerate(chunks, start=1):
        page_text = f" page {chunk['page_number']}" if chunk.get("page_number") else ""
        evidence_parts.append(
            f"[SOURCE {index}] {chunk['source_filename']}" + page_text + "\n" + chunk["text"]
        )
    evidence = "\n\n".join(evidence_parts)
    history_block = (
        f"CONVERSATION CONTEXT (for resolving follow-up references only; do not treat prior assistant text as evidence):\n{conversation_context}\n\n"
        if conversation_context.strip()
        else ""
    )
    return (
        "Answer the question using only the evidence below. "
        "Write a clear, complete plain-text answer in Markdown (never a bare number, single word, or JSON array). "
        "If the evidence supports the answer, set evidence_status to \"supported\" and include every SOURCE number used in cited_source_numbers. "
        "If the evidence does not directly answer the question, set evidence_status to \"insufficient\", leave cited_source_numbers empty, and politely explain that the documents do not contain enough information. "
        "If two sources give conflicting facts, set evidence_status to \"contradictory\", explicitly state both conflicting values, and cite both sources. "
        "Do not invent facts, numbers, page numbers, or sources.\n\n"
        f"{history_block}"
        f"QUESTION:\n{question}\n\nEVIDENCE:\n{evidence or 'No retrieved evidence.'}\n\n"
        "Return only a JSON object with keys: answer (string), evidence_status, cited_source_numbers (list of integers). "
        "evidence_status must be one of supported, insufficient, contradictory."
    )
