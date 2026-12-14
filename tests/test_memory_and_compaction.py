"""Tests for persistent SQLite memory, PII scrubbing, compaction, and async consolidation."""

from __future__ import annotations

from pathlib import Path

import pytest

from tripbuddy.memory.async_consolidator import AsyncMemoryConsolidator
from tripbuddy.memory.compaction import compact_conversation_history
from tripbuddy.memory.store import SqliteMemoryStore, set_default_memory_store
from tripbuddy.tools.travel_tools import retrieve_traveler_preferences


def test_sqlite_memory_store_persists_and_redacts_pii(tmp_path: Path) -> None:
    db_file = tmp_path / "memory.db"
    store = SqliteMemoryStore(db_path=db_file)

    store.save_memory(
        user_id="traveler_42",
        content="I prefer vegetarian food and boutique hotels. Email me at alice@example.com.",
    )
    results = store.search_memories(user_id="traveler_42", query="vegetarian hotels")
    assert len(results) == 1
    assert "alice@example.com" not in results[0]["content"]
    assert "[REDACTED_EMAIL]" in results[0]["content"]

    # Verify tool reads from persistent store.
    set_default_memory_store(store)
    try:
        pref_out = retrieve_traveler_preferences("traveler_42", query="vegetarian")
        assert pref_out["status"] == "ok"
        assert len(pref_out["preferences"]) == 1
    finally:
        set_default_memory_store(None)


def test_history_compaction_reduces_token_bloat() -> None:
    messages = [
        {"role": "user", "content": f"Turn {i}: " + ("planning details " * 25)} for i in range(12)
    ]
    result = compact_conversation_history(messages, max_tokens=200, keep_recent=3)
    assert result.compacted_count == 9
    assert len(result.messages) == 4  # 1 summary + 3 recent
    assert result.messages[0]["role"] == "system"
    assert "Compacted summary" in result.messages[0]["content"]


@pytest.mark.asyncio
async def test_async_memory_consolidator_runs_non_blocking(tmp_path: Path) -> None:
    store = SqliteMemoryStore(db_path=tmp_path / "async_memory.db")
    consolidator = AsyncMemoryConsolidator(store=store)

    task = consolidator.schedule_consolidation(
        user_id="traveler_async",
        conversation_text=(
            "We prefer direct flights and a relaxed morning pace. "
            "Please avoid spicy food and reach me at 555-123-4567."
        ),
    )
    saved_count = await task
    await consolidator.drain()

    assert saved_count == 2
    memories = store.search_memories("traveler_async")
    assert len(memories) == 2
    combined = " ".join(m["content"] for m in memories)
    assert "555-123-4567" not in combined
    assert "[REDACTED_PHONE]" in combined
