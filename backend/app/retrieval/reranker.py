"""Optional cross-encoder reranking with a clear unavailable fallback."""

from time import perf_counter


class Reranker:
    def __init__(self, model_name: str, enabled: bool = False):
        self.model_name = model_name
        self.enabled = enabled
        self._model = None

    def rerank(self, question: str, candidates: list[dict]) -> tuple[list[dict], dict]:
        start = perf_counter()
        if not self.enabled:
            return candidates, {"rerank_status": "disabled", "rerank_ms": 0.0}
        if not candidates:
            return candidates, {"rerank_status": "unavailable_no_candidates", "rerank_ms": 0.0}
        try:
            if self._model is None:
                from sentence_transformers import CrossEncoder
                self._model = CrossEncoder(self.model_name, device="cpu")
            scores = self._model.predict([(question, item["text"]) for item in candidates])
            ordered = [item for _, item in sorted(zip(scores, candidates), key=lambda pair: float(pair[0]), reverse=True)]
            for rank, item in enumerate(ordered, start=1):
                item["rank"] = rank
            return ordered, {"rerank_status": "applied", "rerank_ms": (perf_counter() - start) * 1000}
        except Exception as exc:
            return candidates, {
                "rerank_status": f"unavailable: {type(exc).__name__}",
                "rerank_ms": (perf_counter() - start) * 1000,
            }

