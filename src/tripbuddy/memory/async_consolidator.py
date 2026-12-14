"""Non-blocking asynchronous memory extraction and consolidation."""

from __future__ import annotations

import asyncio
import re
from typing import Any

from tripbuddy.memory.store import SqliteMemoryStore, get_default_memory_store
from tripbuddy.observability.logging import get_logger

_PREFERENCE_CUES = re.compile(
    r"\b(prefer|love|hate|avoid|vegetarian|vegan|budget|luxury|moderate|allergic|pace|direct flight)\b",
    re.IGNORECASE,
)


class AsyncMemoryConsolidator:
    """Schedules memory extraction and persistence as background asyncio tasks.

    This ensures expensive memory consolidation never blocks the interactive
    user turn while still guaranteeing PII scrubbing before storage.
    """

    def __init__(self, store: SqliteMemoryStore | None = None) -> None:
        self._store = store
        self._logger = get_logger("tripbuddy.memory.async")
        self._pending_tasks: set[asyncio.Task[Any]] = set()

    @property
    def store(self) -> SqliteMemoryStore:
        return self._store or get_default_memory_store()

    def extract_candidate_memories(self, conversation_text: str) -> list[str]:
        """Extract concise traveler preference sentences from a turn."""
        candidates: list[str] = []
        for sentence in re.split(r"(?<=[.!?])\s+", conversation_text.strip()):
            cleaned = sentence.strip()
            if len(cleaned) >= 12 and _PREFERENCE_CUES.search(cleaned):
                candidates.append(cleaned)
        return candidates

    async def _consolidate_worker(self, user_id: str, conversation_text: str) -> int:
        """Background coroutine that extracts, scrubs, and persists traveler memories."""
        candidates = self.extract_candidate_memories(conversation_text)
        saved = 0
        for item in candidates:
            await asyncio.to_thread(self.store.save_memory, user_id, item, "preference")
            saved += 1
        self._logger.info(
            "async_memory_consolidated",
            user_id=user_id,
            saved_count=saved,
        )
        return saved

    def schedule_consolidation(self, user_id: str, conversation_text: str) -> asyncio.Task[int]:
        """Fire-and-forget background task so the agent response returns immediately."""
        task: asyncio.Task[int] = asyncio.create_task(
            self._consolidate_worker(user_id=user_id, conversation_text=conversation_text)
        )
        self._pending_tasks.add(task)
        task.add_done_callback(self._pending_tasks.discard)
        return task

    async def drain(self) -> None:
        """Await all in-flight background consolidation tasks (used in tests/shutdown)."""
        if self._pending_tasks:
            await asyncio.gather(*list(self._pending_tasks), return_exceptions=True)
