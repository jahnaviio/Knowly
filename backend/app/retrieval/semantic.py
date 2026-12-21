"""Semantic retrieval using persistent ChromaDB and local Sentence Transformers."""

from time import perf_counter


class SemanticRetriever:
    def __init__(self, indexer):
        self.indexer = indexer

    def retrieve(self, question: str, top_k: int) -> tuple[list[dict], float]:
        start = perf_counter()
        chunks = self.indexer.get_all_chunks()
        if not chunks:
            return [], (perf_counter() - start) * 1000
        query_embedding = self.indexer.embed_texts([question])[0]
        result = self.indexer.collection.query(
            query_embeddings=[query_embedding],
            n_results=min(top_k, len(chunks)),
            include=["documents", "metadatas", "distances"],
        )
        ids = result.get("ids", [[]])[0]
        documents = result.get("documents", [[]])[0]
        metadatas = result.get("metadatas", [[]])[0]
        distances = result.get("distances", [[]])[0]
        retrieved = []
        for rank, (chunk_id, text, metadata, distance) in enumerate(zip(ids, documents, metadatas, distances), start=1):
            page = metadata.get("page_number")
            retrieved.append({
                "chunk_id": chunk_id,
                "document_id": metadata.get("document_id", ""),
                "source_filename": metadata.get("source_filename", ""),
                "page_number": None if page in (None, -1) else int(page),
                "text": text,
                "score": max(0.0, 1.0 - float(distance)),
                "rank": rank,
            })
        return retrieved, (perf_counter() - start) * 1000
