"""Mathematically defined retrieval evaluation metrics."""

import math


def recall_at_k(relevant_ids: set[str], retrieved_ids: list[str], k: int) -> float:
    if not relevant_ids:
        return 0.0
    return len(relevant_ids.intersection(set(retrieved_ids[:k]))) / len(relevant_ids)


def reciprocal_rank(relevant_ids: set[str], retrieved_ids: list[str]) -> float:
    for rank, chunk_id in enumerate(retrieved_ids, start=1):
        if chunk_id in relevant_ids:
            return 1.0 / rank
    return 0.0


def ndcg_at_k(relevant_ids: set[str], retrieved_ids: list[str], k: int) -> float:
    dcg = sum(
        (1.0 if chunk_id in relevant_ids else 0.0) / math.log2(rank + 1)
        for rank, chunk_id in enumerate(retrieved_ids[:k], start=1)
    )
    ideal_count = min(len(relevant_ids), k)
    idcg = sum(1.0 / math.log2(rank + 1) for rank in range(1, ideal_count + 1))
    return dcg / idcg if idcg else 0.0


def mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def aggregate_retrieval_metrics(
    records: list[dict],
    retrieved_by_question: dict[str, list[str]],
    retrieved_documents_by_question: dict[str, list[str]] | None = None,
) -> dict:
    recall5, recall10, rr, ndcg5, ndcg10 = [], [], [], [], []
    def normalize_document_name(value: str) -> str:
        value = value.rsplit(".", 1)[0] if "." in value else value
        value = value.replace("_", " ").replace("-", " ")
        return "".join(character.lower() for character in value if character.isalnum())

    retrieved_documents_by_question = retrieved_documents_by_question or {}
    for record in records:
        relevant = set(record.get("relevant_chunk_ids", []))
        retrieved = retrieved_by_question.get(record["question_id"], [])
        if not relevant:
            relevant = {
                normalize_document_name(value)
                for value in record.get("relevant_document_ids", [])
            }
            retrieved = [
                normalize_document_name(value)
                for value in retrieved_documents_by_question.get(record["question_id"], [])
            ]
        recall5.append(recall_at_k(relevant, retrieved, 5))
        recall10.append(recall_at_k(relevant, retrieved, 10))
        rr.append(reciprocal_rank(relevant, retrieved))
        ndcg5.append(ndcg_at_k(relevant, retrieved, 5))
        ndcg10.append(ndcg_at_k(relevant, retrieved, 10))
    return {
        "recall@5": mean(recall5),
        "recall@10": mean(recall10),
        "mrr": mean(rr),
        "ndcg@5": mean(ndcg5),
        "ndcg@10": mean(ndcg10),
    }
