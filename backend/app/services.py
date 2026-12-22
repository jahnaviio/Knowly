"""Application service composition shared by FastAPI routes and benchmark runs."""

from time import perf_counter

from .config import Settings
from .generation.answer import AnswerGenerator
from .generation.llm import GeminiClient, OllamaClient
from .ingestion.indexer import DocumentIndexer
from .optimization.caching import TTLCache
from .retrieval.hybrid import HybridRetriever
from .retrieval.keyword import BM25Retriever
from .retrieval.reranker import Reranker
from .retrieval.semantic import SemanticRetriever


class AppServices:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.indexer = DocumentIndexer(settings)
        self.semantic = SemanticRetriever(self.indexer)
        self.keyword = BM25Retriever(self.indexer)
        self.hybrid = HybridRetriever(self.semantic, self.keyword, settings.rrf_k)
        self.reranker = Reranker(settings.reranker_model, settings.use_reranker)
        self.ollama = OllamaClient(settings.ollama_base_url, settings.llm_model, settings.ollama_timeout_seconds)
        self.gemini = GeminiClient(
            settings.gemini_api_key,
            settings.gemini_model,
            settings.gemini_base_url,
            settings.gemini_timeout_seconds,
        )
        self.llm = self.gemini if settings.llm_provider == "gemini" else self.ollama
        self.answer = AnswerGenerator(self.llm, settings.generation_temperature, settings.generation_max_tokens)
        self.cache = TTLCache(settings.enable_cache, settings.cache_ttl_seconds)

    def retrieve(self, question: str, mode: str, top_k: int) -> tuple[list[dict], dict]:
        start = perf_counter()
        if mode == "semantic":
            chunks, retrieval_ms = self.semantic.retrieve(question, top_k)
            timings = {"retrieval_ms": retrieval_ms, "rerank_ms": 0.0}
            rerank_status = "disabled"
        elif mode == "keyword":
            chunks, retrieval_ms = self.keyword.retrieve(question, top_k)
            timings = {"retrieval_ms": retrieval_ms, "rerank_ms": 0.0}
            rerank_status = "disabled"
        elif mode in {"hybrid", "reranked"}:
            # When reranker is disabled, retrieve top_k directly so fallback matches hybrid deterministically.
            candidate_k = self.settings.reranker_top_k if (mode == "reranked" and self.reranker.enabled) else top_k
            chunks, timings = self.hybrid.retrieve(question, candidate_k)
            rerank_status = "disabled"
            if mode == "reranked":
                chunks, rerank_info = self.reranker.rerank(question, chunks)
                chunks = chunks[:top_k]
                rerank_status = rerank_info["rerank_status"]
                timings["rerank_ms"] = rerank_info["rerank_ms"]
            else:
                timings["rerank_ms"] = 0.0
        else:
            raise ValueError(f"Unknown retrieval mode: {mode}")

        timings["total_retrieval_ms"] = (perf_counter() - start) * 1000
        for rank, chunk in enumerate(chunks, start=1):
            chunk["rank"] = rank
        return chunks, {"timings": timings, "rerank_status": rerank_status}
