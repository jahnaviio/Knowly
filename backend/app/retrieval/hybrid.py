"""Hybrid retrieval using Reciprocal Rank Fusion of semantic and BM25 rankings."""

from time import perf_counter


class HybridRetriever:
    def __init__(self, semantic_retriever, keyword_retriever, rrf_k: int = 60):
        self.semantic = semantic_retriever
        self.keyword = keyword_retriever
        self.rrf_k = rrf_k

    def retrieve(self, question: str, top_k: int) -> tuple[list[dict], dict[str, float]]:
        start = perf_counter()
        # Use a deeper internal candidate pool before RRF fusion while still returning only top_k.
        candidate_limit = max(top_k * 4, 20)
        semantic_results, semantic_ms = self.semantic.retrieve(question, candidate_limit)
        keyword_results, keyword_ms = self.keyword.retrieve(question, candidate_limit)

        fused: dict[str, dict] = {}
        for rank, item in enumerate(semantic_results, start=1):
            entry = fused.setdefault(item["chunk_id"], dict(item))
            entry["rrf_score"] = entry.get("rrf_score", 0.0) + 1.0 / (self.rrf_k + rank)
        for rank, item in enumerate(keyword_results, start=1):
            entry = fused.setdefault(item["chunk_id"], dict(item))
            entry["rrf_score"] = entry.get("rrf_score", 0.0) + 1.0 / (self.rrf_k + rank)

        ordered = sorted(fused.values(), key=lambda item: item.get("rrf_score", 0.0), reverse=True)[:top_k]
        retrieved = []
        for rank, item in enumerate(ordered, start=1):
            item["score"] = float(item.pop("rrf_score", 0.0))
            item["rank"] = rank
            retrieved.append(item)
        timings = {
            "retrieval_ms": (perf_counter() - start) * 1000,
            "semantic_ms": semantic_ms,
            "keyword_ms": keyword_ms,
        }
        return retrieved, timings
