"""Context bloat management: ADK EventsCompactionConfig and sliding-window compactor."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from tripbuddy.config import get_settings


def build_adk_compaction_config() -> Any:
    """Build Google ADK's EventsCompactionConfig to automatically compact session history."""
    settings = get_settings()
    try:
        from google.adk.apps.app import EventsCompactionConfig

        return EventsCompactionConfig(
            compaction_interval=settings.compaction_interval,
            overlap_size=settings.compaction_overlap_size,
        )
    except ImportError:  # pragma: no cover
        return {
            "compaction_interval": settings.compaction_interval,
            "overlap_size": settings.compaction_overlap_size,
        }


@dataclass(frozen=True)
class CompactionResult:
    """Summary of a conversation history compaction pass."""

    messages: list[dict[str, str]]
    compacted_count: int
    estimated_tokens: int


def estimate_token_count(text: str) -> int:
    """Fast heuristic token estimator (~4 characters per token)."""
    return max(1, (len(text) + 3) // 4)


def compact_conversation_history(
    messages: list[dict[str, str]],
    max_tokens: int = 1200,
    keep_recent: int = 4,
) -> CompactionResult:
    """Compact long conversation history into a rolling summary + recent sliding window.

    Prevents context window bloat when conversations span many turns while
    preserving key user constraints (destinations, budget, pace, dietary needs).
    """
    total_tokens = sum(estimate_token_count(m.get("content", "")) for m in messages)
    if total_tokens <= max_tokens or len(messages) <= keep_recent:
        return CompactionResult(
            messages=list(messages),
            compacted_count=0,
            estimated_tokens=total_tokens,
        )

    older = messages[:-keep_recent]
    recent = messages[-keep_recent:]

    summary_bullets: list[str] = []
    for msg in older:
        role = msg.get("role", "user")
        snippet = msg.get("content", "").strip().replace("\n", " ")
        if snippet:
            summary_bullets.append(f"- {role}: {snippet[:140]}")

    summary_msg = {
        "role": "system",
        "content": (
            f"Compacted summary of {len(older)} earlier turn(s):\n"
            + "\n".join(summary_bullets[-8:])
        ),
    }
    compacted = [summary_msg, *recent]
    new_tokens = sum(estimate_token_count(m.get("content", "")) for m in compacted)
    return CompactionResult(
        messages=compacted,
        compacted_count=len(older),
        estimated_tokens=new_tokens,
    )
