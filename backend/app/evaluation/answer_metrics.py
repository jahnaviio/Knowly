"""Clearly documented approximate answer metrics; human review remains ground truth."""

import re

from .retrieval_metrics import normalize_document_name

_NEGATION_RE = re.compile(r"\b(not|no|never|cannot|can't|won't|don't|doesn't|isn't|aren't|prohibited|excluded|unavailable)\b", re.IGNORECASE)
_NUMBER_RE = re.compile(r"\b\d+(?:\.\d+)?\b")


def token_overlap(reference: str, answer: str) -> float:
    def tokens(text: str) -> set[str]:
        return set(re.findall(r"[\w]+", text.lower()))

    reference_tokens = tokens(reference)
    answer_tokens = tokens(answer)
    if not reference_tokens:
        return 0.0
    return len(reference_tokens.intersection(answer_tokens)) / len(reference_tokens)


def check_numeric_consistency(reference: str, answer: str) -> bool:
    ref_nums = set(_NUMBER_RE.findall(reference))
    if not ref_nums:
        return True
    ans_nums = set(_NUMBER_RE.findall(answer))
    return ref_nums.issubset(ans_nums)


def check_negation_consistency(reference: str, answer: str) -> bool:
    ref_neg = bool(_NEGATION_RE.search(reference))
    ans_neg = bool(_NEGATION_RE.search(answer))
    return ref_neg == ans_neg


def _citations_match_ground_truth(record: dict, citations: list[dict]) -> bool:
    if record.get("answerability") == "unanswerable":
        return not citations
    if not citations:
        return False

    relevant_chunks = set(record.get("relevant_chunk_ids", []))
    if relevant_chunks:
        cited_chunks = {str(c.get("chunk_id", "")) for c in citations}
        return bool(relevant_chunks.intersection(cited_chunks))

    relevant_docs = {normalize_document_name(v) for v in record.get("relevant_document_ids", []) if v}
    if relevant_docs:
        cited_docs = {normalize_document_name(str(c.get("source_filename", ""))) for c in citations}
        return bool(relevant_docs.intersection(cited_docs))

    # No ground-truth IDs supplied; fall back to verifying at least one citation exists.
    return True


def evaluate_answer(record: dict, answer: str, citations: list[dict], evidence_status: str) -> dict:
    reference = record["reference_answer"]
    overlap = token_overlap(reference, answer)
    citation_correct = _citations_match_ground_truth(record, citations)

    numeric_match = True
    negation_consistent = True
    if record["answerability"] == "unanswerable":
        unanswerable_success = evidence_status == "insufficient"
        faithfulness = 1.0 if unanswerable_success else 0.0
    else:
        unanswerable_success = evidence_status != "insufficient"
        numeric_match = check_numeric_consistency(reference, answer)
        negation_consistent = check_negation_consistency(reference, answer)
        if evidence_status == "contradictory":
            # Reward flagging conflict when multiple citations are provided instead of forcing 0.0.
            faithfulness = 1.0 if len(citations) >= 2 else 0.5
        else:
            faithfulness = 1.0 if (evidence_status == "supported" and citation_correct) else 0.0

    # Penalize obvious lexical false-positives when negation or numbers contradict the reference.
    adjusted_overlap = overlap
    if record["answerability"] == "answerable" and (not numeric_match or not negation_consistent):
        adjusted_overlap = round(overlap * 0.5, 4)

    return {
        "reference_overlap_relevance": overlap,
        "correctness_approximation": adjusted_overlap,
        "numeric_match": numeric_match,
        "negation_consistent": negation_consistent,
        "faithfulness_proxy": faithfulness,
        "citation_correct": citation_correct,
        "unanswerable_behavior_correct": unanswerable_success,
    }
