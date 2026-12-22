"""Mathematically defined retrieval evaluation metrics."""

import math


def normalize_document_name(value: str) -> str:
    value = value.rsplit(".", 1)[0] if "." in value else value
    value = value.replace("_", " ").replace("-", " ")
    return "".join(character.lower() for character in value if character.isalnum())


def recall_at_k(relevant_ids: set[str], retrieved_ids: list[str], k: int) -> float:
    if not relevant_ids:
        return 0.0
    return len(relevant_ids.intersection(set(retrieved_ids[:k]))) / len(relevant_ids)


def reciprocal_rank(relevant_ids: set[str], retrieved_ids: list[str]) -> float:
    for rank, item_id in enumerate(retrieved_ids, start=1):
        if item_id in relevant_ids:
            return 1.0 / rank
    return 0.0


def ndcg_at_k(relevant_ids: set[str], retrieved_ids: list[str], k: int) -> float:
    """Compute binary NDCG@K in [0, 1], counting each relevant item at most once."""
    seen: set[str] = set()
    dcg = 0.0
    for rank, item_id in enumerate(retrieved_ids[:k], start=1):
        if item_id in relevant_ids and item_id not in seen:
            dcg += 1.0 / math.log2(rank + 1)
            seen.add(item_id)
    ideal_count = min(len(relevant_ids), k)
    idcg = sum(1.0 / math.log2(rank + 1) for rank in range(1, ideal_count + 1))
    return min(1.0, dcg / idcg) if idcg else 0.0


def mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def aggregate_retrieval_metrics(
    records: list[dict],
    retrieved_by_question: dict[str, list[str]],
    retrieved_documents_by_question: dict[str, list[str]] | None = None,
    top_k: int | None = None,
) -> dict:
    """Aggregate retrieval metrics strictly over answerable records with ground-truth relevance."""
    recall5, recall10, rr, ndcg5, ndcg10 = [], [], [], [], []
    recall_k_vals, ndcg_k_vals = [], []

    retrieved_documents_by_question = retrieved_documents_by_question or {}
    answerable_evaluated = 0
    for record in records:
        if record.get("answerability") == "unanswerable":
            continue
        relevant = set(record.get("relevant_chunk_ids", []))
        retrieved = retrieved_by_question.get(record["question_id"], [])
        if not relevant:
            relevant = {
                normalize_document_name(value)
                for value in record.get("relevant_document_ids", [])
            }
            # Deduplicate document names preserving first rank so NDCG stays bounded in [0, 1].
            raw_docs = [
                normalize_document_name(value)
                for value in retrieved_documents_by_question.get(record["question_id"], [])
            ]
            retrieved = list(dict.fromkeys(raw_docs))
        if not relevant:
            continue

        answerable_evaluated += 1
        recall5.append(recall_at_k(relevant, retrieved, 5))
        recall10.append(recall_at_k(relevant, retrieved, 10))
        rr.append(reciprocal_rank(relevant, retrieved))
        ndcg5.append(ndcg_at_k(relevant, retrieved, 5))
        ndcg10.append(ndcg_at_k(relevant, retrieved, 10))
        if top_k is not None:
            recall_k_vals.append(recall_at_k(relevant, retrieved, top_k))
            ndcg_k_vals.append(ndcg_at_k(relevant, retrieved, top_k))

    result = {
        "recall@5": mean(recall5),
        "recall@10": mean(recall10),
        "mrr": mean(rr),
        "ndcg@5": mean(ndcg5),
        "ndcg@10": mean(ndcg10),
        "answerable_evaluated": answerable_evaluated,
    }
    if top_k is not None:
        result[f"recall@{top_k}"] = mean(recall_k_vals)
        result[f"ndcg@{top_k}"] = mean(ndcg_k_vals)
    return result
