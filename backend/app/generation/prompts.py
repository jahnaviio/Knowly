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
        f"CONVERSATION CONTEXT (for resolving follow-up references only; verify every fact against EVIDENCE):\n{conversation_context}\n\n"
        if conversation_context.strip()
        else ""
    )
    return (
        "Answer the QUESTION using ONLY the EVIDENCE below.\n"
        "Rules:\n"
        "1. Write 1 to 4 clear, complete plain-text sentences (never a bare number, single word, or JSON array). Cover every part of multi-part questions.\n"
        "2. Preserve exact negations, limits, and conditions ('cannot', 'must not', 'unless', 'only if', 'without approval'). Never turn a restriction into permission.\n"
        "3. If EVIDENCE answers the question, set evidence_status to \"supported\" and list every SOURCE number used in cited_source_numbers.\n"
        "4. If EVIDENCE does NOT contain the answer, set evidence_status to \"insufficient\", set cited_source_numbers to [], and state clearly that the uploaded documents do not contain enough information.\n"
        "5. If two sources give CONFLICTING facts (for example, different numbers), set evidence_status to \"contradictory\", explicitly state BOTH conflicting values and their sources side by side (do not pick only one), and cite BOTH SOURCE numbers.\n"
        "6. Never invent facts, numbers, page numbers, or sources.\n\n"
        f"{history_block}"
        f"QUESTION:\n{question}\n\nEVIDENCE:\n{evidence or 'No retrieved evidence.'}\n\n"
        'Return only valid JSON: {"answer": "<complete plain-text answer>", "evidence_status": "supported|insufficient|contradictory", "cited_source_numbers": [1]}'
    )
