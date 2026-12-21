"""Clearly documented approximate answer metrics; human review remains ground truth."""

import re


def token_overlap(reference: str, answer: str) -> float:
    def tokens(text: str) -> set[str]:
        return set(re.findall(r"[\w]+", text.lower()))
    reference_tokens = tokens(reference)
    answer_tokens = tokens(answer)
    if not reference_tokens:
        return 0.0
    return len(reference_tokens.intersection(answer_tokens)) / len(reference_tokens)


def evaluate_answer(record: dict, answer: str, citations: list[dict], evidence_status: str) -> dict:
    reference = record["reference_answer"]
    relevance = token_overlap(reference, answer)
    citation_correct = bool(citations) if record["answerability"] == "answerable" else not citations

    if record["answerability"] == "unanswerable":
        unanswerable_success = evidence_status == "insufficient"
        faithfulness = 1.0 if unanswerable_success else 0.0
    else:
        unanswerable_success = evidence_status != "insufficient"
        faithfulness = 1.0 if evidence_status == "supported" and citations else 0.0

    return {
        "reference_overlap_relevance": relevance,
        "correctness_approximation": relevance,
        "faithfulness_proxy": faithfulness,
        "citation_correct": citation_correct,
        "unanswerable_behavior_correct": unanswerable_success,
    }
