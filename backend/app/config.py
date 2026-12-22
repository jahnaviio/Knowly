"""Application configuration loader combining environment variables and YAML settings."""

import os
from pathlib import Path
from typing import Literal

import yaml
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "configs" / "settings.yaml"
DEFAULT_CORS_ORIGINS = (
    "http://127.0.0.1:5173,"
    "http://localhost:5173,"
    "http://127.0.0.1:8501,"
    "http://localhost:8501"
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env", extra="ignore")

    app_env: str = "development"
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    log_level: str = "INFO"
    api_base_url: str = "http://127.0.0.1:8000"
    cors_origins: str = DEFAULT_CORS_ORIGINS

    llm_provider: Literal["ollama", "gemini"] = "ollama"
    ollama_base_url: str = "http://127.0.0.1:11434"
    llm_model: str = "llama3.2:3b"

    # Gemini API settings (optional; read strictly from env vars, never logged or committed).
    gemini_api_key: str | None = Field(default=None, repr=False)
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta"
    gemini_timeout_seconds: float = Field(default=60, ge=5, le=300)

    # Embedding provider: keep "local" as default so existing behavior is unchanged.
    embedding_provider: Literal["local", "gemini"] = "local"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    gemini_embedding_model: str = "gemini-embedding-001"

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

    @property
    def active_llm_model(self) -> str:
        """Return the active generation model name for the selected provider."""
        return self.gemini_model if self.llm_provider == "gemini" else self.llm_model

    @property
    def active_embedding_model(self) -> str:
        """Return the active embedding model name for the selected provider."""
        return self.gemini_embedding_model if self.embedding_provider == "gemini" else self.embedding_model

    @property
    def cors_origin_list(self) -> list[str]:
        """Return explicit allowed CORS origins (never wildcard '*')."""
        origins: list[str] = []
        for raw in self.cors_origins.split(","):
            origin = raw.strip().rstrip("/")
            if not origin or origin == "*":
                continue
            if origin not in origins:
                origins.append(origin)
        return origins


def load_yaml_settings(path: Path = DEFAULT_CONFIG_PATH) -> dict:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as handle:
        loaded = yaml.safe_load(handle) or {}
    return loaded if isinstance(loaded, dict) else {}


def _resolve_path(value: str | Path) -> Path:
    path = Path(value)
    return path if path.is_absolute() else PROJECT_ROOT / path


def get_settings() -> Settings:
    """Load YAML defaults while letting environment variables take precedence."""
    yaml_config = load_yaml_settings()
    app = yaml_config.get("app", {})
    paths = yaml_config.get("paths", {})
    ingestion = yaml_config.get("ingestion", {})
    retrieval = yaml_config.get("retrieval", {})
    generation = yaml_config.get("generation", {})
    embeddings = yaml_config.get("embeddings", {})
    optimization = yaml_config.get("optimization", {})

    yaml_defaults: dict[str, tuple[str, object]] = {
        "app_env": ("APP_ENV", app.get("env", "development")),
        "app_host": ("APP_HOST", app.get("host", "127.0.0.1")),
        "app_port": ("APP_PORT", app.get("port", 8000)),
        "log_level": ("LOG_LEVEL", app.get("log_level", "INFO")),
        "storage_dir": ("STORAGE_DIR", _resolve_path(paths.get("storage", "storage"))),
        "chunk_size": ("CHUNK_SIZE", ingestion.get("chunk_size", 512)),
        "chunk_overlap": ("CHUNK_OVERLAP", ingestion.get("chunk_overlap", 64)),
        "retrieval_mode": ("RETRIEVAL_MODE", retrieval.get("mode", "hybrid")),
        "top_k": ("TOP_K", retrieval.get("top_k", 5)),
        "use_reranker": ("USE_RERANKER", retrieval.get("use_reranker", False)),
        "rrf_k": ("RRF_K", retrieval.get("rrf_k", 60)),
        "llm_provider": ("LLM_PROVIDER", generation.get("provider", "ollama")),
        "ollama_base_url": ("OLLAMA_BASE_URL", generation.get("base_url", "http://127.0.0.1:11434")),
        "llm_model": ("LLM_MODEL", generation.get("model", "llama3.2:3b")),
        "embedding_model": ("EMBEDDING_MODEL", embeddings.get("model", "sentence-transformers/all-MiniLM-L6-v2")),
        "enable_cache": ("ENABLE_CACHE", optimization.get("enable_cache", False)),
        "cache_ttl_seconds": ("CACHE_TTL_SECONDS", optimization.get("cache_ttl_seconds", 3600)),
    }

    overrides: dict[str, object] = {}
    for field_name, (env_key, default_value) in yaml_defaults.items():
        if env_key not in os.environ:
            overrides[field_name] = default_value

    env_data_dir = os.environ.get("DATA_DIR")
    if env_data_dir:
        base_data = _resolve_path(env_data_dir)
        if "DATA_RAW" not in os.environ:
            overrides["data_raw"] = base_data / "raw"
        if "DATA_PROCESSED" not in os.environ:
            overrides["data_processed"] = base_data / "processed"
        if "DATA_EVALUATION" not in os.environ:
            overrides["data_evaluation"] = base_data / "evaluation"
    else:
        if "DATA_RAW" not in os.environ:
            overrides["data_raw"] = _resolve_path(paths.get("data_raw", "data/raw"))
        if "DATA_PROCESSED" not in os.environ:
            overrides["data_processed"] = _resolve_path(paths.get("data_processed", "data/processed"))
        if "DATA_EVALUATION" not in os.environ:
            overrides["data_evaluation"] = _resolve_path(paths.get("data_evaluation", "data/evaluation"))

    return Settings(**overrides)
