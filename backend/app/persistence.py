"""SQLite persistence for conversations and application preferences."""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class AppPersistence:
    def __init__(self, db_path: Path):
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self.db_path = db_path
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS messages (
                    id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    citations TEXT NOT NULL DEFAULT '[]',
                    retrieved_chunks TEXT NOT NULL DEFAULT '[]',
                    contradiction TEXT DEFAULT NULL,
                    evidence_status TEXT,
                    retrieval_mode TEXT,
                    model TEXT,
                    latency_ms TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS preferences (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
            """)
            # Safe in-place migration for existing databases created before retrieved_chunks existed.
            cols = {row["name"] for row in connection.execute("PRAGMA table_info(messages)").fetchall()}
            if "retrieved_chunks" not in cols:
                connection.execute("ALTER TABLE messages ADD COLUMN retrieved_chunks TEXT NOT NULL DEFAULT '[]'")
            if "contradiction" not in cols:
                connection.execute("ALTER TABLE messages ADD COLUMN contradiction TEXT DEFAULT NULL")

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()

    def create_conversation(self, title: str = "New conversation") -> dict:
        conversation_id = str(uuid.uuid4())
        now = self._now()
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO conversations(id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
                (conversation_id, title.strip() or "New conversation", now, now),
            )
        return self.get_conversation(conversation_id)

    def list_conversations(self) -> list[dict]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM conversations ORDER BY updated_at DESC"
            ).fetchall()
        return [dict(row) for row in rows]

    def get_conversation(self, conversation_id: str) -> dict | None:
        with self._connect() as connection:
            conversation = connection.execute(
                "SELECT * FROM conversations WHERE id = ?", (conversation_id,)
            ).fetchone()
            if conversation is None:
                return None
            messages = connection.execute(
                "SELECT * FROM messages WHERE conversation_id = ? ORDER BY created_at ASC",
                (conversation_id,),
            ).fetchall()
        result = dict(conversation)
        result["messages"] = [dict(row) for row in messages]
        return result

    def add_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        citations: list[dict] | None = None,
        retrieved_chunks: list[dict] | None = None,
        contradiction: dict | None = None,
        evidence_status: str | None = None,
        retrieval_mode: str | None = None,
        model: str | None = None,
        latency_ms: dict[str, float] | None = None,
    ) -> dict:
        message_id = str(uuid.uuid4())
        now = self._now()
        with self._connect() as connection:
            conversation = connection.execute(
                "SELECT id FROM conversations WHERE id = ?", (conversation_id,)
            ).fetchone()
            if conversation is None:
                raise KeyError("Conversation not found")
            connection.execute(
                """
                INSERT INTO messages(
                    id, conversation_id, role, content, citations, retrieved_chunks, contradiction,
                    evidence_status, retrieval_mode, model, latency_ms, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    message_id,
                    conversation_id,
                    role,
                    content,
                    json.dumps(citations or [], ensure_ascii=False),
                    json.dumps(retrieved_chunks or [], ensure_ascii=False),
                    json.dumps(contradiction, ensure_ascii=False) if contradiction else None,
                    evidence_status,
                    retrieval_mode,
                    model,
                    json.dumps(latency_ms or {}, ensure_ascii=False),
                    now,
                ),
            )
            if role == "user":
                title = content.strip().replace("\n", " ")[:64]
                connection.execute(
                    "UPDATE conversations SET title = CASE WHEN title = 'New conversation' THEN ? ELSE title END, updated_at = ? WHERE id = ?",
                    (title or "New conversation", now, conversation_id),
                )
            else:
                connection.execute(
                    "UPDATE conversations SET updated_at = ? WHERE id = ?",
                    (now, conversation_id),
                )
        return self.get_conversation(conversation_id)["messages"][-1]

    def rename_conversation(self, conversation_id: str, title: str) -> dict | None:
        cleaned = title.strip()
        if not cleaned:
            raise ValueError("Conversation title cannot be blank")
        now = self._now()
        with self._connect() as connection:
            cursor = connection.execute(
                "UPDATE conversations SET title = ?, updated_at = ? WHERE id = ?",
                (cleaned, now, conversation_id),
            )
            if cursor.rowcount == 0:
                return None
        return self.get_conversation(conversation_id)

    def delete_conversation(self, conversation_id: str) -> bool:
        with self._connect() as connection:
            connection.execute(
                "DELETE FROM messages WHERE conversation_id = ?", (conversation_id,)
            )
            cursor = connection.execute(
                "DELETE FROM conversations WHERE id = ?", (conversation_id,)
            )
        return cursor.rowcount > 0

    def get_preferences(self) -> dict[str, str]:
        with self._connect() as connection:
            rows = connection.execute("SELECT key, value FROM preferences").fetchall()
        return {row["key"]: row["value"] for row in rows}

    def set_preferences(self, preferences: dict[str, Any]) -> dict[str, str]:
        now = self._now()
        with self._connect() as connection:
            for key, value in preferences.items():
                serialized = value if isinstance(value, str) else json.dumps(value)
                connection.execute(
                    """
                    INSERT INTO preferences(key, value, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(key) DO UPDATE SET
                        value = excluded.value,
                        updated_at = excluded.updated_at
                    """,
                    (str(key), serialized, now),
                )
        return self.get_preferences()
