"""System health, status, configuration, LLM provider probe, and resource reporting routes."""

import httpx
from fastapi import APIRouter, Request

router = APIRouter()


def _probe_llm_health(settings) -> dict:
    """Inspect active LLM provider health without ever exposing API keys or secrets."""
    if settings.llm_provider == "gemini":
        configured = bool((settings.gemini_api_key or "").strip())
        return {
            "provider": "gemini",
            "configured": configured,
            "reachable": configured,
            "model": settings.gemini_model,
            "model_available": configured,
            "installed_models": [settings.gemini_model] if configured else [],
        }

    base_url = settings.ollama_base_url.rstrip("/")
    try:
        response = httpx.get(f"{base_url}/api/tags", timeout=2.5)
        response.raise_for_status()
        data = response.json()
        models = [item.get("name", "") for item in data.get("models", []) if isinstance(item, dict)]
        target = settings.llm_model
        model_available = any(name == target or name.startswith(f"{target}:") for name in models)
        return {
            "provider": "ollama",
            "configured": True,
            "reachable": True,
            "model": target,
            "model_available": model_available,
            "installed_models": models,
        }
    except Exception:
        return {
            "provider": "ollama",
            "configured": True,
            "reachable": False,
            "model": settings.llm_model,
            "model_available": False,
            "installed_models": [],
        }


@router.get("/health")
async def health():
    return {"status": "ok", "service": "knowly", "llm_required_for_answer_generation": True}


@router.get("/llm/health")
async def llm_health(request: Request):
    return _probe_llm_health(request.app.state.settings)


@router.get("/ollama/health")
async def ollama_health(request: Request):
    # Backward-compatible endpoint reflecting the active LLM provider safely.
    return _probe_llm_health(request.app.state.settings)


@router.get("/system/status")
async def system_status(request: Request):
    settings = request.app.state.settings
    indexer = request.app.state.services.indexer
    try:
        import psutil
        memory = psutil.virtual_memory()
        cpu_percent = psutil.cpu_percent(interval=None)
        memory_status = {"used_gb": round(memory.used / (1024 ** 3), 2), "available_gb": round(memory.available / (1024 ** 3), 2)}
    except ImportError:
        memory_status = {"used_gb": None, "available_gb": None}
        cpu_percent = None
    return {
        "status": "ok",
        "indexed_documents": sum(1 for item in indexer.list_documents() if item.get("ingestion_status") == "indexed"),
        "total_chunks": len(indexer.get_all_chunks()),
        "embedding_provider": settings.embedding_provider,
        "embedding_model": settings.active_embedding_model,
        "llm_provider": settings.llm_provider,
        "llm_model": settings.active_llm_model,
        "retrieval_mode": settings.retrieval_mode,
        "reranker_enabled": settings.use_reranker,
        "memory": memory_status,
        "cpu_percent": cpu_percent,
    }


@router.get("/config")
async def get_config(request: Request):
    settings = request.app.state.settings
    return {
        "host": settings.app_host,
        "retrieval_mode": settings.retrieval_mode,
        "top_k": settings.top_k,
        "chunk_size": settings.chunk_size,
        "chunk_overlap": settings.chunk_overlap,
        "rrf_k": settings.rrf_k,
        "reranker_enabled": settings.use_reranker,
        "reranker_model": settings.reranker_model,
        "embedding_provider": settings.embedding_provider,
        "embedding_model": settings.active_embedding_model,
        "llm_provider": settings.llm_provider,
        "llm_model": settings.active_llm_model,
        "cache_enabled": settings.enable_cache,
    }
