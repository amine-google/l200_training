"""Programmatic runner wiring TripBuddy App with persistent DatabaseSessionService."""

from __future__ import annotations

import asyncio

from google.adk.runners import Runner
from google.genai import types

from tripbuddy.agent import app, memory_consolidator
from tripbuddy.memory.store import create_session_service


async def run_single_turn(
    prompt: str,
    user_id: str = "traveler_demo",
    session_id: str = "demo_session_01",
) -> str:
    """Execute one user turn against TripBuddy with persistent session state."""
    session_service = create_session_service()
    existing = await session_service.get_session(
        app_name=app.name, user_id=user_id, session_id=session_id
    )
    if existing is None:
        await session_service.create_session(
            app_name=app.name, user_id=user_id, session_id=session_id
        )

    runner = Runner(app=app, session_service=session_service)
    content = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])

    final_chunks: list[str] = []
    async for event in runner.run_async(
        user_id=user_id,
        session_id=session_id,
        new_message=content,
    ):
        if event.content and event.content.parts:
            for part in event.content.parts:
                if getattr(part, "text", None):
                    final_chunks.append(part.text)

    await memory_consolidator.drain()
    return "\n".join(final_chunks)


def main() -> None:
    """Minimal CLI entrypoint for quick local smoke tests."""
    import sys

    query = (
        " ".join(sys.argv[1:]).strip()
        or "Plan a 3-night moderate food and culture trip to Lisbon in spring."
    )
    print(asyncio.run(run_single_turn(query)))


if __name__ == "__main__":
    main()
