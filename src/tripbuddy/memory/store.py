"""Persistent session state and SQLite-backed long-term memory store with PII redaction."""

from __future__ import annotations

import math
import re
import sqlite3
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from tripbuddy.config import get_settings
from tripbuddy.observability.pii import PIIRedactor

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _tokenize(text: str) -> Counter[str]:
    return Counter(_TOKEN_RE.findall(text.lower()))


def _cosine_similarity(a: Counter[str], b: Counter[str]) -> float:
    if not a or not b:
        return 0.0
    common = set(a.keys()) & set(b.keys())
    dot = sum(a[k] * b[k] for k in common)
    norm_a = math.sqrt(sum(v * v for v in a.values()))
    norm_b = math.sqrt(sum(v * v for v in b.values()))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


class SqliteMemoryStore:
    """Persistent SQLite memory store with mandatory PII scrubbing before writes."""

    def __init__(
        self,
        db_path: Path | str,
        redactor: PIIRedactor | None = None,
    ) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._redactor = redactor or PIIRedactor(use_cloud_dlp=False)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS traveler_memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    category TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_traveler_memories_user
                ON traveler_memories (user_id, created_at DESC)
                """
            )

    def save_memory(self, user_id: str, content: str, category: str = "preference") -> int:
        """Persist a PII-redacted memory entry to SQLite."""
        scrubbed = self._redactor.redact_text(content).strip()
        now = datetime.now(UTC).isoformat()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO traveler_memories (user_id, category, content, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (user_id, category, scrubbed, now),
            )
            return int(cur.lastrowid or 0)

    def search_memories(
        self,
        user_id: str,
        query: str = "",
        limit: int = 5,
    ) -> list[dict[str, Any]]:
        """Retrieve relevant memories for a user ranked by cosine similarity + recency."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, user_id, category, content, created_at
                FROM traveler_memories
                WHERE user_id = ?
                ORDER BY id DESC
                LIMIT 100
                """,
                (user_id,),
            ).fetchall()

        records = [dict(row) for row in rows]
        if not query.strip():
            return records[:limit]

        q_vec = _tokenize(query)
        scored = sorted(
            records,
            key=lambda r: (_cosine_similarity(q_vec, _tokenize(r["content"])), r["id"]),
            reverse=True,
        )
        return scored[:limit]


_DEFAULT_MEMORY_STORE: SqliteMemoryStore | None = None


def get_default_memory_store() -> SqliteMemoryStore:
    """Return a singleton persistent SQLite memory store configured from Settings."""
    global _DEFAULT_MEMORY_STORE
    if _DEFAULT_MEMORY_STORE is None:
        settings = get_settings()
        redactor = PIIRedactor(
            use_cloud_dlp=settings.use_cloud_dlp,
            project_id=settings.google_cloud_project,
        )
        _DEFAULT_MEMORY_STORE = SqliteMemoryStore(
            db_path=settings.memory_db_path,
            redactor=redactor,
        )
    return _DEFAULT_MEMORY_STORE


def set_default_memory_store(store: SqliteMemoryStore | None) -> None:
    """Override the default memory store (useful for isolated tests)."""
    global _DEFAULT_MEMORY_STORE
    _DEFAULT_MEMORY_STORE = store


def create_session_service(session_db_url: str | None = None) -> Any:
    """Create a persistent ADK DatabaseSessionService (with Vertex AI option in prod)."""
    settings = get_settings()
    db_url = session_db_url or settings.session_db_url
    if db_url.startswith("sqlite"):
        # Ensure parent folder exists for local sqlite file paths.
        parts = db_url.split("///", 1)
        if len(parts) == 2 and parts[1] and parts[1] != ":memory:":
            Path(parts[1]).parent.mkdir(parents=True, exist_ok=True)

    from google.adk.sessions import DatabaseSessionService

    return DatabaseSessionService(db_url=db_url)
