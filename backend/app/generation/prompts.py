"""Prompt templates for evidence-grounded question answering."""


def build_answer_prompt(question: str, chunks: list[dict]) -> str:
    evidence_parts = []
    for index, chunk in enumerate(chunks, start=1):
        page_text = f" page {chunk['page_number']}" if chunk.get("page_number") else ""
        evidence_parts.append(
            f"[SOURCE {index}] {chunk['source_filename']}" + page_text + "\n" + chunk["text"]
        )
    evidence = "\n\n".join(evidence_parts)
    return (
        "Answer the question using only the evidence below. "
        "If the evidence is insufficient or contradictory, say so explicitly. "
        "Do not invent page numbers or sources. Cite evidence with SOURCE numbers.\n\n"
        f"QUESTION:\n{question}\n\nEVIDENCE:\n{evidence or 'No retrieved evidence.'}\n\n"
        "Return only a JSON object with keys: answer, evidence_status, cited_source_numbers. "
        "evidence_status must be one of supported, insufficient, contradictory. "
        "cited_source_numbers must be a list of integer SOURCE numbers used in the answer."
    )
