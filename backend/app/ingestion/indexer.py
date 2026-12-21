"""Persistent document registry and vector index management."""

from __future__ import annotations

import hashlib
import json
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path

from ..config import Settings
from .chunker import Chunk, chunk_pages
from .parser import parse_document


class DocumentIndexer:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.settings.storage_dir.mkdir(parents=True, exist_ok=True)
        self.settings.data_raw.mkdir(parents=True, exist_ok=True)
        self.settings.data_processed.mkdir(parents=True, exist_ok=True)

        self.registry_path = self.settings.storage_dir / "documents.json"
        self.processed_path = self.settings.data_processed / "chunks.json"
        self.registry: dict[str, dict] = self._load_registry()
        try:
            import chromadb
            self.chroma = chromadb.PersistentClient(path=str(self.settings.storage_dir / "chroma"))
            self.collection = self.chroma.get_or_create_collection("knowly_chunks")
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

    def _get_embedding_model(self):
        if self._embedding_model is None:
            from sentence_transformers import SentenceTransformer
            self._embedding_model = SentenceTransformer(self.settings.embedding_model, device="cpu")
        return self._embedding_model

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        model = self._get_embedding_model()
        embeddings = model.encode(texts, batch_size=self.settings.embedding_batch_size, show_progress_bar=False, normalize_embeddings=True)
        return embeddings.tolist()

    def ingest_bytes(self, filename: str, content: bytes, category: str = "General") -> dict:
        self._refresh_registry()
        suffix = Path(filename).suffix.lower()
        if suffix not in {".pdf", ".txt", ".docx"}:
            return self._failed_record(filename, "unsupported_file_type", suffix)
        if len(content) > self.settings.max_upload_mb * 1024 * 1024:
            return self._failed_record(filename, "file_too_large", suffix)

        digest = hashlib.sha256(content).hexdigest()
        for existing in self.registry.values():
            if existing.get("sha256") == digest and existing.get("ingestion_status") == "indexed":
                existing["category"] = category.strip() or "General"
                self._save_registry()
                return {**existing, "duplicate": True}

        source_path = self.settings.data_raw / filename
        source_path.write_bytes(content)
        document_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"knowly-document:{digest}"))
        document_version = digest[:12]

        try:
            pages = parse_document(source_path)
            chunks = chunk_pages(
                pages,
                document_id=document_id,
                source_filename=filename,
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

            record = {
                "document_id": document_id,
                "source_filename": filename,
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
            record["duplicate"] = False
            return record
        except Exception as exc:
            record = self._failed_record(filename, str(exc), suffix, document_id=document_id, sha256=digest)
            self.registry[document_id] = record
            self._save_registry()
            return record

    def _failed_record(self, filename: str, error: str, suffix: str, document_id: str | None = None, sha256: str | None = None) -> dict:
        document_id = document_id or str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()
        return {
            "document_id": document_id,
            "source_filename": filename,
            "original_extension": suffix,
            "file_size": 0,
            "category": "General",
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
        record = self.registry.get(document_id)
        if not record:
            return False
        chunk_ids = [chunk["chunk_id"] for chunk in record.get("chunks", [])]
        if chunk_ids and self.collection is not None:
            self.collection.delete(ids=chunk_ids)
        record["ingestion_status"] = "deleted"
        record["chunks"] = []
        record["chunk_count"] = 0
        self._save_registry()
        self._save_processed_chunks()
        source_path = self.settings.data_raw / record.get("source_filename", "")
        if source_path.exists():
            source_path.unlink(missing_ok=True)
        return True

    def reingest_document(self, document_id: str) -> dict:
        record = self.registry.get(document_id)
        if not record:
            return {"error": "Document not found"}
        source_path = self.settings.data_raw / record["source_filename"]
        if not source_path.exists():
            return {"error": "Source file is no longer available"}
        source_bytes = source_path.read_bytes()
        self.delete_document(document_id)
        return self.ingest_bytes(record["source_filename"], source_bytes, record.get("category", "General"))
