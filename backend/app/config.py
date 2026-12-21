"""Application configuration loader combining environment variables and YAML settings."""

from pathlib import Path
from typing import Literal

import yaml
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "configs" / "settings.yaml"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env", extra="ignore")

    app_env: str = "development"
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    log_level: str = "INFO"
    api_base_url: str = "http://127.0.0.1:8000"

    llm_provider: Literal["ollama"] = "ollama"
    ollama_base_url: str = "http://127.0.0.1:11434"
    llm_model: str = "llama3.2:3b"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"

    data_dir: Path = PROJECT_ROOT / "data"
    storage_dir: Path = PROJECT_ROOT / "storage"
    data_raw: Path = PROJECT_ROOT / "data" / "raw"
    data_processed: Path = PROJECT_ROOT / "data" / "processed"
    data_evaluation: Path = PROJECT_ROOT / "data" / "evaluation"

    chunk_size: int = Field(default=512, ge=100, le=2000)
    chunk_overlap: int = Field(default=64, ge=0, le=500)
    retrieval_mode: str = "hybrid"
    top_k: int = Field(default=5, ge=1, le=50)
    semantic_weight: float = Field(default=0.7, ge=0, le=1)
    keyword_weight: float = Field(default=0.3, ge=0, le=1)
    rrf_k: int = Field(default=60, ge=1, le=1000)
    use_reranker: bool = False
    reranker_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    reranker_top_k: int = Field(default=20, ge=1, le=100)

    ollama_timeout_seconds: float = Field(default=60, ge=5, le=300)
    generation_temperature: float = Field(default=0.0, ge=0, le=2)
    generation_max_tokens: int = Field(default=512, ge=64, le=4096)

    enable_cache: bool = False
    cache_ttl_seconds: int = Field(default=3600, ge=1)

    max_upload_mb: int = Field(default=25, ge=1, le=200)
    embedding_batch_size: int = Field(default=16, ge=1, le=128)


def load_yaml_settings(path: Path = DEFAULT_CONFIG_PATH) -> dict:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as handle:
        loaded = yaml.safe_load(handle) or {}
    return loaded if isinstance(loaded, dict) else {}


def get_settings() -> Settings:
    yaml_config = load_yaml_settings()
    app = yaml_config.get("app", {})
    paths = yaml_config.get("paths", {})
    ingestion = yaml_config.get("ingestion", {})
    retrieval = yaml_config.get("retrieval", {})
    generation = yaml_config.get("generation", {})
    embeddings = yaml_config.get("embeddings", {})
    optimization = yaml_config.get("optimization", {})

    values = {
        "app_env": app.get("env", "development"),
        "app_host": app.get("host", "127.0.0.1"),
        "app_port": app.get("port", 8000),
        "log_level": app.get("log_level", "INFO"),
        "data_raw": PROJECT_ROOT / paths.get("data_raw", "data/raw"),
        "data_processed": PROJECT_ROOT / paths.get("data_processed", "data/processed"),
        "data_evaluation": PROJECT_ROOT / paths.get("data_evaluation", "data/evaluation"),
        "storage_dir": PROJECT_ROOT / paths.get("storage", "storage"),
        "chunk_size": ingestion.get("chunk_size", 512),
        "chunk_overlap": ingestion.get("chunk_overlap", 64),
        "retrieval_mode": retrieval.get("mode", "hybrid"),
        "top_k": retrieval.get("top_k", 5),
        "use_reranker": retrieval.get("use_reranker", False),
        "rrf_k": retrieval.get("rrf_k", 60),
        "llm_provider": generation.get("provider", "ollama"),
        "ollama_base_url": generation.get("base_url", "http://127.0.0.1:11434"),
        "llm_model": generation.get("model", "llama3.2:3b"),
        "embedding_model": embeddings.get("model", "sentence-transformers/all-MiniLM-L6-v2"),
        "enable_cache": optimization.get("enable_cache", False),
        "cache_ttl_seconds": optimization.get("cache_ttl_seconds", 3600),
    }

    return Settings(**values)
