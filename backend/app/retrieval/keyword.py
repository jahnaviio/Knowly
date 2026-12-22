"""Keyword retrieval using cached BM25 ranking over persisted document chunks."""

import re
from time import perf_counter


def tokenize(text: str) -> list[str]:
    lowered = text.lower()
    tokens = re.findall(r"[\w]+", lowered)
    # Also retain hyphenated identifiers like POL-FIN-006 or E-503 as single tokens.
    codes = [match for match in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)+", lowered)]
    return tokens + codes


class BM25Retriever:
    def __init__(self, indexer):
        self.indexer = indexer
        self._cached_signature: tuple[str, ...] | None = None
        self._cached_chunks: list[dict] = []
        self._cached_bm25 = None

    def _get_index(self, chunks: list[dict]):
        from rank_bm25 import BM25Okapi

        signature = tuple(chunk["chunk_id"] for chunk in chunks)
        if self._cached_bm25 is None or self._cached_signature != signature:
            self._cached_bm25 = BM25Okapi([tokenize(chunk["text"]) for chunk in chunks])
            self._cached_signature = signature
            self._cached_chunks = chunks
        return self._cached_bm25, self._cached_chunks

    def retrieve(self, question: str, top_k: int) -> tuple[list[dict], float]:
        start = perf_counter()
        chunks = self.indexer.get_all_chunks()
        if not chunks:
            return [], (perf_counter() - start) * 1000
        try:
            bm25, indexed_chunks = self._get_index(chunks)
        except ImportError as exc:
            raise RuntimeError("rank-bm25 is not installed") from exc

        query_tokens = tokenize(question)
        if not query_tokens:
            return [], (perf_counter() - start) * 1000

        scores = bm25.get_scores(query_tokens)
        positive_indices = [index for index, score in enumerate(scores) if score > 0]
        if not positive_indices:
            return [], (perf_counter() - start) * 1000

        order = sorted(positive_indices, key=lambda index: scores[index], reverse=True)[:top_k]
        retrieved = []
        for rank, index in enumerate(order, start=1):
            chunk = indexed_chunks[index]
            page = chunk.get("page_number")
            retrieved.append({
                "chunk_id": chunk["chunk_id"],
                "document_id": chunk["document_id"],
                "source_filename": chunk["source_filename"],
                "page_number": None if page in (None, -1) else int(page),
                "text": chunk["text"],
                "score": float(scores[index]),
                "rank": rank,
            })
        return retrieved, (perf_counter() - start) * 1000
