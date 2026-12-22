"""Persistent document registry and vector index management."""

from __future__ import annotations

import hashlib
import json
import re
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

from ..config import Settings
from .chunker import Chunk, chunk_pages
from .parser import parse_document


ALLOWED_EXTENSIONS = {".pdf", ".txt", ".docx"}
_INVALID_WIN_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def sanitize_filename(filename: str) -> str:
    """Extract a safe basename for display and prevent path traversal."""
    normalized = (filename or "").replace("\\", "/")
    if ".." in normalized.split("/"):
        raise ValueError("Invalid filename: path traversal is not allowed.")
    basename = Path(normalized).name.strip()
    basename = _INVALID_WIN_CHARS.sub("_", basename)
    if not basename or basename in {".", ".."}:
        raise ValueError("Invalid filename.")
    return basename


def resolve_safe_raw_path(data_raw: Path, stored_name: str) -> Path:
    """Resolve a filename strictly inside data_raw or raise ValueError."""
    raw_root = data_raw.resolve()
    candidate = (raw_root / stored_name).resolve()
    if raw_root not in candidate.parents:
        raise ValueError("Access outside data/raw is forbidden.")
    return candidate


def _gemini_slug(model_name: str) -> str:
    raw = model_name.removeprefix("models/").strip().lower()
    slug = re.sub(r"[^a-z0-9]+", "_", raw).strip("_") or "default"
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:8]
    max_slug_len = 63 - len("knowly_chunks_gemini_") - len(digest) - 1
    return f"{slug[:max_slug_len].rstrip('_')}_{digest}"


def get_collection_name(settings: Settings) -> str:
    """Keep legacy 'knowly_chunks' for local embeddings; isolate Gemini collections by model."""
    if settings.embedding_provider == "gemini":
        return f"knowly_chunks_gemini_{_gemini_slug(settings.gemini_embedding_model)}"
    return "knowly_chunks"


def get_registry_filename(settings: Settings) -> str:
    """Keep legacy 'documents.json' for local embeddings; isolate Gemini document metadata."""
    if settings.embedding_provider == "gemini":
        return f"documents_gemini_{_gemini_slug(settings.gemini_embedding_model)}.json"
    return "documents.json"


def get_processed_filename(settings: Settings) -> str:
    """Keep legacy 'chunks.json' for local embeddings; isolate Gemini processed chunk snapshots."""
    if settings.embedding_provider == "gemini":
        return f"chunks_gemini_{_gemini_slug(settings.gemini_embedding_model)}.json"
    return "chunks.json"


