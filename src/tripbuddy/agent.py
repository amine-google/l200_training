"""TripBuddy ADK Multi-Agent definition (Coordinator + Sequential Pipeline + App).

This module exposes ``root_agent`` and ``app`` following Google ADK conventions so
it can be run directly with ``adk web``, ``adk run``, ``adk eval``, or deployed
to Vertex AI Agent Engine / Cloud Run.
"""

from __future__ import annotations

from typing import Any

from google.adk.agents import LlmAgent, SequentialAgent
from google.adk.apps.app import App

from tripbuddy.config import get_settings
from tripbuddy.memory.async_consolidator import AsyncMemoryConsolidator
from tripbuddy.memory.compaction import build_adk_compaction_config
from tripbuddy.observability.intent_tracker import ObservabilityPlugin
from tripbuddy.observability.logging import configure_logging
from tripbuddy.observability.tracing import configure_tracing
from tripbuddy.plugins.guardrails import SafetyAndPolicyPlugin
from tripbuddy.prompts import (
    BOOKING_EXECUTOR_INSTRUCTION,
    COORDINATOR_CONSTITUTION,
    PLANNER_INSTRUCTION,
    RESEARCHER_INSTRUCTION,
)
from tripbuddy.routing import ModelRouter
from tripbuddy.security.secrets import bootstrap_runtime_credentials
from tripbuddy.tools.travel_tools import (
    check_seasonal_weather_advisory,
    estimate_trip_budget,
    reserve_hotel_booking_with_confirmation,
    retrieve_traveler_preferences,
    search_destination_highlights,
)

bootstrap_runtime_credentials()
_settings = get_settings()
_redactor = configure_logging(
    level=_settings.log_level,
    use_cloud_dlp=_settings.use_cloud_dlp,
    project_id=_settings.google_cloud_project,
)
configure_tracing(
    service_name="tripbuddy-agent",
    exporter=_settings.otel_exporter,
    otlp_endpoint=_settings.otlp_endpoint,
    project_id=_settings.google_cloud_project,
)

_router = ModelRouter()
memory_consolidator = AsyncMemoryConsolidator()


async def _schedule_async_memory_callback(callback_context: Any) -> None:
    """ADK after_agent_callback that consolidates traveler preferences asynchronously."""
    user_content = getattr(callback_context, "user_content", None)
    if user_content is None:
        return None
    parts = getattr(user_content, "parts", None) or []
    text = " ".join(str(getattr(p, "text", "")) for p in parts if getattr(p, "text", None))
    if not text.strip():
        return None

    session = getattr(callback_context, "_invocation_context", None)
    user_id = getattr(getattr(session, "session", None), "user_id", "traveler_demo")
    memory_consolidator.schedule_consolidation(user_id=str(user_id), conversation_text=text)
    return None


def build_agent_system() -> tuple[LlmAgent, App]:
    """Construct the multi-agent hierarchy and ADK App with compaction and plugins."""
    researcher_model = _router.model_for_role("destination_researcher").model
    planner_model = _router.model_for_role("itinerary_planner").model
    booking_model = _router.model_for_role("booking_executor").model
    coordinator_model = _router.model_for_role("coordinator").model

    destination_researcher = LlmAgent(
        name="destination_researcher",
        model=researcher_model,
        description="Gathers destination highlights, seasonal weather, and stored preferences.",
        instruction=RESEARCHER_INSTRUCTION,
        tools=[
            retrieve_traveler_preferences,
            search_destination_highlights,
            check_seasonal_weather_advisory,
        ],
        output_key="research_brief",
    )

    itinerary_planner = LlmAgent(
        name="itinerary_planner",
        model=planner_model,
        description="Creates day-by-day itineraries and verifies itemized USD budgets.",
        instruction=PLANNER_INSTRUCTION,
        tools=[estimate_trip_budget],
        output_key="itinerary_plan",
    )

    booking_executor = LlmAgent(
        name="booking_executor",
        model=booking_model,
        description="Handles hotel reservation requests with Human-in-the-Loop confirmation.",
        instruction=BOOKING_EXECUTOR_INSTRUCTION,
        tools=[reserve_hotel_booking_with_confirmation],
        output_key="booking_status",
    )

    trip_planning_pipeline = SequentialAgent(
        name="trip_planning_pipeline",
        description="Sequential multi-agent workflow: Research -> Itinerary Planning -> Booking.",
        sub_agents=[destination_researcher, itinerary_planner, booking_executor],
    )

    coordinator = LlmAgent(
        name="tripbuddy_coordinator",
        model=coordinator_model,
        description="Top-level Concierge Travel Coordinator orchestrating TripBuddy specialists.",
        instruction=COORDINATOR_CONSTITUTION,
        tools=[
            retrieve_traveler_preferences,
            check_seasonal_weather_advisory,
        ],
        sub_agents=[trip_planning_pipeline],
        after_agent_callback=_schedule_async_memory_callback,
    )

    adk_app = App(
        name="tripbuddy",
        root_agent=coordinator,
        events_compaction_config=build_adk_compaction_config(),
        plugins=[
            SafetyAndPolicyPlugin(),
            ObservabilityPlugin(redactor=_redactor),
        ],
    )
    return coordinator, adk_app


root_agent, app = build_agent_system()
