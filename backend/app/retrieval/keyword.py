"""Keyword retrieval using BM25 ranking over persisted document chunks."""

import re
from time import perf_counter


def tokenize(text: str) -> list[str]:
    return re.findall(r"[\w]+", text.lower())


class BM25Retriever:
    def __init__(self, indexer):
        self.indexer = indexer

    def retrieve(self, question: str, top_k: int) -> tuple[list[dict], float]:
        start = perf_counter()
        chunks = self.indexer.get_all_chunks()
        if not chunks:
            return [], (perf_counter() - start) * 1000
        try:
            from rank_bm25 import BM25Okapi
        except ImportError as exc:
            raise RuntimeError("rank-bm25 is not installed") from exc
        bm25 = BM25Okapi([tokenize(chunk["text"]) for chunk in chunks])
        scores = bm25.get_scores(tokenize(question))
        order = sorted(range(len(chunks)), key=lambda index: scores[index], reverse=True)[:top_k]
        retrieved = []
        for rank, index in enumerate(order, start=1):
            chunk = chunks[index]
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
