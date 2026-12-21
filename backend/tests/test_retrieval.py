"""Retrieval and fusion tests."""

from backend.app.retrieval.hybrid import HybridRetriever
from backend.app.retrieval.keyword import BM25Retriever


class FakeSemantic:
    def retrieve(self, question, top_k):
        return ([{"chunk_id": "a", "document_id": "d", "source_filename": "a.txt", "page_number": 1, "text": "alpha", "score": 0.9, "rank": 1}], 1.0)


class FakeKeyword:
    def retrieve(self, question, top_k):
        return ([{"chunk_id": "b", "document_id": "d", "source_filename": "b.txt", "page_number": None, "text": "beta", "score": 1.2, "rank": 1}], 1.0)


def test_rrf_fuses_both_rankings():
    retriever = HybridRetriever(FakeSemantic(), FakeKeyword(), rrf_k=60)
    results, timings = retriever.retrieve("question", 5)
    assert {item["chunk_id"] for item in results} == {"a", "b"}
    assert "retrieval_ms" in timings


def test_rrf_deduplicates_overlapping_chunk():
    class SameRankings:
        def retrieve(self, question, top_k):
            return ([{"chunk_id": "a", "document_id": "d", "source_filename": "a.txt", "page_number": None, "text": "alpha", "score": 0.9, "rank": 1}], 1.0)
    retriever = HybridRetriever(SameRankings(), SameRankings(), rrf_k=60)
    results, _ = retriever.retrieve("question", 5)
    assert len(results) == 1


def test_disabled_reranker_returns_original_candidates():
    from backend.app.retrieval.reranker import Reranker

    reranker = Reranker("unused-model", enabled=False)
    candidates = [{"chunk_id": "a", "text": "A", "rank": 1}]
    result, status = reranker.rerank("question", candidates)
    assert result == candidates
    assert status["rerank_status"] == "disabled"