class DocumentIndexer:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.settings.storage_dir.mkdir(parents=True, exist_ok=True)
        self.settings.data_raw.mkdir(parents=True, exist_ok=True)
        self.settings.data_processed.mkdir(parents=True, exist_ok=True)

        self.collection_name = get_collection_name(settings)
        self.registry_path = self.settings.storage_dir / get_registry_filename(settings)
        self.processed_path = self.settings.data_processed / get_processed_filename(settings)
        self.registry: dict[str, dict] = self._load_registry()
        try:
            import chromadb
            self.chroma = chromadb.PersistentClient(path=str(self.settings.storage_dir / "chroma"))
            existing = {col.name for col in self.chroma.list_collections()}
            if self.collection_name in existing:
                # Preserve existing collections untouched (e.g. legacy L2 space handled in SemanticRetriever).
                self.collection = self.chroma.get_collection(self.collection_name)
            else:
                self.collection = self.chroma.create_collection(
                    name=self.collection_name,
                    metadata={"hnsw:space": "cosine"},
                )
        except ImportError:
            self.chroma = None
            self.collection = None
        self._embedding_model = None

    def _load_registry(self) -> dict[str, dict]:
        if not self.registry_path.exists():
            return {}
        try:
            data = json.loads(self.registry_path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except json.JSONDecodeError:
            return {}

    def _save_registry(self) -> None:
        self.registry_path.write_text(json.dumps(self.registry, indent=2, ensure_ascii=False), encoding="utf-8")

    def _save_processed_chunks(self) -> None:
        chunks = []
        for record in self.registry.values():
            if record.get("ingestion_status") == "indexed":
                chunks.extend(record.get("chunks", []))
        self.processed_path.write_text(json.dumps(chunks, indent=2, ensure_ascii=False), encoding="utf-8")

    def _refresh_registry(self) -> None:
        self.registry = self._load_registry()

    def list_documents(self) -> list[dict]:
        self._refresh_registry()
        return [record for record in self.registry.values() if record.get("ingestion_status") != "deleted"]

    def get_document(self, document_id: str) -> dict | None:
        self._refresh_registry()
        return self.registry.get(document_id)

    def get_all_chunks(self) -> list[dict]:
        self._refresh_registry()
        chunks = []
        for record in self.registry.values():
            if record.get("ingestion_status") == "indexed":
                chunks.extend(record.get("chunks", []))
        return chunks

    def get_raw_path(self, record: dict) -> Path:
        stored_name = record.get("stored_filename") or record.get("source_filename", "")
        return resolve_safe_raw_path(self.settings.data_raw, stored_name)

    def _get_embedding_model(self):
        if self._embedding_model is None:
            from sentence_transformers import SentenceTransformer
            self._embedding_model = SentenceTransformer(self.settings.embedding_model, device="cpu")
        return self._embedding_model

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if self.settings.embedding_provider == "gemini":
            from ..generation.llm import GeminiClient

            client = GeminiClient(
                api_key=self.settings.gemini_api_key,
                base_url=self.settings.gemini_base_url,
                timeout_seconds=self.settings.gemini_timeout_seconds,
            )
            return client.embed_texts(texts, embedding_model=self.settings.gemini_embedding_model)
        model = self._get_embedding_model()
        embeddings = model.encode(
            texts,
            batch_size=self.settings.embedding_batch_size,
            show_progress_bar=False,
            normalize_embeddings=True,
        )
        return embeddings.tolist()

    def ingest_bytes(self, filename: str, content: bytes, category: str = "General") -> dict:
        self._refresh_registry()
        try:
            display_name = sanitize_filename(filename)
        except ValueError as exc:
            return self._failed_record(Path((filename or "invalid").replace("\\", "/")).name or "invalid", str(exc), Path(filename or "").suffix.lower(), file_size=len(content))

        suffix = Path(display_name).suffix.lower()
        if suffix not in ALLOWED_EXTENSIONS:
            return self._failed_record(display_name, "unsupported_file_type", suffix, file_size=len(content))
        if len(content) > self.settings.max_upload_mb * 1024 * 1024:
            return self._failed_record(display_name, f"File exceeds the {self.settings.max_upload_mb} MB size limit.", suffix, file_size=len(content))

        digest = hashlib.sha256(content).hexdigest()
        for existing in self.registry.values():
            if existing.get("sha256") == digest and existing.get("ingestion_status") == "indexed":
                # Do not silently mutate existing document metadata on duplicate upload.
                return {**existing, "duplicate": True}

        document_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"knowly-document:{digest}"))
        document_version = digest[:12]
        stored_filename = f"{document_id}{suffix}"
        final_path = resolve_safe_raw_path(self.settings.data_raw, stored_filename)
        temp_path: Path | None = None

        try:
            with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
                tmp.write(content)
                temp_path = Path(tmp.name)

            pages = parse_document(temp_path)
            chunks = chunk_pages(
                pages,
                document_id=document_id,
                source_filename=display_name,
                chunk_size=self.settings.chunk_size,
                chunk_overlap=self.settings.chunk_overlap,
                document_version=document_version,
            )
            if not chunks:
                raise ValueError("No readable text could be extracted")

            chunk_dicts = [self._chunk_to_dict(chunk) for chunk in chunks]
            page_count = len(pages) if suffix == ".pdf" else None
            if self.collection is None:
                raise RuntimeError("ChromaDB is not installed")
            embeddings = self.embed_texts([chunk.text for chunk in chunks])
            self.collection.upsert(
                ids=[chunk.chunk_id for chunk in chunks],
                embeddings=embeddings,
                documents=[chunk.text for chunk in chunks],
                metadatas=[{
                    "document_id": chunk.document_id,
                    "source_filename": chunk.source_filename,
                    "page_number": chunk.page_number if chunk.page_number is not None else -1,
                    "chunk_index": chunk.chunk_index,
                    "document_version": chunk.document_version,
                } for chunk in chunks],
            )

            # Only persist raw bytes inside data_raw AFTER parsing, chunking, and indexing succeed.
            final_path.write_bytes(content)

            record = {
                "document_id": document_id,
                "source_filename": display_name,
                "stored_filename": stored_filename,
                "original_extension": suffix,
                "file_size": len(content),
                "category": category.strip() or "General",
                "page_count": page_count,
                "sha256": digest,
                "chunk_count": len(chunks),
                "ingestion_status": "indexed",
                "ingestion_timestamp": datetime.now(timezone.utc).isoformat(),
                "document_version": document_version,
                "error": None,
                "chunks": chunk_dicts,
            }
            self.registry[document_id] = record
            self._save_registry()
            self._save_processed_chunks()
            return {**record, "duplicate": False}
        except Exception as exc:
            record = self._failed_record(
                display_name,
                str(exc),
                suffix,
                document_id=document_id,
                sha256=digest,
                file_size=len(content),
                category=category.strip() or "General",
            )
            self.registry[document_id] = record
            self._save_registry()
            return record
        finally:
            if temp_path is not None and temp_path.exists():
                temp_path.unlink(missing_ok=True)

    def _failed_record(
        self,
        filename: str,
        error: str,
        suffix: str,
        document_id: str | None = None,
        sha256: str | None = None,
        file_size: int = 0,
        category: str = "General",
    ) -> dict:
        document_id = document_id or str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()
        return {
            "document_id": document_id,
            "source_filename": filename,
            "stored_filename": None,
            "original_extension": suffix,
            "file_size": file_size,
            "category": category,
            "page_count": None,
            "sha256": sha256 or "",
            "chunk_count": 0,
            "ingestion_status": "failed",
            "ingestion_timestamp": now,
            "document_version": "failed",
            "error": error,
            "chunks": [],
        }

    @staticmethod
    def _chunk_to_dict(chunk: Chunk) -> dict:
        return {
            "chunk_id": chunk.chunk_id,
            "document_id": chunk.document_id,
            "source_filename": chunk.source_filename,
            "page_number": chunk.page_number,
            "chunk_index": chunk.chunk_index,
            "text": chunk.text,
            "ingestion_timestamp": chunk.ingestion_timestamp,
            "document_version": chunk.document_version,
        }

    def delete_document(self, document_id: str) -> bool:
        self._refresh_registry()
        record = self.registry.get(document_id)
        if not record:
            return False
        chunk_ids = [chunk["chunk_id"] for chunk in record.get("chunks", [])]
        if chunk_ids and self.collection is not None:
            self.collection.delete(ids=chunk_ids)

        stored_name = record.get("stored_filename") or record.get("source_filename", "")
        if stored_name:
            try:
                source_path = resolve_safe_raw_path(self.settings.data_raw, stored_name)
                if source_path.exists():
                    # Keep raw file if another record (legacy filename or another provider registry) still references it.
                    shared = False
                    if not record.get("stored_filename"):
                        shared = any(
                            other_id != document_id
                            and other.get("ingestion_status") == "indexed"
                            and (other.get("stored_filename") or other.get("source_filename")) == stored_name
                            for other_id, other in self.registry.items()
                        )
                    if not shared:
                        for reg_file in self.settings.storage_dir.glob("documents*.json"):
                            if reg_file.resolve() == self.registry_path.resolve():
                                continue
                            try:
                                other_registry = json.loads(reg_file.read_text(encoding="utf-8"))
                            except (json.JSONDecodeError, OSError):
                                continue
                            if not isinstance(other_registry, dict):
                                continue
                            if any(
                                other.get("ingestion_status") == "indexed"
                                and (other.get("stored_filename") or other.get("source_filename")) == stored_name
                                for other in other_registry.values()
                                if isinstance(other, dict)
                            ):
                                shared = True
                                break
                    if not shared:
                        source_path.unlink(missing_ok=True)
            except ValueError:
                pass

        record["ingestion_status"] = "deleted"
        record["chunks"] = []
        record["chunk_count"] = 0
        self._save_registry()
        self._save_processed_chunks()
        return True

    def reingest_document(self, document_id: str) -> dict:
        self._refresh_registry()
        record = self.registry.get(document_id)
        if not record:
            return {"error": "Document not found"}
        try:
            source_path = self.get_raw_path(record)
        except ValueError:
            return {"error": "Source file path is invalid"}
        if not source_path.exists():
            return {"error": "Source file is no longer available"}
        source_bytes = source_path.read_bytes()
        display_name = record["source_filename"]
        category = record.get("category", "General")
        self.delete_document(document_id)
        return self.ingest_bytes(display_name, source_bytes, category)
