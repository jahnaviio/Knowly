"""Semantic retrieval using persistent ChromaDB and local Sentence Transformers."""

from time import perf_counter


def distance_to_similarity(distance: float, space: str) -> float:
    """Convert ChromaDB distance to normalized cosine-like similarity in [0, 1].

    Because indexer.py embeds with normalize_embeddings=True:
    - cosine space: distance = 1 - cos  ->  cos = 1 - distance
    - l2 space (Chroma default): squared L2 = 2 - 2*cos  ->  cos = 1 - distance / 2
    - ip space: distance = 1 - dot  ->  cos = 1 - distance
    """
    value = float(distance)
    if space == "l2":
        similarity = 1.0 - (value / 2.0)
    else:
        similarity = 1.0 - value
    return max(0.0, min(1.0, similarity))


class SemanticRetriever:
    def __init__(self, indexer):
        self.indexer = indexer

    def retrieve(self, question: str, top_k: int) -> tuple[list[dict], float]:
        start = perf_counter()
        chunks = self.indexer.get_all_chunks()
        if not chunks or self.indexer.collection is None:
            return [], (perf_counter() - start) * 1000
        query_embedding = self.indexer.embed_texts([question])[0]
        metadata_cfg = self.indexer.collection.metadata or {}
        space = str(metadata_cfg.get("hnsw:space", "l2")).lower()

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
                "score": distance_to_similarity(distance, space),
                "rank": rank,
            })
        return retrieved, (perf_counter() - start) * 1000
